"""mailr's conversation overlay.

Two messages share a conversation only when one names the other in its reply headers
(In-Reply-To or References), in either order of arrival, and both have the same subject once
reply prefixes ("Re:", "Fwd:", "[list]" tags) are removed. A reply that changes the subject
starts a new conversation. Several matching conversations are merged, unless a conversation is
pinned by a manual split. Otherwise the message starts a new conversation.

Nothing else groups mail: not a shared subject and sender, and not a provider's thread id
(Gmail X-GM-THRID, M365 conversationId). This is the rule Gmail has used since 2019 and Fastmail
uses: separate alerts with one recurring subject ("Your Card may not have been present for a
purchase") stay separate emails. The cost is that a reply from a program that drops reply headers
starts its own conversation, which can be joined to its thread by hand (merge). One exception
limits that cost: a reply by its subject ("Re: ...") whose reply headers name no message mailr has
joins the conversation with the same subject that its correspondent is in, within 45 days
(_reply_by_subject). Calendar answers ("Accepted: ...") count as the invitation's subject.
"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from mailr.core.events import record_change
from mailr.core.mime import norm_subject
from mailr.models import Conversation, Message


def reply_ids(m) -> list[str]:
    return [x for x in ([m.in_reply_to] + list(m.references or [])) if x]


# One exception for replies whose program dropped the reply headers: a subject that starts with a
# reply prefix ("Re:", "AW:", "SV:"...) joins the conversation with the same subject that this
# correspondent is in, within REPLY_WINDOW. Alerts and notices do not start with "Re:".
REPLY_PREFIX = re.compile(r"^\s*(re|aw|sv|vs|antw|rif|r|odp|res|回复|答复|回覆)\s*(\[\d+\])?\s*[:：]", re.IGNORECASE)
REPLY_WINDOW = timedelta(days=45)


# Prefixes that do not change what a message is about, beyond the reply prefixes the stored
# normalised subject already drops (mime.norm_subject): calendar answers ("Accepted: Lunch"),
# automatic replies, and reply and forward prefixes in Chinese and Italian ("回复:", "I:").
EXTRA_PREFIX = re.compile(
    r"^\s*((accepted|declined|tentative|tentatively accepted|accepted with note|updated invitation|invitation"
    r"|canceled|cancelled|automatic reply|auto reply|autoreply|out of office)( event)?\s*:\s*"
    r"|(回复|答复|回覆|转发|轉寄|i)\s*[:：]\s*)", re.IGNORECASE)


def topic(norm: str | None) -> str:
    """A normalised subject without those prefixes: the part two messages must share."""
    s = norm or ""
    while True:
        t = norm_subject(EXTRA_PREFIX.sub("", s))
        if t == s:
            return s
        s = t


def correspondents(m, self_addrs: set[str]) -> set[str]:
    """Who m is with, the user aside: its sender, or for mail the user sent, its recipients."""
    if (m.from_email or "").lower() in self_addrs or getattr(m, "sent_by_me", False):
        s = {(a.get("email") or "").lower() for a in (m.to or []) + (m.cc or [])}
    else:
        s = {(m.from_email or "").lower()}
    return s - self_addrs - {a.lower() for a in (m.delivered_to or [])} - {""}


def participants(m) -> set[str]:
    s = {(m.from_email or "").lower()}
    s.update((a.get("email") or "").lower() for a in (m.to or []) + (m.cc or []))
    s.discard("")
    return s


def reply_by_subject(m) -> bool:
    """A reply by its subject ("Re: ..."): the exception above applies when its reply headers,
    if any, name no message mailr has."""
    return bool(topic(m.norm_subject)) and bool(REPLY_PREFIX.match(m.subject or ""))


def same_topic(a: str | None, b: str | None) -> bool:
    """Normalised subjects that may share a conversation: equal apart from calendar-answer
    prefixes, or one of them empty (a reply sent without a subject keeps its thread)."""
    return not a or not b or topic(a) == topic(b)


async def assign(db: AsyncSession, m: Message, *, refresh_now: bool = True,
                 self_addrs: set[str] | None = None) -> int:
    """Attach message m (already flushed, has id) to a conversation and return its id.

    With refresh_now=False the caller refreshes the conversation itself (ingest does, once,
    after rules and labels are final)."""
    uid = m.user_id
    linked_ids = reply_ids(m)
    candidates: set[int] = set()

    if linked_ids:
        rows = await db.execute(
            select(Message.conversation_id, Message.norm_subject).where(
                Message.user_id == uid,
                Message.message_id_hdr.in_(linked_ids),
                Message.conversation_id.is_not(None),
                Message.id != m.id,
            )
        )
        candidates.update(c for c, ns in rows if c is not None and same_topic(ns, m.norm_subject))
        # Replies to the same message that is not here (a list post sent before the account was
        # connected, or one deleted for good) still meet through the id they both name.
        rows = await db.execute(
            text(
                "SELECT conversation_id, norm_subject FROM messages WHERE user_id=:u AND id<>:id "
                "AND conversation_id IS NOT NULL AND \"references\" && CAST(:ids AS varchar[]) "
                "UNION "
                "SELECT conversation_id, norm_subject FROM messages WHERE user_id=:u AND id<>:id "
                "AND conversation_id IS NOT NULL AND in_reply_to = ANY(CAST(:ids AS varchar[]))"
            ),
            {"u": uid, "id": m.id, "ids": linked_ids},
        )
        candidates.update(c for c, ns in rows if c is not None and same_topic(ns, m.norm_subject))

    if m.message_id_hdr:
        # Two index-backed lookups (btree on (user_id, in_reply_to), GIN on references);
        # an OR or `= ANY(array)` would force a scan of every message of the user.
        rows = await db.execute(
            text(
                "SELECT conversation_id, norm_subject FROM messages WHERE user_id=:u AND in_reply_to=:mid "
                "AND id<>:id AND conversation_id IS NOT NULL "
                "UNION "
                "SELECT conversation_id, norm_subject FROM messages "
                "WHERE \"references\" @> ARRAY[CAST(:mid AS varchar)] "
                "AND user_id=:u AND id<>:id AND conversation_id IS NOT NULL"
            ),
            {"u": uid, "id": m.id, "mid": m.message_id_hdr},
        )
        candidates.update(c for c, ns in rows if c is not None and same_topic(ns, m.norm_subject))

    if not candidates and reply_by_subject(m) and m.date:
        candidates.update(await _reply_by_subject(db, m, self_addrs=self_addrs))

    if not candidates:
        conv = Conversation(user_id=uid, subject=m.subject, norm_subject=m.norm_subject)
        db.add(conv)
        await db.flush()
        target = conv.id
    else:
        convs = (
            await db.execute(select(Conversation).where(Conversation.id.in_(candidates)))
        ).scalars().all()
        pinned = [c for c in convs if c.pinned]
        target_conv = pinned[0] if pinned else min(convs, key=lambda c: c.id)
        target = target_conv.id
        merge = [c.id for c in convs if c.id != target and not c.pinned]
        if merge:
            await merge_into(db, uid, target, merge)

    m.conversation_id = target
    await db.flush()
    if refresh_now:
        await refresh(db, uid, [target])
    return target


async def _reply_by_subject(db: AsyncSession, m: Message, *, self_addrs: set[str] | None = None) -> set[int]:
    """The conversation a reply by subject belongs to: same subject, a message in the
    REPLY_WINDOW before it, and the reply's correspondent (its sender; for the user's own reply, a
    recipient) is that message's sender or recipient."""
    if m.date is None:
        return set()
    if self_addrs is None:
        from mailr.core.ingest import my_addresses
        from mailr.models import User

        user = await db.get(User, m.user_id)
        if user is None:
            return set()
        self_addrs = await my_addresses(db, user)
    mine = correspondents(m, self_addrs)
    if not mine:
        return set()
    rows = (await db.execute(
        select(Message.conversation_id, Message.from_email, Message.to, Message.cc).where(
            Message.user_id == m.user_id, Message.id != m.id, Message.deleted.is_(False),
            Message.conversation_id.is_not(None),
            Message.norm_subject.in_({m.norm_subject or "", topic(m.norm_subject)}),
            Message.date >= m.date - REPLY_WINDOW, Message.date <= m.date,
        ).order_by(Message.date.desc()).limit(50))).all()
    for r in rows:
        if r.conversation_id is not None and participants(r) & mine:
            return {r.conversation_id}
    return set()


