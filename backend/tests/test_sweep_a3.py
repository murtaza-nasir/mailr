"""Fixes from the December 2026 backend sweep (A3 findings)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from mailr.connectors.gmail import ALL_MAIL, GmailConnector


async def test_a3_001_gmail_all_mail_sweep_skips_unchanged_folder(monkeypatch):
    """A3 #01: an unchanged All Mail listing is not looked up in the database again."""
    calls = 0

    class FakeCtx:
        state: dict = {}

        async def known_upstream(self, folder, uv, **_kw):
            nonlocal calls
            calls += 1
            return {1, 2, 3}

        async def apply_remote(self, *a, **kw):
            pass

        async def vanished(self, *a, **kw):
            raise AssertionError("nothing is gone")

    class FakeSession:
        client = SimpleNamespace(fetch=None)
        conn = client

        def has(self, _cap):
            return False

        async def call(self, *_a, **_kw):
            return {}

    conn = GmailConnector.__new__(GmailConnector)
    conn.row = SimpleNamespace(id=1, mode="mirror")
    session = FakeSession()

    async def _open():
        return session

    async def _list_present(_s, _folder, _uv, _last):
        return {1, 2, 3}, 3, 3

    async def _folders():
        return []

    monkeypatch.setattr(conn, "_open", _open, raising=False)
    monkeypatch.setattr(conn, "_list_present", _list_present, raising=False)
    monkeypatch.setattr(conn, "folders", _folders, raising=False)
    ctx = FakeCtx()
    fs = {"last_uid": 3}
    await conn._pull_remote_changes(ctx, "[Gmail]/All Mail", ALL_MAIL, 9, fs)
    await conn._pull_remote_changes(ctx, "[Gmail]/All Mail", ALL_MAIL, 9, fs)
    assert calls == 1


async def test_a3_004_abandoned_idempotency_key_runs_again(client, user):
    """A3 #04: a key whose request died (left pending) is taken over after a few minutes."""
    import uuid

    from sqlalchemy import text

    from mailr.db import session_scope

    h = {"Idempotency-Key": "k-" + uuid.uuid4().hex}
    r1 = await client.post("/api/v1/labels", json={"name": "Abandoned"}, headers=h)
    assert r1.status_code == 200
    async with session_scope() as db:
        await db.execute(text(
            "UPDATE idempotency_keys SET status='pending', response=NULL, "
            "created_at = now() - interval '10 minutes' WHERE user_id=:u"), {"u": user.id})
    r2 = await client.post("/api/v1/labels", json={"name": "Abandoned"}, headers=h)
    assert r2.status_code == 200, r2.text
    assert r2.headers.get("idempotent-replayed") is None
    # The new run is stored and replays as usual.
    r3 = await client.post("/api/v1/labels", json={"name": "Abandoned"}, headers=h)
    assert r3.headers.get("idempotent-replayed") == "true"


async def test_a3_005_merge_moves_event_links_and_assistant_runs(client, user, raw):
    """A3 #05: events, assistant runs and outbox rows follow a merged conversation."""
    from helpers.audit_fixes import _conn, _ingest
    from sqlalchemy import select

    from mailr.db import session_scope
    from mailr.models import AssistantRun, EventLink, Outbox

    cid = await _conn(user.id)
    m1, c1, _ = await _ingest(user, raw("Budget", msgid="<b1@x.org>"), cid)
    m2, c2, _ = await _ingest(user, raw("Travel", msgid="<t1@x.org>"), cid)
    assert c1 != c2
    async with session_scope() as db:
        db.add(EventLink(user_id=user.id, conversation_id=c2, connector_id=cid, kind="event", href="/e.ics",
                         uid="e-1", summary="Trip"))
        db.add(AssistantRun(user_id=user.id, trigger="manual", message_id=m2, conversation_id=c2, status="done"))
    r = await client.post("/api/v1/conversations/merge", json={"ids": [c1, c2]})
    assert r.status_code == 200
    target = r.json()["conversation_id"]
    async with session_scope() as db:
        links = (await db.execute(select(EventLink.conversation_id).where(EventLink.user_id == user.id))).scalars().all()
        runs = (await db.execute(select(AssistantRun.conversation_id).where(
            AssistantRun.user_id == user.id))).scalars().all()
        assert (await db.execute(select(Outbox).where(Outbox.user_id == user.id))).first() is None
    assert links == [target] and runs == [target]


