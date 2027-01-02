"""Groups and accounts from the identity provider (core/idp.py, core/users.user_for_oidc_claims):
the claim's shapes (exact name, dotted path, a string as one group), a missing claim, Entra's
overage, the userinfo fallback (web and phone), allowed groups, admin groups with the last-admin
guard, allowed domains, relinking and unlinking, group assignment by hand, and Speakr's answer for
a person outside its groups. site/docs/admin/sign-in.md describes the rules."""

import time
import uuid
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from authlib.jose import JsonWebKey, jwt
from helpers.native_auth import SEED, issuer  # noqa: F401  (a fixture)
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from mailr.core import access, idp
from mailr.db import sessionmaker
from mailr.i18n import ApiError
from mailr.models import AuditLog, Session, User

pytestmark = pytest.mark.db_user


def _tag() -> str:
    return uuid.uuid4().hex[:8]


@pytest.fixture
def cfg(monkeypatch):
    from mailr.config import get_settings

    s = get_settings()

    def set_(**kw):
        for k, v in kw.items():
            monkeypatch.setattr(s, k, v)

    return set_


async def _linked(groups=None, role="user", email=None) -> User:
    from conftest import make_db_user

    u = await make_db_user(email, role=role)
    async with sessionmaker()() as db:
        row = await db.get(User, u.id)
        row.oidc_sub = f"sub-{_tag()}"
        if groups is not None:
            await access.record_idp_groups(db, row, groups)
        await db.commit()
        return await db.get(User, u.id)


def _claims(u: User, **over) -> dict:
    return {"sub": u.oidc_sub, "email": u.email, "email_verified": True, **over}


async def _sign_in(claims: dict) -> User:
    from mailr.core.users import user_for_oidc_claims

    async with sessionmaker()() as db:
        u = await user_for_oidc_claims(db, claims)
        await db.commit()
        return await db.get(User, u.id)


async def _refused(claims: dict) -> ApiError:
    with pytest.raises(ApiError) as e:
        await _sign_in(claims)
    return e.value


async def _audit(uid: int, action: str) -> list[AuditLog]:
    async with sessionmaker()() as db:
        return list((await db.execute(select(AuditLog).where(AuditLog.user_id == uid, AuditLog.action == action)
                                      .order_by(AuditLog.id))).scalars())


# ---------------------------------------------------------------- the claim


def test_claim_shapes(cfg):
    assert idp.read_groups({"groups": ["b", "a", " ", 3, "a"]}) == ["a", "b"]
    assert idp.read_groups({"groups": "Sales, North"}) == ["Sales, North"]  # a string is one group
    assert idp.read_groups({"groups": None}) is idp.MISSING and idp.read_groups({}) is idp.MISSING
    assert idp.read_groups({"groups": {"x": 1}}) is idp.MISSING
    cfg(oidc_groups_claim="realm_access.roles")
    assert idp.read_groups({"realm_access": {"roles": ["staff"]}}) == ["staff"]
    cfg(oidc_groups_claim="resource_access.mailr.web.roles")  # a client id with a dot in it
    assert idp.read_groups({"resource_access": {"mailr.web": {"roles": ["r1"]}}}) == ["r1"]
    cfg(oidc_groups_claim="https://example.com/groups")  # a namespaced claim: the exact name first
    assert idp.read_groups({"https://example.com/groups": ["ns"]}) == ["ns"]
    cfg(oidc_groups_claim="groups")
    assert idp.is_overage({"_claim_names": {"groups": "src1"}, "_claim_sources": {"src1": {}}})
    assert idp.is_overage({"hasgroups": True}) and not idp.is_overage({"groups": []})


async def test_a_missing_claim_is_no_groups_for_a_provider_managed_account(app, cfg):
    u = await _linked(["staff"])
    got = await _sign_in(_claims(u))  # Keycloak leaves the claim out for a person in no group
    assert got.idp_groups == [] and access.effective_groups(got) == []


async def test_a_missing_claim_keeps_assigned_groups_while_the_provider_sends_none(app, cfg):
    u = await _linked()
    async with sessionmaker()() as db:
        (await db.get(User, u.id)).assigned_groups = ["family"]
        await db.commit()
    got = await _sign_in(_claims(u))
    assert got.idp_groups is None and access.effective_groups(got) == ["family"]
    # With a group rule on, the provider decides: no claim, no groups, and no hand-assigned widening.
    cfg(oidc_admin_groups="mailr-admins")
    got = await _sign_in(_claims(u))
    assert got.idp_groups == [] and access.group_source(got) == "idp" and access.effective_groups(got) == []


