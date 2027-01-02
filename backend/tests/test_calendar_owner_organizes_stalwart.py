# ACT-SURFACES: api
"""The owner organizes on a calendar shared at Edit, end to end against a real Stalwart.

The module runs against the suite's own store server, the dev Stalwart of
deploy/dev/docker-compose.yml, unless MAILR_TEST_STALWART_URL and MAILR_TEST_STALWART_ADMIN name
another throwaway Stalwart (tests/dev_services.py). It is never pointed at production.
MAILR_TEST_WITHOUT_STALWART_DAV=1 skips it. Nothing is sent: the outbox rows are only built.

Covered (decision 2027-01-01 "calendar owner organizes", calendar/organizer.py "Acting for the
owner"): Carol, at Edit on Alice's calendar, makes an event with guests there: ORGANIZER is Alice
with SENT-BY Carol, the invitation is queued from Carol's account and names Alice; both count as
its organizer. Carol's change and cancel go out the same way; Alice's change goes out from Alice
without SENT-BY; a guest's reply to Alice updates Alice's calendar. A group calendar keeps the
member who writes as the organizer. Actions: event.invite, event.reschedule, event.cancel.
"""

from __future__ import annotations

import os
import uuid
from datetime import timedelta

import pytest
import pytest_asyncio
from dev_services import stalwart_dav_skip_reason
from helpers.calendar_organizer import _cal_part, _ingest, _itip, _itip_mail, _mime, _outbox, _start
from httpx import ASGITransport, AsyncClient
from icalendar import Calendar
from sqlalchemy import select

from mailr.calendar import builtin, sharing
from mailr.db import sessionmaker
from mailr.models import CalObject, Connector, Identity

URL = os.environ.get("MAILR_TEST_STALWART_URL", "").rstrip("/")
ADMIN = os.environ.get("MAILR_TEST_STALWART_ADMIN", "")
pytestmark = [
    pytest.mark.skipif(not (URL and ":" in ADMIN), reason=stalwart_dav_skip_reason()),
    pytest.mark.serial,  # points the process's store settings at another server
]
API = "/api/v1"
PW = "test-password-123"
DANA, EVAN = "dana@guest.example", "evan@guest.example"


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
    """Alice and Carol, each with a sending identity (their own address)."""
    from mailr.core.users import bootstrap, create_user, delete_store_account
    from mailr.main import create_app

    await bootstrap()
    app = create_app()
    async with sessionmaker()() as db:
        await builtin.set_instance_enabled(db, True, "everyone")
        await sharing.set_policy(db, "anyone")
        await db.commit()
    users = {}
    async with sessionmaker()() as db:
        for short in ("alice", "carol"):
            u = await create_user(db, f"{short}-{uuid.uuid4().hex[:6]}@example.com", short.title(), password=PW)
            users[short] = u
            c = Connector(user_id=u.id, kind="imap", name="out", mode="mirror", enabled=False, status="paused",
                          config={})
            db.add(c)
            await db.flush()
            db.add(Identity(user_id=u.id, connector_id=c.id, email=u.email, name=short.title(), is_default=True,
                            receives=[]))
        await db.commit()
    clients = {k: await _login(app, u.email) for k, u in users.items()}
    yield users, clients
    for c in clients.values():
        await c.aclose()
    async with sessionmaker()() as db:
        await builtin.set_instance_enabled(db, False, "everyone")
        await db.commit()
    for u in users.values():
        try:
            await delete_store_account(u)
        except Exception:  # noqa: BLE001  deleted by the test
            pass


async def _sync(user) -> list[dict]:
    from mailr.calendar import client as cal
    from mailr.calendar import sync

    async with sessionmaker()() as db:
        conn = await builtin.find(db, user.id)
    res = await sync.sync_connector(conn.id)
    assert res.error is None, res.error
    async with sessionmaker()() as db:
        return await cal.collections(db, user.id)


def _named(cals: list[dict], name: str) -> dict:
    found = next((c for c in cals if c.get("name") == name), None)
    assert found is not None, [c.get("name") for c in cals]
    return found


async def _copy(user, uid: str) -> CalObject:
    async with sessionmaker()() as db:
        return (await db.execute(select(CalObject).where(CalObject.user_id == user.id, CalObject.uid == uid,
                                                         CalObject.deleted_at.is_(None)))).scalar_one()


