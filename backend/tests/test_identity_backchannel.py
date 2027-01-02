"""Deprovisioning (site/docs/admin/sign-in.md#when-access-ends): the OIDC back-channel logout
(core/idp.verify_logout_token, backchannel_logout; POST /auth/oidc/backchannel-logout) with
tokens signed here, then with a real logout token from the dev Keycloak (tools/dev-idp), and the
directory check (core/ldap.sync) with a fake directory and against the dev lldap. The dev-IdP
tests skip when it is not running."""

import asyncio
import base64
import hashlib
import json
import re
import secrets
import socket
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit

import httpx
import pytest
from authlib.jose import JsonWebKey, jwt
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from mailr.core import ldap
from mailr.db import sessionmaker
from mailr.models import AuditLog, Session, User

pytestmark = pytest.mark.db_user
API = "/api/v1"
ISSUER = "https://id.backchannel.test"
CLIENT = "mailr-web-bc"
KEY = JsonWebKey.generate_key("RSA", 2048, is_private=True, options={"kid": "bc1"})
EVENT = {"http://schemas.openid.net/event/backchannel-logout": {}}


@pytest.fixture
def cfg(monkeypatch):
    from mailr.config import get_settings

    s = get_settings()

    def set_(**kw):
        for k, v in kw.items():
            monkeypatch.setattr(s, k, v)

    return set_


@pytest.fixture
def provider(monkeypatch, cfg):
    from mailr.api import native_auth

    cfg(oidc_issuer=ISSUER, oidc_client_id=CLIENT, oidc_native_client_id="")

    async def discovery():
        return {"issuer": ISSUER, "jwks_uri": f"{ISSUER}/jwks"}

    async def jwks(uri, refresh=False):
        return {"keys": [KEY.as_dict(is_private=False)]}

    monkeypatch.setattr(native_auth, "_discovery", discovery)
    monkeypatch.setattr(native_auth, "_jwks", jwks)


def _token(alg="RS256", key=KEY, **over):
    now = int(time.time())
    claims = {"iss": ISSUER, "aud": CLIENT, "iat": now, "exp": now + 120, "jti": uuid.uuid4().hex,
              "events": EVENT, **over}
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode({"alg": alg, "kid": "bc1"}, claims, key).decode()


async def _linked_with_sessions(*sids):
    from conftest import make_db_user

    u = await make_db_user()
    async with sessionmaker()() as db:
        row = await db.get(User, u.id)
        row.oidc_sub = f"sub-{uuid.uuid4().hex[:8]}"
        for sid in sids:
            db.add(Session(id=uuid.uuid4().hex, user_id=u.id, csrf="x", oidc_sid=sid, expires_at=_later()))
        await db.commit()
        return await db.get(User, u.id)


async def _sids(uid):
    async with sessionmaker()() as db:
        return sorted(s.oidc_sid or "-" for s in (await db.execute(select(Session).where(Session.user_id == uid)))
                      .scalars())


def _later():
    from datetime import UTC, datetime, timedelta

    return datetime.now(UTC) + timedelta(days=1)


async def _post(app, token):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        return await c.post(f"{API}/auth/oidc/backchannel-logout", content=urlencode({"logout_token": token}),
                            headers={"Content-Type": "application/x-www-form-urlencoded"})


async def test_a_logout_token_ends_the_session_it_names(app, provider):
    u = await _linked_with_sessions("sid-a", "sid-b", None)
    r = await _post(app, _token(sid="sid-a", sub=u.oidc_sub))
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert await _sids(u.id) == ["-", "sid-b"]
    async with sessionmaker()() as db:
        entry = (await db.execute(select(AuditLog).where(AuditLog.user_id == u.id,
                                                         AuditLog.action == "auth.oidc.backchannel_logout"))).scalar_one()
    assert entry.inputs == {"sessions_ended": 1, "by_sid": True}
    # sub alone: every session of the account.
    assert (await _post(app, _token(sub=u.oidc_sub))).status_code == 200
    assert await _sids(u.id) == []


