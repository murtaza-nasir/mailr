"""scan_recent's full-text prefilter (integrations/speakr/mail.py `_scan_query`) passes every
message the old ILIKE conditions found: links with a port, a path prefix, an upper-case host, a
host without a dot or an IP address, and the two notice subjects. The ILIKE conditions still decide,
so nothing new is found either."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Text, select

from mailr.db import sessionmaker
from mailr.integrations.speakr import mail as smail
from mailr.models import Connector, Conversation, Message

BODIES = [
    ("", "Your recording: https://{h}/recordings/12 is ready"),
    ("", "Open <{H}/sub/recordings/7>."),
    ("", "Plain text {h} and /recordings/ apart"),
    ("Transcription ready: Weekly sync", "No link at all"),
    ("Transcription failed: Board", ""),
    ("", "https://other.example/recordings/3"),
    ("", "{h} is down for maintenance"),
    ("Re: transcription ready soon", "nothing"),
]


@pytest.mark.db_user
@pytest.mark.parametrize("base", ["https://speakr.lan:8899", "https://speakr.example.com", "http://localhost:5000",
                                  "http://192.168.1.5:8080", "https://tools.example/speakr"])
async def test_scan_prefilter_finds_what_the_ilike_scan_found(user, monkeypatch, base):
    from urllib.parse import urlsplit

    host = urlsplit(base).hostname or ""
    netloc = urlsplit(base).netloc
    now = datetime.now(UTC)
    async with sessionmaker()() as db:
        conn = Connector(user_id=user.id, kind="speakr", name="S", config={"base_url": base}, data_class="normal")
        db.add(conn)
        for i, (subject, body) in enumerate(BODIES):
            c = Conversation(user_id=user.id, subject=subject, norm_subject=subject.lower())
            db.add(c)
            await db.flush()
            db.add(Message(user_id=user.id, conversation_id=c.id, message_id_hdr=f"<scan{i}@example.test>",
                           subject=subject, norm_subject=subject.lower(), from_email="n@example.test",
                           body_text=body.format(h=netloc, H=f"HTTP://{netloc.upper()}"),
                           date=now - timedelta(hours=i), received_at=now))
        await db.commit()
        cid = conn.id
        # The scan before the prefilter: the ILIKE conditions alone.
        expected = set((await db.execute(select(Message.id).where(
            Message.user_id == user.id, Message.deleted.is_(False), Message.draft.is_(False),
            (Message.subject.ilike("Transcription ready:%") | Message.subject.ilike("Transcription failed:%")
             | Message.body_text.ilike(f"%{host}%/recordings/%")),
            Message.conversation_id.cast(Text).is_not(None)))).scalars())

    seen: set[int] = set()

    async def refs(_db, m, _conns=None):
        seen.add(m.id)
        return []

    monkeypatch.setattr(smail, "refs_of_message", refs)
    await smail.scan_recent(cid)
    assert len(expected) >= 4  # two links, two notice subjects (and the host near a path)
    assert seen == expected
