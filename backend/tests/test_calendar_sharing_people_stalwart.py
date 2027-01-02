# ACT-SURFACES: api
"""Calendar sharing with people, against the dev Stalwart (beside tests/test_calendar_sharing_stalwart.py):
what share answers tell about who is on the server, re-sharing after a downgrade, disabled sharees
and group changes, and DAV access with an app password."""

from __future__ import annotations

import os
import re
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
PROPFIND = b'<?xml version="1.0"?><d:propfind xmlns:d="DAV:"><d:prop><d:current-user-principal/></d:prop></d:propfind>'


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
    group = f"Home {uuid.uuid4().hex[:6]}"
    async with sessionmaker()() as db:
        await builtin.set_instance_enabled(db, True, "everyone")
        await sharing.set_policy(db, "anyone")
        await db.commit()
    users = {}
    async with sessionmaker()() as db:
        for short, role in (("admin", "admin"), ("alice", "user"), ("bob", "user"), ("carol", "user"),
                            ("dave", "user")):
            users[short] = await create_user(db, f"{short}-{uuid.uuid4().hex[:6]}@example.com", short.title(),
                                             password=PW, role=role)
        for short in ("alice", "bob"):
            u = await db.get(type(users[short]), users[short].id)
            u.assigned_groups = [group]
        await db.commit()
    clients = {k: await _login(app, u.email) for k, u in users.items()}
    yield users, clients, app, group
    for c in clients.values():
        await c.aclose()
    async with sessionmaker()() as db:
        await sharing.set_policy(db, "anyone")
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


async def _work(users, clients) -> dict:
    for u in users.values():
        await _sync(u)
    r = await clients["alice"].post(f"{API}/calendar/collections", json={"name": "Work", "kind": "events"})
    assert r.status_code == 200, r.text
    return _named(await _sync(users["alice"]), "Work")


def _day(n: int = 10) -> datetime:
    return (datetime.now(UTC) + timedelta(days=n)).replace(hour=15, minute=0, second=0, microsecond=0)


# ---------------------------------------------------------------- who is on the server


async def test_share_by_id_does_not_reveal_who_is_on_the_server(people):
    """As in notes (notes/sharing._visible): under "groups", PUT …/shares/<id> for someone outside
    the sharer's groups, for an id nobody has and for someone without a Mailr calendar gives one
    and the same 404, with no name; so does stopping a share with someone not on the calendar.
    Someone already on the calendar is still named."""
    from conftest import make_db_user

    users, clients, app, group = people
    work = await _work(users, clients)
    cid = work["calendar_id"]
    no_calendar = await make_db_user(name="Nocal")
    r = await clients["admin"].put(f"{API}/admin/calendars", json={"builtin": True, "sharing": "groups"})
    assert r.status_code == 200
    try:
        base = f"{API}/calendar/collections/{cid}/shares"
        answers = {
            "outside": await clients["alice"].put(f"{base}/{users['carol'].id}", json={"level": "view"}),
            "nobody": await clients["alice"].put(f"{base}/99999999", json={"level": "view"}),
            "no calendar": await clients["alice"].put(f"{base}/{no_calendar.id}", json={"level": "view"}),
            "stop, not on it": await clients["alice"].delete(f"{base}/{users['carol'].id}"),
            "stop, nobody": await clients["alice"].delete(f"{base}/99999999"),
        }
        seen = {k: (r.status_code, r.json()) for k, r in answers.items()}
        assert len({repr(v) for v in seen.values()}) == 1, seen
        assert seen["outside"][0] == 404 and seen["outside"][1]["code"] == "sharing.no_such_person"
        assert not any(n in r.text for r in answers.values() for n in ("Carol", "Nocal"))
        # A group-mate shares as before; someone on the calendar who left the groups is named.
        assert (await clients["alice"].put(f"{base}/{users['bob'].id}", json={"level": "view"})).status_code == 200
        r = await clients["admin"].put(f"{API}/admin/users/{users['bob'].id}/groups", json={"groups": []})
        assert r.status_code == 200
        r = await clients["alice"].put(f"{base}/{users['bob'].id}", json={"level": "edit"})
        assert r.status_code == 403 and "Bob" in r.text
        assert (await clients["alice"].delete(f"{base}/{users['bob'].id}")).status_code == 200
        # Bob, with nothing to share, cannot probe either: the owner's refusal comes first.
        r = await clients["bob"].put(f"{API}/calendar/collections/{cid}/shares/{users['carol'].id}",
                                     json={"level": "view"})
        assert r.status_code == 404 and "Carol" not in r.text
    finally:
        await clients["admin"].put(f"{API}/admin/calendars", json={"builtin": True, "sharing": "anyone"})


async def test_anyone_policy_dialog_lists_the_whole_directory(people):
    """Under "anyone" the calendar dialog lists every user with a calendar as a candidate."""
    users, clients, app, group = people
    work = await _work(users, clients)
    got = (await clients["alice"].get(f"{API}/calendar/collections/{work['calendar_id']}/shares")).json()
    ids = {c["id"] for c in got["candidates"]}
    assert users["carol"].id in ids and users["dave"].id in ids


# ---------------------------------------------------------------- re-sharing after a downgrade


