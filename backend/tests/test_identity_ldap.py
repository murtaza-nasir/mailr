"""LDAP sign-in (core/ldap.py, site/docs/admin/ldap.md): the flow with a fake directory (the
search and the bind are replaced), then against the dev directory of tools/dev-idp (lldap on
127.0.0.1:3890), skipped when it is not running."""

import json
import random
import socket
import uuid
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from mailr.core import access, ldap
from mailr.db import sessionmaker
from mailr.models import ApiToken, AuditLog, Session, User

pytestmark = pytest.mark.db_user
API = "/api/v1"
BASE = "dc=example,dc=test"


def _tag() -> str:
    return uuid.uuid4().hex[:8]


@pytest.fixture
def cfg(monkeypatch):
    from mailr.config import get_settings

    s = get_settings()

    def set_(**kw):
        for k, v in kw.items():
            monkeypatch.setattr(s, k, v)

    set_(ldap_enabled=True, ldap_url="ldap://127.0.0.1:1", ldap_allow_plaintext=True,
         ldap_bind_dn=f"uid=admin,ou=people,{BASE}", ldap_bind_password="x" * 12,
         ldap_user_base=f"ou=people,{BASE}", ldap_allowed_groups="", ldap_admin_groups="",
         ldap_auto_register=False, ldap_link_by_email=True, ldap_nested_groups=False)
    return set_


class FakeDirectory:
    """Entries by login; `password` of each entry. Records every search and bind."""

    def __init__(self, monkeypatch):
        self.entries: dict[str, tuple[ldap.Entry, str]] = {}
        self.calls: list[str] = []
        self.down = False

        async def find(cfg, login):
            self.calls.append("find")
            if self.down:
                raise ldap.Unavailable("connection or service bind failed: test")
            got = self.entries.get(login.lower())
            return ldap.Entry(**{**got[0].__dict__}) if got else None

        async def bind(cfg, entry, password):
            self.calls.append("bind")
            for e, pw in self.entries.values():
                if e.dn == entry.dn:
                    return bool(password) and password == pw
            return False

        monkeypatch.setattr(ldap, "find", find)
        monkeypatch.setattr(ldap, "bind", bind)

    def add(self, uid: str, email: str | None, groups=(), name="", password="dir-password-1", ldap_id=None):
        e = ldap.Entry(dn=f"uid={uid},ou=people,{BASE}", ldap_id=ldap_id or str(uuid.uuid4()), email=email,
                       name=name or uid.title(), username=uid,
                       groups=frozenset(f"cn={g},ou=groups,{BASE}" for g in groups))
        self.entries[uid] = (e, password)
        if email:
            self.entries[email] = (e, password)
        return e


@pytest.fixture
def directory(monkeypatch, cfg):
    return FakeDirectory(monkeypatch)


@pytest.fixture
async def web(app):
    """A client from an address of its own, so the sign-in limits of one test stay its own."""
    ip = f"10.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(1, 254)}"
    async with AsyncClient(transport=ASGITransport(app=app, client=(ip, 4000)), base_url="http://test") as c:
        yield c


@pytest.fixture
def fake_store(monkeypatch):
    """Accounts created by the directory sign-in without a mail store account (conftest.make_db_user)."""
    from conftest import make_db_user

    from mailr.core import users

    async def create_user(db, email, name="", *, password=None, oidc_sub=None, role="user", email_verified=True):
        u = await make_db_user(email, name or email.split("@")[0], password=None, role=role)
        return await db.get(User, u.id)

    monkeypatch.setattr(users, "create_user", create_user)


async def _login(c, login, password):
    return await c.post(f"{API}/auth/login", json={"email": login, "password": password})


async def _row(uid: int) -> User:
    async with sessionmaker()() as db:
        return await db.get(User, uid)


async def _audit(uid: int, action: str) -> list[AuditLog]:
    async with sessionmaker()() as db:
        return list((await db.execute(select(AuditLog).where(AuditLog.user_id == uid, AuditLog.action == action)))
                    .scalars())


# ---------------------------------------------------------------- pure parts


