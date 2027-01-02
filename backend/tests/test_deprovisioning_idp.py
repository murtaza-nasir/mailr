"""Access ending through the directory and the provider (site/docs/admin/sign-in.md#when-access-ends,
site/docs/admin/ldap.md): the directory check's filter and Active Directory's disabled flag,
joins that never take an administrator's account and end the access from before, app passwords
made elsewhere, group names and bases, the sign-in budget of a directory entry, logout token
replays, the web callback's audience, Speakr, the group source at a start, password sign-in of
accounts joined to single sign-on, the session age and the provider check."""

import time
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx
import pytest
from authlib.jose import JsonWebKey, jwt
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text

from mailr.core import access, account_state, idp, ldap
from mailr.db import sessionmaker
from mailr.i18n import ApiError
from mailr.models import ApiToken, Session, User

pytestmark = pytest.mark.db_user
API = "/api/v1"
BASE = "dc=example,dc=test"


def _tag() -> str:
    return uuid.uuid4().hex[:8]


def _later():
    return datetime.now(UTC) + timedelta(days=1)


async def _get(uid):
    async with sessionmaker()() as db:
        return await db.get(User, uid)


@pytest.fixture
def cfg(monkeypatch):
    from mailr.config import get_settings

    s = get_settings()

    def set_(**kw):
        for k, v in kw.items():
            monkeypatch.setattr(s, k, v)

    return set_


@pytest.fixture
def ldap_cfg(cfg):
    cfg(ldap_enabled=True, ldap_url="ldap://127.0.0.1:1", ldap_allow_plaintext=True,
        ldap_bind_dn=f"uid=admin,ou=people,{BASE}", ldap_bind_password="x" * 12, ldap_user_base=f"ou=people,{BASE}",
        ldap_allowed_groups="", ldap_admin_groups="", ldap_auto_register=False, ldap_link_by_email=True,
        ldap_nested_groups=False, ldap_group_base="", ldap_id_attribute="entryUUID",
        ldap_user_filter="(&(objectClass=person)(|(uid={login})(mail={login})))")
    return cfg


def _client(app, ip=None):
    ip = ip or f"10.77.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250 + 1}"
    return AsyncClient(transport=ASGITransport(app=app, client=(ip, 4000)), base_url="http://test")


# ---------------------------------------------------------------- A. the check's filter, AD's flag


class _Conn:
    def __init__(self):
        self.filters: list[str] = []
        self.response: list = []
        self.result = {"result": 0}

    def search(self, base, flt, **kw):
        self.filters.append(flt)


def test_the_directory_check_searches_with_the_user_filter(ldap_cfg):
    d = ldap.Directory(ldap.config())
    d.conn = _Conn()
    assert d.find_id("abc-1") is None
    assert d.conn.filters == ["(&(entryUUID=abc-1)(&(objectClass=person)(|(uid=*)(mail=*))))"]


def test_active_directory_disabled_and_expired_accounts(ldap_cfg):
    past = int((time.time() + 11644473600 - 86400) * 10_000_000)
    future = int((time.time() + 11644473600 + 86400) * 10_000_000)
    assert ldap.ad_inactive({"userAccountControl": [b"514"]})  # 512 + ACCOUNTDISABLE
    assert not ldap.ad_inactive({"userAccountControl": [b"512"]})
    assert ldap.ad_inactive({"accountExpires": [str(past).encode()]})
    assert not ldap.ad_inactive({"accountExpires": [str(future).encode()]})
    assert not ldap.ad_inactive({"accountExpires": [b"9223372036854775807"]})
    assert not ldap.ad_inactive({"accountExpires": [b"0"]})
    ldap_cfg(ldap_id_attribute="objectGUID")
    c = ldap.config()
    assert "userAccountControl" in ldap._wanted_attributes(c)
    e = ldap._entry(c, {"dn": "cn=x", "raw_attributes": {"userAccountControl": [b"514"]}})
    assert e.inactive and not ldap.is_allowed(c, e)


async def test_the_check_turns_off_an_account_disabled_in_active_directory(app, ldap_cfg, monkeypatch):
    from conftest import make_db_user

    ldap_cfg(ldap_id_attribute="objectGUID")
    accounts = []
    for _ in range(2):
        u = await make_db_user()
        async with sessionmaker()() as db:
            row = await db.get(User, u.id)
            row.ldap_id, row.password_hash = str(uuid.uuid4()), None
            await db.commit()
            accounts.append(await db.get(User, u.id))
    off, keep = accounts
    table = {off.ldap_id: ldap.Entry(dn="cn=off", ldap_id=off.ldap_id, inactive=True),
             keep.ldap_id: ldap.Entry(dn="cn=keep", ldap_id=keep.ldap_id)}
    monkeypatch.setattr(ldap, "_look_up", lambda cfg, ids: {i: table.get(i) for i in ids})
    async with sessionmaker()() as db:
        stats = await ldap.sync(db, [off.id, keep.id])
    assert stats["disabled"] == 1
    assert (await _get(off.id)).disabled and not (await _get(keep.id)).disabled