async def test_the_named_claim_feeds_the_groups(app, cfg):
    cfg(oidc_groups_claim="realm_access.roles")
    u = await _linked(["old"])
    got = await _sign_in(_claims(u, realm_access={"roles": ["staff"]}, groups=["ignored"]))
    assert got.idp_groups == ["staff"]


async def test_entra_overage_refuses(app, cfg, caplog):
    u = await _linked(["staff"])
    e = await _refused(_claims(u, _claim_names={"groups": "src1"}, _claim_sources={"src1": {"endpoint": "x"}}))
    assert e.code == "auth.groups_overage"
    assert "too many groups" in caplog.text
    assert (await _audit(u.id, "auth.oidc.refused"))[-1].inputs == {"reason": "groups_overage"}
    async with sessionmaker()() as db:
        assert (await db.get(User, u.id)).idp_groups == ["staff"]  # never read as "no groups"


# ---------------------------------------------------------------- allowed groups


async def test_allowed_groups_apply_to_every_sign_in(app, cfg, caplog):
    cfg(oidc_allowed_groups="Staff, family")
    inside = await _linked()
    assert (await _sign_in(_claims(inside, groups=["staff"]))).idp_groups == ["staff"]  # no case
    outside = await _linked(["staff"])
    e = await _refused(_claims(outside, groups=["front-desk"]))
    assert e.code == "auth.group_not_allowed" and e.status_code == 403
    assert "MAILR_OIDC_ALLOWED_GROUPS" in caplog.text
    assert (await _audit(outside.id, "auth.oidc.refused"))[-1].inputs == {"reason": "group_not_allowed"}
    e = await _refused(_claims(outside))  # no claim: in no group
    assert e.code == "auth.group_not_allowed"
    # A new person outside the groups gets no account, auto-create or not.
    cfg(oidc_auto_create=True)
    e = await _refused({"sub": f"s-{_tag()}", "email": f"n-{_tag()}@example.com", "email_verified": True,
                        "groups": ["front-desk"]})
    assert e.code == "auth.group_not_allowed"


async def test_allowed_groups_refuse_a_household_invite_too(app, cfg, monkeypatch):
    from mailr.core import invites

    async def valid(db, token, email):
        return object()

    monkeypatch.setattr(invites, "valid_for_email", valid)
    cfg(oidc_allowed_groups="family")
    from mailr.core.users import user_for_oidc_claims

    async with sessionmaker()() as db:
        with pytest.raises(ApiError) as e:
            await user_for_oidc_claims(db, {"sub": f"s-{_tag()}", "email": f"i-{_tag()}@example.com",
                                            "email_verified": True, "groups": ["staff"]}, invite_token="t")
    assert e.value.code == "auth.group_not_allowed"


async def test_an_auto_created_account_outside_the_group_is_told_so(app, cfg):
    cfg(oidc_auto_create=True, oidc_auto_create_group="family")
    u = await _linked(["family"])
    async with sessionmaker()() as db:
        (await db.get(User, u.id)).oidc_auto_created = True
        await db.commit()
    e = await _refused(_claims(u, groups=["staff"]))
    assert e.code == "auth.group_not_allowed"  # the account exists: not "no account"
    assert (await _audit(u.id, "auth.oidc.refused"))[-1].inputs == {"reason": "auto_create_group"}


async def test_allowed_domains_limit_auto_create(app, cfg):
    cfg(oidc_auto_create=True, oidc_allowed_domains="example.org, @corp.example")
    e = await _refused({"sub": f"s-{_tag()}", "email": f"x-{_tag()}@example.com", "email_verified": True})
    assert e.code == "auth.domain_not_allowed"
    assert idp.domain_allowed("a@corp.example") and idp.domain_allowed("b@EXAMPLE.org")


# ---------------------------------------------------------------- admin groups