def test_group_names_and_matching():
    assert ldap.group_names("cn=a,ou=g,dc=x; staff\nFamily") == ("cn=a,ou=g,dc=x", "staff", "Family")
    member_of = ["cn=Staff,ou=groups,dc=example,dc=test", "CN=Front\\2C Desk,OU=Groups,DC=example,DC=test"]
    assert ldap.group_name(member_of[0]) == "Staff" and ldap.group_name(member_of[1]) == "Front, Desk"
    assert ldap.group_name("plain") == "plain"
    assert ldap.in_groups(member_of, ["staff"])
    assert ldap.in_groups(member_of, ["cn=front\\, desk, ou=groups,dc=EXAMPLE,dc=test"])
    assert not ldap.in_groups(member_of, ["cn=staff,ou=other,dc=example,dc=test", "family"])


def test_ids_filters_and_settings(cfg):
    guid = uuid.uuid4()
    assert ldap.directory_id("objectGUID", [guid.bytes_le]) == str(guid)
    assert ldap.directory_id("entryUUID", [b"abc-1"]) == "abc-1"
    assert ldap.directory_id("x", [b"\x00\x01"]) == "0001"
    c = ldap.config()
    assert ldap.user_filter(c, "a*)(uid=*") == "(|(uid=a\\2a\\29\\28uid=\\2a)(mail=a\\2a\\29\\28uid=\\2a))"
    assert not ldap.problems(c) and ldap.warnings(c)
    cfg(ldap_allow_plaintext=False)
    assert any("unencrypted" in p for p in ldap.problems())
    cfg(ldap_url="ldaps://dir.example.test", ldap_user_filter="(uid=x)")
    assert ldap.problems() == ["MAILR_LDAP_USER_FILTER has no {login} placeholder"]


# ---------------------------------------------------------------- the flow


async def test_the_local_password_comes_first(app, directory, web):
    from conftest import make_db_user

    u = await make_db_user()
    directory.add("someone", u.email)
    r = await _login(web, u.email, "test-password-123")
    assert r.status_code == 200 and directory.calls == []


async def test_empty_unknown_and_wrong_passwords(app, directory, web):
    directory.add("ann", f"ann-{_tag()}@example.com")
    r = await _login(web, "ann", "")
    assert r.status_code == 401 and directory.calls == []  # never an unauthenticated bind
    assert (await _login(web, "nobody", "x" * 12)).status_code == 401
    r = await _login(web, "ann", "wrong-password")
    assert r.status_code == 401 and r.json()["code"] == "auth.wrong_credentials"
    directory.down = True
    r = await _login(web, "ann", "dir-password-1")
    assert r.status_code == 503 and r.json()["code"] == "auth.directory_unavailable"


async def test_joining_an_account_by_email_ends_its_access_from_before(app, directory, web, cfg):
    from conftest import make_db_user

    u = await make_db_user()
    async with sessionmaker()() as db:
        db.add(Session(id=uuid.uuid4().hex, user_id=u.id, csrf="x", expires_at=_later()))
        db.add(ApiToken(user_id=u.id, name="old", prefix="mlr_test", token_hash=uuid.uuid4().hex, scopes=["read"]))
        await db.commit()
    directory.add("joe", u.email, groups=["Staff"], name="Joe Directory")
    r = await _login(web, "joe", "dir-password-1")  # a directory username, not an email
    assert r.status_code == 200, r.text
    row = await _row(u.id)
    assert row.ldap_id and row.password_hash is None and row.name == "Joe Directory"
    assert row.idp_groups == ["Staff"] and row.idp_groups_source == "ldap" and access.group_source(row) == "idp"
    async with sessionmaker()() as db:
        assert len((await db.execute(select(Session).where(Session.user_id == u.id))).all()) == 1  # the new one
        assert all(t.revoked for t in (await db.execute(select(ApiToken).where(ApiToken.user_id == u.id))).scalars())
    assert await _audit(u.id, "auth.ldap.linked") and await _audit(u.id, "admin_notice.ldap_linked")
    # The old local password is gone; the directory's works with the email too.
    assert (await _login(web, u.email, "test-password-123")).status_code == 401
    assert (await _login(web, u.email, "dir-password-1")).status_code == 200