# ---------------------------------------------------------------- B, C, M. joins


class _Dir:
    def __init__(self, monkeypatch):
        self.entries: dict[str, tuple[ldap.Entry, str]] = {}

        async def find(cfg, login):
            got = self.entries.get(login.lower())
            return ldap.Entry(**{**got[0].__dict__}) if got else None

        async def bind(cfg, entry, password):
            return any(e.dn == entry.dn and password == pw for e, pw in self.entries.values())

        monkeypatch.setattr(ldap, "find", find)
        monkeypatch.setattr(ldap, "bind", bind)

    def add(self, uid, email, password="dir-password-1"):
        e = ldap.Entry(dn=f"uid={uid},ou=people,{BASE}", ldap_id=str(uuid.uuid4()), email=email, username=uid)
        self.entries[uid] = (e, password)
        if email:
            self.entries[email] = (e, password)
        return e


async def test_a_join_by_email_never_takes_an_admin_account(app, ldap_cfg, monkeypatch):
    from conftest import make_db_user

    d = _Dir(monkeypatch)
    adm = await make_db_user(role="admin")
    d.add(f"a{_tag()}", adm.email)
    async with _client(app) as c:
        r = await c.post(f"{API}/auth/login", json={"email": adm.email, "password": "dir-password-1"})
    assert r.status_code == 403 and r.json()["code"] == "auth.admin_not_joined", r.text
    assert (await _get(adm.id)).ldap_id is None
    # Single sign-on: the same.
    with pytest.raises(ApiError) as e:
        async with sessionmaker()() as db:
            from mailr.core.users import user_for_oidc_claims

            await user_for_oidc_claims(db, {"sub": f"s-{_tag()}", "email": adm.email, "email_verified": True})
    assert e.value.code == "auth.admin_not_joined"
    assert (await _get(adm.id)).oidc_sub is None


async def _with_access(uid):
    from mailr.core.auth import create_token

    async with sessionmaker()() as db:
        _raw, tok = await create_token(db, await db.get(User, uid), "agent", ["read"])
        db.add(Session(id=uuid.uuid4().hex, user_id=uid, csrf="x", expires_at=_later()))
        await db.commit()
        return tok.id


async def _access_left(uid, tok_id):
    async with sessionmaker()() as db:
        sessions = (await db.execute(select(Session).where(Session.user_id == uid))).all()
        return len(sessions), not (await db.get(ApiToken, tok_id)).revoked


async def test_a_single_sign_on_join_ends_the_access_from_before(app, cfg):
    from conftest import make_db_user

    from mailr.core.users import user_for_oidc_claims

    u = await make_db_user()
    tok = await _with_access(u.id)
    async with sessionmaker()() as db:
        got = await user_for_oidc_claims(db, {"sub": f"s-{_tag()}", "email": u.email, "email_verified": True})
        await db.commit()
    assert got.id == u.id
    assert await _access_left(u.id, tok) == (0, False)
    row = await _get(u.id)
    assert row.password_hash is None and row.oidc_sub
    # A relink by email (MAILR_OIDC_RELINK_BY_EMAIL) too.
    tok = await _with_access(u.id)
    cfg(oidc_relink_by_email=True)
    async with sessionmaker()() as db:
        await user_for_oidc_claims(db, {"sub": f"s-{_tag()}", "email": u.email, "email_verified": True})
        await db.commit()
    assert await _access_left(u.id, tok) == (0, False)


async def test_unlinking_single_sign_on_ends_tokens_too(app, admin_client):
    u = await _linked_sso()
    tok = await _with_access(u.id)
    r = await admin_client.post(f"{API}/admin/users/{u.id}/unlink-sso", json={})
    assert r.status_code == 200 and r.json()["ended_sessions"] == 1
    assert await _access_left(u.id, tok) == (0, False)


async def _linked_sso(role="user", password=True):
    from conftest import make_db_user

    u = await make_db_user(role=role, password="test-password-123" if password else None)
    async with sessionmaker()() as db:
        row = await db.get(User, u.id)
        row.oidc_sub = f"sub-{_tag()}"
        await db.commit()
        return await db.get(User, u.id)