async def test_a_sid_of_another_account_ends_nothing(app, provider):
    u = await _linked_with_sessions("sid-c")
    other = await _linked_with_sessions()
    assert (await _post(app, _token(sid="sid-c", sub=other.oidc_sub))).status_code == 200
    assert await _sids(u.id) == ["sid-c"]
    assert (await _post(app, _token(sid="sid-c", sub="nobody"))).status_code == 200
    assert await _sids(u.id) == ["sid-c"]


@pytest.mark.parametrize("why,kw", [
    ("issuer", {"iss": "https://elsewhere.test"}),
    ("audience", {"aud": "another-client"}),
    ("no event", {"events": {"something": {}}}),
    ("nonce", {"nonce": "n"}),
    ("no iat", {"iat": None}),
    ("old", {"iat": int(time.time()) - 3600, "exp": None}),
    ("expired", {"exp": int(time.time()) - 3600}),
    ("no sid or sub", {"sid": None, "sub": None}),
])
async def test_tokens_that_are_not_valid_change_nothing(app, provider, why, kw):
    u = await _linked_with_sessions("sid-x")
    claims = {"sid": "sid-x", "sub": u.oidc_sub, **kw}
    r = await _post(app, _token(**claims))
    assert r.status_code == 400 and r.json() == {"error": "invalid_request"}, why
    assert await _sids(u.id) == ["sid-x"]


async def test_signatures_other_keys_and_shared_secrets_are_refused(app, provider):
    u = await _linked_with_sessions("sid-y")
    other = JsonWebKey.generate_key("RSA", 2048, is_private=True, options={"kid": "bc1"})
    assert (await _post(app, _token(key=other, sid="sid-y"))).status_code == 400
    assert (await _post(app, _token(alg="HS256", key=b"k" * 32, sid="sid-y"))).status_code == 400
    assert (await _post(app, "not-a-token")).status_code == 400
    assert (await _post(app, "")).status_code == 400
    assert await _sids(u.id) == ["sid-y"]


# ---------------------------------------------------------------- the dev Keycloak

CACHE = Path.home() / ".cache" / "mailr-dev-idp"
PORT = 18099  # tools/dev-idp/setup BACKCHANNEL_PORT


def _env(name: str) -> dict:
    out = {}
    for line in (CACHE / name).read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def _docker0() -> str | None:
    try:
        import fcntl
        import struct

        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        raw = fcntl.ioctl(s.fileno(), 0x8915, struct.pack("256s", b"docker0"))  # SIOCGIFADDR
        return socket.inet_ntoa(raw[20:24])
    except OSError:
        return None


@pytest.fixture
def keycloak(cfg):
    try:
        with socket.create_connection(("127.0.0.1", 8180), timeout=0.5):
            pass
        mailr, secrets_, users = _env("mailr.env"), _env("secrets.env"), json.loads((CACHE / "users.json").read_text())
    except (OSError, ValueError):
        pytest.skip("the dev identity provider of tools/dev-idp is not running")
    host = _docker0()
    if host is None:
        pytest.skip("no docker0 address for Keycloak's back channel")
    got: list[bytes] = []

    class Catch(BaseHTTPRequestHandler):
        def do_POST(self):
            got.append(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *a):
            pass

    try:
        server = HTTPServer((host, PORT), Catch)
    except OSError:
        pytest.skip(f"port {PORT} on {host} is taken")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    from mailr.api import auth_routes, native_auth

    auth_routes._DISCOVERY.pop(mailr["MAILR_OIDC_ISSUER"], None)
    native_auth._JWKS.clear()
    cfg(oidc_issuer=mailr["MAILR_OIDC_ISSUER"], oidc_client_id=mailr["MAILR_OIDC_CLIENT_ID"], oidc_native_client_id="")
    yield {"mailr": mailr, "secrets": secrets_, "users": users, "got": got}
    server.shutdown()
    server.server_close()


