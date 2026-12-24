"""Fixes from the December 2026 backend sweep (A3b findings)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest


def test_a3b_002_write_back_sends_current_state_not_the_queued_delta():
    """A3b-002: an archive job that runs after its Undo writes the message's current state."""
    from mailr.connectors.tasks import _as_state

    keys = {1: "inbox", 2: "archive", 3: "Receipts", 4: "trash"}
    now_in_inbox = SimpleNamespace(label_ids=[1, 3], seen=False, flagged=True)
    # The archive job, queued first, runs last: the message is back in the Inbox by now.
    archive = {"remove_labels": ["inbox"], "add_labels": ["archive"]}
    assert _as_state(archive, now_in_inbox, keys) == (["inbox"], ["archive"], None, None)
    # A label added and taken off again: the later state (still labelled) wins either way.
    assert _as_state({"remove_labels": ["Receipts"]}, now_in_inbox, keys) == (["Receipts"], [], None, None)
    # Read and star changes follow the row too.
    assert _as_state({"seen": True, "flagged": False}, now_in_inbox, keys) == ([], [], False, True)


def test_a3b_008_interrupted_unpack_is_not_taken_for_a_whole_file(tmp_path, monkeypatch):
    """A3b-008: a zip member cut off mid-unpack is unpacked again, never imported in part."""
    import zipfile

    from mailr.connectors import mbox

    zp = tmp_path / "takeout.zip"
    body = b"From a@b Mon Jan 1 00:00:00 2024\nSubject: x\n\nhello\n" * 50_000
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("All mail.mbox", body)
    out = tmp_path / "All_mail.mbox"
    with zipfile.ZipFile(zp) as z:
        info = z.getinfo("All mail.mbox")
        real_open = open

        def dying_open(path, mode="r", *a, **kw):
            f = real_open(path, mode, *a, **kw)
            if "w" in mode:
                orig = f.write

                def write(chunk):
                    orig(chunk[:1000])
                    raise OSError("worker stopped")
                f.write = write
            return f

        monkeypatch.setattr("builtins.open", dying_open)
        with pytest.raises(OSError):
            mbox._extract(z, info, out)
        monkeypatch.setattr("builtins.open", real_open)
        assert mbox._needs_unpack(out, info)
        # A file of the wrong size left at the final name (an older version) is unpacked again too.
        out.write_bytes(body[:5000])
        assert mbox._needs_unpack(out, info)
        mbox._extract(z, info, out)
        assert not mbox._needs_unpack(out, info) and out.read_bytes() == body


async def test_a3b_015_carddav_outage_keeps_the_address_book_mirror(client, user, monkeypatch):
    """A3b-015: a server that does not answer during a sync leaves the mirrored cards and groups."""
    from helpers.calendar import _connect
    from helpers.carddav import ALICE, _mkbook, _put
    from sqlalchemy import select

    from mailr.calendar import dav
    from mailr.contacts import carddav
    from mailr.db import sessionmaker
    from mailr.models import AddressBook, Connector

    username = await _connect(client)
    book = _mkbook(username)
    _put(book, username, "alice", ALICE)
    [st] = (await client.post("/api/v1/address-books/sync")).json()
    assert st["available"] and st["cards"] == 1
    async with sessionmaker()() as db:
        cid = (await db.execute(select(Connector.id).where(Connector.user_id == user.id,
                                                           Connector.kind == "caldav"))).scalar_one()

    async def down(self, method, url, **kw):
        raise dav.ServerError(f"{method} {url}: ConnectError")

    monkeypatch.setattr(carddav.CardDavClient, "request", down)
    st = await carddav.sync_connector(cid)
    assert st["available"] is False and st["error"]
    async with sessionmaker()() as db:
        assert (await db.execute(select(AddressBook).where(AddressBook.connector_id == cid))).first() is not None
    a = (await client.get("/api/v1/people/alice@ab.example")).json()
    assert a["organization"] == "Northwind Traders, Harbor Logistics"


from helpers.recovery_signs_out_apps import store  # noqa: E402, F401


async def test_a3b_017_recovery_takes_back_an_old_rule_changed_to_allow(app, client, user, store):
    """A3b-017: an old Ask rule switched to Allow in the window is paused by recovery too."""
    from datetime import UTC, datetime, timedelta

    from helpers.agent import _setup_identity

    from mailr.db import sessionmaker
    from mailr.models import PermissionRule

    await _setup_identity(user)
    long_ago = datetime.now(UTC) - timedelta(days=60)
    async with sessionmaker()() as db:
        r = PermissionRule(user_id=user.id, subject="assistant", action="mail.label", effect="ask",
                           constraints={}, source="user", created_at=long_ago)
        db.add(r)
        await db.commit()
        rid = r.id
    assert (await client.patch(f"/api/v1/permissions/{rid}", json={"effect": "allow"})).status_code == 200
    r = await client.post("/api/v1/me/sign-out-everywhere")
    assert r.status_code == 200, r.text
    assert [x["id"] for x in r.json()["review"]["paused_rules"]] == [rid]
    async with sessionmaker()() as db:
        assert (await db.get(PermissionRule, rid)).effect == "ask"