async def test_a_password_signs_in_an_sso_account_only_for_administrators(app):
    user, adm = await _linked_sso(), await _linked_sso(role="admin")
    async with _client(app) as c:
        r = await c.post(f"{API}/auth/login", json={"email": user.email, "password": "test-password-123"})
        assert r.status_code == 403 and r.json()["code"] == "auth.use_single_sign_on", r.text
        # A wrong password is still only "wrong": the refusal tells nothing before the password is right.
        r = await c.post(f"{API}/auth/login", json={"email": user.email, "password": "not-the-password"})
        assert r.status_code == 401
        r = await c.post(f"{API}/auth/login", json={"email": adm.email, "password": "test-password-123"})
        assert r.status_code == 200, r.text


def test_joining_by_email_is_off_by_default():
    from mailr.config import Settings

    assert Settings.model_fields["ldap_link_by_email"].default is False


# ---------------------------------------------------------------- D. app passwords made elsewhere


async def test_app_passwords_made_elsewhere_stop_while_the_account_is_off(monkeypatch):
    from mailr.calendar import phones

    items = {
        "ours": {"description": phones.PREFIX + "Phone", "expiresAt": None},
        "thunderbird": {"description": "Thunderbird", "expiresAt": None},
        "dated": {"description": "Laptop", "expiresAt": "2999-01-01T00:00:00Z"},
        "old": {"description": "Old", "expiresAt": "2001-01-01T00:00:00Z"},
    }

    async def mgmt(method, args):
        if method == "x:AppPassword/get":
            return {"list": [{"id": k, **v} for k, v in items.items()]}
        out: dict = {}
        for pid, patch in (args.get("update") or {}).items():
            items[pid].update(patch)
            out.setdefault("updated", {})[pid] = None
        for pid in args.get("destroy") or []:
            items.pop(pid)
            out.setdefault("destroyed", []).append(pid)
        return out

    monkeypatch.setattr(phones, "_mgmt", mgmt)
    await phones.set_paused("acct", True, disabled=True)
    assert items["ours"]["expiresAt"] == phones.PAUSED and items["thunderbird"]["expiresAt"] == phones.PAUSED
    assert "dated" not in items and items["old"]["expiresAt"] == "2001-01-01T00:00:00Z"
    await phones.set_paused("acct", False, disabled=False)
    assert items["ours"]["expiresAt"] is None and items["thunderbird"]["expiresAt"] is None
    assert items["old"]["expiresAt"] == "2001-01-01T00:00:00Z"


# ---------------------------------------------------------------- E, F. group bases and letter case


def test_groups_outside_the_group_base_count_for_nothing(ldap_cfg):
    ldap_cfg(ldap_group_base=f"ou=groups,{BASE}", ldap_admin_groups="admins")
    c = ldap.config()
    inside, outside = f"cn=admins,ou=groups,{BASE}", f"cn=admins,ou=people,{BASE}"
    assert ldap.in_group_base(c, frozenset({inside, outside, "plain-name"})) == {inside, "plain-name"}
    e = ldap._entry(c, {"dn": "uid=x", "raw_attributes": {"memberOf": [outside.encode()]}})
    assert not ldap.in_groups(e.groups, c["admin_groups"])
    assert any("MAILR_LDAP_ADMIN_GROUPS" in w and "full DN" in w for w in ldap.warnings(c))
    ldap_cfg(ldap_admin_groups=f"cn=admins,ou=groups,{BASE}")
    assert not any("MAILR_LDAP_ADMIN_GROUPS" in w for w in ldap.warnings(ldap.config()))


async def test_group_names_compare_without_letter_case(app):
    from conftest import make_db_user

    from mailr.calendar import groups as calendar_groups
    from mailr.notes import acl

    u = await make_db_user()
    async with sessionmaker()() as db:
        row = await db.get(User, u.id)
        row.assigned_groups = ["Staff"]
        await db.commit()
        row = await db.get(User, u.id)
        assert acl.shared_level(row, [["group", "staff", "edit", False]]) == "edit"
        item = SimpleNamespace(owner_user_id=None, owner_group="STAFF", created_by=None, maker_left=False)
        assert acl.level(row, item, []) == "edit"
        row.stalwart_account_id = f"acct-{_tag()}"
        await db.commit()
        assert u.id in [m.id for m in await calendar_groups.members(db, "staff")]
        row.stalwart_account_id = None
        await db.commit()


