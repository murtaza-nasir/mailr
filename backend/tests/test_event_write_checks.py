"""An event or task write that cannot be right is refused with a 400 before anything reaches the
calendar server, with a catalogue code and no server address (dev Radicale, :15232)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from dev_services import radicale_up
from helpers.calendar import _connect, _token_client

pytestmark = pytest.mark.skipif(not radicale_up(), reason="Radicale dev server not running on :15232")

API = "/api/v1"


def _start(days: int = 3) -> datetime:
    return (datetime.now(UTC) + timedelta(days=days)).replace(hour=15, minute=0, second=0, microsecond=0)


async def _agenda(client, start: datetime) -> list[str]:
    r = await client.get(f"{API}/calendar/agenda", params={"from": start.date().isoformat(),
                                                          "to": (start + timedelta(days=1)).date().isoformat()})
    return [e["summary"] for e in r.json()["events"]]


async def test_impossible_events_are_refused_before_any_write(client, user):
    await _connect(client)
    s = _start()
    cases = [
        ({"recurrence": "FREQ=DAILY;UNTIL=20200101T000000Z"}, "calendar.repeat_ends_before_start"),
        ({"recurrence": "FREQ=DAILY;COUNT=0"}, "calendar.repeat_count"),
        ({"end": (s - timedelta(hours=1)).isoformat()}, "calendar.end_before_start"),
        ({"start": s.date().isoformat(), "end": (s.date() - timedelta(days=5)).isoformat()}, "calendar.end_before_start"),
        ({"start": s.date().isoformat(), "end": s.isoformat()}, "calendar.start_end_kinds"),
        ({"attendees": ["not an email"]}, "calendar.not_an_email"),
        ({"attendees": [{"email": "x@example.com\r\nBCC:evil@example.com"}]}, "calendar.not_an_email"),
    ]
    for extra, code in cases:
        body = {"summary": f"Bad {code}", "start": s.isoformat(), "end": (s + timedelta(hours=1)).isoformat(), **extra}
        r = await client.post(f"{API}/calendar/events", json=body)
        assert r.status_code == 400, (extra, r.text)
        assert r.json()["code"] == code, r.text
        assert "http" not in r.text.lower()
    r = await client.post(f"{API}/calendar/events", json={"summary": "x", "start": s.isoformat(), "reminders": [-5000, 10**9]})
    assert r.status_code == 422
    assert await _agenda(client, s) == []
    # A guest's address is written in its one form.
    r = await client.post(f"{API}/calendar/events", json={"summary": "Fine", "start": s.isoformat(),
                                                          "attendees": [" Pat@Example.COM "], "send_updates": False})
    assert r.status_code == 200, r.text
    assert [a["email"] for a in r.json()["attendee_list"]] == ["pat@example.com"]


async def test_a_change_that_puts_the_end_first_is_refused(client, user):
    await _connect(client)
    s = _start(4)
    r = await client.post(f"{API}/calendar/events", json={"summary": "Keep", "start": s.isoformat(),
                                                          "end": (s + timedelta(hours=1)).isoformat()})
    uid = r.json()["uid"]
    r = await client.patch(f"{API}/calendar/events/{uid}", json={"end": (s - timedelta(hours=2)).isoformat()})
    assert r.status_code == 400 and r.json()["code"] == "calendar.end_before_start", r.text
    r = await client.patch(f"{API}/calendar/events/{uid}", json={"recurrence": "FREQ=WEEKLY;UNTIL=20200101"})
    assert r.status_code == 400 and r.json()["code"] == "calendar.repeat_ends_before_start", r.text
    got = (await client.get(f"{API}/calendar/events/{uid}")).json()
    assert got["end"] > got["start"] and not got.get("rrule")


async def test_a_token_with_a_misnamed_field_is_told(client, user):
    await _connect(client)
    agent = await _token_client(client, ["read", "calendar"])
    try:
        r = await agent.post(f"{API}/calendar/events", json={"summary": "x", "start": _start().isoformat(),
                                                             "rrule": "FREQ=DAILY;COUNT=5"})
        assert r.status_code == 422 and r.json()["code"] == "calendar.unknown_fields" and "rrule" in r.text
    finally:
        await agent.aclose()
    # The web's own extra fields are left out, not written.
    r = await client.post(f"{API}/calendar/events", json={"summary": "Web", "start": _start(5).isoformat(),
                                                          "something": 1})
    assert r.status_code == 200, r.text


async def test_malformed_ranges_and_reminder_times(client, user):
    await _connect(client)
    r = await client.get(f"{API}/calendar/agenda", params={"from": "garbage", "to": "x"})
    assert r.status_code == 400 and r.json()["code"] == "calendar.not_a_time"
    r = await client.get(f"{API}/calendar/delta", params={"window_from": "nope"})
    assert r.status_code == 400
    r = await client.post(f"{API}/tasks", json={"summary": "t", "reminders_at": ["2026-01-04"]})
    assert r.status_code == 400 and r.json()["code"] == "calendar.reminder_needs_time", r.text