async def _identity(user) -> int:
    from mailr.db import session_scope
    from mailr.models import Connector, Identity

    async with session_scope() as db:
        c = Connector(user_id=user.id, kind="imap", name="acct", mode="mirror", config={"smtp": {"host": "x"}},
                      state={}, enabled=False)
        db.add(c)
        await db.flush()
        i = Identity(user_id=user.id, email="me@example.com", name="Me", connector_id=c.id, is_default=True)
        db.add(i)
        await db.flush()
        return i.id


async def test_a3b_024_approving_a_scheduled_send_keeps_its_time(user):
    """A3b-024: an agent's send scheduled for tomorrow, approved tonight, still goes tomorrow."""
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import select

    from mailr.core.sendgate import release
    from mailr.db import session_scope
    from mailr.models import Job, Outbox

    ident = await _identity(user)
    when = datetime.now(UTC) + timedelta(days=1)
    async with session_scope() as db:
        ob = Outbox(user_id=user.id, identity_id=ident, subject="assistant", payload={"subject": "Later"},
                    recipients=["marco@example.org"], send_at=when, status="awaiting_approval")
        db.add(ob)
        await db.flush()
        assert await release(db, ob)
        assert ob.status == "queued" and abs((ob.send_at - when).total_seconds()) < 1
        job = (await db.execute(select(Job).where(Job.kind == "outbox.send", Job.user_id == user.id))).scalar_one()
        assert abs((job.run_at - when).total_seconds()) < 1


async def test_a3b_027_send_limits_only_on_allow_rules(client, user):
    """A3b-027: limits on Deny/Ask rules (and replies/known-only on Deny) are refused."""
    base = {"subject": "assistant", "action": "mail.send"}
    for effect in ("deny", "ask"):
        r = await client.post("/api/v1/permissions", json={**base, "effect": effect, "constraints": {"max_per_hour": 5}})
        assert r.status_code == 400, (effect, r.text)
    r = await client.post("/api/v1/permissions", json={**base, "effect": "deny", "constraints": {"replies_only": True}})
    assert r.status_code == 400
    r = await client.post("/api/v1/permissions", json={**base, "effect": "allow",
                                                       "constraints": {"max_per_hour": 5, "replies_only": True}})
    assert r.status_code == 200, r.text
    # Changing such a rule to Deny is refused too; with the limits taken off it is fine.
    rid = r.json()["id"]
    assert (await client.patch(f"/api/v1/permissions/{rid}", json={"effect": "deny"})).status_code == 400
    r = await client.patch(f"/api/v1/permissions/{rid}", json={"effect": "ask", "constraints": {"replies_only": True}})
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("cons", [{"max_per_hour": "ten"}, {"max_per_day": -1}, {"max_per_hour": True},
                                  {"domains": "example.com"}, {"replies_only": "yes"}, {"identities": [{"a": 1}]}])
async def test_a3b_028_constraint_values_are_type_checked(client, user, cons):
    """A3b-028: a constraint of the wrong type is refused instead of breaking every later check."""
    r = await client.post("/api/v1/permissions", json={"subject": "assistant", "action": "mail.send",
                                                       "effect": "allow", "constraints": cons})
    assert r.status_code == 400, r.text


async def test_a3b_001_parent_and_reply_ingested_together_share_a_conversation(user, raw, monkeypatch):
    """A3b-001: a reply ingested while its parent's ingest is still open joins the parent."""
    import asyncio

    from helpers.audit_fixes import _ingest

    from mailr.core import threading

    real = threading.assign

    async def slow_parent(db, m, **kw):
        cid = await real(db, m, **kw)
        if m.message_id_hdr == "<par@x.org>":
            await asyncio.sleep(0.6)  # the parent's transaction stays open a while
        return cid

    monkeypatch.setattr(threading, "assign", slow_parent)
    parent = _ingest(user, raw("Plans", msgid="<par@x.org>"))

    async def reply():
        await asyncio.sleep(0.2)
        return await _ingest(user, raw("Re: Plans", msgid="<rep@x.org>", irt="<par@x.org>"))

    (_, c1, _), (_, c2, _) = await asyncio.gather(parent, reply())
    assert c1 == c2