async def test_admin_groups_give_and_take_the_role(app, cfg):
    from conftest import make_db_user

    cfg(oidc_admin_group="ops", oidc_admin_groups="mailr-admins, Second Admins")
    await make_db_user(role="admin")  # another enabled admin, so the role can go
    u = await _linked()
    assert (await _sign_in(_claims(u, groups=["second admins"]))).role == "admin"
    assert (await _sign_in(_claims(u, groups=["ops"]))).role == "admin"  # the older name counts too
    assert (await _sign_in(_claims(u, groups=["staff"]))).role == "user"
    changes = await _audit(u.id, "admin.user.role_changed")
    assert [c.inputs for c in changes] == [{"old": "user", "new": "admin", "source": "oidc_groups"},
                                           {"old": "admin", "new": "user", "source": "oidc_groups"}]
    notes = await _audit(u.id, "admin_notice.role")
    assert [n.inputs["msg"]["key"] for n in notes] == ["activity.idp.role_added", "activity.idp.role_removed"]


async def test_the_last_enabled_admin_keeps_the_role(app, cfg, caplog):
    cfg(oidc_admin_groups="mailr-admins")
    u = await _linked(role="admin")
    async with sessionmaker()() as db:  # every other admin is turned off for this test
        others = list((await db.execute(select(User).where(User.role == "admin", User.id != u.id,
                                                           User.disabled.is_(False)))).scalars())
        for o in others:
            o.disabled = True
        await db.commit()
    try:
        assert (await _sign_in(_claims(u, groups=["staff"]))).role == "admin"
        assert "last enabled administrator" in caplog.text
    finally:
        async with sessionmaker()() as db:
            for o in others:
                (await db.get(User, o.id)).disabled = False
            await db.commit()


# ---------------------------------------------------------------- relinking and unlinking


async def test_a_recreated_directory_user_needs_relink_or_unlink(app, cfg, admin_client):
    u = await _linked(["staff"])
    new_sub = f"sub-{_tag()}"
    e = await _refused({"sub": new_sub, "email": u.email, "email_verified": True})
    assert e.code == "auth.linked_to_other_signin"
    cfg(oidc_relink_by_email=True)
    got = await _sign_in({"sub": new_sub, "email": u.email, "email_verified": True, "groups": ["staff"]})
    assert got.id == u.id and got.oidc_sub == new_sub
    assert await _audit(u.id, "auth.oidc.relinked")
    # The relink still needs a verified address.
    e = await _refused({"sub": f"sub-{_tag()}", "email": u.email, "email_verified": False})
    assert e.code == "auth.email_unverified_link"

    # Unlink in Admin → Users: the sessions end, the next sign-in links again by email.
    cfg(oidc_relink_by_email=False)
    async with sessionmaker()() as db:
        db.add(Session(id=uuid.uuid4().hex, user_id=u.id, csrf="x", expires_at=_later()))
        await db.commit()
    r = await admin_client.post(f"/api/v1/admin/users/{u.id}/unlink-sso", json={})
    assert r.status_code == 200 and r.json()["oidc"] is False and r.json()["ended_sessions"] == 1
    async with sessionmaker()() as db:
        assert not (await db.execute(select(Session).where(Session.user_id == u.id))).first()
    r = await admin_client.post(f"/api/v1/admin/users/{u.id}/unlink-sso", json={})
    assert r.status_code == 409
    again = f"sub-{_tag()}"
    assert (await _sign_in({"sub": again, "email": u.email, "email_verified": True})).oidc_sub == again
    assert (await _audit(u.id, "admin_notice.sso_unlinked"))
    # The same through PATCH.
    r = await admin_client.patch(f"/api/v1/admin/users/{u.id}", json={"oidc": False})
    assert r.status_code == 200 and r.json()["oidc"] is False
    r = await admin_client.patch(f"/api/v1/admin/users/{u.id}", json={"oidc": True})
    assert r.status_code == 400


def _later():
    from datetime import UTC, datetime, timedelta

    return datetime.now(UTC) + timedelta(days=1)


async def test_provider_managed_accounts_are_not_widened_by_hand(app, cfg, admin_client):
    u = await _linked()  # linked, the provider has reported no groups yet
    r = await admin_client.put(f"/api/v1/admin/users/{u.id}/groups", json={"groups": ["family"]})
    assert r.status_code == 200  # no group rule: the provider does not send groups, the admin assigns
    cfg(oidc_allowed_groups="staff")
    r = await admin_client.put(f"/api/v1/admin/users/{u.id}/groups", json={"groups": ["family"]})
    assert r.status_code == 409


# ---------------------------------------------------------------- the userinfo endpoint


