# ACT-SURFACES: api
"""Private events (CLASS:PRIVATE) on shared and group calendars, against the dev Stalwart.

The owner's decision (Jan 2027): everyone a calendar is shared with, at View or Edit, sees a
private event only as a busy block labelled "Private event", with no title, place, description,
guests, attachments or reminders, and cannot change it. The owner sees everything.
"""

from __future__ import annotations

import os
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
import pytest_asyncio
from dev_services import stalwart_dav_skip_reason
from httpx import ASGITransport, AsyncClient

from mailr.calendar import builtin, groups, phones, sharing

URL = os.environ.get("MAILR_TEST_STALWART_URL", "").rstrip("/")
ADMIN = os.environ.get("MAILR_TEST_STALWART_ADMIN", "")
pytestmark = [
    pytest.mark.skipif(not (URL and ":" in ADMIN), reason=stalwart_dav_skip_reason()),
    pytest.mark.serial,
]
API = "/api/v1"
PW = "test-password-123"
PUBLIC = "https://dav.example.com"
SECRETS = ("Oncology appointment", "Clinic 4", "Bring the scans", "doctor@example.org", "EMAIL-ALARM-TEXT")


@pytest_asyncio.fixture
async def store(monkeypatch):
    from mailr.config import get_settings
    from mailr.core import store as store_mod

    login, pw = ADMIN.split(":", 1)
    s = get_settings()
    monkeypatch.setattr(s, "stalwart_url", URL)
    monkeypatch.setattr(s, "stalwart_admin_user", login)
    monkeypatch.setattr(s, "stalwart_admin_password", pw)
    monkeypatch.setattr(s, "stalwart_domain", login.split("@", 1)[1])
    monkeypatch.setattr(store_mod, "_service", None)
    yield s
    if store_mod._service is not None:
        await store_mod._service.close()
    store_mod._service = None


async def _login(app, email: str) -> AsyncClient:
    c = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
    r = await c.post(f"{API}/auth/login", json={"email": email, "password": PW})
    assert r.status_code == 200, r.text
    c.headers["X-CSRF-Token"] = r.json()["csrf"]
    return c


@pytest_asyncio.fixture
async def people(store):
    from mailr.core.users import bootstrap, create_user, delete_store_account
    from mailr.db import sessionmaker
    from mailr.main import create_app

    await bootstrap()
    app = create_app()
    async with sessionmaker()() as db:
        await builtin.set_instance_enabled(db, True, "everyone")
        await sharing.set_policy(db, "anyone")
        await db.commit()
    users = {}
    async with sessionmaker()() as db:
        for short, role in (("admin", "admin"), ("alice", "user"), ("bob", "user"), ("carol", "user")):
            users[short] = await create_user(db, f"{short}-{uuid.uuid4().hex[:6]}@example.com", short.title(),
                                             password=PW, role=role)
        await db.commit()
    clients = {k: await _login(app, u.email) for k, u in users.items()}
    yield users, clients, app
    for c in clients.values():
        await c.aclose()
    async with sessionmaker()() as db:
        await builtin.set_instance_enabled(db, False, "everyone")
        await db.commit()
    for u in users.values():
        try:
            await delete_store_account(u)
        except Exception:  # noqa: BLE001
            pass


async def _sync(user) -> list[dict]:
    from mailr.calendar import client as cal
    from mailr.calendar import sync
    from mailr.db import sessionmaker

    async with sessionmaker()() as db:
        conn = await builtin.find(db, user.id)
    res = await sync.sync_connector(conn.id)
    assert res.error is None, res.error
    async with sessionmaker()() as db:
        return await cal.collections(db, user.id)


def _named(cals, name):
    return next((c for c in cals if c.get("name") == name), None)


def _day(n: int = 10) -> datetime:
    return (datetime.now(UTC) + timedelta(days=n)).replace(hour=15, minute=0, second=0, microsecond=0)


