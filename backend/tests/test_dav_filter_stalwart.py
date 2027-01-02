# ACT-SURFACES: api
"""The DAV filter (calendar/dav_filter.py) against the dev Stalwart: what a phone with an app
password reads and writes on someone else's calendar.

The owner's decision (1 Jan 2027, "Gateway rewrites them"): a private event on a shared or group
calendar reaches a sharee's phone only as a busy block labelled "Private event" in the sharee's
language, and the sharee's phone cannot change, move or delete it. The owner's phone is unchanged.

The filter runs in-process (ASGI) in front of the dev Stalwart. tests/test_phone_access_stalwart.py
runs the documented gateway (nginx, docker) in front of it.
"""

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

from mailr.calendar import builtin, dav_filter, groups, phones, sharing

URL = os.environ.get("MAILR_TEST_STALWART_URL", "").rstrip("/")
ADMIN = os.environ.get("MAILR_TEST_STALWART_ADMIN", "")
pytestmark = [
    pytest.mark.skipif(not (URL and ":" in ADMIN), reason=stalwart_dav_skip_reason()),
    pytest.mark.serial,  # points the process's store settings at another server
]
API = "/api/v1"
PW = "test-password-123"
PUBLIC = "https://dav.example.com"
SECRETS = ("Oncology appointment", "Clinic 4", "Bring the scans", "Secret series", "Secret moved")
NS = 'xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"'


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


async def _switch(on: bool) -> None:
    from mailr.db import sessionmaker

    async with sessionmaker()() as db:
        if on:
            await builtin.set_instance_enabled(db, True)
            await phones.set_instance(db, None, PUBLIC)
        await phones.set_instance(db, on, None)
        await db.commit()
    await phones.apply_store_settings()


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
    await _switch(True)
    users = {}
    async with sessionmaker()() as db:
        for short, role in (("admin", "admin"), ("alice", "user"), ("bob", "user")):
            users[short] = await create_user(db, f"{short}-{uuid.uuid4().hex[:6]}@example.com", short.title(),
                                             password=PW, role=role)
        await db.commit()
    clients = {k: await _login(app, u.email) for k, u in users.items()}
    phone = {}
    for short in ("alice", "bob"):
        r = await clients[short].post(f"{API}/me/dav/app-passwords", json={"name": "Test phone"})
        assert r.status_code == 200, r.text
        phone[short] = (users[short].email, r.json()["password"])
    yield users, clients, phone
    for c in clients.values():
        await c.aclose()
    await _switch(False)
    async with sessionmaker()() as db:
        for key in (phones.SETTING, phones.URL_SETTING):
            from mailr.models import InstanceSetting

            row = await db.get(InstanceSetting, key)
            if row is not None:
                await db.delete(row)
        await builtin.set_instance_enabled(db, False, "everyone")
        await db.commit()
    await phones.apply_store_settings()
    for u in users.values():
        try:
            await delete_store_account(u)
        except Exception:  # noqa: BLE001  cleanup of a throwaway account
            pass


def _phone(auth) -> AsyncClient:
    """A phone that reaches Stalwart through the filter."""
    return AsyncClient(transport=ASGITransport(app=dav_filter.create_app(URL)), base_url="http://dav.test", auth=auth)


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


def _ics(uid: str, body: str) -> str:
    return f"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//mailr test//EN\r\n{body}END:VCALENDAR\r\n".replace("{uid}", uid)


def _z(d: datetime) -> str:
    return d.strftime("%Y%m%dT%H%M%SZ")


