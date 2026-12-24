"""A draft whose send waits to go out (undo window, scheduled, waiting for approval).

The send goes out with the content it was given, so the draft cannot change until the
send is cancelled (PUT /drafts/{id} is 409). Such a draft is listed in the Outbox or
Scheduled, not in Drafts, and the Drafts number leaves it out. Undo of a send made before
the first autosave saves the message as a draft (POST /outbox/{id}/cancel?reopen=true)."""

from datetime import UTC, datetime, timedelta

from mailr.db import session_scope
from mailr.models import Connector, Identity

API = "/api/v1"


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


def _payload(ident: int, text: str) -> dict:
    return {"identity_id": ident, "to": [{"email": "marco@example.org", "name": "Marco"}],
            "subject": "Quote", "html": f"<p>{text}</p>", "attachments": []}


async def _drafts(client) -> list[int]:
    r = await client.get(f"{API}/conversations", params={"view": "drafts"})
    assert r.status_code == 200, r.text
    return [c["id"] for c in r.json()["items"]]


async def _drafts_number(client) -> int:
    return (await client.get(f"{API}/counts")).json()["views"]["drafts"]["total"]


async def test_a_scheduled_draft_cannot_change_and_is_not_in_drafts(client, user):
    ident = await _ident(user)
    r = await client.post(f"{API}/drafts", json={"payload": _payload(ident, "First version")})
    assert r.status_code == 200, r.text
    draft = r.json()["draft"]
    conv = draft["conversation_id"]
    assert conv in await _drafts(client) and await _drafts_number(client) == 1

    later = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    r = await client.post(f"{API}/send", json={"payload": _payload(ident, "First version"), "draft_id": draft["id"],
                                               "send_at": later})
    assert r.status_code == 200, r.text
    ob = r.json()["outbox"]

    # Listed in Scheduled only.
    assert conv not in await _drafts(client) and await _drafts_number(client) == 0
    got = (await client.get(f"{API}/drafts/{draft['id']}")).json()
    assert got["pending_send"]["id"] == ob["id"] and got["pending_send"]["status"] == "queued"

    # A change would be lost: refused.
    r = await client.put(f"{API}/drafts/{draft['id']}", json={"payload": _payload(ident, "EDITED AFTER SCHEDULING")})
    assert r.status_code == 409, r.text
    assert r.json()["code"] == "outbox.draft_pending"
    got = (await client.get(f"{API}/drafts/{draft['id']}")).json()
    assert "First version" in got["payload"]["html"]

    # Cancelled (Edit in Scheduled): the draft is back in Drafts and can change.
    r = await client.post(f"{API}/outbox/{ob['id']}/cancel", params={"reopen": "true"})
    assert r.status_code == 200, r.text
    assert r.json()["draft_id"] == draft["id"]
    assert conv in await _drafts(client) and await _drafts_number(client) == 1
    assert (await client.get(f"{API}/drafts/{draft['id']}")).json()["pending_send"] is None
    r = await client.put(f"{API}/drafts/{draft['id']}", json={"payload": _payload(ident, "Second version")})
    assert r.status_code == 200, r.text


async def test_a_draft_in_the_undo_window_is_not_in_drafts(client, user):
    ident = await _ident(user)
    draft = (await client.post(f"{API}/drafts", json={"payload": _payload(ident, "Hello")})).json()["draft"]
    r = await client.post(f"{API}/send", json={"payload": _payload(ident, "Hello"), "draft_id": draft["id"]})
    assert r.status_code == 200, r.text
    ob = r.json()["outbox"]
    assert ob["status"] == "queued"
    assert draft["conversation_id"] not in await _drafts(client) and await _drafts_number(client) == 0
    assert (await client.post(f"{API}/outbox/{ob['id']}/cancel")).status_code == 200
    assert draft["conversation_id"] in await _drafts(client)


async def test_undo_of_a_send_with_no_draft_saves_one(client, user):
    ident = await _ident(user)
    r = await client.post(f"{API}/send", json={"payload": _payload(ident, "Typed quickly")})
    assert r.status_code == 200, r.text
    ob = r.json()["outbox"]
    assert ob["draft_id"] is None and await _drafts(client) == []

    r = await client.post(f"{API}/outbox/{ob['id']}/cancel", params={"reopen": "true"})
    assert r.status_code == 200, r.text
    did = r.json()["draft_id"]
    assert did is not None
    got = (await client.get(f"{API}/drafts/{did}")).json()
    assert "Typed quickly" in got["payload"]["html"] and got["payload"]["subject"] == "Quote"
    assert got["draft"]["conversation_id"] in await _drafts(client)


async def test_a_plain_cancel_saves_no_draft(client, user):
    ident = await _ident(user)
    ob = (await client.post(f"{API}/send", json={"payload": _payload(ident, "Gone")})).json()["outbox"]
    r = await client.post(f"{API}/outbox/{ob['id']}/cancel")
    assert r.status_code == 200 and r.json()["draft_id"] is None
    assert await _drafts(client) == []


async def test_undo_puts_the_sent_text_into_the_saved_draft(client, user):
    """Text typed after the last autosave went out with the send: Undo reopens the draft with it, so the
    window opens the draft by id and its version (no 'Updated by' merge with the older copy)."""
    ident = await _ident(user)
    draft = (await client.post(f"{API}/drafts", json={"payload": _payload(ident, "Older text")})).json()["draft"]
    r = await client.post(f"{API}/send", json={"payload": _payload(ident, "Newer text"), "draft_id": draft["id"]})
    assert r.status_code == 200, r.text
    ob = r.json()["outbox"]
    r = await client.post(f"{API}/outbox/{ob['id']}/cancel", params={"reopen": "true"})
    assert r.status_code == 200, r.text
    assert r.json()["draft_id"] == draft["id"]
    got = (await client.get(f"{API}/drafts/{draft['id']}")).json()
    assert "Newer text" in got["payload"]["html"]
    assert got["version"] is not None