# ---------------------------------------------------------------- G. one budget per directory entry


async def test_every_login_of_an_entry_shares_one_budget(app, ldap_cfg, monkeypatch):
    from fastapi import HTTPException

    from mailr.core import throttle

    d = _Dir(monkeypatch)
    uid = f"g{_tag()}"
    d.add(uid, f"{uid}@example.com")
    d.entries[f"{uid}-upn"] = d.entries[uid]  # another form of the login, the same entry
    monkeypatch.setattr(throttle, "LOGIN_PER_ACCOUNT", throttle.Limit(f"t-{_tag()}", 2, timedelta(minutes=15)))
    async with sessionmaker()() as db:
        for login in (uid, f"{uid}@example.com"):
            assert (await ldap.sign_in(db, login, "wrong-password")).reason == "bad_password"
        with pytest.raises(HTTPException) as e:
            await ldap.sign_in(db, f"{uid}-upn", "wrong-password")
    assert e.value.status_code == 429


# ---------------------------------------------------------------- H, I. logout tokens, the callback

ISSUER = "https://deprov-idp.example.test"
CLIENT = "mailr-web-deprov"
KEY = JsonWebKey.generate_key("RSA", 2048, is_private=True, options={"kid": "dp1"})


@pytest.fixture
def provider(monkeypatch, cfg):
    from mailr.api import auth_routes, native_auth

    cfg(oidc_issuer=ISSUER, oidc_client_id=CLIENT, oidc_client_secret="", oidc_native_client_id="",
        base_url="http://test")
    disc = {"issuer": ISSUER, "authorization_endpoint": f"{ISSUER}/authorize", "token_endpoint": f"{ISSUER}/token",
            "jwks_uri": f"{ISSUER}/jwks", "userinfo_endpoint": f"{ISSUER}/userinfo"}
    monkeypatch.setitem(auth_routes._DISCOVERY, ISSUER, disc)

    async def jwks(uri, refresh=False):
        return {"keys": [KEY.as_dict(is_private=False)]}

    monkeypatch.setattr(native_auth, "_jwks", jwks)
    return disc


async def test_a_logout_token_counts_once(app, provider):
    u = await _linked_sso()
    async with sessionmaker()() as db:
        db.add(Session(id=uuid.uuid4().hex, user_id=u.id, csrf="x", oidc_sid="sid-1", expires_at=_later()))
        await db.commit()
    now = int(time.time())
    token = jwt.encode({"alg": "RS256", "kid": "dp1"}, {
        "iss": ISSUER, "aud": CLIENT, "iat": now, "exp": now + 120, "jti": uuid.uuid4().hex, "sid": "sid-1",
        "events": {idp.BACKCHANNEL_EVENT: {}}}, KEY).decode()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        post = lambda: c.post(f"{API}/auth/oidc/backchannel-logout", content=urlencode({"logout_token": token}),
                              headers={"Content-Type": "application/x-www-form-urlencoded"})
        assert (await post()).status_code == 200
        assert (await post()).status_code == 400


def _web(app, monkeypatch, provider, answer):
    """The web callback with a provider whose token endpoint gives `answer()`."""
    from mailr.api import auth_routes

    def handler(req: httpx.Request) -> httpx.Response:
        if str(req.url) == f"{ISSUER}/token":
            return httpx.Response(200, json=answer())
        if str(req.url) == f"{ISSUER}/jwks":
            return httpx.Response(200, json={"keys": [KEY.as_dict(is_private=False)]})
        return httpx.Response(404)

    real = httpx.AsyncClient
    monkeypatch.setattr(auth_routes, "httpx", SimpleNamespace(
        URL=httpx.URL, AsyncClient=lambda **kw: real(transport=httpx.MockTransport(handler))))
    monkeypatch.setattr(auth_routes, "after_sign_in", lambda *a, **kw: None)


async def _round_trip(c, claims_for):
    r = await c.get(f"{API}/auth/oidc/start", params={"next": "/inbox"})
    q = {k: v[0] for k, v in parse_qs(urlsplit(r.headers["location"]).query).items()}
    claims_for(q["nonce"])
    return await c.get(f"{API}/auth/oidc/callback", params={"code": "c", "state": q["state"]})