async def _shared(users, clients, phone, level: str = "edit") -> dict:
    """Alice's "Work" calendar shared with Bob at `level`: a private event made in mailr (place,
    description, reminder), a public event, and a private daily series whose moved second occurrence
    has no CLASS of its own, put by Alice's phone."""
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
    private_uid = r.json()["uid"]
    r = await clients["alice"].post(f"{API}/calendar/events", json={
        "summary": "Team lunch", "start": (d + timedelta(hours=3)).isoformat(),
        "end": (d + timedelta(hours=4)).isoformat(), "calendar": work["url"]})
    assert r.status_code == 200, r.text
    path = groups.path_of(work["url"])
    s = d + timedelta(days=1)
    series = _ics("series-" + uuid.uuid4().hex[:8], (
        "BEGIN:VEVENT\r\nUID:{uid}\r\nDTSTAMP:20270101T000000Z\r\n"
        f"DTSTART:{_z(s)}\r\nDTEND:{_z(s + timedelta(hours=1))}\r\nRRULE:FREQ=DAILY;COUNT=3\r\n"
        "SUMMARY:Secret series\r\nCLASS:PRIVATE\r\nLOCATION:Clinic 4\r\nEND:VEVENT\r\n"
        "BEGIN:VEVENT\r\nUID:{uid}\r\nDTSTAMP:20270101T000000Z\r\n"
        f"RECURRENCE-ID:{_z(s + timedelta(days=1))}\r\nDTSTART:{_z(s + timedelta(days=1, hours=2))}\r\n"
        f"DTEND:{_z(s + timedelta(days=1, hours=3))}\r\nSUMMARY:Secret moved\r\nEND:VEVENT\r\n"))
    async with _phone(phone["alice"]) as h:
        r = await h.put(path + "series.ics", content=series, headers={"Content-Type": "text/calendar"})
        assert r.status_code == 201, r.text
    r = await clients["alice"].put(f"{API}/calendar/collections/{work['calendar_id']}/shares/{users['bob'].id}",
                                   json={"level": level})
    assert r.status_code == 200, r.text
    assert _named(await _sync(users["bob"]), "Work") is not None
    return {"path": path, "day": d, "moved": s + timedelta(days=1, hours=2), "private_uid": private_uid}


def _secrets(text: str) -> list[str]:
    return [s for s in SECRETS if s in text]


def _query(prop: str = "<d:getetag/><c:calendar-data/>", inner: str = "") -> bytes:
    return (f'<?xml version="1.0"?><c:calendar-query {NS}><d:prop>{prop}</d:prop><c:filter>'
            f'<c:comp-filter name="VCALENDAR"><c:comp-filter name="VEVENT">{inner}</c:comp-filter></c:comp-filter>'
            '</c:filter></c:calendar-query>').encode()


def _hrefs(text: str) -> list[str]:
    return re.findall(r"<(?:\w+:)?href>([^<]+\.ics)</(?:\w+:)?href>", text)


async def _report(h: AsyncClient, path: str, body: bytes, depth: str = "1") -> httpx.Response:
    r = await h.request("REPORT", path, headers={"Depth": depth, "Content-Type": "application/xml"}, content=body)
    assert r.status_code == 207, r.text
    return r