async def _shared_work(users, clients, level: str) -> tuple[dict, dict, datetime]:
    """Alice's "Work" calendar with a private event, shared with Bob at `level`."""
    for u in users.values():
        await _sync(u)
    r = await clients["alice"].post(f"{API}/calendar/collections", json={"name": "Work", "kind": "events"})
    assert r.status_code == 200, r.text
    work = _named(await _sync(users["alice"]), "Work")
    d = _day()
    r = await clients["alice"].post(f"{API}/calendar/events", json={
        "summary": "Oncology appointment", "start": d.isoformat(), "end": (d + timedelta(hours=1)).isoformat(),
        "calendar": work["url"], "class": "PRIVATE", "location": "Clinic 4", "description": "Bring the scans",
        "reminders": [30]})
    assert r.status_code == 200, r.text
    r = await clients["alice"].put(f"{API}/calendar/collections/{work['calendar_id']}/shares/{users['bob'].id}",
                                   json={"level": level})
    assert r.status_code == 200, r.text
    bob_work = _named(await _sync(users["bob"]), "Work")
    assert bob_work is not None
    return work, bob_work, d


async def _switch(on: bool) -> None:
    from mailr.db import sessionmaker

    async with sessionmaker()() as db:
        if on:
            await builtin.set_instance_enabled(db, True)
            await phones.set_instance(db, None, PUBLIC)
        await phones.set_instance(db, on, None)
        await db.commit()
    await phones.apply_store_settings()


REPORT = (b'<?xml version="1.0"?><c:calendar-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav">'
          b'<d:prop><d:getetag/><c:calendar-data/></d:prop><c:filter><c:comp-filter name="VCALENDAR">'
          b'<c:comp-filter name="VEVENT"/></c:comp-filter></c:filter></c:calendar-query>')


async def test_dav_probe_what_stalwart_serves_a_sharee(people):
    """Recorded, not a rule of mailr: what Stalwart itself gives a sharee's phone (an app password)
    for a private event on a calendar shared at View."""
    users, clients, app = people
    work, _, _ = await _shared_work(users, clients, "view")
    await _switch(True)
    try:
        r = await clients["bob"].post(f"{API}/me/dav/app-passwords", json={"name": "probe phone"})
        assert r.status_code == 200, r.text
        auth = (users["bob"].email, r.json()["password"])
        path = groups.path_of(work["url"])
        async with httpx.AsyncClient(base_url=URL, auth=auth) as h:
            r = await h.request("REPORT", path, headers={"Depth": "1", "Content-Type": "application/xml"},
                                content=REPORT)
        print("stalwart REPORT to sharee:", r.status_code, r.text[:3000])
        assert r.status_code == 207
    finally:
        await _switch(False)


def _clean(text: str) -> list[str]:
    return [s for s in SECRETS if s in text]


async def _mirror_rows(user_id: int, uid: str):
    from sqlalchemy import select

    from mailr.db import sessionmaker
    from mailr.models import CalObject

    async with sessionmaker()() as db:
        return list((await db.execute(select(CalObject).where(CalObject.user_id == user_id,
                                                                CalObject.uid == uid))).scalars())