async def test_the_callback_refuses_a_token_without_mailr_as_its_audience(app, monkeypatch, provider):
    u = await _linked_sso()
    state: dict = {}
    _web(app, monkeypatch, provider, lambda: {"id_token": jwt.encode({"alg": "RS256", "kid": "dp1"}, state["c"],
                                                                      KEY).decode(), "access_token": "at"})

    def claims(nonce, **over):
        now = int(time.time())
        state["c"] = {k: v for k, v in {"iss": ISSUER, "aud": CLIENT, "sub": u.oidc_sub, "email": u.email,
                                         "email_verified": True, "nonce": nonce, "iat": now, "exp": now + 300,
                                         **over}.items() if v is not None}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await _round_trip(c, lambda n: claims(n, aud=None))
        assert r.status_code in (302, 303, 307) and "code=auth.token_wrong_app" in r.headers["location"]
        r = await _round_trip(c, lambda n: claims(n, aud=[CLIENT, "other"], azp="other"))
        assert "code=auth.token_wrong_app" in r.headers["location"]


# ---------------------------------------------------------------- J. Speakr


async def test_speakr_is_not_connected_for_an_account_that_is_off(app):
    from mailr.integrations.speakr import sso

    u = await _linked_sso()
    async with sessionmaker()() as db:
        (await db.get(User, u.id)).disabled = True
        await db.commit()
    async with sessionmaker()() as db:
        assert await sso._finish(db, {"u": u.id, "url": "https://speakr.test"}, {"sub": u.oidc_sub}, "at") == "failed"


async def test_removing_a_user_revokes_their_speakr_tokens(app, admin_client, monkeypatch):
    from conftest import make_db_user

    from mailr.integrations.speakr import sso
    from mailr.integrations.speakr import store as speakr_store
    from mailr.models import Connector

    u = await make_db_user()
    async with sessionmaker()() as db:
        db.add(Connector(user_id=u.id, kind=speakr_store.KIND, name="Speakr", mode="mirror", enabled=True))
        await db.commit()
    seen = []

    async def revoke(db, c):
        seen.append(c.user_id)
        return True

    monkeypatch.setattr(sso, "revoke_on_remove", revoke)
    r = await admin_client.delete(f"{API}/admin/users/{u.id}", params={"confirm": u.email})
    assert r.status_code == 200, r.text
    assert seen == [u.id]


# ---------------------------------------------------------------- K. the group source at a start


async def test_turning_the_group_rules_on_runs_the_group_hooks(app, cfg, monkeypatch):
    from mailr.notes import sharing as notes_sharing

    u = await _linked_sso()
    async with sessionmaker()() as db:
        row = await db.get(User, u.id)
        row.assigned_groups = ["staff"]
        await db.execute(text("DELETE FROM instance_settings WHERE key = :k"), {"k": access.RULES_KEY})
        await db.commit()
    seen = []

    async def changed(db, user, before):
        seen.append((user.id, before))

    monkeypatch.setattr(notes_sharing, "groups_changed", changed)
    async with sessionmaker()() as db:
        assert await access.follow_rule_change(db) == 0  # the first start: remembered only
    cfg(oidc_issuer="https://idp.test", oidc_allowed_groups="staff")
    async with sessionmaker()() as db:
        assert await access.follow_rule_change(db) >= 1
    assert (u.id, ["staff"]) in seen
    async with sessionmaker()() as db:
        assert await access.follow_rule_change(db) == 0  # nothing changed since


# ---------------------------------------------------------------- N. the session age, the provider check


async def test_a_single_sign_on_session_ends_after_the_maximum_age(app, cfg):
    """A web session ends after MAILR_OIDC_MAX_SESSION_HOURS; a phone app's session (marked by
    the server, not by the client's device label) keeps its normal length."""
    from mailr.core.auth import create_session

    cfg(oidc_max_session_hours=12)
    u = await _linked_sso()
    long_ago = datetime.now(UTC) - timedelta(hours=13)
    async with sessionmaker()() as db:
        row = await db.get(User, u.id)
        old, s_old = await create_session(db, row, oidc_sid="x", sso_at=long_ago)
        # A client that calls itself "android" is still a web session.
        labelled, _ = await create_session(db, row, device="android", sso_at=long_ago)
        native, _ = await create_session(db, row, device="android", sso_at=long_ago, sso_native=True)
        new, _ = await create_session(db, row, sso_at=datetime.now(UTC) - timedelta(hours=1))
        plain, _ = await create_session(db, row)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        for raw, ok in ((old, False), (labelled, False), (native, True), (new, True), (plain, True)):
            c.cookies.set("mailr_session", raw)
            assert ((await c.get(f"{API}/me")).status_code == 200) is ok
    async with sessionmaker()() as db:
        assert await db.get(Session, s_old.id) is None