async def test_a_directory_account_has_no_local_password(app, directory, web, admin_client):
    from conftest import make_db_user

    from mailr.core import invites

    u = await make_db_user()
    directory.add("kay", u.email)
    r = await _login(web, "kay", "dir-password-1")
    assert r.status_code == 200
    web.headers["X-CSRF-Token"] = r.json()["csrf"]
    r = await web.post(f"{API}/me/password", json={"current": "dir-password-1", "new": "n" * 12})
    assert r.status_code == 403 and r.json()["code"] == "auth.password_in_directory"
    me = (await web.get(f"{API}/me")).json()
    assert me["sign_in"] == {"password": False, "ldap": True}
    r = await admin_client.post(f"{API}/admin/users/{u.id}/password", json={"password": "a" * 12})
    assert r.status_code == 409 and r.json()["code"] == "admin.password_in_directory"
    assert (await admin_client.put(f"{API}/admin/users/{u.id}/groups", json={"groups": ["x"]})).status_code == 409
    assert not invites.may_set_password(await _row(u.id))
    users = (await admin_client.get(f"{API}/admin/users", params={"q": u.email})).json()
    assert [x["ldap"] for x in users["items"] if x["id"] == u.id] == [True]


async def test_joining_is_refused_for_sso_signup_and_other_entries(app, directory, web, cfg):
    from conftest import make_db_user

    sso, signup, other = await make_db_user(), await make_db_user(), await make_db_user()
    async with sessionmaker()() as db:
        (await db.get(User, sso.id)).oidc_sub = f"s-{_tag()}"
        (await db.get(User, signup.id)).email_verified = False
        (await db.get(User, other.id)).ldap_id = f"another-{_tag()}"
        await db.commit()
    for u, why in ((sso, "linked_to_sso"), (signup, "signup_unverified"), (other, "linked_to_other_entry")):
        directory.add(f"u{u.id}", u.email)
        r = await _login(web, f"u{u.id}", "dir-password-1")
        assert r.status_code == 403 and r.json()["code"] == "auth.linked_to_other_signin", (why, r.text)
        assert (await _audit(u.id, "auth.ldap.refused"))[-1].inputs == {"reason": why}
        assert (await _row(u.id)).password_hash  # nothing changed
    plain = await make_db_user()
    cfg(ldap_link_by_email=False)
    directory.add("plain", plain.email)
    assert (await _login(web, "plain", "dir-password-1")).status_code == 403


async def test_a_directory_account_is_never_joined_to_single_sign_on(app, directory, web, cfg):
    from conftest import make_db_user

    from mailr.core.users import user_for_oidc_claims
    from mailr.i18n import ApiError

    u = await make_db_user()
    directory.add("lee", u.email)
    assert (await _login(web, "lee", "dir-password-1")).status_code == 200
    cfg(oidc_issuer="https://id.example.test")
    async with sessionmaker()() as db:
        with pytest.raises(ApiError) as e:
            await user_for_oidc_claims(db, {"sub": f"s-{_tag()}", "email": u.email, "email_verified": True})
    assert e.value.code == "auth.linked_to_other_signin"


async def test_allowed_and_admin_groups(app, directory, web, cfg, caplog):
    from conftest import make_db_user

    cfg(ldap_allowed_groups=f"staff; cn=mailr-admins,ou=groups,{BASE}", ldap_admin_groups="mailr-admins")
    await make_db_user(role="admin")
    u = await make_db_user()
    e = directory.add("max", u.email, groups=["front-desk"])
    r = await _login(web, "max", "dir-password-1")
    assert r.status_code == 403 and r.json()["code"] == "auth.group_not_allowed"
    assert "MAILR_LDAP_ALLOWED_GROUPS" in caplog.text
    assert (await _row(u.id)).ldap_id is None  # refused before the account was touched
    e.groups = frozenset({f"cn=Mailr-Admins,ou=groups,{BASE}"})
    assert (await _login(web, "max", "dir-password-1")).status_code == 200
    assert (await _row(u.id)).role == "admin"
    e.groups = frozenset({f"cn=staff,ou=groups,{BASE}"})
    assert (await _login(web, "max", "dir-password-1")).status_code == 200
    row = await _row(u.id)
    assert row.role == "user" and row.idp_groups == ["staff"]
    changes = [a.inputs for a in await _audit(u.id, "admin.user.role_changed")]
    assert changes == [{"old": "user", "new": "admin", "source": "ldap_groups"},
                       {"old": "admin", "new": "user", "source": "ldap_groups"}]
    notes = await _audit(u.id, "admin_notice.role")
    assert notes and notes[-1].inputs["by"] == "the directory"