async def test_a_sharees_phone_reads_private_events_as_blocks(people):
    """calendar-query, calendar-multiget (also for part of the data), GET, sync-collection,
    PROPFIND and an expanded query: every private event, and the moved occurrence of a private
    series, is a block labelled in the reader's language; the public event is whole; the ETag
    is the owner's."""
    users, clients, phone = people
    from mailr.db import sessionmaker
    from mailr.models import User

    async with sessionmaker()() as db:
        bob = await db.get(User, users["bob"].id)
        bob.settings = {**(bob.settings or {}), "language": "de"}
        await db.commit()
    cal = await _shared(users, clients, phone)
    path = cal["path"]
    async with _phone(phone["bob"]) as h:
        r = await _report(h, path, _query())
        assert _secrets(r.text) == [], r.text
        assert "Team lunch" in r.text
        assert r.text.count("SUMMARY:Privater Termin") == 3  # the event, the series and its override
        assert "X-MAILR-PRIVATE:TRUE" in r.text and "RRULE:FREQ=DAILY;COUNT=3" in r.text
        assert cal["private_uid"] in r.text
        assert r.headers["cache-control"] == "private"
        hrefs = _hrefs(r.text)
        assert len(hrefs) == 3
        private_href = next(x for x in hrefs if cal["private_uid"] in _resource(r.text, x))
        assert "VALARM" not in _resource(r.text, private_href)
        # Part of the data: Stalwart would leave out CLASS; the filter asks for all of it.
        body = (f'<?xml version="1.0"?><c:calendar-multiget {NS}><d:prop><d:getetag/><c:calendar-data>'
                '<c:comp name="VCALENDAR"><c:comp name="VEVENT"><c:prop name="SUMMARY"/><c:prop name="UID"/>'
                '</c:comp></c:comp></c:calendar-data></d:prop>'
                + "".join(f"<d:href>{x}</d:href>" for x in hrefs) + "</c:calendar-multiget>").encode()
        r = await _report(h, path, body)
        assert _secrets(r.text) == [] and r.text.count("Privater Termin") == 3, r.text
        r = await h.get(private_href)
        assert r.status_code == 200 and _secrets(r.text) == [] and "SUMMARY:Privater Termin" in r.text
        sharee_etag = r.headers["etag"]
        r = await _report(h, path, (f'<?xml version="1.0"?><d:sync-collection {NS}><d:sync-token/>'
                                    '<d:sync-level>1</d:sync-level><d:prop><d:getetag/><c:calendar-data/></d:prop>'
                                    '</d:sync-collection>').encode(), depth="0")
        assert _secrets(r.text) == [] and "Team lunch" in r.text and "sync-token" in r.text
        r = await h.request("PROPFIND", path, headers={"Depth": "1"}, content=(
            f'<?xml version="1.0"?><d:propfind {NS}><d:prop><d:getetag/><c:calendar-data/></d:prop>'
            '</d:propfind>').encode())
        assert r.status_code == 207 and _secrets(r.text) == [], r.text
        # Expanded, over the moved occurrence only: no master in the answer, the stored series is private.
        m = cal["moved"]
        r = await _report(h, path, _query(
            f'<d:getetag/><c:calendar-data><c:expand start="{_z(m - timedelta(hours=1))}" '
            f'end="{_z(m + timedelta(hours=2))}"/></c:calendar-data>',
            f'<c:time-range start="{_z(m - timedelta(hours=1))}" end="{_z(m + timedelta(hours=2))}"/>'))
        assert _secrets(r.text) == [] and "Privater Termin" in r.text, r.text
    async with _phone(phone["alice"]) as h:
        r = await _report(h, path, _query())
        assert {"Oncology appointment", "Clinic 4", "Bring the scans", "Secret series", "Secret moved"} <= set(
            _secrets(r.text)), r.text
        assert "Privater Termin" not in r.text and "Private event" not in r.text
        r = await h.get(private_href)
        assert "Oncology appointment" in r.text and r.headers["etag"] == sharee_etag
        assert "cache-control" not in r.headers


async def test_a_filter_on_details_does_not_tell_which_private_events_match(people):
    """A calendar-query text match on SUMMARY finds the public event, never a private one; a
    time-range query still lists the private events."""
    users, clients, phone = people
    cal = await _shared(users, clients, phone, "view")
    path = cal["path"]
    match = '<c:prop-filter name="SUMMARY"><c:text-match collation="i;unicode-casemap">{}</c:text-match></c:prop-filter>'
    async with _phone(phone["bob"]) as h:
        r = await _report(h, path, _query("<d:getetag/>", match.format("Oncology")))
        assert _hrefs(r.text) == [] and "calendar-data" not in r.text, r.text
        r = await _report(h, path, _query("<d:getetag/>", match.format("Team lunch")))
        assert len(_hrefs(r.text)) == 1 and "calendar-data" not in r.text
        d = cal["day"]
        r = await _report(h, path, _query("<d:getetag/>", f'<c:time-range start="{_z(d - timedelta(hours=1))}" '
                                                          f'end="{_z(d + timedelta(hours=1))}"/>'))
        assert len(_hrefs(r.text)) == 1
    async with _phone(phone["alice"]) as h:
        r = await _report(h, path, _query("<d:getetag/>", match.format("Oncology")))
        assert len(_hrefs(r.text)) == 1