async def test_the_web_sign_in_keeps_an_offline_refresh_token_and_the_sso_time(app, monkeypatch, provider, cfg):
    from mailr.core import oidc_check
    from mailr.core.crypto import decrypt_for_user

    u = await _linked_sso()
    state: dict = {}
    _web(app, monkeypatch, provider, lambda: {
        "id_token": jwt.encode({"alg": "RS256", "kid": "dp1"}, state["c"], KEY).decode(), "access_token": "at",
        "refresh_token": state["rt"], "scope": state["scope"]})

    def claims(nonce):
        now = int(time.time())
        state["c"] = {"iss": ISSUER, "aud": CLIENT, "sub": u.oidc_sub, "email": u.email, "email_verified": True,
                      "nonce": nonce, "iat": now, "exp": now + 300}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        state.update(rt="online-rt", scope="openid email")
        cfg(oidc_scopes="openid email profile offline_access")
        r = await _round_trip(c, claims)
        assert r.headers["location"] == "/inbox", r.headers["location"]
        assert (await _get(u.id)).oidc_refresh_enc is None  # not granted offline access: not kept
        state.update(rt="offline-rt", scope="openid email offline_access")
        await _round_trip(c, claims)
    row = await _get(u.id)
    assert decrypt_for_user(row.id, row.data_key_wrapped, row.oidc_refresh_enc,
                            context=oidc_check._context(row.id)) == "offline-rt"
    async with sessionmaker()() as db:
        s = (await db.execute(select(Session).where(Session.user_id == u.id))).scalars().all()
    assert s and all(x.sso_at is not None for x in s)


async def _with_refresh(uid, rt="rt"):
    from mailr.core import oidc_check

    async with sessionmaker()() as db:
        row = await db.get(User, uid)
        oidc_check.store_refresh(row, {"refresh_token": rt})
        await db.commit()


@pytest.fixture
def answers(monkeypatch, cfg):
    """The provider's answer per refresh token: None (invalid_grant), claims, or an exception."""
    from mailr.api import native_auth
    from mailr.core import oidc_check

    cfg(oidc_issuer=ISSUER, oidc_check_minutes=60, oidc_scopes="openid offline_access", oidc_allowed_groups="")
    by_rt: dict = {}

    async def discovery():
        return {"issuer": ISSUER, "token_endpoint": f"{ISSUER}/token"}

    async def refresh(d, rt):
        got = by_rt[rt]
        if isinstance(got, Exception):
            raise got
        return None if got is None else {"claims": got, "refresh_token": rt + "+"}

    async def claims(d, answer):
        return answer["claims"]

    monkeypatch.setattr(native_auth, "_discovery", discovery)
    monkeypatch.setattr(oidc_check, "_refresh", refresh)
    monkeypatch.setattr(oidc_check, "_claims", claims)
    return by_rt


async def _check(ids):
    from mailr.core import oidc_check

    async with sessionmaker()() as db:
        return await oidc_check.check(db, sorted(ids))


async def test_the_provider_check(app, answers, cfg):
    from mailr.core import oidc_check

    gone, kept, outside = await _linked_sso(), await _linked_sso(), await _linked_sso()
    for u in (gone, kept, outside):
        await _with_refresh(u.id, f"rt-{u.id}")
    answers[f"rt-{gone.id}"] = None
    answers[f"rt-{kept.id}"] = {"sub": kept.oidc_sub, "groups": ["staff"]}
    answers[f"rt-{outside.id}"] = {"sub": outside.oidc_sub, "groups": ["front-desk"]}
    cfg(oidc_allowed_groups="staff")
    tok = await _with_access(gone.id)
    stats = await _check({gone.id, kept.id, outside.id})
    assert stats["disabled"] == 2, stats
    g, k, o = await _get(gone.id), await _get(kept.id), await _get(outside.id)
    assert g.disabled and g.directory_disabled and g.oidc_refresh_enc is None
    assert o.disabled and o.directory_disabled and o.idp_groups == ["front-desk"]
    assert not k.disabled and k.idp_groups == ["staff"]
    assert await _access_left(gone.id, tok) == (0, True)  # turned off: the token is kept, refused
    # Let in again: turned on again, with the new refresh token kept.
    answers[f"rt-{outside.id}+"] = {"sub": outside.oidc_sub, "groups": ["staff"]}
    answers[f"rt-{kept.id}+"] = {"sub": kept.oidc_sub, "groups": ["staff"]}
    assert (await _check({kept.id, outside.id}))["enabled"] == 1
    assert not (await _get(outside.id)).disabled
    assert oidc_check.SKIP_ALL_OFF  # (named below)


