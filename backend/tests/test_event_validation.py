"""What an event write refuses before anything reaches the calendar server, and how times written
without an offset are read across a clock change (America/New_York, Europe/Berlin). Pure: no
server, fixed dates."""

from __future__ import annotations

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pytest
from icalendar import Calendar

from mailr.calendar import expand, ical

NY = ZoneInfo("America/New_York")
BERLIN = ZoneInfo("Europe/Berlin")


def _times(payload: dict, zone=NY) -> tuple[datetime, datetime]:
    ev = next(iter(ical.build_event({"summary": "x", **payload}, zone).walk("VEVENT")))
    return ev["dtstart"].dt.astimezone(UTC), ev["dtend"].dt.astimezone(UTC)


@pytest.mark.parametrize("rule, code", [
    ("FREQ=DAILY;COUNT=0", "calendar.repeat_count"),
    ("FREQ=DAILY;COUNT=-5", "calendar.repeat_count"),
    ("FREQ=DAILY;INTERVAL=0", "calendar.repeat_interval"),
    ("FREQ=WEEKLY;INTERVAL=-1", "calendar.repeat_interval"),
    ("FREQ=YEARLY;BYMONTH=13", "calendar.repeat_part"),
    ("FREQ=MONTHLY;BYMONTHDAY=0", "calendar.repeat_part"),
    ("FREQ=MINUTELY", "calendar.rule_unsupported"),
    ("COUNT=3", "calendar.rule_invalid"),
    ("FREQ=DAILY;COUNT=x", "calendar.rule_invalid"),
])
def test_bad_rules_are_refused(rule, code):
    with pytest.raises(ical.Invalid) as e:
        ical.check_rrule(rule)
    assert e.value.code == code


def test_a_rule_that_ends_before_the_start_is_refused():
    start = datetime(2026, 1, 10, 9, tzinfo=NY)
    with pytest.raises(ical.Invalid) as e:
        ical.check_rrule("FREQ=DAILY;UNTIL=20200101T000000Z", start)
    assert e.value.code == "calendar.repeat_ends_before_start"
    with pytest.raises(ical.Invalid):
        ical.check_rrule("FREQ=DAILY;UNTIL=20260109", start)  # a date UNTIL, as the web writes it
    ical.check_rrule("FREQ=DAILY;UNTIL=20260110", start)  # the start's own day: one occurrence
    ical.check_rrule("FREQ=MONTHLY;BYMONTHDAY=-1;COUNT=3", start)
    with pytest.raises(ical.Invalid):
        ical.build_event({"summary": "x", "start": "2026-01-10T09:00:00Z", "recurrence": "FREQ=DAILY;UNTIL=20200101T000000Z"}, UTC)


@pytest.mark.parametrize("payload, code", [
    ({"start": "2026-01-10T10:00:00Z", "end": "2026-01-10T09:00:00Z"}, "calendar.end_before_start"),
    ({"start": "2026-01-10", "end": "2026-01-05"}, "calendar.end_before_start"),
    ({"start": "2026-01-10", "end": "2026-01-10T09:00"}, "calendar.start_end_kinds"),
])
def test_impossible_times_are_refused(payload, code):
    with pytest.raises(ical.Invalid) as e:
        ical.build_event({"summary": "x", **payload}, NY)
    assert e.value.code == code


def test_a_one_day_event_may_end_on_its_own_date():
    ev = next(iter(ical.build_event({"summary": "x", "start": "2026-01-10", "end": "2026-01-10"}, NY).walk("VEVENT")))
    assert (ev["dtstart"].dt, ev["dtend"].dt) == (date(2026, 1, 10), date(2026, 1, 11))


def test_changes_are_checked_after_they_are_merged():
    ev = next(iter(ical.build_event({"summary": "x", "start": "2026-01-10T09:00:00Z",
                                     "end": "2026-01-10T10:00:00Z"}, UTC).walk("VEVENT")))
    with pytest.raises(ical.Invalid):
        ical.apply_changes(ev, {"end": "2026-01-10T08:00:00Z"}, UTC)
    with pytest.raises(ical.Invalid):
        ical.apply_changes(ev, {"recurrence": "FREQ=DAILY;UNTIL=20200101T000000Z"}, UTC)