def _organizer(ics: str):
    comp = next(iter(Calendar.from_ical(ics).walk("VEVENT")))
    org = comp.get("organizer")
    return str(org).lower().removeprefix("mailto:"), str(org.params.get("SENT-BY") or "").lower()


async def _shared_work(users, clients) -> tuple[dict, dict]:
    """Alice's "Work", shared with Carol at Edit: (Alice's entry, Carol's entry)."""
    for u in users.values():
        await _sync(u)
    r = await clients["alice"].post(f"{API}/calendar/collections", json={"name": "Work", "kind": "events"})
    assert r.status_code == 200, r.text
    work = _named(await _sync(users["alice"]), "Work")
    r = await clients["alice"].put(f"{API}/calendar/collections/{work['calendar_id']}/shares/{users['carol'].id}",
                                   json={"level": "edit"})
    assert r.status_code == 200, r.text
    w_c = _named(await _sync(users["carol"]), "Work")
    assert w_c["read_only"] is False and w_c["shared"]["level"] == "edit"
    return work, w_c


async def test_the_owner_organizes_what_an_editor_schedules(people):
    """ACT event.invite, ACT event.reschedule, ACT event.cancel: Carol (Edit) invites on Alice's
    calendar as Alice's SENT-BY; Carol's and Alice's changes, a reply to Alice, and the cancels."""
    users, clients = people
    alice_u, carol_u = users["alice"], users["carol"]
    alice, carol = clients["alice"], clients["carol"]
    a_mail, c_mail = alice_u.email.lower(), carol_u.email.lower()
    _, w_c = await _shared_work(users, clients)

    # Carol creates: Alice organizes, Carol sends.
    start = _start()
    r = await carol.post(f"{API}/calendar/events", json={
        "summary": "Budget review", "start": start.isoformat(), "end": (start + timedelta(hours=1)).isoformat(),
        "calendar": w_c["url"], "attendees": [{"email": DANA, "name": "Dana"}, EVAN]})
    assert r.status_code == 200, r.text
    ev = r.json()
    uid = ev["uid"]
    assert ev["invites"]["recipients"] == [DANA, EVAN]
    obj = await _copy(carol_u, uid)
    assert _organizer(obj.ics) == (a_mail, f"mailto:{c_mail}")
    assert obj.is_organizer  # Carol acts for the owner
    [ob] = await _outbox(carol_u)
    assert await _outbox(alice_u) == []
    assert sorted(ob.recipients) == [DANA, EVAN]
    msg = await _mime(carol_u, ob)
    assert c_mail in msg["From"].lower()
    method, ics = _cal_part(msg)
    assert method == "REQUEST" and _organizer(ics) == (a_mail, f"mailto:{c_mail}")
    assert ob.payload["text"].startswith("Alice (sent by Carol) invited you")
    got = (await carol.get(f"{API}/calendar/events/{uid}")).json()
    assert got["is_organizer"] is True and got["organizer"].lower() == a_mail
    # Alice's copy: she organizes it, and is a guest who accepted.
    await _sync(alice_u)
    a_obj = await _copy(alice_u, uid)
    assert a_obj.is_organizer and _organizer(a_obj.ics)[0] == a_mail
    assert {a["email"]: a["partstat"] for a in a_obj.attendees}[a_mail] == "ACCEPTED"
    assert (await alice.get(f"{API}/calendar/events/{uid}")).json()["is_organizer"] is True

    # Dana accepts, to the organizer (Alice): Alice's calendar has the answer; Carol sees it too.
    reply = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:x\r\nMETHOD:REPLY\r\nBEGIN:VEVENT\r\n"
             f"UID:{uid}\r\nDTSTAMP:20261001T120000Z\r\nSEQUENCE:{a_obj.sequence or 0}\r\n"
             f"ORGANIZER:mailto:{a_mail}\r\nATTENDEE;PARTSTAT=ACCEPTED;CN=Dana:mailto:{DANA}\r\n"
             "END:VEVENT\r\nEND:VCALENDAR\r\n")
    mid = await _ingest(alice_u, _itip_mail(reply, f"Dana <{DANA}>", a_mail))
    assert (await _itip(alice_u, mid))["applied"]
    assert {a["email"]: a["partstat"] for a in (await _copy(alice_u, uid)).attendees}[DANA] == "ACCEPTED"
    await _sync(carol_u)
    assert {a["email"]: a["partstat"] for a in (await _copy(carol_u, uid)).attendees}[DANA] == "ACCEPTED"

    # Carol moves it: an update from Carol, still for Alice.
    later = start + timedelta(hours=2)
    r = await carol.patch(f"{API}/calendar/events/{uid}", json={"start": later.isoformat(),
                                                                "end": (later + timedelta(hours=1)).isoformat()})
    assert r.status_code == 200, r.text
    ob = (await _outbox(carol_u))[-1]
    assert ob.payload["subject"] == "Updated invitation: Budget review"
    assert _organizer(_cal_part(await _mime(carol_u, ob))[1]) == (a_mail, f"mailto:{c_mail}")

    # Alice moves it back: her own update, without SENT-BY, in her calendar and her mail.
    await _sync(alice_u)
    r = await alice.patch(f"{API}/calendar/events/{uid}", json={"start": start.isoformat(),
                                                                "end": (start + timedelta(hours=1)).isoformat()})
    assert r.status_code == 200, r.text
    [a_ob] = await _outbox(alice_u)
    assert a_ob.payload["subject"] == "Updated invitation: Budget review"
    assert a_ob.payload["text"].startswith("Alice updated")
    assert _organizer(_cal_part(await _mime(alice_u, a_ob))[1]) == (a_mail, "")
    assert _organizer((await _copy(alice_u, uid)).ics) == (a_mail, "")

    # Carol cancels: a CANCEL from Carol for Alice.
    await _sync(carol_u)
    n = len(await _outbox(carol_u))
    r = await carol.post(f"{API}/calendar/events/{uid}/cancel", json={})
    assert r.status_code == 200, r.text
    [cancel] = (await _outbox(carol_u))[n:]
    method, ics = _cal_part(await _mime(carol_u, cancel))
    assert method == "CANCEL" and _organizer(ics) == (a_mail, f"mailto:{c_mail}")
    assert sorted(cancel.recipients) == [DANA, EVAN]

    # A second event, cancelled by Alice by deleting it: a CANCEL from Alice.
    r = await carol.post(f"{API}/calendar/events", json={
        "summary": "Planning", "start": start.isoformat(), "end": (start + timedelta(hours=1)).isoformat(),
        "calendar": w_c["url"], "attendees": [DANA]})
    assert r.status_code == 200, r.text
    uid2 = r.json()["uid"]
    await _sync(alice_u)
    r = await alice.delete(f"{API}/calendar/events/{uid2}")
    assert r.status_code == 200, r.text
    cancel = (await _outbox(alice_u))[-1]
    method, ics = _cal_part(await _mime(alice_u, cancel))
    assert method == "CANCEL" and cancel.recipients == [DANA] and _organizer(ics) == (a_mail, "")