async def test_auto_register(app, directory, web, cfg, fake_store):
    email = f"new-{_tag()}@example.com"
    directory.add("neo", email, groups=["staff"])
    r = await _login(web, "neo", "dir-password-1")
    assert r.status_code == 403 and r.json()["code"] == "auth.no_account"
    cfg(ldap_auto_register=True)
    r = await _login(web, "neo", "dir-password-1")
    assert r.status_code == 200, r.text
    async with sessionmaker()() as db:
        row = (await db.execute(select(User).where(User.email == email))).scalar_one()
    assert row.ldap_id and row.password_hash is None and row.idp_groups == ["staff"]
    directory.add("nomail", None)
    r = await _login(web, "nomail", "dir-password-1")
    assert r.status_code == 403 and r.json()["code"] == "auth.directory_no_email"


async def test_a_disabled_account_stays_out(app, directory, web):
    from conftest import make_db_user

    u = await make_db_user()
    directory.add("dis", u.email)
    assert (await _login(web, "dis", "dir-password-1")).status_code == 200
    async with sessionmaker()() as db:
        (await db.get(User, u.id)).disabled = True
        await db.commit()
    assert (await _login(web, "dis", "dir-password-1")).status_code == 401


async def test_the_sign_in_page_takes_a_username(app, cfg, web):
    cfg(local_login=False)
    got = (await web.get(f"{API}/auth/config")).json()
    assert got["ldap"] is True and got["local_login"] is True
    got = (await web.get(f"{API}/auth/native-config")).json()
    assert got["ldap"] is True and got["local_login"] is True


async def test_local_passwords_stay_off_with_local_login_off(app, directory, web, cfg):
    from conftest import make_db_user

    cfg(local_login=False)
    u = await make_db_user()
    assert (await _login(web, u.email, "test-password-123")).status_code == 401
    assert directory.calls == ["find"]


def _later():
    from datetime import UTC, datetime, timedelta

    return datetime.now(UTC) + timedelta(days=1)


# ---------------------------------------------------------------- the dev directory (lldap)

CACHE = Path.home() / ".cache" / "mailr-dev-idp"


def _dev_directory() -> dict | None:
    try:
        with socket.create_connection(("127.0.0.1", 3890), timeout=0.5):
            pass
        secrets = dict(line.split("=", 1) for line in (CACHE / "secrets.env").read_text().splitlines()
                       if "=" in line and not line.startswith("#"))
        users = json.loads((CACHE / "users.json").read_text())
        return {"admin": secrets["LLDAP_ADMIN_PASSWORD"].strip().strip('"'), "users": users}
    except (OSError, KeyError, ValueError):
        return None


@pytest.fixture
def lldap(cfg):
    dev = _dev_directory()
    if dev is None:
        pytest.skip("the dev directory of tools/dev-idp is not running")
    cfg(ldap_url="ldap://127.0.0.1:3890", ldap_bind_password=dev["admin"], ldap_id_attribute="entryUUID",
        ldap_name_attribute="cn", ldap_username_attribute="uid", ldap_group_attribute="memberOf")
    return dev["users"]


async def test_the_dev_directory(app, lldap, web, cfg):
    """ben (staff, speakr-users) joins an account with his address; dev is in no group."""
    from conftest import make_db_user

    cfg(ldap_allowed_groups="staff;family;mailr-admins")
    async with sessionmaker()() as db:  # left over from an interrupted run
        for row in (await db.execute(select(User).where(User.email == "ben@example.com"))).scalars():
            await db.delete(row)
        await db.commit()
    u = await make_db_user("ben@example.com")
    try:
        entry = await ldap.find(ldap.config(), "ben")
        assert entry and entry.email == "ben@example.com" and entry.ldap_id
        assert not await ldap.bind(ldap.config(), entry, "")
        assert not await ldap.bind(ldap.config(), entry, "not-his-password")
        r = await _login(web, "ben", lldap["ben"])
        assert r.status_code == 200, r.text
        row = await _row(u.id)
        assert row.ldap_id == entry.ldap_id and sorted(row.idp_groups or []) == ["speakr-users", "staff"]
        r = await _login(web, "dev", lldap["dev"])
        assert r.status_code == 403 and r.json()["code"] == "auth.group_not_allowed"
        assert (await _login(web, "ben", "not-his-password")).status_code == 401
    finally:
        async with sessionmaker()() as db:
            row = await db.get(User, u.id)
            if row is not None:
                await db.delete(row)
            await db.commit()


def test_ldap_check_command(lldap, capsys):
    from mailr.cli import ldap_check

    assert ldap_check("ada") == 0
    out = capsys.readouterr().out
    assert "ok      service bind" in out and "entry   uid=ada,ou=people" in out and "mailr-admins" in out
    assert lldap["ada"] not in out
    assert ldap_check("nobody-here") == 1