async def test_a3_009_delete_label_with_underscore_keeps_other_folders(client, user):
    """A3 #09: `_` in a label name is no wildcard when its sub-labels are found."""
    from sqlalchemy import select

    from mailr.db import session_scope
    from mailr.models import Connector, Job

    async with session_scope() as db:
        db.add(Connector(user_id=user.id, kind="imap", name="Mirror", mode="mirror", data_class="normal",
                         config={}, state={}, enabled=True))
    ids = {}
    for name in ("2024_taxes", "2024-taxes", "2024-taxes/receipts", "2024_taxes/kept"):
        r = await client.post("/api/v1/labels", json={"name": name})
        ids[name] = r.json()["id"]
    r = await client.delete(f"/api/v1/labels/{ids['2024_taxes']}")
    assert r.status_code == 200, r.text
    async with session_scope() as db:
        ops = (await db.execute(select(Job.payload).where(Job.user_id == user.id,
                                                          Job.kind == "connector.folder_op"))).scalars().all()
    deletes = [n for op in ops if op.get("op") == "delete" for n in op["names"]]
    assert sorted(deletes) == ["2024_taxes", "2024_taxes/kept"]


@pytest.mark.parametrize("case", ["name", "address", "message_id", "in_reply_to", "recipient"])
async def test_a3_015_long_headers_are_stored(user, raw, case):
    """A3 #15: an over-long sender name, address, Message-ID or In-Reply-To no longer stops the
    email from being stored."""
    from helpers.audit_fixes import _ingest

    from mailr.db import session_scope
    from mailr.models import Message

    long = "x" * 1100
    kw: dict = {}
    if case == "name":
        kw["frm"] = f"{'N' * 400} <alice@example.org>"
    elif case == "address":
        kw["frm"] = f"Alice <{'a' * 360}@example.org>"
    elif case == "message_id":
        kw["msgid"] = f"<{long}@example.org>"
    elif case == "in_reply_to":
        kw["irt"] = f"<{long}@example.org>"
    elif case == "recipient":
        kw["frm"] = f"Me <{user.email}>"
        kw["to"] = f"Bob <{'b' * 360}@example.org>, carol@example.org"
    mid, cid, _ = await _ingest(user, raw("Long header", **kw))
    async with session_scope() as db:
        m = await db.get(Message, mid)
        assert m is not None and cid is not None
        assert len(m.from_name) <= 300 and len(m.from_email) <= 320
        assert m.message_id_hdr is None or len(m.message_id_hdr) <= 998
        assert m.in_reply_to is None and all(len(r) <= 998 for r in m.references or [])


def test_a3_007_rethread_command_is_gone(monkeypatch, capsys):
    """A3 #07: `mailr rethread` (which lost mute, snooze and follow-ups) is removed."""
    import sys

    from mailr import cli
    from mailr.core import threading

    assert not hasattr(threading, "rethread_all")
    monkeypatch.setattr(sys, "argv", ["mailr", "rethread", "a@example.org"])
    with pytest.raises(SystemExit) as e:
        cli.main()
    assert e.value.code == 2


async def test_a3_014_new_backfills_run_once_on_their_own(user, monkeypatch):
    """A3 #14: a release's one-off backfill runs once after the upgrade; the existing ones are done."""
    from mailr.core import backfills

    assert await backfills.queue_due() == []  # the migration recorded the existing ones
    ran: list[int] = []

    async def fill(uid):
        ran.append(uid)

    monkeypatch.setitem(backfills.ONCE, "test-backfill", fill)
    assert await backfills.queue_due() == ["test-backfill"]
    await backfills.run_backfill({"name": "test-backfill"}, None)
    assert user.id in ran
    assert await backfills.queue_due() == []
    await backfills.run_backfill({"name": "test-backfill"}, None)
    assert ran.count(user.id) == 1


@pytest.mark.parametrize("old", ["langid-backfill", "resnippet", "auth-results-backfill", "decisions"])
def test_a3_014_backfills_are_under_maintenance(monkeypatch, old):
    import sys

    from mailr import cli

    monkeypatch.setattr(sys, "argv", ["mailr", old, "--help"])
    with pytest.raises(SystemExit) as e:
        cli.main()
    assert e.value.code == 2
    seen = {}
    monkeypatch.setattr(cli, "_run", lambda coro: seen.setdefault("c", coro.cr_code.co_name) and coro.close())
    monkeypatch.setattr(sys, "argv", ["mailr", "maintenance", "langid-backfill", "--days", "1"])
    cli.main()
    assert seen["c"] == "_langid_backfill"