def _sign_in(kc: dict, login: str) -> dict:
    """An authorization code sign-in at Keycloak as `login`, without a browser: the ID token."""
    m = kc["mailr"]
    iss, redirect = m["MAILR_OIDC_ISSUER"], "http://mailr.test/api/v1/auth/oidc/callback"
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    with httpx.Client(timeout=20, follow_redirects=False) as c:
        r = c.get(f"{iss}/protocol/openid-connect/auth", params={
            "client_id": m["MAILR_OIDC_CLIENT_ID"], "redirect_uri": redirect, "response_type": "code",
            "scope": "openid email profile", "state": "s", "nonce": secrets.token_hex(8),
            "code_challenge": challenge, "code_challenge_method": "S256"})
        action = re.search(r'<form[^>]+id="kc-form-login"[^>]+action="([^"]+)"', r.text) or \
            re.search(r'action="([^"]+login-actions/authenticate[^"]*)"', r.text)
        assert action, "no Keycloak login form"
        # Keycloak marks its cookies Secure; browsers send them to 127.0.0.1 over http, httpx does not.
        jar = "; ".join(f"{k.name}={k.value}" for k in c.cookies.jar)
        r = c.post(urljoin(str(r.url), action.group(1).replace("&amp;", "&")), headers={"Cookie": jar},
                   data={"username": login, "password": kc["users"][login]})
        assert r.status_code in (302, 303), f"Keycloak sign-in answered {r.status_code}"
        code = parse_qs(urlsplit(r.headers["location"]).query)["code"][0]
        r = c.post(f"{iss}/protocol/openid-connect/token", data={
            "grant_type": "authorization_code", "code": code, "redirect_uri": redirect, "code_verifier": verifier,
            "client_id": m["MAILR_OIDC_CLIENT_ID"], "client_secret": m["MAILR_OIDC_CLIENT_SECRET"]})
        r.raise_for_status()
        part = r.json()["id_token"].split(".")[1]
        return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))


def _end_keycloak_sessions(kc: dict, login: str) -> None:
    base = kc["mailr"]["MAILR_OIDC_ISSUER"].split("/realms/")[0]
    realm = kc["mailr"]["MAILR_OIDC_ISSUER"].rsplit("/", 1)[1]
    with httpx.Client(timeout=20) as c:
        tok = c.post(f"{base}/realms/master/protocol/openid-connect/token", data={
            "grant_type": "password", "client_id": "admin-cli", "username": "admin",
            "password": kc["secrets"]["KEYCLOAK_ADMIN_PASSWORD"]}).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        uid = c.get(f"{base}/admin/realms/{realm}/users", params={"username": login, "exact": "true"},
                    headers=h).json()[0]["id"]
        c.post(f"{base}/admin/realms/{realm}/users/{uid}/logout", headers=h).raise_for_status()


async def test_a_real_logout_token_from_keycloak(app, keycloak):
    """eve signs in at Keycloak; Mailr holds a session with her sid; an admin ends her Keycloak
    sessions; Keycloak's logout token ends that Mailr session and no other."""
    claims = _sign_in(keycloak, "eve")
    assert claims.get("sid")
    from conftest import make_db_user

    async with sessionmaker()() as db:  # left over from an interrupted run
        for row in (await db.execute(select(User).where(User.oidc_sub == claims["sub"]))).scalars():
            await db.delete(row)
        await db.commit()
    u = await make_db_user()
    try:
        async with sessionmaker()() as db:
            row = await db.get(User, u.id)
            row.oidc_sub = claims["sub"]
            db.add(Session(id=uuid.uuid4().hex, user_id=u.id, csrf="x", oidc_sid=claims["sid"], expires_at=_later()))
            db.add(Session(id=uuid.uuid4().hex, user_id=u.id, csrf="x", oidc_sid="another", expires_at=_later()))
            await db.commit()
        _end_keycloak_sessions(keycloak, "eve")
        for _ in range(100):
            if keycloak["got"]:
                break
            await asyncio.sleep(0.1)
        assert keycloak["got"], "Keycloak sent no logout token (backchannel.logout.url, docker0 reachable?)"
        token = parse_qs(keycloak["got"][0].decode())["logout_token"][0]
        r = await _post(app, token)
        assert r.status_code == 200, r.text
        assert await _sids(u.id) == ["another"]
        assert (await _post(app, _token(sid="x"))).status_code == 400  # a token signed here is not Keycloak's
    finally:
        async with sessionmaker()() as db:
            row = await db.get(User, u.id)
            if row is not None:
                await db.delete(row)
            await db.commit()


