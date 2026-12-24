"""Splitting a recurring event in two ("This and following").

`following(cal, occ, ...)` builds the later series from an unchanged copy of the resource, and
`cut(cal, occ, ...)` ends the earlier one before `occ`. Together the two keep what the series had:

- a series with COUNT keeps its number of occurrences: the earlier part ends with UNTIL, and the
  later part has COUNT set to the occurrences that were still to come. COUNT counts the starts the
  RRULE generates, before EXDATE removes any (RFC 5545 3.8.5.3), and so does this.
- exceptions stay on their side of the split. EXDATE, RDATE and the overrides (moved or edited
  occurrences, per-occurrence answers) before `occ` stay in the earlier series; those from `occ`
  on move to the later one, under its UID. The n-th occurrence from the split in the old series is
  the n-th occurrence of the new one, so an exception follows its occurrence when the edit moves
  the series in time, to another zone, or between timed and all-day. When the edit changes the
  rule itself, an exception is kept only where the new rule still has that same occurrence.
"""

from __future__ import annotations

import copy
from datetime import UTC, date, datetime, timedelta, tzinfo
from types import SimpleNamespace
from typing import Any

import recurring_ical_events
from icalendar import Calendar

from mailr.calendar import ical
from mailr.calendar.expand import MAX_GENERATED


def _instant(v: datetime | date, user_tz: tzinfo) -> datetime:
    return ical.as_utc(v, user_tz) or datetime.min.replace(tzinfo=UTC)


def rule_starts(master: Any, cal: Any, user_tz: tzinfo, stop: datetime) -> list[datetime | date]:
    """The starts the master's RRULE generates up to `stop` (an instant), in order, as aware
    datetimes or dates: no RDATE, no EXDATE and no overrides. At most MAX_GENERATED."""
    if master.get("rrule") is None:
        return []
    c = ical.new_calendar()
    for tz in cal.walk("VTIMEZONE"):
        c.add_component(copy.deepcopy(tz))
    m = copy.deepcopy(master)
    for k in ("rdate", "exdate"):
        m.pop(k, None)
    c.add_component(m)
    start = getattr(m.get("dtstart"), "dt", None)
    if start is None:
        return []
    hi_utc = stop + timedelta(days=2)
    # Bounds in the form the master uses: dates, naive local times for floating events, or instants.
    if not isinstance(start, datetime):
        lo, hi = start - timedelta(days=1), hi_utc.astimezone(user_tz).date()
    elif start.tzinfo is None:
        lo, hi = start - timedelta(days=1), hi_utc.astimezone(user_tz).replace(tzinfo=None)
    else:
        lo, hi = start - timedelta(days=1), hi_utc
    out: list[datetime | date] = []
    for comp in recurring_ical_events.of(c).between(lo, hi):
        v = ical.value(comp.get("dtstart"), c, user_tz)[0]
        if v is not None and _instant(v, user_tz) <= stop:
            out.append(v)
        if len(out) >= MAX_GENERATED:
            break
    out.sort(key=lambda v: _instant(v, user_tz))
    return out


def _list_values(comp: Any, name: str, cal: Any, user_tz: tzinfo) -> list[datetime | date]:
    """The values of a date list property (EXDATE, RDATE) as aware datetimes or dates."""
    out: list[datetime | date] = []
    for prop in ical.as_list(comp.get(name)):
        params = getattr(prop, "params", {})
        for d in getattr(prop, "dts", None) or [prop]:
            raw = getattr(d, "dt", d)
            if isinstance(raw, tuple):  # an RDATE period: its start
                raw = raw[0]
            if not isinstance(raw, date):
                continue
            v = ical.value(SimpleNamespace(dt=raw, params=params), cal, user_tz)[0]
            if v is not None:
                out.append(v)
    return out


def _set_list(comp: Any, name: str, values: list[datetime | date], user_tz: tzinfo) -> None:
    comp.pop(name, None)
    for v in values:
        comp.add(name, ical.in_zone_of(comp.get("dtstart"), v, user_tz))


def _rid(o: Any, cal: Any, user_tz: tzinfo) -> datetime | date | None:
    return ical.value(o.get("recurrence-id"), cal, user_tz)[0]


def _shift(v: Any, old: datetime | date, new: datetime | date, user_tz: tzinfo) -> Any:
    """`v` (an override's DTSTART or DTEND value) moved as far as its occurrence moved, from
    `old` to `new`. Both timed: by the same span of time; both dates: by the same days."""
    if isinstance(old, datetime) and isinstance(new, datetime) and isinstance(v, datetime):
        delta = _instant(new, user_tz) - _instant(old, user_tz)
        aware = v if v.tzinfo else v.replace(tzinfo=user_tz)
        moved = (aware.astimezone(UTC) + delta).astimezone(aware.tzinfo)
        return moved if v.tzinfo else moved.replace(tzinfo=None)
    if not isinstance(old, datetime) and not isinstance(new, datetime):
        return v + (new - old)
    return None


def _occurrence_map(old_master: Any, new_master: Any, cal: Any, new_cal: Any, occ: datetime | date,
                    wanted: list[datetime | date], same_rule: bool, user_tz: tzinfo) -> dict[str, datetime | date]:
    """For each wanted occurrence of the old series (at or after `occ`), the new series'
    occurrence that stands for it, keyed by the old occurrence's canonical string."""
    if not wanted:
        return {}
    need = {ical.canonical_occurrence(w) for w in wanted}
    last = max(_instant(w, user_tz) for w in wanted)
    found: dict[str, datetime | date] = {}
    at = _instant(occ, user_tz)
    if same_rule:
        olds = [v for v in rule_starts(old_master, cal, user_tz, last) if _instant(v, user_tz) >= at]
        # The new series' n-th start can lie later than the old one's (a move to a later time).
        news = rule_starts(new_master, new_cal, user_tz, last + (last - at) + timedelta(days=400))
        for old, new in zip(olds, news, strict=False):
            key = ical.canonical_occurrence(old)
            if key in need:
                found[key] = new
        return found
    for new in rule_starts(new_master, new_cal, user_tz, last):
        key = ical.canonical_occurrence(new)
        if key in need:
            found[key] = new
    return found