async def test_a3_013_duplicate_indexes_gone_and_messages_fillfactor():
    """A3 #13: prefix-duplicate indexes are dropped; messages keep room for HOT updates."""
    from sqlalchemy import text

    from mailr.db import session_scope

    async with session_scope() as db:
        left = (await db.execute(text(
            "SELECT indexname FROM pg_indexes WHERE indexname = ANY(:n)"),
            {"n": ["ix_labels_user_id", "ix_assistant_runs_order_id", "ix_speakr_participant_aliases_conn",
                   "ix_review_sender_choices_user_id"]})).scalars().all()
        opts = (await db.execute(text("SELECT reloptions FROM pg_class WHERE relname='messages'"))).scalar()
        trgm = (await db.execute(text("SELECT count(*) FROM pg_indexes WHERE indexname = ANY(:n)"),
                                 {"n": ["ix_msg_cc_trgm", "ix_msg_bcc_trgm", "ix_msg_list_trgm"]})).scalar()
    assert left == [] and "fillfactor=90" in (opts or []) and trgm == 3


def test_a3_006_passages_have_no_conversation_column():
    """A3 #06: the passage's conversation comes from its message; the stale copy is gone."""
    from mailr.models import MessagePassage

    assert "conversation_id" not in MessagePassage.__table__.c


@pytest.mark.parametrize("status", ["failed", "uncertain"])
async def test_a3_008_upload_cleanup_keeps_files_of_retryable_sends(user, status):
    """A3 #08: a failed or uncertain send can be retried, so its attachments stay."""
    import os
    import time
    from datetime import UTC, datetime
    from pathlib import Path

    from mailr.config import get_settings
    from mailr.core import tasks
    from mailr.db import session_scope
    from mailr.models import Connector, Identity, Outbox

    d = Path(get_settings().data_dir) / "uploads" / str(user.id)
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"blob{status}.bin"
    f.write_bytes(b"x")
    old = time.time() - 40 * 86400
    os.utime(f, (old, old))
    async with session_scope() as db:
        c = Connector(user_id=user.id, kind="imap", name="a", mode="mirror", config={}, state={}, enabled=False)
        db.add(c)
        await db.flush()
        i = Identity(user_id=user.id, email="me@example.com", name="Me", connector_id=c.id)
        db.add(i)
        await db.flush()
        db.add(Outbox(user_id=user.id, identity_id=i.id, payload={"attachments": [{"blob": f"blob{status}"}]},
                      recipients=["a@example.org"], status=status, send_at=datetime.now(UTC)))
    await tasks._cleanup_uploads()
    assert f.exists()


async def test_a3_010_underscore_and_percent_in_search_match_only_themselves(client, user, raw):
    """A3 #10: `_` and `%` typed in a search are no LIKE wildcards."""
    from helpers.audit_fixes import _ingest

    await _ingest(user, raw("about first_name fields", frm="Ann <ann_x@example.org>"))
    await _ingest(user, raw("about firstXname fields", frm="Bob <annyx@example.org>"))
    await _ingest(user, raw("a 100% match", frm="Cy <cy@example.org>"))

    async def subjects(q):
        r = await client.get("/api/v1/conversations", params={"view": "all", "q": q})
        assert r.status_code == 200, r.text
        return sorted(c["subject"] for c in r.json()["items"])

    assert await subjects("subject:first_name") == ["about first_name fields"]
    assert await subjects("from:ann_x") == ["about first_name fields"]
    assert await subjects('subject:"100%"') == ["a 100% match"]
    assert await subjects("subject:%") == ["a 100% match"]


async def test_a3_011_token_last_used_is_written_at_most_once_a_minute(client, user):
    """A3 #11: a token's last use is recorded once a minute, not on every request."""
    from datetime import UTC, datetime, timedelta

    from helpers.audit_fixes import _token
    from sqlalchemy import update

    from mailr.db import session_scope
    from mailr.models import ApiToken

    tok = await _token(client, ["read"])
    recent = datetime.now(UTC) - timedelta(seconds=10)
    async with session_scope() as db:
        await db.execute(update(ApiToken).where(ApiToken.user_id == user.id).values(last_used_at=recent))
    assert (await tok.get("/api/v1/labels")).status_code == 200
    async with session_scope() as db:
        t = (await db.execute(ApiToken.__table__.select().where(ApiToken.user_id == user.id))).first()
        assert abs((t.last_used_at - recent).total_seconds()) < 0.01
        await db.execute(update(ApiToken).where(ApiToken.user_id == user.id)
                         .values(last_used_at=datetime.now(UTC) - timedelta(minutes=2)))
    assert (await tok.get("/api/v1/labels")).status_code == 200
    async with session_scope() as db:
        t = (await db.execute(ApiToken.__table__.select().where(ApiToken.user_id == user.id))).first()
        assert (datetime.now(UTC) - t.last_used_at).total_seconds() < 30
    await tok.aclose()