async def test_a3b_003_label_delete_rescues_mail_the_sync_skipped(client, user):
    """A3b-003: a UID the sync gave up on never blocks the folder delete; it is copied to Archive first."""
    import uuid

    from helpers.connectors import (
        create_connector,
        imap,
        make_upstream_account,
        msg,
        run_jobs,
        run_sync,
    )
    from sqlalchemy import update

    from mailr.connectors.tasks import folder_op
    from mailr.core.jobs import Retry
    from mailr.db import session_scope
    from mailr.models import Connector

    email, pw = make_upstream_account()
    kept, big = f"<kept-{uuid.uuid4().hex}@x.org>", f"<big-{uuid.uuid4().hex}@x.org>"
    c = imap(email, pw)
    c.create_folder("Work")
    c.append("Work", msg("Synced", msgid=kept))
    c.logout()
    conn = await create_connector(client, email, pw, mode="mirror")
    await run_sync(conn["id"])
    c = imap(email, pw)
    c.append("Work", msg("Too large", msgid=big))
    c.select_folder("Work", readonly=True)
    big_uid = max(c.search(["ALL"]))
    c.logout()
    async with session_scope() as db:
        row = await db.get(Connector, conn["id"])
        st = dict(row.state or {})
        folders = dict(st.get("folders") or {})
        folders["Work"] = {**(folders.get("Work") or {}), "skipped": {str(big_uid): "larger than 50 MB"}}
        await db.execute(update(Connector).where(Connector.id == row.id).values(state={**st, "folders": folders}))
    work = next(lb for lb in (await client.get("/api/v1/labels")).json() if lb["name"] == "Work")
    assert (await client.delete(f"/api/v1/labels/{work['id']}")).status_code == 200
    try:
        await run_jobs("connector.folder_op", user.id)
    except Retry:
        pytest.fail("the delete waits for a message the sync will never record")
    c = imap(email, pw)
    names = [f[2] for f in c.list_folders()]
    c.select_folder("Archive", readonly=True)
    data = c.fetch(c.search(["ALL"]), [b"BODY.PEEK[HEADER.FIELDS (MESSAGE-ID)]"])
    c.logout()
    assert "Work" not in names
    archived = b"".join(d[b"BODY[HEADER.FIELDS (MESSAGE-ID)]"] for d in data.values())
    assert big.encode() in archived and kept.encode() in archived
    assert folder_op


async def test_a3b_003_folder_delete_waits_are_capped():
    """A3b-003: after an hour of waits the delete fails with a reason instead of retrying forever."""
    from mailr.connectors.tasks import FOLDER_DELETE_WAITS, _wait_for_sync
    from mailr.core.jobs import Retry

    with pytest.raises(Retry):
        await _wait_for_sync({"waits": FOLDER_DELETE_WAITS - 1}, None, "Work", 2)
    with pytest.raises(RuntimeError, match="2 message"):
        await _wait_for_sync({"waits": FOLDER_DELETE_WAITS}, None, "Work", 2)


async def test_a3b_004_unproven_copies_only_still_close_the_session(monkeypatch):
    """A3b-004: when no older copy proves to be the message, the session ref_hashes opened is closed."""
    from mailr.connectors import tasks

    closed = []

    class Conn:
        async def ref_hashes(self, refs):
            return {}

        async def delete_refs(self, refs):
            raise AssertionError("nothing to delete")

        async def _close(self, hard=False):
            closed.append(True)

    ref = {"connector": 1, "folder": "INBOX", "uidvalidity": 7, "uid": 3}
    monkeypatch.setattr(tasks, "retention_refs", lambda m, cid: ([], [ref]))
    m = SimpleNamespace(id=5, content_hash="abc")
    assert await tasks._delete_message_refs(Conn(), 1, [m]) == ([], [])
    assert closed


async def test_a3b_005_006_every_address_on_a_card_is_kept_and_long_ones_skipped(client, user):
    """A3b-005: each email address of a card becomes a person with the card's fields.
    A3b-006: an address too long to store is left out instead of failing the whole file."""
    import uuid

    from sqlalchemy import select

    from mailr.db import sessionmaker
    from mailr.models import Person

    t = uuid.uuid4().hex[:8]
    long_addr = "x" * 330 + "@example.org"
    vcf = (f"BEGIN:VCARD\r\nVERSION:3.0\r\nFN:Ana Ruiz\r\nORG:Harbour Co\r\nEMAIL;TYPE=WORK:ana-{t}@work.example\r\n"
           f"EMAIL;TYPE=HOME:ana-{t}@home.example\r\nEMAIL:{long_addr}\r\nEND:VCARD\r\n"
           f"BEGIN:VCARD\r\nVERSION:3.0\r\nFN:Too Long\r\nEMAIL:{long_addr}\r\nEND:VCARD\r\n")
    r = await client.post("/api/v1/uploads", files={"file": ("c.vcf", vcf.encode(), "text/vcard")})
    blob = r.json()["blob"]
    pv = (await client.post("/api/v1/imports/preview", json={"kind": "vcf", "blobs": [blob]})).json()
    assert pv["counts"]["people"] == 2 and pv["counts"]["no_email"] == 1, pv
    r = await client.post("/api/v1/imports", json={"kind": "vcf", "blobs": [blob]})
    assert r.status_code == 200, r.text
    assert r.json()["counts"]["people"] == 2
    async with sessionmaker()() as db:
        got = {p.email: (p.name, p.organization) for p in (await db.execute(
            select(Person).where(Person.user_id == user.id, Person.email.like(f"ana-{t}@%")))).scalars()}
    assert got == {f"ana-{t}@work.example": ("Ana Ruiz", "Harbour Co"),
                   f"ana-{t}@home.example": ("Ana Ruiz", "Harbour Co")}


