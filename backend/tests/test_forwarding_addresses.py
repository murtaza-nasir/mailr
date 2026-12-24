"""Forwarding addresses for filters: add an address, a code goes to it, the code
verifies it, and a filter's "Forward it to" takes it. An admin setting (Admin, on by default)
turns the verification requirement off, so filters forward to any address. Local-only mail,
Spam, Trash and blocked senders are never forwarded either way; forwards still go through the
send gate (core/tasks.py rules_forward)."""
import re

from helpers.agent import _ingest, _setup_identity
from sqlalchemy import select

from mailr.db import sessionmaker
from mailr.models import Outbox

GMAIL_XML = b"""<?xml version='1.0' encoding='UTF-8'?>
<feed xmlns='http://www.w3.org/2005/Atom' xmlns:apps='http://schemas.google.com/apps/2006'>
<entry><category term='filter'></category><title>Mail Filter</title>
<apps:property name='from' value='billing@vendor.example'/>
<apps:property name='forwardTo' value='books@accountant.example'/>
</entry></feed>"""


async def _code_for(user_id, addr):
    async with sessionmaker()() as db:
        ob = (await db.execute(select(Outbox).where(Outbox.user_id == user_id, Outbox.recipients.contains([addr]))
                               .order_by(Outbox.id.desc()))).scalars().first()
    return re.search(r"(\d{6})", ob.payload["subject"]).group(1)


async def test_add_verify_and_use_a_forwarding_address(client, user):
    await _setup_identity(user)
    rule = {"query": "from:billing@vendor.example", "actions": {"forward_to": "books@accountant.example"}}
    r = await client.post("/api/v1/rules", json=rule)
    assert r.status_code == 400 and r.json()["code"] == "forwarding.not_verified"
    assert (await client.get("/api/v1/forwarding/policy")).json() == {"verification_required": True}
    r = await client.post("/api/v1/forwarding", json={"email": "Books@Accountant.example"})
    assert r.status_code == 200 and r.json()["verified"] is False
    code = await _code_for(user.id, "books@accountant.example")
    r = await client.post("/api/v1/forwarding/verify", json={"email": "books@accountant.example", "code": code})
    assert r.status_code == 200 and r.json()["verified"] is True
    r = await client.post("/api/v1/rules", json=rule)
    assert r.status_code in (200, 201), r.text
    listed = (await client.get("/api/v1/forwarding")).json()
    assert [(f["email"], f["verified"]) for f in listed] == [("books@accountant.example", True)]
    assert (await client.delete("/api/v1/forwarding/books@accountant.example")).status_code == 200
    assert (await client.get("/api/v1/forwarding")).json() == []


async def test_admin_can_turn_verification_off(client, user, admin_client, raw):
    from mailr.core.tasks import rules_forward

    _, me = await _setup_identity(user)
    r = await client.put("/api/v1/admin/policies", json={"forwarding_verification": False})
    assert r.status_code == 403  # admins only
    r = await admin_client.put("/api/v1/admin/policies", json={"forwarding_verification": False})
    assert r.status_code == 200 and r.json()["forwarding_verification"] is False
    try:
        assert (await client.get("/api/v1/forwarding/policy")).json() == {"verification_required": False}
        rule = {"query": "from:billing@vendor.example", "actions": {"forward_to": "Books@Accountant.example"}}
        r = await client.post("/api/v1/rules", json=rule)
        assert r.status_code in (200, 201), r.text
        assert r.json()["actions"]["forward_to"] == "books@accountant.example"
        bad = await client.post("/api/v1/rules", json={"query": "from:x", "actions": {"forward_to": "not an address"}})
        assert bad.status_code == 400
        mid, _ = await _ingest(user.id, raw("Invoice", frm="Vendor <billing@vendor.example>", to=me))
        await rules_forward({"message_id": mid, "to": "books@accountant.example"}, None)
        async with sessionmaker()() as db:
            rows = (await db.execute(select(Outbox).where(Outbox.user_id == user.id,
                                                          Outbox.recipients.contains(["books@accountant.example"])))).scalars().all()
        assert len(rows) == 1 and rows[0].payload["_system"] == {"auto_forward": True}
        # Gmail filters keep their forward when no verification is needed.
        r = await client.post("/api/v1/rules/import-gmail", files={"file": ("f.xml", GMAIL_XML, "text/xml")})
        assert r.status_code == 200 and r.json()["forwarding_needs_verification"] == []
    finally:
        await admin_client.put("/api/v1/admin/policies", json={"forwarding_verification": True})
    # On again: an address nobody verified is not forwarded to.
    mid2, _ = await _ingest(user.id, raw("Invoice 2", frm="Vendor <billing@vendor.example>", to=me))
    await rules_forward({"message_id": mid2, "to": "books@accountant.example"}, None)
    async with sessionmaker()() as db:
        rows = (await db.execute(select(Outbox).where(Outbox.user_id == user.id,
                                                      Outbox.recipients.contains(["books@accountant.example"])))).scalars().all()
    assert len(rows) == 1


async def test_local_only_mail_is_never_forwarded_without_verification(client, user, admin_client, raw):
    from mailr.core.tasks import rules_forward

    lid, me_l = await _setup_identity(user, data_class="local_only")
    await admin_client.put("/api/v1/admin/policies", json={"forwarding_verification": False})
    try:
        mid, _ = await _ingest(user.id, raw("Private", frm="Vendor <billing@vendor.example>", to=me_l), connector_id=lid)
        await rules_forward({"message_id": mid, "to": "books@accountant.example"}, None)
        async with sessionmaker()() as db:
            rows = (await db.execute(select(Outbox).where(Outbox.user_id == user.id))).scalars().all()
        assert rows == []
    finally:
        await admin_client.put("/api/v1/admin/policies", json={"forwarding_verification": True})