# ---------------------------------------------------------------- the directory check


@pytest.fixture
def ldap_on(cfg):
    cfg(ldap_enabled=True, ldap_url="ldap://127.0.0.1:1", ldap_allow_plaintext=True, ldap_bind_dn="uid=admin",
        ldap_bind_password="x" * 12, ldap_user_base="ou=people,dc=example,dc=test", ldap_allowed_groups="staff",
        ldap_admin_groups="", ldap_nested_groups=False)


async def _directory_account(groups=("staff",), role="user", disabled=False, directory_disabled=False):
    from conftest import make_db_user

    u = await make_db_user(role=role)
    async with sessionmaker()() as db:
        row = await db.get(User, u.id)
        row.ldap_id = f"id-{uuid.uuid4().hex[:10]}"
        row.password_hash = None
        row.disabled, row.directory_disabled = disabled, directory_disabled
        db.add(Session(id=uuid.uuid4().hex, user_id=u.id, csrf="x", expires_at=_later()))
        await db.commit()
        return await db.get(User, u.id), [f"cn={g},ou=groups,dc=example,dc=test" for g in groups]


@pytest.fixture
def entries(monkeypatch):
    table: dict[str, ldap.Entry | None] = {}
    state = {"down": False}

    def look_up(cfg, ids):
        if state["down"]:
            raise ldap.Unavailable("test")
        return {i: table.get(i) for i in ids}

    monkeypatch.setattr(ldap, "_look_up", look_up)
    return table, state


async def _sync(ids):
    async with sessionmaker()() as db:
        # Only this test's accounts: the others in the database are not the fake directory's.
        return await ldap.sync(db, sorted(ids))


async def test_the_directory_check(app, ldap_on, entries, monkeypatch):
    from conftest import make_db_user

    table, state = entries
    keep, staff = await _directory_account()
    gone, _ = await _directory_account()
    moved, _ = await _directory_account()
    back, _ = await _directory_account(disabled=True, directory_disabled=True)
    by_admin, _ = await _directory_account(disabled=True)
    local = await make_db_user()  # not joined to the directory: never touched
    await make_db_user(role="admin")
    ids = {keep.id, gone.id, moved.id, back.id, by_admin.id, local.id}
    e = lambda u, groups: ldap.Entry(dn=f"uid=u{u.id}", ldap_id=u.ldap_id, email=u.email, name="Dir Name",
                                     groups=frozenset(groups))
    table[keep.ldap_id] = e(keep, staff)
    table[gone.ldap_id] = None
    table[moved.ldap_id] = e(moved, ["cn=front-desk,ou=groups,dc=example,dc=test"])
    table[back.ldap_id] = e(back, staff)
    table[by_admin.ldap_id] = e(by_admin, staff)

    state["down"] = True
    assert (await _sync(ids)) == {"skipped": "directory unavailable"}
    assert not (await _get(gone.id)).disabled

    state["down"] = False
    stats = await _sync(ids)
    assert stats["disabled"] == 2 and stats["enabled"] == 1, stats
    k, g, m, b, a, lo = [await _get(x) for x in (keep.id, gone.id, moved.id, back.id, by_admin.id, local.id)]
    assert not k.disabled and k.name == "Dir Name" and k.idp_groups == ["staff"]
    assert g.disabled and g.directory_disabled and m.disabled and m.directory_disabled and m.idp_groups == ["front-desk"]
    assert not b.disabled and not b.directory_disabled
    assert a.disabled and not a.directory_disabled  # turned off by an admin: stays off
    assert not lo.disabled
    async with sessionmaker()() as db:
        assert not (await db.execute(select(Session).where(Session.user_id == g.id))).first()
        notes = list((await db.execute(select(AuditLog).where(AuditLog.user_id == g.id,
                                                              AuditLog.action == "admin_notice.disabled"))).scalars())
    assert notes[-1].inputs["by"] == "the directory" and notes[-1].inputs["msg"]["key"] == "activity.idp.directory_gone"

    # Every entry missing at once: a wrong base, not everyone leaving. Nothing changes.
    for i in list(table):
        table[i] = None
    assert (await _sync(ids)) == {"skipped": "no entry found"}
    assert not (await _get(keep.id)).disabled