def test_a3b_016_vcard_parse_drops_addresses_too_long_to_store():
    """A3b-016: the address-book sync reads cards with vcard.parse too; a card with an address over
    320 characters no longer stops every merge."""
    from mailr.contacts import vcard

    c = vcard.parse("BEGIN:VCARD\r\nVERSION:3.0\r\nFN:A\r\nEMAIL:" + "y" * 330 + "@example.org\r\n"
                    "EMAIL:a@example.org\r\nEND:VCARD\r\n")
    assert [e["email"] for e in c["emails"]] == ["a@example.org"]


async def test_a3b_009_removing_a_file_account_removes_its_upload(client, user):
    """A3b-009: the upload and the unpack folder of a removed file import leave the import space."""
    from mailr.connectors.mbox import imports_root

    root = imports_root(user.id)
    root.mkdir(parents=True, exist_ok=True)
    (root / "a3b009.mbox").write_bytes(b"From x\nSubject: a\n\nb\n")
    r = await client.post("/api/v1/connectors", json={"kind": "file", "name": "Old", "config": {"path": "a3b009.mbox"}})
    assert r.status_code == 200, r.text
    cid = r.json()["id"]
    (root / f".extract-{cid}").mkdir()
    (root / f".extract-{cid}" / "part.mbox").write_bytes(b"x")
    assert (await client.delete(f"/api/v1/connectors/{cid}")).status_code == 200
    assert not (root / "a3b009.mbox").exists() and not (root / f".extract-{cid}").exists()


async def test_a3b_009_abandoned_uploads_are_cleaned_up_after_a_week(client, user):
    """A3b-009: an upload no file account names is removed after 7 days; one an account names stays."""
    import os
    import time

    from mailr.connectors.mbox import UPLOAD_LEDGER, imports_root
    from mailr.core import tasks

    root = imports_root(user.id)
    root.mkdir(parents=True, exist_ok=True)
    old = time.time() - 8 * 86400
    for n in ("left.mbox", "named.mbox", UPLOAD_LEDGER):
        (root / n).write_bytes(b"From x\nSubject: a\n\nb\n")
        os.utime(root / n, (old, old))
    (root / ".extract-999999").mkdir(exist_ok=True)
    os.utime(root / ".extract-999999", (old, old))
    r = await client.post("/api/v1/connectors", json={"kind": "file", "name": "Kept", "config": {"path": "named.mbox"}})
    assert r.status_code == 200, r.text
    await tasks._cleanup_imports()
    assert not (root / "left.mbox").exists() and not (root / ".extract-999999").exists()
    assert (root / "named.mbox").exists() and (root / UPLOAD_LEDGER).exists()


async def test_a3b_010_resumed_file_import_reports_the_whole_import(client, user, monkeypatch):
    """A3b-010: counts survive a restart, and messages read again after the last saved place count
    as imported, not as already present."""
    import mailbox

    from helpers.connectors import msg, run_sync

    from mailr.connectors import runner
    from mailr.connectors.mbox import imports_root
    from mailr.db import sessionmaker
    from mailr.models import Connector

    root = imports_root(user.id)
    root.mkdir(parents=True, exist_ok=True)
    path = root / "resume.mbox"
    box = mailbox.mbox(str(path))
    for i in range(120):
        box.add(mailbox.mboxMessage(msg(f"Note {i}")))
    box.flush()
    box.close()
    r = await client.post("/api/v1/connectors", json={"kind": "file", "name": "R", "config": {"path": path.name}})
    cid = r.json()["id"]
    real = runner.ingest_raw

    class WorkerDied(BaseException):
        pass

    async def dies_at_71(db, store, raw, opts):
        if b"Subject: Note 70\n" in raw or b"Subject: Note 70\r\n" in raw:
            raise WorkerDied
        return await real(db, store, raw, opts)

    monkeypatch.setattr(runner, "ingest_raw", dies_at_71)
    with pytest.raises(WorkerDied):
        await run_sync(cid)
    monkeypatch.setattr(runner, "ingest_raw", real)
    await run_sync(cid)
    async with sessionmaker()() as db:
        st = (await db.get(Connector, cid)).state
    assert st["summary"] == "Imported 120 messages (0 already present)", st["summary"]