async def test_a_sharees_phone_cannot_change_a_private_event(people):
    """PUT, DELETE, MOVE and COPY of a private event (and of a private series) answer 403 to an
    Edit sharee's phone, in the reader's language; the public event can still be changed; the
    sharee's phone cannot delete or move the whole calendar; the owner's phone can delete it."""
    users, clients, phone = people
    cal = await _shared(users, clients, phone, "edit")
    path = cal["path"]
    async with _phone(phone["bob"]) as h:
        r = await _report(h, path, _query())
        hrefs = _hrefs(r.text)
        public = next(x for x in hrefs if "Team lunch" in _resource(r.text, x))
        private = [x for x in hrefs if x != public]
        home = "/dav/cal/" + users["bob"].email.replace("@", "%40") + "/default/"
        for href in private:
            r = await h.put(href, content=_ics("x", "BEGIN:VEVENT\r\nUID:x\r\nDTSTAMP:20270101T000000Z\r\n"
                                                    "DTSTART:20270111T150000Z\r\nSUMMARY:Empty\r\nEND:VEVENT\r\n"),
                            headers={"Content-Type": "text/calendar"})
            assert r.status_code == 403 and "private event" in r.text, r.text
            assert (await h.delete(href)).status_code == 403
            assert (await h.request("MOVE", href, headers={"Destination": home + "moved.ics"})).status_code == 403
            assert (await h.request("COPY", href, headers={"Destination": home + "copy.ics"})).status_code == 403
        # Over a private event from the sharee's own calendar: refused too.
        r = await h.put(home + "mine.ics", content=_ics("mine-1", "BEGIN:VEVENT\r\nUID:{uid}\r\nDTSTAMP:20270101T000000Z"
                                                                  "\r\nDTSTART:20270111T150000Z\r\nSUMMARY:Mine\r\n"
                                                                  "END:VEVENT\r\n"),
                        headers={"Content-Type": "text/calendar"})
        assert r.status_code == 201, r.text
        r = await h.request("MOVE", home + "mine.ics", headers={"Destination": private[0], "Overwrite": "T"})
        assert r.status_code == 403
        r = await h.get(public)
        new = r.text.replace("SUMMARY:Team lunch", "SUMMARY:Team lunch moved")
        r = await h.put(public, content=new, headers={"Content-Type": "text/calendar", "If-Match": r.headers["etag"]})
        assert r.status_code in (200, 204), r.text
        assert (await h.delete(path)).status_code == 403
        assert (await h.request("MOVE", path, headers={"Destination": home.rsplit("/", 2)[0] + "/work2/"})).status_code == 403
    async with _phone(phone["alice"]) as h:
        r = await _report(h, path, _query())
        assert "Oncology appointment" in r.text and "Secret series" in r.text and "Team lunch moved" in r.text
        target = next(x for x in _hrefs(r.text) if "Oncology appointment" in _resource(r.text, x))
        assert (await h.delete(target)).status_code == 204


def _resource(text: str, href: str) -> str:
    return text.split(href, 1)[1].split("response>", 1)[0]


async def test_a_group_calendar_shows_every_member_blocks(people):
    """A group calendar has no owner: the member whose phone made the private event reads it as a
    block too, as on the web."""
    users, clients, phone = people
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
        family = _named(await _sync(users["alice"]), "Family")
        path = groups.path_of(family["url"])
        uid = uuid.uuid4().hex
        async with _phone(phone["alice"]) as h:
            r = await h.put(path + f"{uid}.ics", headers={"Content-Type": "text/calendar"}, content=_ics(uid, (
                "BEGIN:VEVENT\r\nUID:{uid}\r\nDTSTAMP:20270101T000000Z\r\nDTSTART:20270111T150000Z\r\n"
                "DTEND:20270111T160000Z\r\nSUMMARY:Oncology appointment\r\nCLASS:PRIVATE\r\nEND:VEVENT\r\n")))
            assert r.status_code == 201, r.text
        for who in ("alice", "bob"):
            async with _phone(phone[who]) as h:
                r = await _report(h, path, _query())
                assert _secrets(r.text) == [] and "SUMMARY:Private event" in r.text, who
                r = await h.delete(path + f"{uid}.ics")
                assert r.status_code == 403, who
    finally:
        await clients["admin"].delete(f"{API}/admin/calendars/groups/{gid}", params={"confirm": "Family"})


async def test_free_busy_query_holds_no_details(people):
    """Stalwart refuses free-busy-query to an app password (no davCalFreeBusyQuery); whatever the
    answer, it holds no detail."""
    users, clients, phone = people
    cal = await _shared(users, clients, phone, "view")
    async with _phone(phone["bob"]) as h:
        r = await h.request("REPORT", cal["path"], headers={"Depth": "1"}, content=(
            b'<?xml version="1.0"?><c:free-busy-query xmlns:c="urn:ietf:params:xml:ns:caldav">'
            b'<c:time-range start="20200101T000000Z" end="20400101T000000Z"/></c:free-busy-query>'))
        assert r.status_code in (200, 403) and _secrets(r.text) == []


async def test_a_wrong_password_gets_the_servers_401(people):
    users, clients, phone = people
    async with _phone((users["bob"].email, "not-the-password")) as h:
        r = await h.request("PROPFIND", "/dav/cal/", headers={"Depth": "0"})
        assert r.status_code == 401
        assert r.headers.get("www-authenticate")