async def test_userinfo_groups_fill_a_missing_claim(monkeypatch):
    calls = []

    async def fake(discovery, token):
        calls.append(token)
        return {"sub": "s1", "groups": ["staff"], "email_verified": True, "email": "evil@example.com"}

    monkeypatch.setattr(idp, "_get_userinfo", fake)
    d = {"userinfo_endpoint": "https://id.example/userinfo"}
    got = await idp.with_userinfo_groups(d, {"sub": "s1", "email": "me@example.com", "email_verified": False}, "at")
    # Only the groups are taken; the ID token stays the source of everything else.
    assert got == {"sub": "s1", "email": "me@example.com", "email_verified": False, "groups": ["staff"]}
    assert await idp.with_userinfo_groups(d, {"sub": "s1", "groups": []}, "at") == {"sub": "s1", "groups": []}
    assert await idp.with_userinfo_groups(d, {"sub": "s1"}, None) == {"sub": "s1"}
    assert calls == ["at"]

    async def other(discovery, token):
        return {"sub": "s2", "groups": ["admins"]}

    monkeypatch.setattr(idp, "_get_userinfo", other)
    assert (await idp.with_userinfo_groups(d, {"sub": "s1"}, "at")).get(idp.USERINFO_FAILED)

    async def down(discovery, token):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(idp, "_get_userinfo", down)
    assert (await idp.with_userinfo_groups(d, {"sub": "s1"}, "at")).get(idp.USERINFO_FAILED)


async def test_unreadable_userinfo_is_never_no_groups(app, cfg):
    u = await _linked(["staff"])
    e = await _refused(_claims(u, **{idp.USERINFO_FAILED: True}))
    assert e.code == "auth.groups_unavailable" and e.status_code == 503
    async with sessionmaker()() as db:
        assert (await db.get(User, u.id)).idp_groups == ["staff"]


async def test_the_phone_app_sends_the_access_token_for_the_groups(app, issuer, monkeypatch, cfg):
    from mailr.api import native_auth

    cfg(oidc_admin_groups="mailr-admins")
    seen = []

    async def discovery():
        return {"issuer": "https://id.example.test", "jwks_uri": "https://id.example.test/jwks",
                "userinfo_endpoint": "https://id.example.test/userinfo"}

    async def fake(d, token):
        seen.append(token)
        return {"sub": sub, "groups": ["staff"]}

    monkeypatch.setattr(native_auth, "_discovery", discovery)
    monkeypatch.setattr(idp, "_get_userinfo", fake)
    sub = f"s-{_tag()}"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.post("/api/v1/auth/oidc/native", json={"id_token": issuer(sub=sub), "nonce_seed": SEED,
                                                           "access_token": "phone-access-token"})
    assert r.status_code == 200, r.text
    assert seen == ["phone-access-token"]
    async with sessionmaker()() as db:
        assert (await db.get(User, r.json()["user"]["id"])).idp_groups == ["staff"]


# ---------------------------------------------------------------- the web callback with userinfo

ISSUER = "https://sso-groups.example.test"
CLIENT = "mailr-web-groups"
KEY = JsonWebKey.generate_key("RSA", 2048, is_private=True, options={"kid": "k1"})