def following(cal: Calendar, occ: datetime | date, changes: dict[str, Any], user_tz: tzinfo,
              new_uid: str) -> Calendar:
    """The later series: from `occ` on, with `changes` applied, as a new calendar object. `cal`
    is not changed."""
    master, overrides = ical.master_and_overrides(cal)
    at = _instant(occ, user_tz)
    new = copy.deepcopy(master)
    new.pop("uid", None)
    new.add("uid", new_uid)
    start = ical.in_zone_of(master.get("dtstart"), occ, user_tz)
    dur = None
    if new.get("dtend") is not None:
        dur = new["dtend"].dt - new["dtstart"].dt
    new.pop("dtstart", None)
    new.add("dtstart", start)
    if dur is not None:
        new.pop("dtend", None)
        new.add("dtend", start + dur)
    rule = dict(new.get("rrule") or {})
    count = rule.get("COUNT")
    if count:
        before = sum(1 for v in rule_starts(master, cal, user_tz, at) if _instant(v, user_tz) < at)
        rule["COUNT"] = [max(1, int(count[0]) - before)]
    new.pop("rrule", None)
    if rule:
        new.add("rrule", rule)
    for k in ("exdate", "rdate"):
        new.pop(k, None)
    ical.apply_changes(new, changes, user_tz, bump=False)
    out = ical.new_calendar()
    out.add_component(new)
    for tz in cal.walk("VTIMEZONE"):
        out.add_component(copy.deepcopy(tz))

    later_ex = [v for v in _list_values(master, "exdate", cal, user_tz) if _instant(v, user_tz) >= at]
    later_ov = [(o, rid) for o in overrides if (rid := _rid(o, cal, user_tz)) is not None
                and _instant(rid, user_tz) >= at]
    same_rule = "recurrence" not in changes
    mapped = _occurrence_map(master, new, cal, out, occ, later_ex + [rid for _, rid in later_ov], same_rule, user_tz)

    # RDATEs are extra occurrences outside the rule: they move as far as the split occurrence.
    new_start = ical.value(new.get("dtstart"), out, user_tz)[0]
    old_start = ical.value(SimpleNamespace(dt=start, params={}), cal, user_tz)[0]
    rdates = []
    for v in _list_values(master, "rdate", cal, user_tz):
        if _instant(v, user_tz) < at:
            continue
        moved = _shift(v, old_start, new_start, user_tz) if old_start and new_start else None
        rdates.append(moved if moved is not None else v)
    _set_list(new, "rdate", rdates, user_tz)
    _set_list(new, "exdate", [m for v in later_ex if (m := mapped.get(ical.canonical_occurrence(v))) is not None],
              user_tz)

    for o, rid in later_ov:
        target = mapped.get(ical.canonical_occurrence(rid))
        if target is None:
            continue
        ov = copy.deepcopy(o)
        ov.pop("uid", None)
        ov.add("uid", new_uid)
        ov.pop("recurrence-id", None)
        ov.add("recurrence-id", ical.in_zone_of(new.get("dtstart"), target, user_tz))
        if ical.same_instant(o.get("recurrence-id"), occ):
            # The occurrence the edit was made from: the edit applies to it as well.
            ical.apply_changes(ov, changes, user_tz, master=new, bump=False)
        else:
            _move_override(ov, rid, target, new, user_tz)
        out.add_component(ov)
    return out


def _move_override(ov: Any, old: datetime | date, new: datetime | date, master: Any, user_tz: tzinfo) -> None:
    """An override's own time moved as far as its occurrence moved; when the occurrence changed
    between timed and all-day, the override takes the new series' time."""
    s = getattr(ov.get("dtstart"), "dt", None)
    e = getattr(ov.get("dtend"), "dt", None)
    s2 = _shift(s, old, new, user_tz) if s is not None else None
    e2 = _shift(e, old, new, user_tz) if e is not None else None
    if s is not None and s2 is None:
        s2 = ical.in_zone_of(master.get("dtstart"), new, user_tz)
        dur = None
        if master.get("dtend") is not None:
            dur = master["dtend"].dt - master["dtstart"].dt
        e2 = s2 + dur if dur is not None else None
    if s2 is not None:
        ov.pop("dtstart", None)
        ov.add("dtstart", s2)
    if e2 is not None:
        ov.pop("dtend", None)
        ov.pop("duration", None)
        ov.add("dtend", e2)


def cut(cal: Calendar, occ: datetime | date, user_tz: tzinfo) -> None:
    """End the series before `occ`: UNTIL in place of COUNT, and no override, EXDATE or RDATE
    from `occ` on (they belong to the later series)."""
    master, overrides = ical.master_and_overrides(cal)
    at = _instant(occ, user_tz)
    ical.truncate_series(master, occ, user_tz)
    for o in overrides:
        rid = _rid(o, cal, user_tz)
        if rid is not None and _instant(rid, user_tz) >= at:
            cal.subcomponents.remove(o)
    for name in ("exdate", "rdate"):
        if master.get(name) is not None:
            _set_list(master, name, [v for v in _list_values(master, name, cal, user_tz)
                                     if _instant(v, user_tz) < at], user_tz)