async def test_the_directory_check_keeps_the_last_admin(app, ldap_on, entries):
    table, _ = entries
    adm, _ = await _directory_account(role="admin")
    async with sessionmaker()() as db:
        others = list((await db.execute(select(User).where(User.role == "admin", User.id != adm.id,
                                                           User.disabled.is_(False)))).scalars())
        for o in others:
            o.disabled = True
        await db.commit()
    try:
        extra, _ = await _directory_account()
        table[adm.ldap_id] = None
        table[extra.ldap_id] = ldap.Entry(dn="uid=x", ldap_id=extra.ldap_id, groups=frozenset({"cn=staff,dc=x"}))
        await _sync({adm.id, extra.id})
        assert not (await _get(adm.id)).disabled
    finally:
        async with sessionmaker()() as db:
            for o in others:
                (await db.get(User, o.id)).disabled = False
            await db.commit()


async def test_the_sign_in_turns_a_directory_disabled_account_on_again(app, ldap_on, monkeypatch):
    u, staff = await _directory_account(disabled=True, directory_disabled=True)
    entry = ldap.Entry(dn="uid=z", ldap_id=u.ldap_id, email=u.email, groups=frozenset(staff))

    async def find(cfg, login):
        return entry

    async def bind(cfg, e, pw):
        return pw == "dir-password-1"

    monkeypatch.setattr(ldap, "find", find)
    monkeypatch.setattr(ldap, "bind", bind)
    async with AsyncClient(transport=ASGITransport(app=app, client=("10.9.9.9", 1)), base_url="http://test") as c:
        r = await c.post(f"{API}/auth/login", json={"email": "z", "password": "dir-password-1"})
    assert r.status_code == 200, r.text
    row = await _get(u.id)
    assert not row.disabled and not row.directory_disabled


async def _get(uid):
    async with sessionmaker()() as db:
        return await db.get(User, uid)


def test_the_check_against_the_dev_directory():
    """The id search of the dev lldap: ben's entry by its entryUUID, with his groups."""
    try:
        with socket.create_connection(("127.0.0.1", 3890), timeout=0.5):
            pass
        admin = _env("secrets.env")["LLDAP_ADMIN_PASSWORD"]
    except (OSError, KeyError):
        pytest.skip("the dev directory of tools/dev-idp is not running")
    from mailr.config import get_settings

    s = get_settings()
    saved = {k: getattr(s, k) for k in ("ldap_enabled", "ldap_url", "ldap_allow_plaintext", "ldap_bind_dn",
                                        "ldap_bind_password", "ldap_user_base")}
    try:
        s.ldap_enabled, s.ldap_url, s.ldap_allow_plaintext = True, "ldap://127.0.0.1:3890", True
        s.ldap_bind_dn, s.ldap_bind_password = "uid=admin,ou=people,dc=example,dc=test", admin
        s.ldap_user_base = "ou=people,dc=example,dc=test"
        c = ldap.config()
        with ldap.Directory(c) as d:
            ben = d.find_user("ben")
            assert ben and ben.ldap_id
        got = ldap._look_up(c, [ben.ldap_id, str(uuid.uuid4())])
        assert got[ben.ldap_id] and sorted(ldap.names_of(got[ben.ldap_id])) == ["speakr-users", "staff"]
        assert list(got.values())[1] is None
    finally:
        for k, v in saved.items():
            setattr(s, k, v)
