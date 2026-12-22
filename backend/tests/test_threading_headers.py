"""Mail threads only by reply headers with the same subject (core/threading.py), and
`mailr rethread-split` splits what the old subject and provider-thread rules grouped."""

from email.utils import parsedate_to_datetime

from conftest import mail_date
from helpers.core_flow import _ingest
from sqlalchemy import func, select, text, update

from mailr.core import rethread_split, threading
from mailr.db import sessionmaker
from mailr.intel import llm, summarize
from mailr.models import AuditLog, Conversation, Message, User

ALERT = "8 New Jobs - My Job Alert"
UNSUB = "List-Unsubscribe: <https://jobs.example/unsubscribe>"
DATES = (mail_date(-6, "08:00"), mail_date(-2, "08:00"), mail_date(12, "08:00"))


async def _alerts(user, raw, **kw):
    return [await _ingest(user, raw(ALERT, frm="Job Alerts <alerts@jobs.example>", date=d, extra=UNSUB), **kw)
            for d in DATES]


async def test_recurring_alerts_stay_separate(user, raw):
    convs = [c for _, c in await _alerts(user, raw)]
    assert len(set(convs)) == 3
    # A header-only bulk signal (Precedence) from an ordinary-looking address counts too.
    a = await _ingest(user, raw("Weekly digest", frm="Digest <digest@club.example>", extra="Precedence: bulk"))
    b = await _ingest(user, raw("Weekly digest", frm="Digest <digest@club.example>", extra="Precedence: bulk",
                                date=mail_date(7)))
    assert a[1] != b[1]


async def test_provider_thread_id_never_groups(user, raw):
    one = await _ingest(user, raw(ALERT, frm="Job Alerts <alerts@jobs.example>", msgid="<gm1@jobs.example>",
                                  date=DATES[0], extra=UNSUB), upstream={"thread_key": "gm:42"})
    two = await _ingest(user, raw(ALERT, frm="Job Alerts <alerts@jobs.example>", date=DATES[1], extra=UNSUB),
                        upstream={"thread_key": "gm:42"})
    assert one[1] != two[1]
    # Not even for a message with reply headers that name a message mailr does not have.
    three = await _ingest(user, raw("Re: " + ALERT, frm="Bob <bob@example.org>", irt="<missing@elsewhere>",
                                    date=DATES[2]), upstream={"thread_key": "gm:42"})
    assert three[1] not in (one[1], two[1])


async def test_reply_to_newsletter_threads(user, raw):
    news = raw("The Friday Letter", frm="Letters <news@paper.example>", msgid="<fri1@paper.example>",
               extra="List-Id: <letters.paper.example>")
    _, c1 = await _ingest(user, news)
    _, c2 = await _ingest(user, raw("Re: The Friday Letter", frm="Bob <bob@example.org>", irt="<fri1@paper.example>",
                                    date=mail_date(1)))
    # A list follow-up that names the original (References) threads as well.
    _, c3 = await _ingest(user, raw("The Friday Letter", frm="Letters <news@paper.example>",
                                    irt="<fri1@paper.example>", extra="List-Id: <letters.paper.example>",
                                    date=mail_date(2)))
    assert c1 == c2 == c3


async def test_same_subject_and_sender_without_headers_stay_separate(user, raw):
    # The card alerts that started this: one sender, one subject, no reply headers, no bulk headers.
    subject = "Your Card may not have been present for a purchase"
    frm = "Card Services <cards@bank.example>"
    convs = [c for _, c in [await _ingest(user, raw(subject, frm=frm, date=mail_date(d))) for d in (-9, -2, 0)]]
    assert len(set(convs)) == 3
    # A person's mail too.
    _, c1 = await _ingest(user, raw("Field trip forms"))
    _, c2 = await _ingest(user, raw("Field trip forms", date=mail_date(2)))
    assert c1 != c2


