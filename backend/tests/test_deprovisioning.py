"""Turning an account off and the work that waits for it (core/account_state.py), the guards of the
directory check (core/ldap.sync), the native hand-over's single sign-on link and the admin list's
directory marker (site/docs/admin/users.md#turning-an-account-off)."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text

from mailr.core import account_state, ldap
from mailr.core.jobs import Retry
from mailr.db import sessionmaker
from mailr.models import ApiToken, Connector, PushTarget, Session, User

pytestmark = pytest.mark.db_user
API = "/api/v1"
STAFF = "cn=staff,ou=groups,dc=example,dc=test"


def _later():
    return datetime.now(UTC) + timedelta(days=1)


async def _get(uid):
    async with sessionmaker()() as db:
        return await db.get(User, uid)


async def _set_disabled(uid, off: bool):
    async with sessionmaker()() as db:
        u = await db.get(User, uid)
        await account_state.set_disabled(db, u, off)
        await db.commit()


# ---------------------------------------------------------------- the directory check's guards


@pytest.fixture
def cfg(monkeypatch):
    from mailr.config import get_settings

    s = get_settings()

    def set_(**kw):
        for k, v in kw.items():
            monkeypatch.setattr(s, k, v)

    set_(ldap_enabled=True, ldap_url="ldap://127.0.0.1:1", ldap_allow_plaintext=True, ldap_bind_dn="uid=admin",
         ldap_bind_password="x" * 12, ldap_user_base="ou=people,dc=example,dc=test", ldap_allowed_groups="staff",
         ldap_admin_groups="", ldap_nested_groups=False, ldap_group_base="")
    return set_


@pytest.fixture
def table(monkeypatch):
    found: dict[str, ldap.Entry | None] = {}
    monkeypatch.setattr(ldap, "_look_up", lambda cfg, ids: {i: found.get(i) for i in ids})
    return found


async def _account(role="user", groups=None):
    from conftest import make_db_user

    u = await make_db_user(role=role)
    async with sessionmaker()() as db:
        row = await db.get(User, u.id)
        row.ldap_id = f"id-{uuid.uuid4().hex[:10]}"
        row.password_hash = None
        if groups is not None:
            row.idp_groups, row.idp_groups_at, row.idp_groups_source = groups, datetime.now(UTC), "ldap"
        await db.commit()
        return await db.get(User, u.id)


def _entry(u, groups=()):
    return ldap.Entry(dn=f"uid=u{u.id},ou=people,dc=example,dc=test", ldap_id=u.ldap_id, email=u.email,
                      groups=frozenset(groups))


async def _sync(ids):
    async with sessionmaker()() as db:
        return await ldap.sync(db, sorted(ids))


async def test_one_account_alone_is_not_turned_off_by_the_check(app, cfg, table):
    u = await _account()
    table[u.ldap_id] = None  # gone, or a wrong base: the check cannot tell
    assert await _sync({u.id}) == {"skipped": ldap.SKIP_ALL_OFF}
    assert not (await _get(u.id)).disabled


async def test_a_misspelt_allowed_group_turns_nobody_off(app, cfg, table):
    cfg(ldap_allowed_groups="stafff")
    a, b = await _account(), await _account()
    table[a.ldap_id], table[b.ldap_id] = _entry(a, [STAFF]), _entry(b, [STAFF])
    assert await _sync({a.id, b.id}) == {"skipped": ldap.SKIP_ALL_OFF}
    assert not (await _get(a.id)).disabled and not (await _get(b.id)).disabled


async def test_unreadable_groups_change_nothing_while_a_group_rule_is_set(app, cfg, table):
    from mailr.core import health

    cfg(ldap_allowed_groups="", ldap_admin_groups="admins")
    adm = await _account(role="admin", groups=["admins"])
    other = await _account(role="admin", groups=["admins"])
    user = await _account(groups=["staff"])
    for u in (adm, other, user):
        table[u.ldap_id] = _entry(u)  # found, with no groups: memberOf not readable
    assert await _sync({adm.id, other.id, user.id}) == {"skipped": ldap.SKIP_NO_GROUPS}
    for u in (adm, other):
        row = await _get(u.id)
        assert row.role == "admin" and row.idp_groups == ["admins"]
    assert (await _get(user.id)).idp_groups == ["staff"]
    ok, detail, warn = await health.check_directory()
    assert ok is False and warn is True and "group" in str(detail)


async def test_without_a_group_rule_unread_groups_are_kept(app, cfg, table):
    from mailr.core import health

    cfg(ldap_allowed_groups="")
    a, b = await _account(groups=["staff"]), await _account(groups=["sales"])
    table[a.ldap_id], table[b.ldap_id] = _entry(a), _entry(b)
    stats = await _sync({a.id, b.id})
    assert stats["groups"] == "kept" and stats["disabled"] == 0
    assert (await _get(a.id)).idp_groups == ["staff"] and (await _get(b.id)).idp_groups == ["sales"]
    ok, _detail, warn = await health.check_directory()
    assert ok is True and warn is True


# ---------------------------------------------------------------- what is kept while an account is off


async def test_tokens_and_sessionless_push_targets_survive_a_turn_off(app):
    from conftest import make_db_user

    from mailr.core.auth import create_token

    u = await make_db_user()
    async with sessionmaker()() as db:
        raw, tok = await create_token(db, await db.get(User, u.id), "agent", ["read"])
        db.add(Session(id=uuid.uuid4().hex, user_id=u.id, csrf="x", expires_at=_later()))
        db.add(PushTarget(user_id=u.id, kind="ntfy", endpoint=f"https://ntfy.test/{uuid.uuid4().hex}", events=[]))
        await db.commit()
    bearer = {"Authorization": f"Bearer {raw}"}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        assert (await c.get(f"{API}/me", headers=bearer)).status_code == 200
        await _set_disabled(u.id, True)
        assert (await c.get(f"{API}/me", headers=bearer)).status_code == 401
        async with sessionmaker()() as db:
            assert not (await db.get(ApiToken, tok.id)).revoked
            assert not (await db.execute(select(Session).where(Session.user_id == u.id))).first()
            assert (await db.execute(select(PushTarget).where(PushTarget.user_id == u.id))).first()
        await _set_disabled(u.id, False)
        assert (await c.get(f"{API}/me", headers=bearer)).status_code == 200


async def test_no_push_reaches_an_account_that_is_off(app, monkeypatch):
    from conftest import make_db_user

    from mailr.core import push

    sent = []

    async def deliver(t, *a, **k):
        sent.append(t.id)
        return True

    monkeypatch.setattr(push, "deliver", deliver)
    u = await make_db_user()
    async with sessionmaker()() as db:
        db.add(PushTarget(user_id=u.id, kind="unifiedpush", endpoint=f"https://up.test/{uuid.uuid4().hex}",
                          events=[]))
        await db.commit()
    await _set_disabled(u.id, True)
    await push.push_approval_decided({"user_id": u.id, "ids": [1], "outcome": "approved"}, None)
    assert sent == []
    await _set_disabled(u.id, False)
    await push.push_approval_decided({"user_id": u.id, "ids": [1], "outcome": "approved"}, None)
    assert len(sent) == 1


# ---------------------------------------------------------------- work for an account that is off


async def _connector(uid, **kw):
    async with sessionmaker()() as db:
        c = Connector(user_id=uid, kind="imap", name="x", mode="mirror", enabled=True, status="idle", **kw)
        db.add(c)
        await db.commit()
        return c.id


async def test_mail_accounts_pause_while_the_account_is_off(app):
    from conftest import make_db_user

    from mailr.connectors import runner

    u = await make_db_user()
    cid = await _connector(u.id)
    try:
        async with sessionmaker()() as db:
            assert cid in (await runner._wanted(db))[1]
        await _set_disabled(u.id, True)
        async with sessionmaker()() as db:
            assert cid not in (await runner._wanted(db))[1]
        await _set_disabled(u.id, False)
        async with sessionmaker()() as db:
            assert cid in (await runner._wanted(db))[1]
    finally:
        async with sessionmaker()() as db:
            await db.execute(text("DELETE FROM connectors WHERE id=:i"), {"i": cid})
            await db.commit()


async def test_a_scheduled_send_waits_while_the_account_is_off(app):
    from conftest import make_db_user

    from mailr.core import sendgate
    from mailr.core.jobs import enqueue
    from mailr.models import Identity, Job, Outbox

    u = await make_db_user()
    async with sessionmaker()() as db:
        ident = Identity(user_id=u.id, email=u.email, name="Me", is_default=True, receives=[])
        db.add(ident)
        await db.flush()
        ob = Outbox(user_id=u.id, identity_id=ident.id, payload={"subject": "later"}, recipients=["a@example.com"],
                    status="queued", send_at=datetime.now(UTC) - timedelta(minutes=1))
        db.add(ob)
        await db.flush()
        oid = ob.id
        await enqueue(db, "outbox.send", {"outbox_id": oid}, user_id=u.id,
                      run_at=datetime.now(UTC) + timedelta(seconds=account_state.OFF_WAIT_SECONDS))
        await db.commit()
    await _set_disabled(u.id, True)
    with pytest.raises(Retry) as held:
        await sendgate.send_job({"outbox_id": oid}, None)
    assert held.value.delay == account_state.OFF_WAIT_SECONDS
    async with sessionmaker()() as db:
        assert (await db.get(Outbox, oid)).status == "queued"  # neither failed nor dropped
    await _set_disabled(u.id, False)
    async with sessionmaker()() as db:  # turned on again: the held job is brought forward
        run_at = (await db.execute(select(Job.run_at).where(
            Job.kind == "outbox.send", Job.user_id == u.id, Job.status == "queued"))).scalar_one()
        assert run_at <= datetime.now(UTC) + timedelta(seconds=5)
        await db.execute(text("DELETE FROM jobs WHERE user_id=:u"), {"u": u.id})
        await db.commit()


async def test_changes_for_the_provider_and_approved_actions_wait(app):
    from conftest import make_db_user

    from mailr.connectors import tasks as ctasks
    from mailr.core import permissions
    from mailr.models import PendingAction

    u = await make_db_user()
    cid = await _connector(u.id)
    async with sessionmaker()() as db:
        pa = PendingAction(user_id=u.id, subject="token:1", actor="agent", action="mail.send", payload={}, preview={},
                           status="approved", expires_at=_later())
        db.add(pa)
        await db.commit()
        pid = pa.id
    await _set_disabled(u.id, True)
    try:
        with pytest.raises(Retry):
            await ctasks.write_back({"connector_id": cid, "message_ids": [], "change": {"seen": True}}, None)
        with pytest.raises(Retry):
            await permissions.execute_job({"pending_id": pid}, None)
        async with sessionmaker()() as db:
            assert (await db.get(PendingAction, pid)).status == "approved"
    finally:
        async with sessionmaker()() as db:
            await db.execute(text("DELETE FROM connectors WHERE id=:i"), {"i": cid})
            await db.commit()


async def test_forwards_away_replies_and_reminders_are_skipped(app, monkeypatch):
    from conftest import make_db_user

    from mailr.calendar import planner
    from mailr.core import forwarding, tasks, vacation
    from mailr.models import Message, ReminderSchedule

    u = await make_db_user()
    async with sessionmaker()() as db:
        m = Message(user_id=u.id, subject="hi", from_email="x@example.com", label_ids=[])
        db.add(m)
        r = ReminderSchedule(user_id=u.id, key=f"k-{uuid.uuid4().hex[:6]}", kind="t", title="Call",
                             fire_at=datetime.now(UTC))
        db.add(r)
        await db.commit()
        mid, rid, fire_at = m.id, r.id, r.fire_at.isoformat()
    asked = []

    async def may_forward_to(*a):
        asked.append(a)
        return True

    monkeypatch.setattr(forwarding, "may_forward_to", may_forward_to)
    monkeypatch.setattr(vacation, "active", lambda user: asked.append("vacation") or None)
    delivered = []

    async def _deliver(*a, **k):
        delivered.append(a)

    monkeypatch.setattr(planner, "_deliver", _deliver)

    async def relevant(*a):
        return True

    monkeypatch.setattr(planner, "_still_relevant", relevant)  # a reminder that would be delivered
    await _set_disabled(u.id, True)
    await tasks.rules_forward({"message_id": mid, "to": "me@example.net"}, None)
    await vacation.vacation_reply({"message_id": mid}, None)
    await planner.fire({"id": rid, "fire_at": fire_at}, None)
    assert asked == [] and delivered == []
    async with sessionmaker()() as db:
        assert (await db.get(ReminderSchedule, rid)).fired_at is not None  # not delivered later either


async def test_speakr_is_not_synced_for_an_account_that_is_off(app):
    from conftest import make_db_user

    from mailr.integrations.speakr import store as speakr_store
    from mailr.integrations.speakr import sync as speakr_sync

    u = await make_db_user()
    async with sessionmaker()() as db:
        c = Connector(user_id=u.id, kind=speakr_store.KIND, name="Speakr", mode="mirror", enabled=True, status="idle")
        db.add(c)
        await db.commit()
        cid = c.id
    await _set_disabled(u.id, True)
    try:
        assert await speakr_sync.sync_connector(cid) == {"skipped": "account off"}
    finally:
        async with sessionmaker()() as db:
            await db.execute(text("DELETE FROM connectors WHERE id=:i"), {"i": cid})
            await db.commit()


# ---------------------------------------------------------------- the native hand-over


async def test_the_hand_over_keeps_the_single_sign_on_link(app):
    import base64
    import hashlib
    import secrets

    from conftest import make_db_user

    from mailr.core.auth import create_session

    u = await make_db_user()
    async with sessionmaker()() as db:
        raw, s = await create_session(db, await db.get(User, u.id), "mailr-android/0.6", "10.0.0.2",
                                      device="android", oidc_sid="sid-handover", sso_native=True,
                                      sso_at=datetime.now(UTC) - timedelta(hours=20))
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        c.cookies.set("mailr_session", raw)
        r = await c.post(f"{API}/auth/handover", json={"app": "notes", "challenge": challenge, "device_name": "P"},
                         headers={"X-CSRF-Token": s.csrf})
        assert r.status_code == 200, r.text
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.post(f"{API}/auth/handover/redeem", json={"token": r.json()["token"], "verifier": verifier})
        assert r.status_code == 200, r.text
    async with sessionmaker()() as db:
        rows = list((await db.execute(select(Session).where(Session.user_id == u.id))).scalars())
    assert sorted(x.oidc_sid for x in rows) == ["sid-handover", "sid-handover"]
    # A phone session past the web limit still hands over; the new one is a phone session too,
    # with the time of the provider's sign-in.
    assert all(x.sso_native for x in rows) and len({x.sso_at for x in rows}) == 1


# ---------------------------------------------------------------- the admin list


async def test_the_admin_list_marks_accounts_the_directory_check_turned_off(app):
    from conftest import _signed_in, make_db_user

    admin = await make_db_user(role="admin")
    u = await make_db_user()
    async with sessionmaker()() as db:
        row = await db.get(User, u.id)
        row.disabled, row.directory_disabled = True, True
        await db.commit()
    c = await _signed_in(app, admin)
    try:
        items = (await c.get(f"{API}/admin/users", params={"q": u.email})).json()["items"]
    finally:
        await c.aclose()
    assert [(i["id"], i["directory_disabled"]) for i in items] == [(u.id, True)]