def test_naive_times_are_read_in_the_events_zone():
    # The user is in Berlin; the event is written in New York time.
    s, e = _times({"start": "2027-01-12T10:00:00", "end": "2027-01-12T11:00:00", "tz": "America/New_York"}, BERLIN)
    assert (s, e) == (datetime(2027, 1, 12, 15, tzinfo=UTC), datetime(2027, 1, 12, 16, tzinfo=UTC))
    s, _ = _times({"start": "2027-01-12T10:00:00"}, BERLIN)  # no zone named: the user's
    assert s == datetime(2027, 1, 12, 9, tzinfo=UTC)


@pytest.mark.parametrize("zone, start, end, want_start, want_minutes", [
    # Spring forward, New York 14 Mar 2027: 02:30 does not exist; it moves to 03:30 and stays an hour.
    (NY, "2027-03-14T02:30:00", "2027-03-14T03:30:00", datetime(2027, 3, 14, 7, 30, tzinfo=UTC), 60),
    # Fall back, New York 7 Nov 2027: 01:30 happens twice; the first, and one hour long.
    (NY, "2027-11-07T01:30:00", "2027-11-07T02:30:00", datetime(2027, 11, 7, 5, 30, tzinfo=UTC), 60),
    # Berlin, 28 Mar 2027 (02:00 → 03:00) and 31 Oct 2027 (03:00 → 02:00).
    (BERLIN, "2027-03-28T02:15:00", "2027-03-28T03:15:00", datetime(2027, 3, 28, 1, 15, tzinfo=UTC), 60),
    (BERLIN, "2027-10-31T02:30:00", "2027-10-31T03:00:00", datetime(2027, 10, 31, 0, 30, tzinfo=UTC), 30),
    # An ordinary evening keeps its wall times.
    (BERLIN, "2027-06-01T18:00:00", "2027-06-01T19:30:00", datetime(2027, 6, 1, 16, tzinfo=UTC), 90),
])
def test_clock_changes_neither_shorten_nor_stretch_an_event(zone, start, end, want_start, want_minutes):
    name = "America/New_York" if zone is NY else "Europe/Berlin"
    s, e = _times({"start": start, "end": end, "tz": name}, zone)
    assert s == want_start and (e - s).total_seconds() == want_minutes * 60
    ev = next(iter(ical.build_event({"summary": "x", "start": "2027-01-04T09:00:00Z", "end": "2027-01-04T10:00:00Z"},
                                    zone).walk("VEVENT")))
    ical.apply_changes(ev, {"start": start, "end": end, "tz": name}, zone)
    s2, e2 = ev["dtstart"].dt.astimezone(UTC), ev["dtend"].dt.astimezone(UTC)
    assert (s2, (e2 - s2).total_seconds()) == (want_start, want_minutes * 60)


@pytest.mark.parametrize("zone", [NY, BERLIN])
def test_following_cut_of_a_floating_series_drops_the_chosen_day(zone):
    text = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//t//EN\r\nBEGIN:VEVENT\r\nUID:f\r\nDTSTAMP:20270101T000000Z\r\n"
            "DTSTART:20270322T100000\r\nDTEND:20270322T110000\r\nRRULE:FREQ=DAILY;COUNT=10\r\nSUMMARY:x\r\n"
            "END:VEVENT\r\nEND:VCALENDAR\r\n")
    cal = Calendar.from_ical(text)
    master = next(iter(cal.walk("VEVENT")))
    # The 4th occurrence, 25 Mar 10:00 local (a Berlin series crosses the 28 Mar change later).
    ical.truncate_series(master, datetime(2027, 3, 25, 10, tzinfo=zone), zone)
    until = master["rrule"]["UNTIL"][0]
    assert isinstance(until, datetime) and until.tzinfo is None
    got, _ = expand.instances(cal, datetime(2027, 3, 1, tzinfo=UTC), datetime(2027, 5, 1, tzinfo=UTC), zone)
    assert len(got) == 3