async def test_a3b_011_mbox_import_passes_the_stored_bytes(client, user, monkeypatch):
    """A3b-011: the import reads each message's bytes and headers, without building and
    serialising a message tree first; Status flags still apply."""
    import mailbox

    from helpers.connectors import run_sync
    from sqlalchemy import select

    from mailr.connectors.mbox import imports_root
    from mailr.db import sessionmaker
    from mailr.models import Message

    root = imports_root(user.id)
    root.mkdir(parents=True, exist_ok=True)
    path = root / "bytes.mbox"
    raw = (b"From: Ann <ann@example.org>\nTo: me@example.com\nSubject: Read one\n"
           b"Message-ID: <a3b011@example.org>\nDate: Tue, 1 Dec 2026 10:00:00 +0000\nStatus: RO\n\nbody\n")
    path.write_bytes(b"From ann@example.org Tue Dec  1 10:00:00 2026\n" + raw + b"\n")

    def no_tree(self, key):
        raise AssertionError("get_message builds the whole message tree")

    monkeypatch.setattr(mailbox.mbox, "get_message", no_tree)
    r = await client.post("/api/v1/connectors", json={"kind": "file", "name": "B", "config": {"path": path.name}})
    totals = await run_sync(r.json()["id"])
    assert totals["new"] == 1
    async with sessionmaker()() as db:
        m = (await db.execute(select(Message).where(Message.user_id == user.id,
                                                    Message.message_id_hdr == "<a3b011@example.org>"))).scalar_one()
    assert m.seen is True


def test_a3b_013_strip_prefix_keeps_the_messages_own_keywords_header():
    """A3b-013: only the two lines the export wrote are removed."""
    from mailr.core.backup import strip_prefix

    orig = b"X-Keywords: $label1\nFrom: a@example.org\n\nbody\n"
    assert strip_prefix(b"X-Mailr-Labels: Inbox\nX-Keywords: Inbox\n" + orig) == orig
    assert strip_prefix(b"X-Mailr-Labels: Inbox\nX-Keywords: Inbox\nFrom: a@example.org\n\nb\n") == \
        b"From: a@example.org\n\nb\n"