@pytest.mark.parametrize("level", ["view", "edit"])
async def test_sharee_sees_a_private_event_as_a_block(people, level):
    """At View and at Edit: the agenda, the event, search and free/busy show a block labelled
    "Private event" with the times and nothing else; the sharee's mirror holds no detail."""
    users, clients, app = people
    work, bob_work, d = await _shared_work(users, clients, level)
    rng = {"from": d.date().isoformat(), "to": (d + timedelta(days=1)).date().isoformat()}
    r = await clients["bob"].get(f"{API}/calendar/agenda", params=rng)
    assert r.status_code == 200
    assert _clean(r.text) == []
    ev = next(e for e in r.json()["events"] if e["calendar"] == bob_work["url"])
    assert ev["summary"] == "Private event" and ev["private_busy"] is True and ev["class"] == "PRIVATE"
    assert ev["location"] == "" and ev["description"] == "" and ev["reminders"] == [] and ev["no_reminders"] is True
    assert ev["attendee_list"] == [] and not ev["organizer"]
    assert ev["start"].startswith(d.date().isoformat())
    r = await clients["bob"].get(f"{API}/calendar/events/{ev['uid']}")
    assert r.status_code == 200 and _clean(r.text) == [] and r.json()["private_busy"] is True
    r = await clients["bob"].get(f"{API}/calendar/events/search", params={"q": "Oncology"})
    assert r.status_code == 200 and r.json()["items"] == []
    r = await clients["bob"].get(f"{API}/calendar/events/search", params={"q": "Clinic"})
    assert r.status_code == 200 and r.json()["items"] == []
    rows = await _mirror_rows(users["bob"].id, ev["uid"])
    assert rows and all(_clean(o.ics + o.summary + o.location + o.description) == [] for o in rows)
    from mailr.db import sessionmaker
    from mailr.models import ReminderSchedule

    async with sessionmaker()() as db:
        from sqlalchemy import select

        planned = (await db.execute(select(ReminderSchedule).where(
            ReminderSchedule.user_id == users["bob"].id,
            ReminderSchedule.object_id.in_([o.id for o in rows])))).scalars().all()
    assert planned == []
    # The owner sees everything.
    r = await clients["alice"].get(f"{API}/calendar/agenda", params=rng)
    mine = next(e for e in r.json()["events"] if e["calendar"] == work["url"])
    assert mine["summary"] == "Oncology appointment" and mine["location"] == "Clinic 4"
    assert mine["private_busy"] is False and mine["class"] == "PRIVATE"


async def test_edit_sharee_cannot_change_move_or_delete_a_private_event(people):
    users, clients, app = people
    work, bob_work, d = await _shared_work(users, clients, "edit")
    rng = {"from": d.date().isoformat(), "to": (d + timedelta(days=1)).date().isoformat()}
    ev = next(e for e in (await clients["bob"].get(f"{API}/calendar/agenda", params=rng)).json()["events"]
              if e["calendar"] == bob_work["url"])
    uid = ev["uid"]
    r = await clients["bob"].patch(f"{API}/calendar/events/{uid}", json={"summary": "Lunch"})
    assert r.status_code == 403, r.text
    assert r.json().get("code") == "calendar.private_read_only"
    r = await clients["bob"].patch(f"{API}/calendar/events/{uid}",
                                   json={"start": (d + timedelta(hours=2)).isoformat(),
                                         "end": (d + timedelta(hours=3)).isoformat()})
    assert r.status_code == 403, r.text
    r = await clients["bob"].delete(f"{API}/calendar/events/{uid}")
    assert r.status_code == 403, r.text
    # Bob's own calendar as a target: a move is refused too.
    own = next(c for c in await _sync(users["bob"]) if c.get("url") != bob_work["url"] and c.get("events")
               and not c.get("read_only") and not c.get("shared"))
    r = await clients["bob"].patch(f"{API}/calendar/events/{uid}", json={"calendar": own["url"]})
    assert r.status_code == 403, r.text
    await _sync(users["alice"])
    mine = next(e for e in (await clients["alice"].get(f"{API}/calendar/agenda", params=rng)).json()["events"]
                if e["uid"] == uid)
    assert mine["summary"] == "Oncology appointment" and mine["location"] == "Clinic 4"
    assert mine["description"] == "Bring the scans" and mine["reminders"] == [30]
    assert mine["start"] == ev["start"]