async def test_web_sign_in_reads_groups_from_userinfo(app, cfg, monkeypatch):
    """Groups only at the userinfo endpoint (Authelia's default; dev-idp `groups-claim userinfo`):
    the admin group and the allowed groups still work."""
    from conftest import make_db_user

    from mailr.api import auth_routes

    await make_db_user(role="admin")
    u = await _linked(["staff"])
    cfg(oidc_issuer=ISSUER, oidc_client_id=CLIENT, oidc_client_secret="", base_url="http://test",
        oidc_admin_groups="mailr-admins", oidc_allowed_groups="staff,mailr-admins")
    monkeypatch.setitem(auth_routes._DISCOVERY, ISSUER, {
        "issuer": ISSUER, "authorization_endpoint": f"{ISSUER}/authorize", "token_endpoint": f"{ISSUER}/token",
        "jwks_uri": f"{ISSUER}/jwks", "userinfo_endpoint": f"{ISSUER}/userinfo"})
    state: dict = {}

    def handler(req: httpx.Request) -> httpx.Response:
        if str(req.url) == f"{ISSUER}/token":
            return httpx.Response(200, json={"id_token": jwt.encode({"alg": "RS256", "kid": "k1"}, state["claims"],
                                                                     KEY).decode(),
                                             "access_token": "web-at", "token_type": "Bearer"})
        if str(req.url) == f"{ISSUER}/jwks":
            return httpx.Response(200, json={"keys": [KEY.as_dict(is_private=False)]})
        return httpx.Response(404)

    real = httpx.AsyncClient
    monkeypatch.setattr(auth_routes, "httpx", SimpleNamespace(
        URL=httpx.URL, AsyncClient=lambda **kw: real(transport=httpx.MockTransport(handler))))
    monkeypatch.setattr(auth_routes, "after_sign_in", lambda *a, **kw: None)

    async def userinfo(d, token):
        assert token == "web-at"
        return {"sub": u.oidc_sub, "groups": state["groups"]}

    monkeypatch.setattr(idp, "_get_userinfo", userinfo)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        for groups, role, ok in ((["staff", "mailr-admins"], "admin", True), (["staff"], "user", True),
                                 (["front-desk"], "user", False)):
            r = await c.get("/api/v1/auth/oidc/start", params={"next": "/inbox"})
            q = {k: v[0] for k, v in parse_qs(urlsplit(r.headers["location"]).query).items()}
            now = int(time.time())
            state["claims"] = {"iss": ISSUER, "aud": CLIENT, "sub": u.oidc_sub, "email": u.email,
                               "email_verified": True, "nonce": q["nonce"], "iat": now, "exp": now + 300}
            state["groups"] = groups
            r = await c.get("/api/v1/auth/oidc/callback", params={"code": "c", "state": q["state"]})
            loc = r.headers["location"]
            if ok:
                assert loc == "/inbox", loc
                async with sessionmaker()() as db:
                    row = await db.get(User, u.id)
                    assert row.role == role and row.idp_groups == sorted(groups)
            else:
                assert "code=auth.group_not_allowed" in loc, loc


# ---------------------------------------------------------------- Speakr


def test_speakrs_group_refusal_is_named_and_lasting():
    from mailr.integrations.speakr import auto, sso

    assert sso._result_for(403, {"code": "sso_group_not_allowed"}) == "group_not_allowed"
    assert "group_not_allowed" in sso.RESULTS and "group_not_allowed" in auto.LASTING
    assert not auto.due({"state": "failed", "reason": "group_not_allowed", "at": time.time() - 7200})


# ---------------------------------------------------------------- group calendars without a calendar


async def test_members_without_a_calendar_of_their_own_get_the_group_calendars(app):
    """calendar/builtin.mode_for: "full" with the policy's calendar, "groups" for a member of a
    group with a group calendar, nothing for anyone else (site/docs/admin/calendars.md)."""
    from conftest import make_db_user

    from mailr.calendar import builtin
    from mailr.models import AccessPolicy, GroupCalendar, InstanceSetting

    g, other = f"Family-{_tag()}", f"staff-{_tag()}"
    async with sessionmaker()() as db:
        before = {k: (await db.get(InstanceSetting, k)) for k in (builtin.SETTING, builtin.WHO_SETTING)}
        saved = {k: (v.value if v is not None else None) for k, v in before.items()}
        await builtin._set(db, builtin.SETTING, True)  # no jobs queued: nothing here needs the store
        await builtin._set(db, builtin.WHO_SETTING, "groups")
        db.add(AccessPolicy(group_name=other.upper(), models={}, features={"calendar": True}, needs={}))
        db.add(GroupCalendar(group_name=g, name="Family", access="write"))
        await db.commit()
    member, staff, nobody = [await make_db_user(model_access=False) for _ in range(3)]
    try:
        async with sessionmaker()() as db:
            (await db.get(User, member.id)).assigned_groups = [g]
            (await db.get(User, staff.id)).assigned_groups = [other]  # the policy's name in other case
            await db.commit()
            assert await builtin.mode_for(db, await db.get(User, member.id)) == "groups"
            assert await builtin.mode_for(db, await db.get(User, staff.id)) == "full"
            assert await builtin.mode_for(db, await db.get(User, nobody.id)) is None
            assert await builtin.shown_for(db, member.id) and not await builtin.full_for(db, member.id)
            assert await builtin.full_for(db, staff.id)
    finally:
        async with sessionmaker()() as db:
            for gc in (await db.execute(select(GroupCalendar).where(GroupCalendar.group_name == g))).scalars():
                await db.delete(gc)
            for p in (await db.execute(select(AccessPolicy).where(AccessPolicy.group_name == other.upper()))).scalars():
                await db.delete(p)
            for k, v in saved.items():
                row = await db.get(InstanceSetting, k)
                if v is None and row is not None:
                    await db.delete(row)
                elif row is not None:
                    row.value = v
            await db.commit()