async def test_reply_threads_in_either_order(user, raw):
    _, child = await _ingest(user, raw("Re: Budget", frm="Ann <ann@example.org>", irt="<budget1@example.org>",
                                       date=mail_date(1)))
    _, parent = await _ingest(user, raw("Budget", frm="Bob <bob@example.org>", msgid="<budget1@example.org>"))
    assert child == parent
    # Prefixes in other languages and list tags do not count as a new subject.
    _, aw = await _ingest(user, raw("AW: [Finance] Budget", frm="Cy <cy@example.org>", irt="<budget1@example.org>",
                                    date=mail_date(2)))
    assert aw == parent


async def test_a_changed_subject_starts_a_new_conversation(user, raw):
    _, first = await _ingest(user, raw("Budget", msgid="<b2@example.org>"))
    _, renamed = await _ingest(user, raw("Re: Travel plans", frm="Ann <ann@example.org>", irt="<b2@example.org>",
                                         date=mail_date(1)))
    assert renamed != first
    # A reply without a subject keeps its thread.
    _, empty = await _ingest(user, raw("", frm="Ann <ann@example.org>", irt="<b2@example.org>", date=mail_date(2)))
    assert empty == first


async def test_replies_to_a_missing_message_meet(user, raw):
    _, one = await _ingest(user, raw("Re: Picnic", frm="Ann <ann@example.org>", irt="<gone@example.org>"))
    _, two = await _ingest(user, raw("Re: Picnic", frm="Bob <bob@example.org>", irt="<gone@example.org>",
                                     date=mail_date(1)))
    assert one == two


async def test_a_reply_without_headers_joins_its_correspondents_thread(user, raw):
    _, conv = await _ingest(user, raw("Wall panels", frm="Vendor <sales@panels.example>", to=user.email, msgid="<wp1@panels.example>"))
    # The vendor's program sends "Re:" with no reply headers.
    _, reply = await _ingest(user, raw("Re: Wall panels", frm="Vendor <sales@panels.example>", to=user.email, date=mail_date(3)))
    assert reply == conv
    # Someone else's "Re:" with the same subject is not part of it...
    _, other = await _ingest(user, raw("Re: Wall panels", frm="Eve <eve@elsewhere.example>", to=user.email, date=mail_date(4)))
    assert other != conv
    # ...nor is the vendor's after 45 days, nor a notice without "Re:".
    # (It arrives then too: a Date far ahead of the arrival is not believed.)
    _, late = await _ingest(user, raw("Re: Wall panels", frm="Vendor <sales@panels.example>", to=user.email, date=mail_date(60)),
                            received_at=parsedate_to_datetime(mail_date(60)))
    _, notice = await _ingest(user, raw("Wall panels", frm="Vendor <sales@panels.example>", to=user.email, date=mail_date(5)))
    assert conv not in (late, notice)


async def test_a_calendar_answer_stays_with_the_invitation(user, raw):
    _, invite = await _ingest(user, raw("Lunch Club: Friday", frm="Org <org@club.example>", to=user.email,
                                        msgid="<inv1@club.example>"))
    _, answer = await _ingest(user, raw("Accepted: Lunch Club: Friday", frm=f"Me <{user.email}>",
                                        to="org@club.example", irt="<inv1@club.example>", date=mail_date(1)))
    assert answer == invite
    # Prefixes in any order: an answer to a forwarded invitation, and a reply in Chinese.
    _, fwd = await _ingest(user, raw("Fw: GPC Meeting", frm="Org <org@club.example>", to=user.email,
                                     msgid="<inv2@club.example>"))
    _, acc = await _ingest(user, raw("Accepted: Fw: GPC Meeting", frm=f"Me <{user.email}>", to="org@club.example",
                                     irt="<inv2@club.example>", date=mail_date(1)))
    _, zh = await _ingest(user, raw("回复: GPC Meeting", frm="Org <org@club.example>", to=user.email,
                                    date=mail_date(2)))
    assert fwd == acc == zh