async def test_the_provider_check_changes_nothing_when_all_would_go_or_it_cannot_ask(app, answers):
    from mailr.core import oidc_check

    a, b = await _linked_sso(), await _linked_sso()
    for u in (a, b):
        await _with_refresh(u.id, f"rt-{u.id}")
    answers[f"rt-{a.id}"] = answers[f"rt-{b.id}"] = None
    assert await _check({a.id, b.id}) == {"skipped": oidc_check.SKIP_ALL_OFF}
    answers[f"rt-{a.id}"] = answers[f"rt-{b.id}"] = oidc_check.Unavailable("status 503")
    assert await _check({a.id, b.id}) == {"skipped": oidc_check.SKIP_UNAVAILABLE}
    assert not (await _get(a.id)).disabled and not (await _get(b.id)).disabled


async def test_a_sign_in_the_provider_allows_turns_the_account_on_again(app, cfg):
    from mailr.core.users import user_for_oidc_claims

    u = await _linked_sso()
    async with sessionmaker()() as db:
        row = await db.get(User, u.id)
        await account_state.set_disabled(db, row, True)
        row.directory_disabled = True
        await db.commit()
    async with sessionmaker()() as db:
        got = await user_for_oidc_claims(db, {"sub": u.oidc_sub, "email": u.email, "email_verified": True})
        await db.commit()
    assert not (await _get(got.id)).disabled


# ---------------------------------------------------------------- N. the provider check with the dev Keycloak


def _kc_tokens(kc: dict, login: str) -> dict:
    """An authorization code sign-in at the dev Keycloak with offline access: the token answer."""
    import base64
    import hashlib
    import re
    import secrets
    from urllib.parse import urljoin

    m = kc["mailr"]
    iss, redirect = m["MAILR_OIDC_ISSUER"], "http://mailr.test/api/v1/auth/oidc/callback"
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    with httpx.Client(timeout=20, follow_redirects=False) as c:
        r = c.get(f"{iss}/protocol/openid-connect/auth", params={
            "client_id": m["MAILR_OIDC_CLIENT_ID"], "redirect_uri": redirect, "response_type": "code",
            "scope": "openid email profile offline_access", "state": "s", "nonce": secrets.token_hex(8),
            "code_challenge": challenge, "code_challenge_method": "S256"})
        action = re.search(r'<form[^>]+id="kc-form-login"[^>]+action="([^"]+)"', r.text) or \
            re.search(r'action="([^"]+login-actions/authenticate[^"]*)"', r.text)
        assert action, "no Keycloak login form"
        jar = "; ".join(f"{k.name}={k.value}" for k in c.cookies.jar)
        r = c.post(urljoin(str(r.url), action.group(1).replace("&amp;", "&")), headers={"Cookie": jar},
                   data={"username": login, "password": kc["users"][login]})
        assert r.status_code in (302, 303), f"Keycloak sign-in answered {r.status_code}"
        code = parse_qs(urlsplit(r.headers["location"]).query)["code"][0]
        r = c.post(f"{iss}/protocol/openid-connect/token", data={
            "grant_type": "authorization_code", "code": code, "redirect_uri": redirect, "code_verifier": verifier,
            "client_id": m["MAILR_OIDC_CLIENT_ID"], "client_secret": m["MAILR_OIDC_CLIENT_SECRET"]})
        r.raise_for_status()
        return r.json()


def _kc_admin(kc: dict, login: str, what: str) -> None:
    """As Keycloak's admin, for `login`: end the offline access of Mailr's client (`revoke`), or
    every session (`logout`)."""
    base, realm = kc["mailr"]["MAILR_OIDC_ISSUER"].split("/realms/")
    with httpx.Client(timeout=20) as c:
        tok = c.post(f"{base}/realms/master/protocol/openid-connect/token", data={
            "grant_type": "password", "client_id": "admin-cli", "username": "admin",
            "password": kc["secrets"]["KEYCLOAK_ADMIN_PASSWORD"]}).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        uid = c.get(f"{base}/admin/realms/{realm}/users", params={"username": login, "exact": "true"},
                    headers=h).json()[0]["id"]
        if what == "revoke":
            r = c.delete(f"{base}/admin/realms/{realm}/users/{uid}/consents/{kc['mailr']['MAILR_OIDC_CLIENT_ID']}",
                         headers=h)
            assert r.status_code in (204, 404), r.status_code
        else:
            c.post(f"{base}/admin/realms/{realm}/users/{uid}/logout", headers=h).raise_for_status()


