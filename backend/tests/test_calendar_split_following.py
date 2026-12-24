"""The "This and following" change of a recurring event splits it into two series. The two
together keep the series' number of occurrences, its exceptions stay on their side of the split,
and the split is either both writes or neither."""

from datetime import UTC, date, datetime, timedelta

import pytest
from dev_services import radicale_up as _radicale_up
from helpers.calendar import _connect

from mailr.calendar import dav, writer

pytestmark = pytest.mark.skipif(not _radicale_up(), reason="Radicale dev server not running on :15232")

API = "/api/v1"


async def _agenda(client, first: date, days: int) -> list[dict]:
    r = await client.get(f"{API}/calendar/agenda", params={
        "from": first.isoformat(), "to": (first + timedelta(days=days)).isoformat()})
    assert r.status_code == 200, r.text
    return sorted(r.json()["events"], key=lambda e: e["start"])


async def _series(client, start: datetime, rule: str, **extra) -> str:
    r = await client.post(f"{API}/calendar/events", json={
        "summary": "Standup", "start": start.isoformat(), "end": (start + timedelta(minutes=15)).isoformat(),
        "recurrence": rule, **extra})
    assert r.status_code == 200, r.text
    return r.json()["uid"]


def _first() -> datetime:
    return (datetime.now(UTC) + timedelta(days=2)).replace(hour=9, minute=0, second=0, microsecond=0)


async def test_a_count_series_keeps_its_count_across_the_split(client, user):
    await _connect(client)
    start = _first()
    uid = await _series(client, start, "FREQ=DAILY;COUNT=10")
    fourth = start + timedelta(days=3)
    r = await client.patch(f"{API}/calendar/events/{uid}", json={
        "scope": "following", "occurrence": fourth.isoformat(),
        "start": (fourth + timedelta(hours=2)).isoformat(), "end": (fourth + timedelta(hours=2, minutes=15)).isoformat()})
    assert r.status_code == 200, r.text
    new_uid = r.json()["uid"]
    events = await _agenda(client, start.date(), 40)
    assert len(events) == 10, [e["start"] for e in events]
    assert [e["uid"] for e in events] == [uid] * 3 + [new_uid] * 7
    assert [e["start"] for e in events[3:]] == [
        (fourth + timedelta(days=i, hours=2)).isoformat() for i in range(7)]


async def test_exceptions_stay_on_their_side_of_the_split(client, user):
    await _connect(client)
    start = _first()
    uid = await _series(client, start, "FREQ=DAILY;COUNT=10")
    occ = [start + timedelta(days=i) for i in range(10)]
    for i, title in ((1, "Two"), (5, "Six")):
        r = await client.patch(f"{API}/calendar/events/{uid}", json={
            "summary": title, "scope": "this", "occurrence": occ[i].isoformat()})
        assert r.status_code == 200, r.text
    r = await client.delete(f"{API}/calendar/events/{uid}", params={"scope": "this", "occurrence": occ[7].isoformat()})
    assert r.status_code == 200, r.text
    assert len(await _agenda(client, start.date(), 20)) == 9

    # Move the fourth and later occurrences two hours later.
    r = await client.patch(f"{API}/calendar/events/{uid}", json={
        "scope": "following", "occurrence": occ[3].isoformat(),
        "start": (occ[3] + timedelta(hours=2)).isoformat(), "end": (occ[3] + timedelta(hours=2, minutes=15)).isoformat()})
    assert r.status_code == 200, r.text
    new_uid = r.json()["uid"]
    events = await _agenda(client, start.date(), 20)
    got = [(e["uid"], e["summary"], e["start"]) for e in events]
    moved = [o + timedelta(hours=2) for o in occ]
    assert got == [
        (uid, "Standup", occ[0].isoformat()), (uid, "Two", occ[1].isoformat()), (uid, "Standup", occ[2].isoformat()),
        (new_uid, "Standup", moved[3].isoformat()), (new_uid, "Standup", moved[4].isoformat()),
        (new_uid, "Six", moved[5].isoformat()), (new_uid, "Standup", moved[6].isoformat()),
        (new_uid, "Standup", moved[8].isoformat()), (new_uid, "Standup", moved[9].isoformat()),
    ]
    # The override in the new series answers to that series' own occurrence.
    six = next(e for e in events if e["summary"] == "Six")
    assert six["occurrence"] == moved[5].isoformat()


async def test_an_until_series_keeps_its_end(client, user):
    await _connect(client)
    start = _first()
    last = start + timedelta(days=5)
    uid = await _series(client, start, f"FREQ=DAILY;UNTIL={last.strftime('%Y%m%dT%H%M%SZ')}")
    r = await client.patch(f"{API}/calendar/events/{uid}", json={
        "summary": "Later standup", "scope": "following", "occurrence": (start + timedelta(days=2)).isoformat()})
    assert r.status_code == 200, r.text
    events = await _agenda(client, start.date(), 20)
    assert [e["summary"] for e in events] == ["Standup"] * 2 + ["Later standup"] * 4


