"""An approved send waits the user's undo window, as their own Send does, so a misclick on
Allow once can still be taken back."""
from datetime import UTC, datetime, timedelta

from sqlalchemy import update

from mailr.core import permissions, publicid
from mailr.db import session_scope
from mailr.models import Connector, Identity, Outbox, PendingAction, User


async def _ident(user) -> int:
    async with session_scope() as db:
        c = Connector(user_id=user.id, kind="imap", name="acct", mode="mirror", config={"smtp": {"host": "x"}},
                      state={}, enabled=False)
        db.add(c)
        await db.flush()
        i = Identity(user_id=user.id, email="me@example.com", name="Me", connector_id=c.id, is_default=True)
        db.add(i)
        await db.flush()
        return i.id


async def _asked_to_send(user, ident, draft_id=None) -> tuple[int, int]:
    """Ambrose's request to send, waiting for approval: (outbox id, approval id)."""
    async with session_scope() as db:
        ob = Outbox(user_id=user.id, identity_id=ident, subject="assistant",
                    draft_jmap_id=str(draft_id) if draft_id else None, payload={"subject": "Re: Quote"},
                    recipients=["marco@example.org"], send_at=datetime.now(UTC), status="awaiting_approval")
        db.add(ob)
        await db.flush()
        pa = PendingAction(user_id=user.id, subject="assistant", action="mail.send", payload={"outbox_id": ob.id},
                           expires_at=datetime.now(UTC) + timedelta(days=1))
        db.add(pa)
        await db.flush()
        return ob.id, pa.id

API = "/api/v1"


async def test_approved_send_waits_the_undo_window(client, user):
    async with session_scope() as db:
        await db.execute(update(User).where(User.id == user.id).values(settings={**(user.settings or {}), "undo_send_seconds": 20}))
    ident = await _ident(user)
    oid, aid = await _asked_to_send(user, ident)
    before = datetime.now(UTC)
    r = await client.post(f"{API}/approvals/{publicid.encode('approval', aid)}/decide", json={"decision": "approve"})
    assert r.status_code == 200, r.text
    await permissions.execute_job({"pending_id": aid}, None)
    async with session_scope() as db:
        ob = await db.get(Outbox, oid)
        assert ob.status == "queued"
        assert ob.send_at >= before + timedelta(seconds=19)
    # Undo (cancel) still works in that window.
    r = await client.post(f"{API}/outbox/{oid}/cancel")
    assert r.status_code == 200, r.text


async def test_a_later_scheduled_time_is_kept(client, user):
    ident = await _ident(user)
    oid, aid = await _asked_to_send(user, ident)
    later = datetime.now(UTC) + timedelta(hours=3)
    async with session_scope() as db:
        await db.execute(update(Outbox).where(Outbox.id == oid).values(send_at=later))
    await client.post(f"{API}/approvals/{publicid.encode('approval', aid)}/decide", json={"decision": "approve"})
    await permissions.execute_job({"pending_id": aid}, None)
    async with session_scope() as db:
        assert abs(((await db.get(Outbox, oid)).send_at - later).total_seconds()) < 1