async def test_own_and_group_calendars_keep_the_writer_as_organizer(people):
    """Carol's own calendar and a group calendar (no owner person): Carol organizes, no SENT-BY,
    and the mail is hers alone."""
    from mailr.calendar import groups

    users, clients = people
    carol_u = users["carol"]
    group = f"crew-{uuid.uuid4().hex[:6]}"
    async with sessionmaker()() as db:
        for u in users.values():
            row = await db.get(type(u), u.id)
            row.assigned_groups = [group]
        gc = await groups.create(db, group, "Crew rota", "#2E7D32", "write")
        await db.commit()
    try:
        for u in users.values():
            await _sync(u)
        rota = _named(await _sync(carol_u), "Crew rota")
        start = _start()
        for cal in (None, rota["url"]):
            r = await clients["carol"].post(f"{API}/calendar/events", json={
                "summary": "Shift", "start": start.isoformat(), "end": (start + timedelta(hours=1)).isoformat(),
                "attendees": [DANA], **({"calendar": cal} if cal else {})})
            assert r.status_code == 200, r.text
            obj = await _copy(carol_u, r.json()["uid"])
            assert _organizer(obj.ics) == (carol_u.email.lower(), "") and obj.is_organizer
            ob = (await _outbox(carol_u))[-1]
            assert ob.payload["text"].startswith("Carol invited you")
        assert await _outbox(users["alice"]) == []
    finally:
        async with sessionmaker()() as db:
            await groups.delete(db, await db.get(groups.GroupCalendar, gc.id))
            await db.commit()