async def test_group_calendar_member_sees_a_private_event_as_a_block(people):
    """A group calendar has no owner: every member, the one who made the event included, sees
    its private events as blocks."""
    users, clients, app = people
    from mailr.db import sessionmaker

    name = f"Home {uuid.uuid4().hex[:6]}"
    async with sessionmaker()() as db:
        for short in ("alice", "bob"):
            u = await db.get(type(users[short]), users[short].id)
            u.assigned_groups = [name]
        await db.commit()
    r = await clients["admin"].post(f"{API}/admin/calendars/groups", json={"group": name, "name": "Family"})
    assert r.status_code == 200, r.text
    gid = r.json()["id"]
    try:
        cal_a = _named(await _sync(users["alice"]), "Family")
        assert cal_a is not None, "the group calendar did not reach Alice"
        d = _day(11)
        r = await clients["alice"].post(f"{API}/calendar/events", json={
            "summary": "Oncology appointment", "start": d.isoformat(), "end": (d + timedelta(hours=1)).isoformat(),
            "calendar": cal_a["url"], "class": "PRIVATE", "location": "Clinic 4"})
        assert r.status_code == 200, r.text
        rng = {"from": d.date().isoformat(), "to": (d + timedelta(days=1)).date().isoformat()}
        await _sync(users["bob"])
        for who in ("alice", "bob"):
            r = await clients[who].get(f"{API}/calendar/agenda", params=rng)
            assert _clean(r.text) == [], who
            assert any(e["private_busy"] for e in r.json()["events"]), who
        # The nightly export of group calendars keeps the event itself: the members' mirrors hold
        # only the block, so that calendar is read from the store.
        from mailr.calendar import backup

        manifest, files = await backup.collect_groups()
        entry = next(c for c in manifest["collections"] if c.get("group_calendar_id") == gid)
        assert entry["source"] == "store"
        assert "Oncology appointment" in files[entry["file"]] and "Clinic 4" in files[entry["file"]]
    finally:
        await clients["admin"].delete(f"{API}/admin/calendars/groups/{gid}", params={"confirm": "Family"})


async def test_assistant_calendar_tools_see_only_the_block(people):
    users, clients, app = people
    work, bob_work, d = await _shared_work(users, clients, "view")
    from mailr.agent.tools import ToolCtx, run_tool
    from mailr.core.auth import ALL_SCOPES, Principal
    from mailr.db import sessionmaker
    from mailr.models import User

    seen = []
    async with sessionmaker()() as db:
        u = await db.get(User, users["bob"].id)
        p = Principal(user=u, scopes=set(ALL_SCOPES) - {"admin"})
        ctx = ToolCtx(db=db, p=p, assistant=True, chat_session_id="s-priv", ui={}, untrusted=False,
                      chat_context=None)
        ctx.local_model = False
        for name, args in (("list_calendar", {"from": d.date().isoformat(),
                                              "to": (d + timedelta(days=1)).date().isoformat()}),
                           ("search_events", {"text": "Oncology", "from": d.date().isoformat(),
                                              "to": (d + timedelta(days=1)).date().isoformat()}),
                           ("search_calendar", {"q": "Clinic"}),
                           ("search_calendar", {"q": "Private event"})):
            try:
                res = await run_tool(ctx, name, args)
                seen.append((name, str(res.data)))
            except Exception as e:  # noqa: BLE001  a tool missing under this name is not the point
                seen.append((name, f"error {e}"))
    print(seen)
    assert all(_clean(text) == [] for _, text in seen)
    assert any("Private event" in text for _, text in seen)


async def test_a_mirror_synced_before_the_rule_is_redacted_on_the_next_sync(people):
    """Rows mirrored before this rule (full copies) become blocks: the migration clears their
    ETags and the collection's sync token, and the next sync writes them again."""
    users, clients, app = people
    work, bob_work, d = await _shared_work(users, clients, "view")
    from sqlalchemy import select, update

    from mailr.db import sessionmaker
    from mailr.models import CalCollection, CalObject

    full = None
    async with sessionmaker()() as db:
        obj = (await db.execute(select(CalObject).where(CalObject.user_id == users["alice"].id,
                                                         CalObject.summary == "Oncology appointment"))).scalar_one()
        full = obj.ics
        await db.execute(update(CalObject).where(CalObject.user_id == users["bob"].id, CalObject.uid == obj.uid)
                         .values(ics=full, summary="Oncology appointment", location="Clinic 4", class_="PRIVATE"))
        await db.commit()
    async with sessionmaker()() as db:
        from mailr.calendar import private_events

        await private_events.resync_mirrored(db)
        await db.commit()
        coll = (await db.execute(select(CalCollection).where(CalCollection.user_id == users["bob"].id,
                                                             CalCollection.href == bob_work["url"]))).scalar_one()
        assert coll.sync_token is None
    await _sync(users["bob"])
    rows = await _mirror_rows(users["bob"].id, obj.uid)
    assert rows and all(_clean(o.ics + o.summary + o.location) == [] for o in rows)