async def merge_into(db: AsyncSession, uid: int, target: int, sources: list[int]) -> None:
    await db.execute(
        update(Message)
        .where(Message.user_id == uid, Message.conversation_id.in_(sources))
        .values(conversation_id=target)
    )
    # Snooze / mute / a follow-up reminder survive the merge if any source had them.
    await db.execute(
        text(
            "UPDATE conversations t SET muted = t.muted OR s.muted, "
            "snoozed_until = GREATEST(t.snoozed_until, s.snoozed_until), "
            "follow_up_at = COALESCE(t.follow_up_at, s.follow_up_at), "
            "follow_up_since = COALESCE(t.follow_up_since, s.follow_up_since), "
            "nudged_at = COALESCE(t.nudged_at, s.nudged_at) "
            "FROM (SELECT bool_or(muted) muted, max(snoozed_until) snoozed_until, max(follow_up_at) follow_up_at, "
            "      max(follow_up_since) follow_up_since, max(nudged_at) nudged_at "
            "      FROM conversations WHERE id = ANY(:src)) s WHERE t.id=:t"
        ),
        {"src": sources, "t": target},
    )
    await db.execute(text("DELETE FROM conversations WHERE id = ANY(:src)"), {"src": sources})
    await record_change(db, uid, "conversation", sources, "delete")


