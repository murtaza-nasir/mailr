"""What an approval card is about (agent/present.py open_target): the card's `open` field, so its
heading can open the item. Set from the action, its payload and, once it ran, its result; null when
nothing can be opened (many items, a setting, an item not made yet, or one that is gone)."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from helpers.agent import _ingest, _setup_identity, _token_client
from helpers.agent_approvals import _decide
from helpers.calendar import _connect
from helpers.public_ids import pub  # noqa: F401
from sqlalchemy import select, update

from mailr.agent import present
from mailr.db import sessionmaker
from mailr.models import Identity, Message, Outbox


def _pa(user, action, payload=None, result=None, status="pending"):
    return SimpleNamespace(user_id=user.id, action=action, payload=payload or {}, result=result, status=status)


async def _open(pa):
    async with sessionmaker()() as db:
        return await present.open_target(db, pa)


async def _reply_to(pa):
    async with sessionmaker()() as db:
        return await present.reply_target(db, pa)


async def _draft_of(user, subject):
    async with sessionmaker()() as db:
        m = (await db.execute(select(Message).where(Message.user_id == user.id, Message.draft.is_(True),
                                                    Message.subject == subject))).scalars().one()
        return m.id, m.conversation_id


async def test_mail_actions_open_their_one_conversation(client, user, raw):
    m1, conv = await _ingest(user.id, raw("Room booking", msgid="<rb1@x.example>"))
    m2, _ = await _ingest(user.id, raw("Re: Room booking", msgid="<rb2@x.example>", irt="<rb1@x.example>"))
    m3, other = await _ingest(user.id, raw("Something else"))
    assert other != conv
    for action, verb in (("mail.label", "archive"), ("mail.trash", "trash"), ("mail.spam", "spam")):
        want = {"kind": "conversation", "id": conv}
        assert await _open(_pa(user, action, {"action": verb, "message_ids": [m1, m2]})) == want
        assert await _open(_pa(user, action, {"action": verb, "message_ids": [m1]}, {"affected": 1}, "executed")) == want
    # Two conversations, a cleanup plan or a review: many items, nothing to open.
    assert await _open(_pa(user, "mail.label", {"action": "archive", "message_ids": [m1, m3]})) is None
    assert await _open(_pa(user, "mail.trash", {"op": "cleanup", "action": "trash", "conversation_ids": [conv]})) is None
    assert await _open(_pa(user, "mail.unsubscribe", {"message_id": m3})) == {"kind": "conversation", "id": other}
    # Deleted forever: gone.
    async with sessionmaker()() as db:
        await db.execute(update(Message).where(Message.id == m3).values(deleted=True))
        await db.commit()
    assert await _open(_pa(user, "mail.delete", {"action": "delete_forever", "message_ids": [m3]}, {"affected": 1},
                           "executed")) is None


async def test_drafts_open_the_draft_before_and_after(client, user, raw):
    _, me = await _setup_identity(user)
    parent, conv = await _ingest(user.id, raw("Budget", to=me))
    r = await client.post("/api/v1/drafts", json={"payload": {"to": [{"email": "a@x.example", "name": ""}],
                                                              "subject": "Budget plan", "html": "<p>Hi</p>",
                                                              "cc": [], "bcc": [], "attachments": []}})
    assert r.status_code == 200, r.text
    did, dconv = await _draft_of(user, "Budget plan")
    want = {"kind": "draft", "id": did, "conversation_id": dconv}
    # A change to a saved draft, waiting and done.
    assert await _open(_pa(user, "mail.draft", {"op": "save", "draft_id": did, "payload": {}})) == want
    # A new draft: its id is only in the result.
    new = {"op": "save", "payload": {"subject": "Budget plan"}}
    assert await _open(_pa(user, "mail.draft", new)) is None
    assert await _open(_pa(user, "mail.draft", new, {"draft_id": did, "conversation_id": dconv}, "executed")) == want
    # A result that names a draft is read only once the request ran.
    assert await _open(_pa(user, "mail.draft", new, {"draft_id": did}, "denied")) is None
    # A new reply, not saved yet: nothing to open (the card shows its text); the email it answers
    # is its own link (reply_target), until the draft is saved.
    reply = {"op": "save", "payload": {"subject": "Re: Budget", "in_reply_to_message_id": parent}}
    assert await _open(_pa(user, "mail.draft", reply)) is None
    assert await _reply_to(_pa(user, "mail.draft", reply)) == {"kind": "conversation", "id": conv, "subject": "Budget",
                                                                "forward": False}
    fwd = {"op": "save", "payload": {"subject": "Fwd: Budget", "forward_of_message_id": parent}}
    assert (await _reply_to(_pa(user, "mail.draft", fwd)))["forward"] is True
    assert await _reply_to(_pa(user, "mail.draft", reply, {"draft_id": did, "conversation_id": dconv}, "executed")) is None
    assert await _reply_to(_pa(user, "mail.draft", {"op": "save", "draft_id": did, "payload": reply["payload"]})) is None
    assert await _reply_to(_pa(user, "mail.draft", new)) is None
    # A brief rewrite is not a draft.
    assert await _open(_pa(user, "mail.draft", {"op": "brief", "run_id": 1})) is None
    # The draft is gone (sent): its conversation, while that is there.
    async with sessionmaker()() as db:
        await db.execute(update(Message).where(Message.id == did).values(draft=False))
        await db.commit()
    done = {"draft_id": did, "conversation_id": dconv}
    assert await _open(_pa(user, "mail.draft", new, done, "executed")) == {"kind": "conversation", "id": dconv}


async def test_a_send_opens_its_conversation(client, user, raw):
    _, me = await _setup_identity(user)
    _, conv = await _ingest(user.id, raw("Lunch", to=me))
    async with sessionmaker()() as db:
        iid = (await db.execute(select(Identity.id).where(Identity.user_id == user.id))).scalars().first()
        now = datetime.now(UTC)
        reply = Outbox(user_id=user.id, identity_id=iid, conversation_id=conv, payload={}, recipients=["a@x.example"],
                       send_at=now, status="awaiting_approval", mime_message_id="<reply-1@x.example>")
        fresh = Outbox(user_id=user.id, identity_id=iid, payload={}, recipients=["a@x.example"], send_at=now,
                       status="awaiting_approval", mime_message_id="<new-1@x.example>")
        db.add_all([reply, fresh])
        await db.commit()
        rid, fid = reply.id, fresh.id
    assert await _open(_pa(user, "mail.send", {"outbox_id": rid})) == {"kind": "conversation", "id": conv}
    # A new message: nothing to open until it is sent; then the conversation of the sent copy.
    assert await _open(_pa(user, "mail.send", {"outbox_id": fid})) is None
    _, sent_conv = await _ingest(user.id, raw("Hello", frm=f"Me <{me}>", msgid="<new-1@x.example>"),
                                 source="send", roles=["sent"])
    async with sessionmaker()() as db:
        await db.execute(update(Outbox).where(Outbox.id == fid).values(status="sent"))
        await db.commit()
    assert await _open(_pa(user, "mail.send", {"outbox_id": fid}, {"status": "queued"}, "executed")) \
        == {"kind": "conversation", "id": sent_conv}


async def test_tasks_and_events(client, user):
    await _connect(client)
    t = (await client.post("/api/v1/tasks", json={"summary": "Book the room"})).json()
    want = {"kind": "task", "id": t["uid"]}
    assert await _open(_pa(user, "tasks.update", {"uid": t["uid"], "changes": {"summary": "x"}})) == want
    assert await _open(_pa(user, "tasks.complete", {"uid": t["uid"]}, {"uid": t["uid"]}, "executed")) == want
    # A new task exists only after it ran.
    assert await _open(_pa(user, "tasks.create", {"summary": "Book the room"})) is None
    assert await _open(_pa(user, "tasks.create", {"summary": "Book the room"}, t, "executed")) == want
    # A whole list of tasks: many items.
    assert await _open(_pa(user, "tasks.bulk", {"op": "bulk", "uids": [t["uid"]]})) is None
    assert (await client.delete(f"/api/v1/tasks/{t['uid']}")).status_code == 200
    assert await _open(_pa(user, "tasks.delete", {"uid": t["uid"]}, {"ok": True}, "executed")) is None

    start = (datetime.now(UTC) + timedelta(days=3)).replace(minute=0, second=0, microsecond=0)
    ev = (await client.post("/api/v1/calendar/events", json={"summary": "Planning", "start": start.isoformat()})).json()
    want = {"kind": "event", "id": ev["uid"]}
    assert await _open(_pa(user, "calendar.update", {"uid": ev["uid"], "changes": {}})) == want
    assert await _open(_pa(user, "calendar.update", {"uid": ev["uid"], "occurrence": "20270101T090000Z"})) \
        == {**want, "occurrence": "20270101T090000Z"}
    assert await _open(_pa(user, "calendar.create", {"summary": "Planning"})) is None
    assert await _open(_pa(user, "calendar.create", {"summary": "Planning"}, ev, "executed")) == want
    # A task's UID is not an event.
    assert await _open(_pa(user, "calendar.update", {"uid": t["uid"]})) is None
    assert (await client.delete(f"/api/v1/calendar/events/{ev['uid']}")).status_code == 200
    assert await _open(_pa(user, "calendar.delete", {"uid": ev["uid"]}, {"ok": True}, "executed")) is None


async def test_notes(client, user):
    a = (await client.post("/api/v1/notes", json={"kind": "text", "title": "Packing"})).json()["note"]
    b = (await client.post("/api/v1/notes", json={"kind": "text", "title": "Menu"})).json()["note"]
    want = {"kind": "note", "id": a["id"]}
    edit = {"ops": [{"op": "note.edit", "note": a["id"], "args": {"title": "Packing list"}}]}
    assert await _open(_pa(user, "notes.edit", edit)) == want
    made = {"ok": True, "results": [{"op": "note.create", "ok": True, "note": a["id"]}]}
    assert await _open(_pa(user, "notes.create", {"ops": [{"op": "note.create", "note": None, "args": {}}]})) is None
    assert await _open(_pa(user, "notes.create", {"ops": [{"op": "note.create", "note": None, "args": {}}]}, made,
                           "executed")) == want
    two = {"ops": [{"op": "note.state", "note": a["id"], "args": {}}, {"op": "note.state", "note": b["id"], "args": {}}]}
    assert await _open(_pa(user, "notes.labels", two)) is None
    assert (await client.delete(f"/api/v1/notes/{a['id']}")).status_code == 200
    assert await _open(_pa(user, "notes.delete", {"ops": [{"op": "note.trash", "note": a["id"]}]})) is None


async def test_nothing_to_open(client, user, admin_client, raw):
    assert await _open(_pa(user, "prefs.write", {"settings": {"x": 1}})) is None
    assert await _open(_pa(user, "labels.write", {"op": "label.create", "name": "Travel"})) is None
    assert await _open(_pa(user, "web.search", {"q": "x"})) is None
    # Another account's conversation is never named.
    m, _ = await _ingest(user.id, raw("Mine"))
    other = SimpleNamespace(user_id=user.id + 10_000_000, action="mail.label", payload={"action": "archive",
                            "message_ids": [m]}, result=None, status="pending")
    assert await _open(other) is None
    # A broken payload never breaks the card.
    assert await _open(_pa(user, "mail.label", {"action": "archive", "message_ids": "x"})) is None


async def test_the_card_has_open_with_public_ids(pub, client, user):
    """Through the API: a token's new task has nothing to open while it waits, and the task once it
    ran. A conversation or draft id is given out as a public id."""
    await _connect(client)
    r = await client.post("/api/v1/tokens", json={"name": "helper", "scopes": ["read", "calendar"]})
    agent = _token_client(client, r.json()["token"])
    r = await agent.post("/api/v1/tasks", json={"summary": "Call the venue"})
    assert r.status_code == 202, r.text
    aid = r.json()["approval"]["id"]
    card = (await client.get(f"/api/v1/approvals/{aid}")).json()
    assert card["open"] is None
    await _decide(user.id, pub.decode("approval", aid))
    card = (await client.get(f"/api/v1/approvals/{aid}")).json()
    assert card["status"] == "executed"
    assert card["open"]["kind"] == "task" and card["open"]["id"]
    assert [c["open"] for c in (await client.get("/api/v1/approvals", params={"status": "all"})).json()
            if c["id"] == aid] == [card["open"]]
    await agent.aclose()
    out = pub.out({"open": {"kind": "draft", "id": pub.MsgId(5), "conversation_id": pub.ConvId(7)}})
    assert out["open"]["id"] == pub.encode("message", 5) and out["open"]["conversation_id"] == pub.encode("conversation", 7)