async def test_a_zoned_weekly_series_across_a_clock_change(client, user):
    """Weekly at 9:00 in New York over the March or November change: the count holds and the
    later part keeps the local time."""
    from zoneinfo import ZoneInfo

    await _connect(client)
    ny = ZoneInfo("America/New_York")
    today = datetime.now(ny)
    # Four weeks before the next clock change (second Sunday of March, first Sunday of November).
    year = today.year
    candidates = []
    for y in (year, year + 1):
        mar = date(y, 3, 8)
        candidates.append(mar + timedelta(days=(6 - mar.weekday()) % 7))
        nov = date(y, 11, 1)
        candidates.append(nov + timedelta(days=(6 - nov.weekday()) % 7))
    change = min(c for c in candidates if c - timedelta(days=28) > today.date() + timedelta(days=1))
    first_day = change - timedelta(days=27)  # a Monday four weeks before
    start = datetime(first_day.year, first_day.month, first_day.day, 9, 0, tzinfo=ny)
    uid = await _series(client, start, "FREQ=WEEKLY;COUNT=8", tz="America/New_York")
    third = start + timedelta(weeks=2)
    r = await client.patch(f"{API}/calendar/events/{uid}", json={
        "scope": "following", "occurrence": third.astimezone(UTC).isoformat(),
        "start": (third + timedelta(hours=1)).isoformat(), "end": (third + timedelta(hours=1, minutes=15)).isoformat()})
    assert r.status_code == 200, r.text
    events = await _agenda(client, first_day - timedelta(days=1), 70)
    local = [datetime.fromisoformat(e["start"]).astimezone(ny) for e in events]
    assert len(local) == 8
    assert [(t.hour, t.minute) for t in local] == [(9, 0)] * 2 + [(10, 0)] * 6


async def test_an_all_day_count_series(client, user):
    await _connect(client)
    first = (datetime.now(UTC) + timedelta(days=3)).date()
    r = await client.post(f"{API}/calendar/events", json={
        "summary": "Leave", "start": first.isoformat(), "end": (first + timedelta(days=1)).isoformat(),
        "all_day": True, "recurrence": "FREQ=DAILY;COUNT=6"})
    assert r.status_code == 200, r.text
    uid = r.json()["uid"]
    r = await client.delete(f"{API}/calendar/events/{uid}", params={
        "scope": "this", "occurrence": (first + timedelta(days=4)).isoformat()})
    assert r.status_code == 200, r.text
    r = await client.patch(f"{API}/calendar/events/{uid}", json={
        "summary": "Leave (moved)", "scope": "following", "occurrence": (first + timedelta(days=2)).isoformat(),
        "start": (first + timedelta(days=3)).isoformat(), "end": (first + timedelta(days=4)).isoformat(),
        "all_day": True})
    assert r.status_code == 200, r.text
    events = await _agenda(client, first, 20)
    assert [(e["summary"], e["start"][:10]) for e in events] == [
        ("Leave", first.isoformat()), ("Leave", (first + timedelta(days=1)).isoformat()),
        ("Leave (moved)", (first + timedelta(days=3)).isoformat()),
        ("Leave (moved)", (first + timedelta(days=4)).isoformat()),
        # The fifth occurrence was deleted; it stays deleted one day later.
        ("Leave (moved)", (first + timedelta(days=6)).isoformat()),
    ]


async def test_a_failed_truncation_removes_the_new_series(client, user, monkeypatch):
    await _connect(client)
    start = _first()
    uid = await _series(client, start, "FREQ=DAILY;COUNT=10")

    async def refuse(*a, **k):
        raise dav.DavError("refused")

    monkeypatch.setattr(writer, "rmw", refuse)
    r = await client.patch(f"{API}/calendar/events/{uid}", json={
        "summary": "Later", "scope": "following", "occurrence": (start + timedelta(days=3)).isoformat()})
    assert r.status_code >= 400
    monkeypatch.undo()
    events = await _agenda(client, start.date(), 20)
    assert [(e["uid"], e["summary"]) for e in events] == [(uid, "Standup")] * 10


async def test_a_failed_create_leaves_the_series_whole(client, user, monkeypatch):
    await _connect(client)
    start = _first()
    uid = await _series(client, start, "FREQ=DAILY;COUNT=10")

    async def refuse(*a, **k):
        raise dav.DavError("refused")

    monkeypatch.setattr(writer, "create", refuse)
    r = await client.patch(f"{API}/calendar/events/{uid}", json={
        "summary": "Later", "scope": "following", "occurrence": (start + timedelta(days=3)).isoformat()})
    assert r.status_code >= 400
    monkeypatch.undo()
    events = await _agenda(client, start.date(), 20)
    assert [(e["uid"], e["summary"]) for e in events] == [(uid, "Standup")] * 10