async def split(db: AsyncSession, uid: int, message_ids: list[int], *, pin: bool = True) -> int:
    """Move messages into a new conversation, pinned for a manual correction so the threader
    will not merge it back (pin=False for repairs of the threader's own mistakes)."""
    msgs = (
        await db.execute(select(Message).where(Message.user_id == uid, Message.id.in_(message_ids)))
    ).scalars().all()
    if not msgs:
        raise ValueError("no messages")
    old = {m.conversation_id for m in msgs}
    conv = Conversation(user_id=uid, subject=msgs[0].subject, norm_subject=msgs[0].norm_subject,
                        pinned=pin)
    db.add(conv)
    await db.flush()
    for m in msgs:
        m.conversation_id = conv.id
    await db.flush()
    await refresh(db, uid, [conv.id, *[o for o in old if o]])
    return conv.id


async def merge(db: AsyncSession, uid: int, conversation_ids: list[int]) -> int:
    convs = (
        await db.execute(
            select(Conversation.id).where(
                Conversation.user_id == uid, Conversation.id.in_(conversation_ids)
            )
        )
    ).scalars().all()
    if len(convs) < 2:
        raise ValueError("need two conversations")
    target = min(convs)
    await merge_into(db, uid, target, [c for c in convs if c != target])
    await db.execute(update(Conversation).where(Conversation.id == target).values(pinned=True))
    await refresh(db, uid, [target])
    return target


