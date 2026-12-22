"""Connector sync, threading and job-lane changes taken from commit d86906e8:
batched lookups, the skipped sweep of an unchanged folder, and a wake-up that is not lost."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import event, select

from mailr.connectors.imap import ImapConnector
from mailr.connectors.runner import RunnerContext
from mailr.core import jobs, threading
from mailr.db import engine, sessionmaker
from mailr.models import Connector, Conversation, Message


@pytest.mark.db_user
async def test_known_upstream_with_uids_and_messages_for_uids_batch(user):
    async with sessionmaker()() as db:
        conn = Connector(user_id=user.id, kind="imap", name="Test", mode="mirror",
                         data_class="normal", config={}, state={})
        db.add(conn)
        await db.flush()
        cid = conn.id
        now = datetime.now(UTC)
        # Three primary refs + one secondary copy ref
        for uid in (10, 20, 30):
            db.add(Message(
                user_id=user.id, connector_id=cid, message_id_hdr=f"<u{uid}@example.test>",
                subject=f"Msg {uid}", norm_subject=f"msg {uid}", from_email="a@example.test",
                date=now, received_at=now,
                upstream={"connector": cid, "folder": "INBOX", "uidvalidity": 7, "uid": uid},
            ))
        db.add(Message(
            user_id=user.id, connector_id=cid, message_id_hdr="<copy40@example.test>",
            subject="Copy 40", norm_subject="copy 40", from_email="a@example.test",
            date=now, received_at=now,
            upstream={"connector": 999, "folder": "OTHER", "uidvalidity": 1, "uid": 1,
                      "copies": [{"connector": cid, "folder": "INBOX", "uidvalidity": 7, "uid": 40}]},
        ))
        await db.commit()

    ctx = RunnerContext(cid, user.id, {})
    # Filtered by explicit uids returns only matching primary + copy UIDs
    got = await ctx.known_upstream("INBOX", 7, uids=[10, 40, 99])
    assert got == {10, 40}
    # Empty uids returns empty set without hitting DB
    assert await ctx.known_upstream("INBOX", 7, uids=[]) == set()
    # Unfiltered returns all four
    assert await ctx.known_upstream("INBOX", 7) == {10, 20, 30, 40}

    # _messages_for_uids loads primary + copy in a batched query (no per-row db.get loop)
    sql_count = 0

    def _before(_conn, _cursor, _stmt, _params, _ctx, _execmany):
        nonlocal sql_count
        sql_count += 1

    async with sessionmaker()() as db:
        event.listen(engine().sync_engine, "before_cursor_execute", _before)
        try:
            pairs = await ctx._messages_for_uids(db, "INBOX", 7, [10, 20, 30, 40])
        finally:
            event.remove(engine().sync_engine, "before_cursor_execute", _before)
    assert {u for _, u in pairs} == {10, 20, 30, 40}
    # 2 ref queries (primary + copies) + 1 batched Message SELECT = 3 statements regardless of N
    assert sql_count == 3


async def test_imap_sweep_gone_skips_unchanged_clean_pass():
    calls = 0

    class FakeCtx:
        state: dict = {}

        async def known_upstream(self, folder: str, uv: int) -> set[int]:
            nonlocal calls
            calls += 1
            return {1, 2, 3}

    conn = ImapConnector.__new__(ImapConnector)
    conn.row = SimpleNamespace(id=1)
    ctx = FakeCtx()
    fs: dict = {}

    # First pass checks known_upstream and caches clean signature
    gone1 = await conn._sweep_gone(ctx, None, "INBOX", 42, fs, {1, 2, 3}, 3, 3, 3)
    assert gone1 == []
    assert calls == 1

    # Second identical pass skips known_upstream
    gone2 = await conn._sweep_gone(ctx, None, "INBOX", 42, fs, {1, 2, 3}, 3, 3, 3)
    assert gone2 == []
    assert calls == 1

    # When a UID vanishes from present, signature changes and known_upstream runs again
    gone3 = await conn._sweep_gone(ctx, None, "INBOX", 42, fs, {1, 3}, 2, 2, 3)
    assert gone3 == [2]
    assert calls == 2
    assert "clean_sweep_sig" not in fs


@pytest.mark.db_user
async def test_threading_aggregate_skips_solo_sql_for_inbound_conversations(user):
    now = datetime.now(UTC)
    async with sessionmaker()() as db:
        c_in = Conversation(user_id=user.id, subject="Inbound", norm_subject="inbound")
        c_solo = Conversation(user_id=user.id, subject="Note", norm_subject="note")
        db.add_all([c_in, c_solo])
        await db.flush()
        db.add(Message(
            user_id=user.id, conversation_id=c_in.id, message_id_hdr="<in1@example.test>",
            subject="Inbound", norm_subject="inbound", from_email="other@example.test",
            to=[{"email": user.email}], sent_by_me=False, date=now, received_at=now,
        ))
        db.add(Message(
            user_id=user.id, conversation_id=c_solo.id, message_id_hdr="<solo1@example.test>",
            subject="Note", norm_subject="note", from_email=user.email,
            to=[{"email": user.email}], sent_by_me=True, date=now, received_at=now,
        ))
        await db.flush()

        stmts: list[str] = []

        def _cap(_conn, _cursor, stmt, _params, _ctx, _execmany):
            stmts.append(stmt)

        event.listen(engine().sync_engine, "before_cursor_execute", _cap)
        try:
            agg_in = await threading.aggregate(db, [c_in.id])
        finally:
            event.remove(engine().sync_engine, "before_cursor_execute", _cap)

        assert agg_in[c_in.id]["to_self"] is False
        assert agg_in[c_in.id]["recipients"] == []
        # _SOLO_SQL and _MINE_SQL were not executed for an inbound conversation
        assert not any('"to", cc, bcc' in s for s in stmts)

        agg_solo = await threading.aggregate(db, [c_solo.id])
        assert agg_solo[c_solo.id]["to_self"] is True
        assert agg_solo[c_solo.id]["recipients"] == []


@pytest.mark.db_user
async def test_rethread_all_batched_preserves_threads_and_aggregates(user):
    t0 = datetime.now(UTC) - timedelta(hours=2)
    t1 = t0 + timedelta(minutes=10)
    async with sessionmaker()() as db:
        m1 = Message(
            user_id=user.id, message_id_hdr="<root@example.test>", subject="Project plan",
            norm_subject="project plan", from_email="alice@example.test",
            to=[{"email": user.email}], snippet="first", date=t0, received_at=t0,
        )
        m2 = Message(
            user_id=user.id, message_id_hdr="<reply@example.test>", in_reply_to="<root@example.test>",
            references=["<root@example.test>"], subject="Re: Project plan",
            norm_subject="project plan", from_email=user.email,
            to=[{"email": "alice@example.test"}], sent_by_me=True, snippet="second", date=t1, received_at=t1,
        )
        m3 = Message(
            user_id=user.id, message_id_hdr="<alert@example.test>", subject="Receipt",
            norm_subject="receipt", from_email="shop@example.test",
            to=[{"email": user.email}], snippet="paid", date=t1, received_at=t1,
        )
        db.add_all([m1, m2, m3])
        await db.flush()
        n = await threading.rethread_all(db, user.id)
        assert n == 3
        await db.commit()

        convs = (await db.execute(select(Conversation).where(Conversation.user_id == user.id)
                                  .order_by(Conversation.message_count.desc()))).scalars().all()
        assert len(convs) == 2
        assert convs[0].message_count == 2
        assert convs[0].snippet == "second"
        assert convs[1].message_count == 1
        assert convs[1].snippet == "paid"


async def test_job_lane_does_not_lose_wake_during_claim(monkeypatch):
    """A NOTIFY arriving while _counted_claim is in flight must wake the lane immediately."""
    sem = asyncio.Semaphore(1)
    wake = asyncio.Event()
    turns = jobs.Lane(kinds=["test.lost_wake"], slots=1)
    claims = 0
    second_claim = asyncio.Event()

    async def fake_claim(_kinds, _exclude, _turns):
        nonlocal claims
        claims += 1
        if claims == 1:
            # Simulate pg_notify arriving while the first claim is executing
            wake.set()
            return None
        second_claim.set()
        await asyncio.sleep(10)
        return None

    async def fake_run(_job):
        return None

    monkeypatch.setattr(jobs, "_counted_claim", fake_claim)
    task = asyncio.create_task(jobs._lane(sem, wake, turns, False, fake_run))
    try:
        # The second claim comes at once (<0.5 s), not after the 2 s poll
        await asyncio.wait_for(second_claim.wait(), timeout=0.5)
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