@pytest.fixture
def dev_keycloak(cfg):
    import json
    import socket

    from test_identity_backchannel import CACHE, _env

    try:
        with socket.create_connection(("127.0.0.1", 8180), timeout=0.5):
            pass
        mailr, secrets_, users = _env("mailr.env"), _env("secrets.env"), json.loads((CACHE / "users.json").read_text())
    except (OSError, ValueError):
        pytest.skip("the dev identity provider of tools/dev-idp is not running")
    from mailr.api import auth_routes, native_auth

    auth_routes._DISCOVERY.pop(mailr["MAILR_OIDC_ISSUER"], None)
    native_auth._JWKS.clear()
    cfg(oidc_issuer=mailr["MAILR_OIDC_ISSUER"], oidc_client_id=mailr["MAILR_OIDC_CLIENT_ID"],
        oidc_client_secret=mailr["MAILR_OIDC_CLIENT_SECRET"], oidc_native_client_id="", oidc_check_minutes=60,
        oidc_scopes="openid email profile groups offline_access", oidc_allowed_groups="", oidc_admin_groups="",
        oidc_admin_group="")
    yield {"mailr": mailr, "secrets": secrets_, "users": users}
    auth_routes._DISCOVERY.pop(mailr["MAILR_OIDC_ISSUER"], None)


async def test_the_provider_check_with_the_dev_keycloak(app, dev_keycloak):
    """ben and fay sign in with offline access; the check reads their groups from Keycloak; ben's
    offline access is ended at Keycloak; the next check turns ben's account off, and not fay's."""
    from conftest import make_db_user

    from mailr.core import oidc_check

    made: list[int] = []
    try:
        for login in ("ben", "fay"):
            answer = _kc_tokens(dev_keycloak, login)
            assert "offline_access" in answer.get("scope", "").split(), "Keycloak gave no offline access"
            part = answer["id_token"].split(".")[1]
            import base64
            import json

            sub = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))["sub"]
            async with sessionmaker()() as db:  # left over from an interrupted run
                for row in (await db.execute(select(User).where(User.oidc_sub == sub))).scalars():
                    await db.delete(row)
                await db.commit()
            u = await make_db_user()
            made.append(u.id)
            async with sessionmaker()() as db:
                row = await db.get(User, u.id)
                row.oidc_sub = sub
                assert oidc_check.store_refresh(row, answer)
                await db.commit()
        ben, fay = made
        stats = await _check(made)
        assert stats.get("accounts") == 2 and stats.get("disabled") == 0 and stats.get("unanswered") == 0, stats
        assert "staff" in (await _get(ben)).idp_groups
        _kc_admin(dev_keycloak, "ben", "revoke")
        stats = await _check(made)
        assert stats.get("disabled") == 1, stats
        b, f = await _get(ben), await _get(fay)
        assert b.disabled and b.directory_disabled and b.oidc_refresh_enc is None
        assert not f.disabled and f.oidc_refresh_enc is not None
    finally:
        for login in ("ben", "fay"):  # Keycloak as before the test: no offline access, no session
            _kc_admin(dev_keycloak, login, "revoke")
            _kc_admin(dev_keycloak, login, "logout")
        async with sessionmaker()() as db:
            for uid in made:
                row = await db.get(User, uid)
                if row is not None:
                    await db.delete(row)
            await db.commit()



def test_a_provider_check_without_offline_access_is_reported(monkeypatch, tmp_path):
    import os

    from test_configcheck import GOOD_KEY, SECRET_VALUES

    from mailr.core import configcheck

    for k in list(os.environ):
        if k.startswith("MAILR_"):
            monkeypatch.delenv(k)
    for k, v in {"MAILR_SECRET_KEY": GOOD_KEY, "MAILR_BASE_URL": "https://mail.example.com", "MAILR_DEV": "false",
                 "MAILR_STALWART_ADMIN_PASSWORD": SECRET_VALUES[0], "MAILR_DATA_DIR": str(tmp_path),
                 "MAILR_DATABASE_URL": SECRET_VALUES[2], "MAILR_IMAP_HOSTNAME": "mail.example.com",
                 "MAILR_OIDC_ISSUER": "https://idp.example.com", "MAILR_OIDC_CLIENT_ID": "mailr"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.chdir(tmp_path)
    assert ("warning", "MAILR_OIDC_SCOPES") in {(p.level, p.var) for p in configcheck.problems()}
    monkeypatch.setenv("MAILR_OIDC_SCOPES", "openid email profile offline_access")
    assert ("warning", "MAILR_OIDC_SCOPES") not in {(p.level, p.var) for p in configcheck.problems()}
