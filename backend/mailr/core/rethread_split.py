"""Repair for conversations grouped by something other than reply headers (`mailr rethread-split`).

Before 18 Dec 2026 the threader also joined mail by subject and sender (45 days) and by a
provider's thread id. It now joins only messages linked by their reply headers with the same
subject (core/threading.py); this splits what it joined before. A conversation qualifies when it
is not pinned (the user's own split or merge) and its messages fall into more than one group
under the new rule. The group holding the earliest message stays; every other group moves to a
conversation of its own (threading.split, unpinned), which keeps each message's labels and flags
and copies the conversation's mute and snooze.

Safe on a live database: one batch per transaction, each conversation locked and re-checked
before it changes, and a per-user advisory lock so two runs never work on the same user.
Running it again finds nothing to do.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from mailr.core import threading
from mailr.core.events import record_change
from mailr.models import AuditLog, Conversation, Message

BATCH = 50

_COLS = (Message.id, Message.date, Message.subject, Message.norm_subject, Message.message_id_hdr,
         Message.in_reply_to, Message.references, Message.draft, Message.from_email, Message.to, Message.cc,
         Message.delivered_to, Message.sent_by_me)

_CANDIDATES = """
SELECT m.conversation_id
FROM messages m JOIN conversations c ON c.id = m.conversation_id
WHERE m.user_id = :u AND NOT m.deleted AND NOT c.pinned AND m.conversation_id > :after
GROUP BY m.conversation_id
HAVING count(*) >= 2
ORDER BY m.conversation_id
LIMIT :lim
"""


@dataclass
class Found:
    conversation_id: int
    subject: str
    groups: list[list[int]]  # message ids; groups[0] stays
    first: datetime | None
    last: datetime | None


@dataclass
class Report:
    user_id: int
    found: list[Found] = field(default_factory=list)
    new_conversations: int = 0
    messages_moved: int = 0
    summaries_dropped: int = 0


def _groups(rows, self_addrs: frozenset[str] | set[str] = frozenset()) -> list[list[int]]:
    """Messages connected the way threading.assign connects them: a message joins every message
    whose Message-ID it names, and every message naming one of the same ids, when the two have
    the same normalised subject (threading.same_topic: an empty subject matches any). A reply by
    its subject whose reply headers name no message here (threading.reply_by_subject) joins every
    earlier message with the same subject within threading.REPLY_WINDOW that has its correspondent
    (threading.correspondents; `self_addrs` are the user's own addresses). Groups are ordered by their earliest message."""
    parent: dict[tuple, tuple] = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        parent[find(a)] = find(b)

    # A header id is a node per subject, so only messages with the same subject meet there.
    subjects: dict[str, set[str]] = {}
    for r in rows:
        ns = threading.topic(r.norm_subject)
        ids = ([r.message_id_hdr] if r.message_id_hdr else []) + threading.reply_ids(r)
        for x in ids:
            subjects.setdefault(x, set()).add(ns)
    for r in rows:
        node = ("m", r.id)
        find(node)
        ns = threading.topic(r.norm_subject)
        ids = ([r.message_id_hdr] if r.message_id_hdr else []) + threading.reply_ids(r)
        for x in ids:
            if ns:
                union(node, ("h", x, ns))
                if "" in subjects[x]:
                    union(node, ("h", x, ""))
            else:
                for other in subjects[x]:  # no subject: joins the thread whatever its subject
                    union(node, ("h", x, other))
    known = {r.message_id_hdr for r in rows if r.message_id_hdr}
    for r in rows:
        if not (r.date and threading.reply_by_subject(r)) or set(threading.reply_ids(r)) & known:
            continue
        mine = threading.correspondents(r, set(self_addrs))
        for o in rows:
            if (mine and o.id != r.id and o.date and threading.topic(o.norm_subject) == threading.topic(r.norm_subject)
                    and timedelta(0) <= r.date - o.date <= threading.REPLY_WINDOW and threading.participants(o) & mine):
                union(("m", r.id), ("m", o.id))
    order = sorted(rows, key=lambda r: (r.date is None, r.date or datetime.min.replace(tzinfo=UTC), r.id))
    out: dict[tuple, list[int]] = {}
    for r in order:
        out.setdefault(find(("m", r.id)), []).append(r.id)
    return list(out.values())


def _plan(conv_id: int, rows, self_addrs: set[str]) -> Found | None:
    if len(rows) < 2:
        return None
    groups = _groups(rows, self_addrs)
    if len(groups) < 2:
        return None
    by_id = {r.id: r for r in rows}
    dates = [r.date for r in rows if r.date]
    first = by_id[groups[0][0]]
    return Found(conv_id, first.subject or "", groups, min(dates) if dates else None,
                 max(dates) if dates else None)


async def _rows(db: AsyncSession, conv_id: int):
    return (await db.execute(select(*_COLS).where(
        Message.conversation_id == conv_id, Message.deleted.is_(False)))).all()


async def _self_addrs(db: AsyncSession, uid: int) -> set[str]:
    from mailr.core.ingest import my_addresses
    from mailr.models import User

    user = await db.get(User, uid)
    return await my_addresses(db, user) if user else set()


async def find(db: AsyncSession, uid: int, *, after: int = 0, limit: int = BATCH) -> tuple[list[Found], int | None]:
    """One batch of qualifying conversations after conversation id `after`, and the cursor for
    the next batch (None at the end)."""
    ids = list((await db.execute(text(_CANDIDATES), {"u": uid, "after": after, "lim": limit})).scalars())
    me = await _self_addrs(db, uid)
    out = [f for cid in ids if (f := _plan(cid, await _rows(db, cid), me))]
    return out, (ids[-1] if len(ids) == limit else None)


async def _apply(db: AsyncSession, uid: int, conv_id: int, report: Report) -> Found | None:
    conv = (await db.execute(select(Conversation).where(
        Conversation.id == conv_id, Conversation.user_id == uid).with_for_update())).scalar_one_or_none()
    if conv is None or conv.pinned:
        return None
    f = _plan(conv_id, await _rows(db, conv_id), await _self_addrs(db, uid))  # re-checked under the lock
    if f is None:
        return None
    muted, snoozed = conv.muted, conv.snoozed_until
    moved: list[int] = []
    for group in f.groups[1:]:
        new_id = await threading.split(db, uid, group, pin=False)
        new = await db.get(Conversation, new_id)
        assert new is not None
        new.muted, new.snoozed_until = muted, snoozed
        moved += group
        report.new_conversations += 1
    await db.flush()
    await record_change(db, uid, "message", moved)
    report.messages_moved += len(moved)
    return f


async def run(uid: int, *, dry_run: bool) -> Report:
    """Find (and unless dry_run, split) every qualifying conversation of user `uid`."""
    from mailr.db import sessionmaker
    from mailr.intel.summarize import drop_cached

    report = Report(uid)
    after: int | None = 0
    while after is not None:
        async with sessionmaker()() as db:
            if dry_run:
                found, after = await find(db, uid, after=after)
                report.found += found
                continue
            await db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
                             {"k": f"rethread-split:{uid}"})
            found, after = await find(db, uid, after=after)
            done = [f for f in found if await _apply(db, uid, f.conversation_id, report)]
            await db.commit()
        report.found += done
        report.summaries_dropped += drop_cached(uid, [f.conversation_id for f in done])
    if not dry_run and report.found:
        async with sessionmaker()() as db:
            db.add(AuditLog(user_id=uid, actor="system", action="threading.rethread_split",
                            target=f"user {uid}", inputs={"dry_run": False},
                            result={"conversations": len(report.found),
                                    "new_conversations": report.new_conversations,
                                    "messages_moved": report.messages_moved,
                                    "summaries_dropped": report.summaries_dropped,
                                    "conversation_ids": [f.conversation_id for f in report.found][:60]}))
            await db.commit()
    return report


def describe(report: Report, *, dry_run: bool, sample: int = 10) -> str:
    n = len(report.found)
    msgs = sum(len(g) for f in report.found for g in f.groups)
    convs = sum(len(f.groups) for f in report.found)
    verb = "would split" if dry_run else "split"
    lines = [(f"user {report.user_id}: {verb} {n} conversation(s): {msgs} messages "
              f"into {convs} conversations ({convs - n} new)")]
    if not dry_run:
        lines.append(f"moved {report.messages_moved} messages, dropped {report.summaries_dropped} cached summaries")
    for f in report.found[:sample]:
        subj = f.subject if len(f.subject) <= 40 else f.subject[:39] + "…"
        span = f"{f.first:%Y-%m-%d}..{f.last:%Y-%m-%d}" if f.first and f.last else "-"
        sizes = "+".join(str(len(g)) for g in f.groups)
        lines.append(f"  conversation {f.conversation_id}: {sizes} messages, {span}, \"{subj}\"")
    if n > sample:
        lines.append(f"  … and {n - sample} more")
    return "\n".join(lines)