async def test_a_reply_naming_an_unknown_message_joins_by_subject(user, raw):
    _, conv = await _ingest(user, raw("Tour", frm="Office <office@flats.example>", to=user.email))
    _, reply = await _ingest(user, raw("Re: Tour", frm="Office <office@flats.example>", to=user.email,
                                       irt="<their-system@flats.example>", date=mail_date(1)))
    assert reply == conv


async def test_repair_keeps_a_reply_without_headers(user, raw):
    a, _ = await _ingest(user, raw("Tour", frm="Guide <guide@tours.example>", to=user.email))
    b, _ = await _ingest(user, raw("Re: Tour", frm="Guide <guide@tours.example>", to=user.email, date=mail_date(2)))
    c, _ = await _ingest(user, raw("Tour", frm="Guide <guide@tours.example>", to=user.email, date=mail_date(3)))
    await _glue(user.id, [a, b, c])
    dry = await rethread_split.run(user.id, dry_run=True)
    (found,) = dry.found
    assert sorted(map(sorted, found.groups)) == sorted([sorted([a, b]), [c]])


async def _glue(uid: int, mids: list[int], *, pinned: bool = False) -> int:
    """Put messages into one conversation, as the old subject fallback did."""
    async with sessionmaker()() as db:
        target = (await db.get(Message, mids[0])).conversation_id
        old = set((await db.execute(select(Message.conversation_id).where(Message.id.in_(mids)))).scalars())
        await db.execute(update(Message).where(Message.id.in_(mids)).values(conversation_id=target))
        await db.execute(update(Conversation).where(Conversation.id == target).values(pinned=pinned, muted=True))
        await threading.refresh(db, uid, list(old))
        await db.commit()
        return target


async def test_repair_splits_conversations_not_linked_by_headers(client, user, raw, monkeypatch):
    labels = {lb["role"]: lb["id"] for lb in (await client.get("/api/v1/labels")).json() if lb["role"]}
    alerts = [m for m, _ in await _alerts(user, raw)]
    glued = await _glue(user.id, alerts)
    await client.post("/api/v1/messages/actions", json={"ids": [alerts[1]], "action": "trash"})
    # Controls: a newsletter with a reply, and a pinned (manual) merge of alerts. A person's two
    # messages joined only by subject are split too.
    _, news = await _ingest(user, raw("The Friday Letter", frm="Letters <news@paper.example>",
                                      msgid="<fri9@paper.example>", extra="List-Id: <letters.paper.example>"))
    await _ingest(user, raw("The Friday Letter", frm="Letters <news@paper.example>", irt="<fri9@paper.example>",
                            extra="List-Id: <letters.paper.example>", date=mail_date(2)))
    person = [m for m, _ in [await _ingest(user, raw("Budget", frm="Ann <ann@example.org>")),
                             await _ingest(user, raw("Budget", frm="Ann <ann@example.org>",
                                                     date=mail_date(2)))]]
    person_conv = await _glue(user.id, person)
    pinned_alerts = [m for m, _ in [
        await _ingest(user, raw("Price drop", frm="Shop <noreply@shop.example>")),
        await _ingest(user, raw("Price drop", frm="Shop <noreply@shop.example>", date=mail_date(2)))]]
    pinned = await _glue(user.id, pinned_alerts, pinned=True)

    # The glued alerts get no summary (no model call).
    async def no_chat(*a, **kw):
        raise AssertionError("no model call for a run of alerts")
    monkeypatch.setattr(llm, "chat", no_chat)
    async with sessionmaker()() as db:
        out = await summarize.summarize(db, await db.get(User, user.id), glued, force=True)
    assert out["available"] is False

    dry = await rethread_split.run(user.id, dry_run=True)
    assert sorted(f.conversation_id for f in dry.found) == sorted([glued, person_conv])
    assert "would split 2 conversation" in rethread_split.describe(dry, dry_run=True)
    async with sessionmaker()() as db:
        assert len(set((await db.execute(select(Message.conversation_id).where(
            Message.id.in_(alerts)))).scalars())) == 1

    async with sessionmaker()() as db:
        cursor = (await db.execute(text("SELECT coalesce(max(id),0) FROM change_log WHERE user_id=:u"),
                                   {"u": user.id})).scalar_one()
    rep = await rethread_split.run(user.id, dry_run=False)
    assert rep.new_conversations == 3 and rep.messages_moved == 3
    async with sessionmaker()() as db:
        msgs = {m.id: m for m in (await db.execute(select(Message).where(Message.id.in_(alerts)))).scalars()}
        convs = {m.conversation_id for m in msgs.values()}
        assert len(convs) == 3 and msgs[alerts[0]].conversation_id == glued
        assert labels["trash"] in msgs[alerts[1]].label_ids and labels["inbox"] in msgs[alerts[2]].label_ids
        for c in (await db.execute(select(Conversation).where(Conversation.id.in_(convs)))).scalars():
            assert c.message_count == 1 and c.muted and not c.pinned
        assert len(set((await db.execute(select(Message.conversation_id).where(
            Message.id.in_(person)))).scalars())) == 2
        assert set((await db.execute(select(Message.conversation_id).where(
            Message.id.in_(pinned_alerts)))).scalars()) == {pinned}
        assert (await db.get(Conversation, news)).message_count == 2
        changes = (await db.execute(text("SELECT entity, entity_id FROM change_log WHERE user_id=:u AND id>:c"),
                                    {"u": user.id, "c": cursor})).all()
        assert {("message", alerts[1]), ("message", alerts[2])} <= set(changes)
        assert ("conversation", glued) in set(changes)
        audits = (await db.execute(select(func.count()).select_from(AuditLog).where(
            AuditLog.user_id == user.id, AuditLog.action == "threading.rethread_split"))).scalar_one()
        assert audits == 1

    # Idempotent: nothing left to do, no second audit row.
    again = await rethread_split.run(user.id, dry_run=False)
    assert not again.found and again.messages_moved == 0
    async with sessionmaker()() as db:
        assert (await db.execute(select(func.count()).select_from(AuditLog).where(
            AuditLog.user_id == user.id, AuditLog.action == "threading.rethread_split"))).scalar_one() == 1