# "live" = not in Trash or Spam (:hidden holds those label ids). Like Gmail, a conversation's
# summary (unread count, snippet, date, size) comes from its live messages when it has any;
# messages the user deleted only count when everything in the conversation is deleted.
_STATS_SQL = """
SELECT conversation_id AS cid,
  count(*) AS n,
  count(*) FILTER (WHERE NOT draft) AS n_visible,
  count(*) FILTER (WHERE NOT draft AND NOT (label_ids && CAST(:hidden AS int[]))) AS n_live,
  count(*) FILTER (WHERE NOT seen AND NOT draft) AS unread,
  count(*) FILTER (WHERE NOT seen AND NOT draft AND NOT (label_ids && CAST(:hidden AS int[]))) AS unread_live,
  count(*) FILTER (WHERE draft) AS drafts,
  bool_or(has_attachments) AS has_attachments,
  bool_or(flagged) AS starred,
  bool_or(important) AS important,
  bool_or(NOT draft AND NOT sent_by_me) AS has_other,
  max(importance_score) AS importance_score,
  min(date) AS first_date,
  max(coalesce(date, received_at)) FILTER (WHERE NOT draft) AS last_visible,
  max(coalesce(date, received_at)) FILTER (WHERE NOT draft AND NOT (label_ids && CAST(:hidden AS int[]))) AS last_live,
  max(coalesce(date, received_at)) AS last_any,
  (array_agg(subject ORDER BY date ASC NULLS LAST, id) FILTER (WHERE subject <> ''))[1] AS subject,
  (array_agg(norm_subject ORDER BY date ASC NULLS LAST, id) FILTER (WHERE norm_subject <> ''))[1] AS norm_subject,
  (array_agg(snippet ORDER BY date DESC NULLS LAST, id DESC)
     FILTER (WHERE NOT draft AND NOT (label_ids && CAST(:hidden AS int[]))))[1] AS snippet_live,
  (array_agg(snippet ORDER BY date DESC NULLS LAST, id DESC) FILTER (WHERE NOT draft))[1] AS snippet_visible,
  (array_agg(snippet ORDER BY date DESC NULLS LAST, id DESC))[1] AS snippet_any,
  (array_agg(category ORDER BY date DESC NULLS LAST, id DESC) FILTER (WHERE category IS NOT NULL AND NOT draft))[1] AS category,
  (array_agg(primary_action ORDER BY date DESC NULLS LAST, id DESC)
     FILTER (WHERE NOT draft AND NOT (label_ids && CAST(:hidden AS int[]))))[1] AS primary_action
FROM messages
WHERE conversation_id = ANY(:ids) AND NOT deleted {extra}
GROUP BY conversation_id
"""
# A conversation's labels: every label of its messages, except that a message in Spam or Trash
# brings only its folder labels (Spam, Trash, Sent...), not its user labels. A label's list, its
# count and the inbox tabs built on it then leave spam out, as Gmail does (8 Oct 2026: a promotion
# in Spam that carried the "GitHub" label showed in the GitHub tab). Searches read the messages,
# so `label:github in:spam` still finds it.
_LABELS_SQL = """
SELECT m.conversation_id AS cid, array_agg(DISTINCT l ORDER BY l) AS labels
FROM messages m, unnest(m.label_ids) l
WHERE m.conversation_id = ANY(:ids) AND NOT m.deleted {extra}
  AND (NOT (m.label_ids && CAST(:hidden AS int[])) OR l = ANY(CAST(:roles AS int[])))
GROUP BY m.conversation_id
"""
_PEOPLE_SQL = """
SELECT DISTINCT ON (conversation_id, from_email) conversation_id AS cid, from_email, from_name, sent_by_me,
       bool_or(origin IS NOT NULL) OVER (PARTITION BY conversation_id, from_email) AS shared,
       coalesce(date, received_at) AS d, id, draft
FROM messages
WHERE conversation_id = ANY(:ids) AND NOT deleted AND from_email <> '' {extra}
ORDER BY conversation_id, from_email, draft, coalesce(date, received_at) ASC NULLS LAST, id
"""


# The messages of conversations in which no one but the user wrote (a sent email without a reply, a
# note to self): only these need their recipients. A non-draft message from someone else leaves the
# conversation out.
_SOLO_SQL = """
SELECT conversation_id AS cid, id, draft, sent_by_me, coalesce(date, received_at) AS d, "to", cc, bcc
FROM messages
WHERE conversation_id = ANY(:solo_ids) AND NOT deleted {extra}
"""
# The user's own addresses per conversation: the account address and every identity (aliases
# included), as core.ingest.my_addresses has them.
_MINE_SQL = """
SELECT c.id AS cid, lower(u.email) AS a FROM conversations c JOIN users u ON u.id = c.user_id WHERE c.id = ANY(:ids)
UNION
SELECT c.id, lower(i.email) FROM conversations c JOIN identities i ON i.user_id = c.user_id WHERE c.id = ANY(:ids)
"""
MAX_RECIPIENTS = 12


def solo_summary(rows: list, mine: set[str]) -> tuple[bool, list[dict[str, Any]]]:
    """`to_self` and `recipients` of a conversation from its messages (`rows`: draft, sent_by_me,
    d, id, to, cc, bcc), as the list rows read them. The messages that count are the non-draft ones,
    or the drafts when there is nothing else (as for `participants`). When the user wrote all of them,
    `recipients` holds the people they went to, in order of first appearance, without the user's own
    addresses, at most MAX_RECIPIENTS ("To: Dana Whitfield" in a Sent list). `to_self` is true only
    when every such message went to the user's own addresses and nowhere else (a note to self)."""
    rows = [r for r in rows if not r["draft"]] or list(rows)
    if not rows or not all(r["sent_by_me"] for r in rows):
        return False, []
    rows.sort(key=lambda r: (r["d"] is None, r["d"] or 0, r["id"]))
    out: dict[str, dict[str, Any]] = {}
    to_self = True
    for r in rows:
        addrs = [a for a in (r["to"] or []) + (r["cc"] or []) + (r["bcc"] or []) if (a or {}).get("email")]
        if not addrs:
            to_self = False  # nowhere known (a copy without its headers): not provably to self
        for a in addrs:
            e = a["email"].strip().lower()
            if e in mine:
                continue
            to_self = False
            if e not in out and len(out) < MAX_RECIPIENTS:
                out[e] = {"email": a["email"], "name": a.get("name") or None}
    return to_self, list(out.values())


