"""GET /compose/reply: who a reply goes to, and what a forward takes along.

Reply all to a message I sent leaves out my own addresses (my other identities and the account
address), as it does for a received message. A forward copies the original's attachments into
the upload area from one parse of the message, off the event loop."""

from email.message import EmailMessage

from helpers.agent import _setup_identity
from helpers.core_flow import _ingest

from mailr.core import mime

API = "/api/v1"


async def test_reply_all_to_my_own_message_leaves_out_my_addresses(client, user):
    _, me = await _setup_identity(user)
    msg = EmailMessage()
    msg["From"] = f"Me <{me}>"
    msg["To"] = f"bo@example.org, {user.email}"
    msg["Cc"] = f"{me}, cy@example.org"
    msg["Subject"] = "Plans"
    msg["Message-ID"] = "<plans-1@example.com>"
    msg.set_content("Let's meet.")
    mid, _ = await _ingest(user, msg.as_bytes(), roles=["sent"])
    r = await client.get(f"{API}/compose/reply", params={"message_id": mid, "mode": "reply_all"})
    assert r.status_code == 200, r.text
    p = r.json()
    p = p.get("payload", p)
    to = [a["email"] for a in p["to"]]
    cc = [a["email"] for a in p["cc"]]
    assert to == ["bo@example.org"]
    assert cc == ["cy@example.org"]


async def test_reply_to_a_note_to_myself_still_has_a_recipient(client, user):
    _, me = await _setup_identity(user)
    msg = EmailMessage()
    msg["From"] = me
    msg["To"] = me
    msg["Subject"] = "Note"
    msg["Message-ID"] = "<note-1@example.com>"
    msg.set_content("Remember milk.")
    mid, _ = await _ingest(user, msg.as_bytes(), roles=["sent"])
    p = (await client.get(f"{API}/compose/reply", params={"message_id": mid, "mode": "reply_all"})).json()
    p = p.get("payload", p)
    assert [a["email"] for a in p["to"]] == [me]


async def test_forward_reads_every_attachment_from_one_parse(client, user, monkeypatch):
    await _setup_identity(user)
    msg = EmailMessage()
    msg["From"] = "Ann <ann@example.org>"
    msg["To"] = user.email
    msg["Subject"] = "Files"
    msg["Message-ID"] = "<files-1@example.com>"
    msg.set_content("Two files.")
    msg.add_attachment(b"one,two\n", maintype="text", subtype="csv", filename="a.csv")
    msg.add_attachment(b"%PDF-1.4\n%%EOF\n", maintype="application", subtype="pdf", filename="b.pdf")
    mid, _ = await _ingest(user, msg.as_bytes())

    calls = {"get_parts": 0}
    real = mime.get_parts

    def counting(raw, indexes):
        calls["get_parts"] += 1
        return real(raw, indexes)

    monkeypatch.setattr(mime, "get_parts", counting)
    monkeypatch.setattr(mime, "get_part", lambda *a, **k: (_ for _ in ()).throw(AssertionError("one parse per file")))
    p = (await client.get(f"{API}/compose/reply", params={"message_id": mid, "mode": "forward"})).json()
    p = p.get("payload", p)
    assert sorted(a["filename"] for a in p["attachments"]) == ["a.csv", "b.pdf"]
    assert calls["get_parts"] == 1
    # The copies are in the upload area.
    from mailr.api.mail_write import upload_dir

    got = {a["filename"]: (upload_dir(user.id) / a["blob"]).read_bytes() for a in p["attachments"]}
    assert got["a.csv"] == b"one,two\n"
