"""Private events (CLASS:PRIVATE) on calendars other people see: a busy block for everyone but the
owner (site/docs/user-guide/calendar.md, "Private events").

- **Who sees less.** A person's built-in calendar account lists their own calendars (under their
  own calendar home), the calendars other people share with them, and their groups' calendars
  (calendar/sharing.py, calendar/groups.py). Every calendar outside their own home is `foreign`:
  there, a private event reaches that person only as a block with its times, labelled "Private
  event" in their language. Its title, place, description, guests, organizer, attachments, links,
  categories, colour and reminders never enter their mirror. That holds at View and at Edit, and
  for a group calendar for every member, the one who made the event included: the calendar server
  keeps no record of who made an event, so mailr cannot tell the maker apart from the other members.
- **Where.** `redact` runs on every write to the mirror (mirror.upsert_object: the sync, a
  refresh, a write's own result). Everything that reads the mirror therefore reads the block: the
  agenda and the event, search, free/busy, find-a-time, reminders (none: the block carries the
  "no reminders" marker), Ambrose's calendar tools, meeting prep, exports of the mirror and the
  phone app's delta.
- **The marker.** Each hidden component gets X-MAILR-PRIVATE:TRUE. The parse turns it into the
  class HIDDEN (ical.component_fields), so a read knows a block without parsing the text; the API
  still says class PRIVATE, with `private_busy` true.
- **No writes.** A sharee at Edit cannot change, move or delete a block (`refuse`, used by
  calendar/writer.py): a write would put the block's empty copy over the owner's event.
- **Phones.** Stalwart serves a private event in full to anyone who may read the calendar (checked
  on the dev Stalwart, Jan 2027). The DAV gateway (deploy/dav-gateway) therefore sends calendar
  requests through mailr's DAV filter (calendar/dav_filter.py), which applies this same rule with
  `redact` and `has_private` to what a phone reads and refuses its writes to a private event.
"""

from __future__ import annotations

from typing import Any

from icalendar import Calendar
from sqlalchemy.ext.asyncio import AsyncSession

from mailr.models import CalCollection, CalObject, Connector, User

MARK = "X-MAILR-PRIVATE"
HIDDEN = "X-HIDDEN"  # the mirror's class of a hidden component (fits the column's 12 characters)
# What a block keeps: its identity, times, recurrence, status and busy state.
KEEP = {"UID", "DTSTAMP", "DTSTART", "DTEND", "DURATION", "RRULE", "RDATE", "EXDATE", "EXRULE", "RECURRENCE-ID",
        "SEQUENCE", "STATUS", "TRANSP", "CLASS", "CREATED", "LAST-MODIFIED"}


def _class(comp: Any) -> str:
    return str(comp.get("class") or "").strip().upper()


def is_private(comp: Any, master_private: bool = False) -> bool:
    """A VEVENT that is private: CLASS:PRIVATE, or an override with no CLASS of a private series."""
    c = _class(comp)
    return c == "PRIVATE" or (not c and master_private)


def has_private(cal: Any) -> bool:
    comps = list(cal.walk("VEVENT"))
    master = next((c for c in comps if c.get("recurrence-id") is None), None)
    mp = master is not None and is_private(master)
    return any(is_private(c, mp and c is not master) for c in comps)


def redact_calendar(cal: Any, label: str, everything: bool = False) -> bool:
    """Turn each private VEVENT of `cal` into a block, in place. True when one changed.

    `everything`: every VEVENT, private or not (an expanded copy of a series whose stored text
    has a private part: the copy lacks the master, so its own classes cannot be trusted)."""
    comps = list(cal.walk("VEVENT"))
    master = next((c for c in comps if c.get("recurrence-id") is None), None)
    mp = master is not None and is_private(master)
    changed = False
    for comp in comps:
        if not everything and not is_private(comp, mp and comp is not master):
            continue
        for key in [k for k in comp if str(k).upper() not in KEEP]:
            comp.pop(key, None)
        comp.subcomponents = []
        if everything:
            comp.pop("class", None)
        if not _class(comp):
            comp.add("class", "PRIVATE")
        comp.add("summary", label)
        comp.add("x-mailr-no-reminder", "TRUE")
        comp.add(MARK.lower(), "TRUE")
        changed = True
    return changed


def redact(ics: str, label: str, everything: bool = False) -> str | None:
    """The text of a resource with its private events as blocks; None when it has none
    (`everything`: see redact_calendar)."""
    from mailr.calendar import ical

    cal = Calendar.from_ical(ics)
    if not (everything or has_private(cal)) or not redact_calendar(cal, label, everything):
        return None
    return ical.serialize(cal)


def marked(comp: Any) -> bool:
    return str(comp.get(MARK.lower()) or "").strip().upper() == "TRUE"


def label_for(user: User | None) -> str:
    from mailr import i18n

    return i18n.t("calendar_private.title", i18n.user_language(user) if user is not None else i18n.DEFAULT)


async def foreign(db: AsyncSession, coll: CalCollection) -> bool:
    """The collection is someone else's: listed by the user's built-in account outside their own
    calendar home (a calendar shared with them, or a group calendar)."""
    from mailr.calendar import groups

    conn = await db.get(Connector, coll.connector_id)
    if conn is None or not conn.builtin or conn.kind != "caldav":
        return False
    account = str((conn.config or {}).get("account") or "")
    if not account:
        home = str(((conn.state or {}).get("caldav") or {}).get("home") or "")
        if not home:
            return False
        own = groups.path_of(home)
    else:
        own = groups.home_of(account)
    return not groups.path_of(coll.href).lower().startswith(own.lower())


def hidden(obj: CalObject) -> bool:
    """The mirror row is a private event shown as a block."""
    return (obj.class_ or "") == HIDDEN


def refuse(obj: CalObject) -> None:
    """A block cannot be changed, moved or deleted here (only the owner changes a private event).
    That holds for a whole series with one private occurrence too: its text here lacks the
    occurrence's details, and a write would put that copy over the owner's."""
    if obj is not None and (hidden(obj) or MARK in (obj.ics or "")):
        from mailr.i18n import ApiError

        raise ApiError(403, "calendar.private_read_only")


# The rows a built-in account mirrored before this rule: a private event, not yet a block. Their
# ETags and their calendars' sync tokens are cleared, so the next sync fetches them again and
# `redact` writes them as blocks (the migration that brought the rule runs this once).
RESYNC_SQL = (
    "WITH hit AS (SELECT o.id, o.collection_id FROM cal_objects o JOIN connectors c ON c.id = o.connector_id "
    "WHERE c.builtin AND o.deleted_at IS NULL AND o.kind = 'event' AND o.ics ILIKE '%CLASS:PRIVATE%' "
    "AND o.ics NOT ILIKE '%X-MAILR-PRIVATE%'), "
    "o AS (UPDATE cal_objects SET etag = NULL WHERE id IN (SELECT id FROM hit) RETURNING id) "
    "UPDATE cal_collections SET sync_token = NULL, ctag = NULL "
    "WHERE id IN (SELECT collection_id FROM hit)")


async def resync_mirrored(db: AsyncSession) -> None:
    from sqlalchemy import text

    await db.execute(text(RESYNC_SQL))