async def test_single_message_gets_no_summary(client, user, raw, monkeypatch):
    async def no_chat(*a, **kw):
        raise AssertionError("no model call for one message")
    monkeypatch.setattr(llm, "chat", no_chat)
    monkeypatch.setattr(llm, "available", lambda *a, **kw: _true())
    _, conv = await _ingest(user, raw("Lunch on Friday?", frm="Ann <ann@example.org>"))
    r = (await client.get(f"/api/v1/conversations/{conv}/summary", params={"wait": "true"})).json()
    assert r["status"] == "unavailable"
    r = (await client.get(f"/api/v1/conversations/{conv}/summary")).json()
    assert r["status"] == "unavailable"


async def _true():
    return True


async def test_a_date_far_in_the_future_is_not_believed(user, raw):
    """Mail dated a year ahead (a wrong clock, or spam) stayed at the top of the inbox until that
    date. Its date is its arrival time; a clock a few minutes fast is believed."""
    from datetime import UTC, datetime, timedelta
    from email.utils import format_datetime

    ahead = format_datetime(datetime.now(UTC) + timedelta(days=400))
    mid, cid = await _ingest(user, raw("From the future", frm="Fut <fut@example.org>", date=ahead))
    soon = format_datetime((datetime.now(UTC) + timedelta(minutes=10)).replace(microsecond=0))
    mid2, _ = await _ingest(user, raw("A fast clock", frm="Fast <fast@example.org>", date=soon))
    async with sessionmaker()() as db:
        m = await db.get(Message, mid)
        conv = await db.get(Conversation, cid)
        assert m is not None and conv is not None and m.date is not None and conv.last_date is not None
        assert m.date == m.received_at
        assert conv.last_date <= datetime.now(UTC) + timedelta(minutes=1)
        fast = await db.get(Message, mid2)
        assert fast is not None and fast.date is not None
        assert fast.date > datetime.now(UTC) + timedelta(minutes=5)