async def test_reshared_person_after_the_resharer_is_downgraded(people):
    """Carol (share) adds Dave; Alice then lowers Carol to view. Recorded: Dave keeps his grant
    (it is Alice's ACL); the dialog should still show him to Alice."""
    users, clients, app, group = people
    work = await _work(users, clients)
    cid = work["calendar_id"]
    await clients["alice"].put(f"{API}/calendar/collections/{cid}/shares/{users['carol'].id}", json={"level": "share"})
    w_c = _named(await _sync(users["carol"]), "Work")
    r = await clients["carol"].put(f"{API}/calendar/collections/{w_c['calendar_id']}/shares/{users['dave'].id}",
                                   json={"level": "edit"})
    assert r.status_code == 200, r.text
    await clients["alice"].put(f"{API}/calendar/collections/{cid}/shares/{users['carol'].id}", json={"level": "view"})
    got = (await clients["alice"].get(f"{API}/calendar/collections/{cid}/shares")).json()
    assert {p["id"]: p["level"] for p in got["people"]} == {users["carol"].id: "view", users["dave"].id: "edit"}
    # Carol can no longer manage people.
    r = await clients["carol"].delete(f"{API}/calendar/collections/{w_c['calendar_id']}/shares/{users['dave'].id}")
    assert r.status_code == 403


# ---------------------------------------------------------------- disabled, group change


async def test_disabled_sharee_and_group_change(people):
    users, clients, app, group = people
    work = await _work(users, clients)
    cid = work["calendar_id"]
    r = await clients["admin"].put(f"{API}/admin/calendars", json={"builtin": True, "sharing": "groups"})
    assert r.status_code == 200
    try:
        r = await clients["alice"].put(f"{API}/calendar/collections/{cid}/shares/{users['bob'].id}",
                                       json={"level": "edit"})
        assert r.status_code == 200, r.text
        # Bob leaves the group: the share stays (documented), marked outside the policy.
        r = await clients["admin"].put(f"{API}/admin/users/{users['bob'].id}/groups", json={"groups": []})
        assert r.status_code == 200
        got = (await clients["alice"].get(f"{API}/calendar/collections/{cid}/shares")).json()
        bob = next(p for p in got["people"] if p["id"] == users["bob"].id)
        assert bob["outside_policy"] is True
        assert _named(await _sync(users["bob"]), "Work") is not None
        # Disabled: listed as disabled; re-enabled: the share works again.
        assert (await clients["admin"].patch(f"{API}/admin/users/{users['bob'].id}",
                                              json={"disabled": True})).status_code == 200
        got = (await clients["alice"].get(f"{API}/calendar/collections/{cid}/shares")).json()
        assert next(p for p in got["people"] if p["id"] == users["bob"].id)["disabled"] is True
        assert (await clients["admin"].patch(f"{API}/admin/users/{users['bob'].id}",
                                              json={"disabled": False})).status_code == 200
        bob_c = await _login(app, users["bob"].email)
        w_b = _named(await _sync(users["bob"]), "Work")
        assert w_b is not None and w_b["read_only"] is False
        await bob_c.aclose()
    finally:
        await clients["admin"].put(f"{API}/admin/calendars", json={"builtin": True, "sharing": "anyone"})


# ---------------------------------------------------------------- DAV and read-only


def _event(uid: str) -> str:
    return ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//audit//EN\r\nBEGIN:VEVENT\r\n"
            f"UID:{uid}\r\nDTSTAMP:20261008T120000Z\r\nDTSTART:20270112T140000Z\r\nDTEND:20270112T150000Z\r\n"
            "SUMMARY:From a phone\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")


async def _switch(on: bool) -> None:
    from mailr.db import sessionmaker

    async with sessionmaker()() as db:
        if on:
            await builtin.set_instance_enabled(db, True)
            await phones.set_instance(db, None, PUBLIC)
        await phones.set_instance(db, on, None)
        await db.commit()
    await phones.apply_store_settings()


async def test_dav_app_password_respects_view_share_and_unshare(people):
    """Bob's phone (an app password) may read Alice's calendar shared at view, may not write it,
    and loses it once Alice stops sharing."""
    users, clients, app, group = people
    work = await _work(users, clients)
    cid = work["calendar_id"]
    await _switch(True)
    try:
        r = await clients["alice"].put(f"{API}/calendar/collections/{cid}/shares/{users['bob'].id}",
                                       json={"level": "view"})
        assert r.status_code == 200
        await _sync(users["bob"])
        r = await clients["bob"].post(f"{API}/me/dav/app-passwords", json={"name": "audit phone"})
        assert r.status_code == 200, r.text
        auth = (users["bob"].email, r.json()["password"])
        from mailr.db import sessionmaker

        async with sessionmaker()() as db:
            a_login = await groups.user_login(db, users["alice"])
        path = groups.path_of(work["url"]) if work.get("url") else None
        assert path and a_login.replace("@", "%40") in path.lower(), (path, a_login)
        async with httpx.AsyncClient(base_url=URL, auth=auth) as h:
            r = await h.request("PROPFIND", path, headers={"Depth": "0"}, content=PROPFIND)
            print("bob PROPFIND alice Work:", r.status_code)
            assert r.status_code == 207
            uid = uuid.uuid4().hex
            r = await h.put(path + f"{uid}.ics", content=_event(uid), headers={"Content-Type": "text/calendar",
                                                                              "If-None-Match": "*"})
            print("bob PUT into view-shared:", r.status_code)
            assert r.status_code == 403
        r = await clients["alice"].delete(f"{API}/calendar/collections/{cid}/shares/{users['bob'].id}")
        assert r.status_code == 200
        async with httpx.AsyncClient(base_url=URL, auth=auth) as h:
            r = await h.request("PROPFIND", path, headers={"Depth": "1"}, content=PROPFIND)
            print("bob PROPFIND after unshare:", r.status_code)
            assert r.status_code in (403, 404)
        _ = re
    finally:
        await _switch(False)