async def aggregate(db: AsyncSession, conv_ids: list[int],
                    only_message_ids: list[int] | None = None) -> dict[int, dict]:
    """Conversation summary fields computed in SQL (three set-based queries for any number
    of conversations). `only_message_ids` restricts the inputs (used to build the view a
    restricted API token may see)."""
    conv_ids = [c for c in dict.fromkeys(conv_ids) if c]
    if not conv_ids:
        return {}
    hidden, roles = (await db.execute(text(
        "SELECT coalesce(array_agg(id) FILTER (WHERE role IN ('trash', 'junk')), '{}'), coalesce(array_agg(id), '{}') "
        "FROM labels WHERE role IS NOT NULL AND user_id IN "
        "(SELECT DISTINCT user_id FROM conversations WHERE id = ANY(:ids))"), {"ids": conv_ids})).one()
    extra, params = "", {"ids": conv_ids, "hidden": list(hidden or []), "roles": list(roles or [])}
    if only_message_ids is not None:
        extra, params["mids"] = "AND id = ANY(:mids)", list(only_message_ids)
    out: dict[int, dict] = {}
    for r in (await db.execute(text(_STATS_SQL.format(extra=extra)), params)).mappings():
        visible = r["n_visible"] > 0
        live = r["n_live"] > 0
        out[r["cid"]] = {
            "subject": r["subject"] or "", "norm_subject": r["norm_subject"] or "",
            "snippet": (r["snippet_live"] if live else r["snippet_visible"] if visible else r["snippet_any"]) or "",
            "first_date": r["first_date"],
            "last_date": r["last_live"] if live else r["last_visible"] if visible else r["last_any"],
            "message_count": r["n_live"] if live else r["n_visible"] if visible else r["n"],
            "unread_count": r["unread_live"] if live else r["unread"], "draft_count": r["drafts"],
            "has_attachments": bool(r["has_attachments"]), "starred": bool(r["starred"]),
            "important": bool(r["important"]), "importance_score": r["importance_score"],
            "category": r["category"], "label_ids": [], "participants": [],
            "primary_action": r["primary_action"],
            "_visible": visible,
            "_has_other": bool(r["has_other"]),
        }
    lextra = extra.replace("id =", "m.id =")
    for r in (await db.execute(text(_LABELS_SQL.format(extra=lextra)), params)).mappings():
        if r["cid"] in out:
            out[r["cid"]]["label_ids"] = list(r["labels"] or [])
    people: dict[int, list] = {}
    for r in (await db.execute(text(_PEOPLE_SQL.format(extra=extra)), params)).mappings():
        agg = out.get(r["cid"])
        if agg is None or (agg["_visible"] and r["draft"]):
            continue
        people.setdefault(r["cid"], []).append(r)
    for cid, rows in people.items():
        rows.sort(key=lambda x: (x["d"] is None, x["d"] or 0, x["id"]))
        # "shared": mail from this address here was shared in by another app (Message.origin); the
        # assistant does not call it "me". The key is there only when true.
        out[cid]["participants"] = [{"email": x["from_email"], "name": x["from_name"], "me": x["sent_by_me"],
                                     **({"shared": True} if x["shared"] else {})}
                                    for x in rows[:12]]
    solo_cids = [cid for cid, v in out.items() if not v.pop("_has_other", False)]
    solo: dict[int, list] = {}
    if solo_cids:
        for r in (await db.execute(text(_SOLO_SQL.format(extra=extra)),
                                   {**params, "solo_ids": solo_cids})).mappings():
            if r["cid"] in out:
                solo.setdefault(r["cid"], []).append(r)
    mine: dict[int, set[str]] = {}
    if solo:
        for r in (await db.execute(text(_MINE_SQL), {"ids": list(solo)})).mappings():
            if r["a"]:
                mine.setdefault(r["cid"], set()).add(r["a"])
    for cid, v in out.items():
        v["to_self"], v["recipients"] = solo_summary(solo.get(cid, []), mine.get(cid, set())) if cid in solo else (False, [])
        v.pop("_visible", None)
    return out


