"""People counts when mail from one person arrives in parallel (core/people.py record).

A long ingest transaction (a store sync indexing many messages) holds the person rows it touched
until it commits. Other mail from the same person used to wait for it (up to 306 s in production);
now it leaves its share in people_pending, and apply_pending adds it once the row is free.
"""

from __future__ import annotations

import asyncio
import time

from sqlalchemy import select, text

from mailr.core import people
from mailr.core.ingest import IngestOptions, ingest_raw
from mailr.core.store import user_store
from mailr.db import sessionmaker
from mailr.models import Person, User

SENDER = "busy.sender@example.org"


async def _ingest(uid: int, data: bytes, **kw) -> float:
    t0 = time.monotonic()
    async with sessionmaker()() as db:
        u = await db.get(User, uid)
        store = await user_store(db, u)
        await ingest_raw(db, store, data, IngestOptions(**kw))
        await db.commit()
    return time.monotonic() - t0


async def _person(uid: int, email: str) -> Person | None:
    async with sessionmaker()() as db:
        return (await db.execute(select(Person).where(Person.user_id == uid, Person.email == email))).scalar_one_or_none()


async def _pending(uid: int) -> int:
    async with sessionmaker()() as db:
        return (await db.execute(text("SELECT count(*) FROM people_pending WHERE user_id = :u"), {"u": uid})).scalar()


async def test_parallel_mail_from_one_sender_never_waits_and_counts_once(user, raw):
    await _ingest(user.id, raw("first", frm=f"Busy Sender <{SENDER}>"))
    assert (await _person(user.id, SENDER)).received_count == 1

    n = 6
    # Another transaction holds the person's row for the whole time the new mail arrives.
    async with sessionmaker()() as holder:
        await holder.execute(text("SELECT 1 FROM people WHERE user_id = :u AND email = :e FOR UPDATE"),
                             {"u": user.id, "e": SENDER})
        # With the old code each ingest waited for the holder, which commits only after them.
        took = await asyncio.wait_for(asyncio.gather(*[
            _ingest(user.id, raw(f"parallel {i}", frm=f"Busy Sender <{SENDER}>")) for i in range(n)]), timeout=60)
        await holder.commit()
    assert max(took) < 30
    assert await _pending(user.id) == n

    assert await people.apply_pending() >= n
    assert await _pending(user.id) == 0
    p = await _person(user.id, SENDER)
    assert p.received_count == 1 + n
    assert p.name == "Busy Sender"
    assert p.strength > 0


async def test_parallel_mail_without_a_holder_counts_every_message(user, raw):
    n = 8
    await asyncio.gather(*[_ingest(user.id, raw(f"burst {i}", frm="Burst <burst@example.org>"))
                           for i in range(n)])
    await people.apply_pending()
    assert (await _person(user.id, "burst@example.org")).received_count == n
    assert await _pending(user.id) == 0


async def test_waiting_shares_of_sent_mail_keep_last_sent_and_name(user, raw):
    async with sessionmaker()() as holder:
        # Pat has no row yet: a holder that inserts it first makes the sent copy wait on the
        # unique index instead of a row.
        await holder.execute(text(
            "INSERT INTO people (user_id, email, name, organization, received_count, sent_count, notes, blocked, "
            "strength) VALUES (:u, 'pat@example.net', '', '', 0, 0, '', false, 0)"), {"u": user.id})
        await asyncio.wait_for(_ingest(user.id, raw("to pat", frm=user.email, to="Pat Recipient <pat@example.net>",
                                                    extra="Cc: pat@example.net"), roles=["sent"]), timeout=60)
        await holder.commit()
    assert await _pending(user.id) == 1  # one row per address, To and Cc together
    await people.apply_pending()
    p = await _person(user.id, "pat@example.net")
    assert (p.sent_count, p.received_count, p.name) == (2, 0, "Pat Recipient")
    assert p.last_sent is not None and p.strength > 0
    assert await _pending(user.id) == 0