async def test_a3b_014_a_failed_restore_drops_the_half_restored_database(app, tmp_path, monkeypatch):
    """A3b-014: when pg_restore stops, the new database is dropped again unless asked to keep it."""
    import asyncpg

    from mailr.core import dbdump

    f = tmp_path / "broken.dump"
    f.write_bytes(b"PGDMP not really")

    async def fails(args, env, file):
        raise dbdump.DumpError("pg_restore: error: could not read input file")

    monkeypatch.setattr(dbdump, "_run_from_file", fails)

    async def exists(name):
        conn = await asyncpg.connect(dbdump._dsn("postgres"))
        try:
            return bool(await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", name))
        finally:
            await conn.close()

    with pytest.raises(dbdump.DumpError, match="dropped"):
        await dbdump.restore(f, "a3b014_failed")
    assert not await exists("a3b014_failed")
    with pytest.raises(dbdump.DumpError, match="kept"):
        await dbdump.restore(f, "a3b014_failed", keep_failed=True)
    assert await exists("a3b014_failed")
    await dbdump.drop_database("a3b014_failed")


async def test_a3b_018_current_password_guesses_are_limited_like_sign_in(client, user):
    """A3b-018: wrong current passwords in Change password count in the sign-in limits."""
    codes = []
    for _ in range(11):
        r = await client.post("/api/v1/me/password", json={"current": "wrong-guess-000", "new": "a-new-password-456"})
        codes.append(r.status_code)
    assert codes[:10] == [400] * 10 and codes[10] == 429


async def test_a3b_019_password_by_patch_is_the_same_reset_as_post(admin_client, user):
    """A3b-019: one reset path; PATCH with a password does what POST .../password does."""
    from sqlalchemy import select

    from mailr.db import sessionmaker
    from mailr.models import AuditLog

    r = await admin_client.patch(f"/api/v1/admin/users/{user.id}", json={"password": "a-new-password-42"})
    assert r.status_code == 200, r.text
    async with sessionmaker()() as db:
        n = (await db.execute(select(AuditLog).where(AuditLog.user_id == user.id,
                                                     AuditLog.action == "admin_notice.password"))).scalar_one()
    assert "reset your password" in n.inputs["description"]


async def test_a3b_020_new_accounts_hash_the_password_off_the_event_loop(app, monkeypatch):
    """A3b-020: create_user hashes through run_hashing, as sign-in and password change do."""
    import uuid

    from mailr.core import auth, users
    from mailr.db import sessionmaker

    seen = []
    real = auth.run_hashing

    async def spy(fn, *args):
        seen.append(fn.__name__)
        return await real(fn, *args)

    monkeypatch.setattr(auth, "run_hashing", spy)
    async with sessionmaker()() as db:
        await users.create_user(db, f"a3b020-{uuid.uuid4().hex[:6]}@example.org", password="long-enough-pw-1")
        await db.rollback()
    assert seen == ["hash_password"]


async def test_a3b_021_malformed_token_patch_and_audit_cursor_are_400s(client):
    """A3b-021: bad input to PATCH /tokens/{id} and GET /audit is refused, not a server error."""
    r = await client.post("/api/v1/tokens", json={"name": "t", "scopes": ["read"]})
    tid = r.json()["api_token"]["id"]
    for body in ({"send_policy": {"max_per_hour": 5000}}, {"send_policy": "all"}, {"scopes": "read"},
                 {"local_only": "maybe"}):
        r = await client.patch(f"/api/v1/tokens/{tid}", json=body)
        assert r.status_code in (400, 422), (body, r.status_code)
    r = await client.patch(f"/api/v1/tokens/{tid}", json={"name": "renamed", "send_policy": {"mode": "policy"}})
    assert r.status_code == 200 and r.json()["name"] == "renamed"
    for cur in ("not-base64!", "e30=", "W10="):
        r = await client.get("/api/v1/audit", params={"cursor": cur})
        assert r.status_code == 400, (cur, r.status_code)


@pytest.mark.parametrize("body", [
    {"undo_send_seconds": "ten"}, {"undo_send_seconds": True}, {"spam_junk_score": None},
    {"spam_junk_score": "high"}, {"spam_suspect_score": [1]}, {"spam_upstream_unknown_threshold": {}},
    {"page_size": 0}, {"spam_classifier": "maybe"}, {"density": "tiny"}, {"theme": 3}, {"reading_pane": "left"},
    {"default_reply": "forward"}, {"categories": "primary"}, {"priority_sections": [1, 2]},
])
async def test_a3b_022_settings_values_are_checked(client, body):
    """A3b-022: a value of the wrong type or out of range is refused, never stored."""
    r = await client.patch("/api/v1/me/settings", json=body)
    assert r.status_code == 400, (body, r.status_code)


async def test_a3b_022_good_values_still_save_and_bad_stored_ones_fall_back(client, user):
    from mailr.intel import spam

    r = await client.patch("/api/v1/me/settings", json={
        "undo_send_seconds": 20, "spam_junk_score": 25, "spam_suspect_score": 5.5, "page_size": 100,
        "spam_classifier": "score", "density": "compact", "categories": ["primary", "social"],
        "priority_sections": ["important", "everything"]})
    assert r.status_code == 200, r.text
    user.settings = {"spam_junk_score": None, "spam_classifier": "junk"}
    assert spam.settings_for(user) == ("junk", spam.DEFAULT_JUNK_SCORE)


async def _a3b_026_setup(user, raw, monkeypatch, payload_extra):
    from datetime import UTC, datetime

    from helpers.agent import _setup_identity
    from helpers.audit_fixes import _ingest
    from sqlalchemy import select

    from mailr.core import sendgate
    from mailr.db import session_scope
    from mailr.models import Identity

    await _setup_identity(user)
    mid, _, _ = await _ingest(user, raw("Original", msgid="<orig-a3b026@example.org>", frm="Bob <bob@example.org>"))
    sent = []

    class Smtp:
        async def send(self, data, mail_from, rcpts):
            sent.append(data)
            return "250 queued"

    async def fake_connector_for(db, row):
        return Smtp()

    monkeypatch.setattr("mailr.connectors.loader.connector_for", fake_connector_for)
    monkeypatch.setattr(sendgate, "connector_for", fake_connector_for, raising=False)
    async with session_scope() as db:
        ident = (await db.execute(select(Identity).where(Identity.user_id == user.id))).scalars().first()
        p = sendgate._SystemPrincipal(user)
        ob = await sendgate.SendGate(db, p).submit({
            "identity_id": ident.id, "to": [{"email": "bob@example.org", "name": "Bob"}], "subject": "Re: Original",
            "text": "Thanks", "in_reply_to_message_id": mid, **payload_extra(mid)},
            send_at=datetime.now(UTC))
        oid = ob.id
    return mid, oid, sent


async def test_a3b_026_a_reply_whose_original_was_deleted_for_good_still_goes_out(app, user, raw, monkeypatch):
    """A3b-026: the parent's headers are kept at submit; a purged parent does not stop the send."""
    from sqlalchemy import update

    from mailr.core import sendgate
    from mailr.db import session_scope, sessionmaker
    from mailr.models import Message, Outbox

    mid, oid, sent = await _a3b_026_setup(user, raw, monkeypatch, lambda mid: {})
    async with session_scope() as db:
        await db.execute(update(Message).where(Message.id == mid).values(deleted=True))
        await db.execute(update(Outbox).where(Outbox.id == oid).values(status="queued"))
    await sendgate.send_job({"outbox_id": oid}, None)
    async with sessionmaker()() as db:
        ob = await db.get(Outbox, oid)
    assert ob.status == "sent", ob.error
    assert b"In-Reply-To: <orig-a3b026@example.org>" in sent[0]


async def test_a3b_026_an_expired_upload_fails_at_once(app, user, raw, monkeypatch):
    """A3b-026: an ApiError (an expired upload) is permanent: no retries."""
    from sqlalchemy import update

    from mailr.core import sendgate
    from mailr.db import session_scope, sessionmaker
    from mailr.models import Outbox

    _, oid, _ = await _a3b_026_setup(user, raw, monkeypatch, lambda mid: {
        "attachments": [{"blob": "0" * 32, "filename": "a.pdf", "type": "application/pdf", "size": 3}]})
    async with session_scope() as db:
        await db.execute(update(Outbox).where(Outbox.id == oid).values(status="queued"))
    await sendgate.send_job({"outbox_id": oid}, None)
    async with sessionmaker()() as db:
        ob = await db.get(Outbox, oid)
    assert ob.status == "failed" and ob.attempts == 1, (ob.status, ob.attempts, ob.error)


async def test_a3b_029_policy_group_names_match_whatever_the_case(admin_client, user):
    """A3b-029: a policy named "Family" applies to members of the provider's group "family"."""
    from sqlalchemy import update

    from mailr.core import access
    from mailr.db import sessionmaker
    from mailr.models import User

    async with sessionmaker()() as db:
        await db.execute(update(User).where(User.id == user.id).values(assigned_groups=["family-a3b"]))
        await db.commit()
    r = await admin_client.post("/api/v1/admin/access/policies",
                                json={"group": "Family-A3B", "description": "", "features": {"lab": True}, "models": {}})
    assert r.status_code in (200, 201), r.text
    async with sessionmaker()() as db:
        acc = await access.for_user(db, await db.get(User, user.id))
    assert acc.policies == ["Family-A3B"] and acc.features["lab"] is True
    ov = (await admin_client.get("/api/v1/admin/access")).json()
    assert next(x for x in ov["policies"] if x["group"] == "Family-A3B")["members"] == 1


async def test_a3b_030_forgetting_a_block_lifts_every_address_it_blocked(app, user):
    """A3b-030: a Screener block of a domain blocked each address of its held mail; Forget lifts them all."""
    from sqlalchemy import select

    from mailr.api.org_routes import set_blocked
    from mailr.core import screener
    from mailr.core.sendgate import _SystemPrincipal
    from mailr.db import sessionmaker
    from mailr.models import Person, ScreenerSender

    async with sessionmaker()() as db:
        e = ScreenerSender(user_id=user.id, key="harbour-a3b.example", email="ann@harbour-a3b.example", name="Ann",
                           status="blocked", block_to="spam")
        db.add(e)
        for a in ("ann@harbour-a3b.example", "bob@harbour-a3b.example", "eve@other-a3b.example"):
            await set_blocked(db, user.id, a, True)
        await db.flush()
        await screener.forget(db, _SystemPrincipal(user), e)
        await db.commit()
        got = {p.email: p.blocked for p in (await db.execute(select(Person).where(
            Person.user_id == user.id, Person.email.like("%a3b.example")))).scalars()}
    assert got == {"ann@harbour-a3b.example": False, "bob@harbour-a3b.example": False, "eve@other-a3b.example": True}


async def test_a3b_033_send_draft_twice_queues_one_send(client, user, raw):
    """A3b-033: a second send_draft for the same draft returns the waiting request, not a second one."""
    from helpers.agent import _seed_thread, _setup_identity, _token_client
    from sqlalchemy import select

    from mailr.db import sessionmaker
    from mailr.models import Outbox, PendingAction

    _, me = await _setup_identity(user)
    m1, _ = await _seed_thread(user, raw, me)
    tok = (await client.post("/api/v1/tokens", json={"name": "w", "scopes": ["read", "draft", "send"]})).json()["token"]
    async with _token_client(client, tok) as a:
        r = await a.post("/api/v1/agent/tools/create_draft",
                         json={"reply_to_message_id": m1, "mode": "reply", "body": "On it."})
        did = r.json()["result"]["draft_id"]
        first = (await a.post("/api/v1/agent/tools/send_draft", json={"draft_id": did})).json()["result"]
        again = (await a.post("/api/v1/agent/tools/send_draft", json={"draft_id": did})).json()["result"]
    assert again["outbox_id"] == first["outbox_id"] and again["approval_id"] == first["approval_id"]
    async with sessionmaker()() as db:
        rows = (await db.execute(select(Outbox).where(Outbox.user_id == user.id, Outbox.draft_jmap_id == str(did)))).scalars().all()
        pas = (await db.execute(select(PendingAction).where(PendingAction.user_id == user.id,
                                                            PendingAction.action == "mail.send",
                                                            PendingAction.status == "pending"))).scalars().all()
    assert len(rows) == 1 and len(pas) == 1


async def test_a3b_034_forwarding_code_mail_and_re_adding_a_verified_address(client, user):
    """A3b-034: the code mail is in the user's language; adding a verified address again leaves it verified."""
    import uuid
    from datetime import UTC, datetime

    from helpers.agent import _setup_identity
    from sqlalchemy import select, update

    from mailr.db import sessionmaker
    from mailr.models import ForwardAddress, Outbox

    await _setup_identity(user)
    assert (await client.patch("/api/v1/me/settings", json={"language": "de"})).status_code == 200
    addr = f"fw-{uuid.uuid4().hex[:6]}@elsewhere.example"
    assert (await client.post("/api/v1/forwarding", json={"email": addr})).status_code == 200
    async with sessionmaker()() as db:
        ob = (await db.execute(select(Outbox).where(Outbox.recipients.contains([addr])))).scalars().one()
        assert "forward mail to" not in ob.payload["text"] and addr in ob.payload["text"]
        await db.execute(update(ForwardAddress).where(ForwardAddress.email == addr).values(verified_at=datetime.now(UTC)))
        await db.commit()
    r = await client.post("/api/v1/forwarding", json={"email": addr})
    assert r.status_code == 409
    async with sessionmaker()() as db:
        f = (await db.execute(select(ForwardAddress).where(ForwardAddress.email == addr))).scalar_one()
    assert f.verified_at is not None


async def test_a3b_035_effective_permissions_read_the_rules_once(app, user, monkeypatch):
    """A3b-035: the effective view loads the rules once, not once per action class."""
    from mailr.core import permissions
    from mailr.db import sessionmaker

    calls = []
    real = permissions._rules

    async def counted(db, uid, subjects):
        calls.append(1)
        return await real(db, uid, subjects)

    monkeypatch.setattr(permissions, "_rules", counted)
    async with sessionmaker()() as db:
        out = await permissions.effective(db, user, "assistant")
    assert len(out) > 10 and len(calls) == 1


async def test_a3b_035_people_have_a_domain_index(app):
    """A3b-035: the Screener's domain counts have an index of their own."""
    from sqlalchemy import text

    from mailr.db import session_scope

    async with session_scope() as db:
        d = (await db.execute(text("SELECT indexdef FROM pg_indexes WHERE indexname = 'ix_people_user_domain'"))).scalar()
    assert d and "split_part" in d


async def test_a3b_036_a_token_cannot_retry_its_uncertain_send(client, user):
    """A3b-036: an uncertain send may have gone out; only the signed-in user retries it."""
    from datetime import UTC, datetime

    from helpers.agent import _setup_identity, _token_client
    from sqlalchemy import select

    from mailr.db import sessionmaker
    from mailr.models import ApiToken, Identity, Outbox

    await _setup_identity(user)
    tok = (await client.post("/api/v1/tokens", json={"name": "w", "scopes": ["read", "draft", "send"]})).json()["token"]
    async with sessionmaker()() as db:
        t = (await db.execute(select(ApiToken).where(ApiToken.user_id == user.id))).scalars().first()
        ident = (await db.execute(select(Identity).where(Identity.user_id == user.id))).scalars().first()
        ob = Outbox(user_id=user.id, identity_id=ident.id, token_id=t.id, payload={"subject": "x"},
                    recipients=["a@example.org"], status="uncertain", send_at=datetime.now(UTC))
        db.add(ob)
        await db.commit()
        oid = ob.id
    async with _token_client(client, tok) as a:
        assert (await a.post(f"/api/v1/outbox/{oid}/retry")).status_code == 403
    async with sessionmaker()() as db:
        assert (await db.get(Outbox, oid)).status == "uncertain"
    assert (await client.post(f"/api/v1/outbox/{oid}/retry")).status_code == 200


async def test_a3b_007_an_ics_import_cut_short_keeps_its_undo_list(user, monkeypatch):
    """A3b-007: the batch and its Undo list are committed as events reach the server, so an import
    that dies part way can still be taken back."""
    from sqlalchemy import select

    from mailr.calendar import expand as cexpand
    from mailr.calendar import writer
    from mailr.core import imports
    from mailr.db import sessionmaker
    from mailr.models import ImportBatch, User

    class Died(BaseException):
        pass

    calls = []

    async def create(db, uid_, coll, cal_, uid):
        calls.append(uid)
        if len(calls) == 30:
            raise Died()

    monkeypatch.setattr(writer, "create", create)
    monkeypatch.setattr(cexpand, "rule_problem", lambda cal_: None)
    pl = imports.Plan(kind="ics", counts={"events": 40}, sample=[], data=[(f"u{i}", None) for i in range(40)],
                      target={"id": 0, "name": "Family"})
    async with sessionmaker()() as db:
        u = await db.get(User, user.id)
        with pytest.raises(Died):
            await imports.run(db, u, None, pl, "a3b007.ics")
    async with sessionmaker()() as db:
        b = (await db.execute(select(ImportBatch).where(ImportBatch.user_id == user.id,
                                                        ImportBatch.source == "a3b007.ics"))).scalar_one()
    assert b.undo["uids"] == [f"u{i}" for i in range(24)] and b.counts["partial"] is True