async def refresh(db: AsyncSession, uid: int, conv_ids: list[int]) -> None:
    """Recompute denormalised conversation aggregates from their messages."""
    conv_ids = [c for c in dict.fromkeys(conv_ids) if c]
    if not conv_ids:
        return
    await db.flush()
    aggs = await aggregate(db, conv_ids)
    from mailr.core.mailaccounts import account_ids_for

    accts = await account_ids_for(db, uid, conv_ids)  # the account index (core/mailaccounts.py)
    convs = (await db.execute(select(Conversation).where(Conversation.id.in_(conv_ids)))).scalars().all()
    deleted = []
    for conv in convs:
        a = aggs.get(conv.id)
        if a is None:
            await db.delete(conv)
            deleted.append(conv.id)
            continue
        conv.subject = a["subject"] or conv.subject
        conv.norm_subject = a["norm_subject"]
        conv.snippet = a["snippet"]
        conv.first_date = a["first_date"]
        conv.last_date = a["last_date"]
        conv.message_count = a["message_count"]
        conv.unread_count = a["unread_count"]
        conv.draft_count = a["draft_count"]
        conv.has_attachments = a["has_attachments"]
        conv.starred = a["starred"]
        conv.important = a["important"]
        conv.importance_score = a["importance_score"]
        conv.category = a["category"] or conv.category
        conv.label_ids = a["label_ids"]
        conv.account_ids = accts.get(conv.id, [])
        conv.participants = a["participants"]
        conv.to_self = a["to_self"]
        conv.recipients = a["recipients"]
        conv.primary_action = a.get("primary_action")
    await db.flush()
    if deleted:
        await record_change(db, uid, "conversation", deleted, "delete")
    live = [c for c in conv_ids if c not in deleted]
    if live:
        await record_change(db, uid, "conversation", live)


async def rethread_all(db: AsyncSession, uid: int) -> int:
    """Rebuild the overlay from scratch for a user (after an import). Keeps pinned splits."""
    from mailr.core import tally
    from mailr.core.ingest import my_addresses
    from mailr.models import User, light_message

    tally.touch(db, (await db.execute(text("SELECT id FROM conversations WHERE user_id=:u AND NOT pinned"),
                                      {"u": uid})).scalars())
    await db.execute(
        text(
            "UPDATE messages SET conversation_id=NULL WHERE user_id=:u AND conversation_id IN "
            "(SELECT id FROM conversations WHERE user_id=:u AND NOT pinned)"
        ),
        {"u": uid},
    )
    await db.execute(
        text("DELETE FROM conversations WHERE user_id=:u AND NOT pinned"), {"u": uid}
    )
    ids = list((
        await db.execute(
            select(Message.id).where(Message.user_id == uid, Message.conversation_id.is_(None))
            .order_by(Message.date.asc().nulls_first(), Message.id)
        )
    ).scalars().all())
    user = await db.get(User, uid)
    self_addrs = await my_addresses(db, user) if user is not None else set()
    touched: list[int] = []
    seen_convs: set[int] = set()
    for i in range(0, len(ids), 500):
        chunk = ids[i:i + 500]
        by_id = {m.id: m for m in (await db.execute(
            select(Message).options(*light_message()).where(Message.id.in_(chunk))
        )).scalars()}
        for mid in chunk:
            m = by_id.get(mid)
            if m is None:
                continue
            cid = await assign(db, m, refresh_now=False, self_addrs=self_addrs)
            if cid not in seen_convs:
                seen_convs.add(cid)
                touched.append(cid)
    for i in range(0, len(touched), 500):
        await refresh(db, uid, touched[i:i + 500])
    return len(ids)


async def count(db: AsyncSession, uid: int) -> int:
    return (
        await db.execute(select(func.count()).select_from(Conversation).where(Conversation.user_id == uid))
    ).scalar_one()
