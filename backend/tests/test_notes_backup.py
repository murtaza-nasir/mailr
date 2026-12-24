"""The daily plain-file export of notes, lists and tables (notes/backup.py) and its readiness
check `notes_export` (core/health.py)."""

from __future__ import annotations

import csv
import io
import json
from datetime import UTC, datetime, timedelta

import pytest
from openpyxl import load_workbook

from mailr.config import get_settings
from mailr.core import backup as mail_backup
from mailr.core import health
from mailr.notes import backup

# These tests never touch the mail store: database-only users (conftest.make_db_user).
pytestmark = pytest.mark.db_user

API = "/api/v1"


@pytest.fixture
def dirs(tmp_path, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "data_dir", str(tmp_path / "data"))
    monkeypatch.setattr(s, "backup_target", "")
    return tmp_path


async def _content(client):
    r = await client.post(f"{API}/notes", json={"kind": "checklist", "title": "Groceries", "lines": "milk ×2\neggs"})
    assert r.status_code == 200, r.text
    r = await client.post(f"{API}/notes", json={"kind": "text", "title": "Wifi", "body": "The password is on the fridge."})
    assert r.status_code == 200, r.text
    r = await client.post(f"{API}/tables", json={"name": "Trip costs", "columns": [
        {"name": "Item", "type": "text"}, {"name": "Cost", "type": "number"}]})
    assert r.status_code == 200, r.text
    t = r.json()["table"]
    cols = {c["name"]: c["id"] for c in t["columns"]}
    r = await client.post(f"{API}/tables/{t['id']}/rows", json={"cells": {cols["Item"]: "Tent", cols["Cost"]: 120}})
    assert r.status_code == 200, r.text
    return t


async def test_export_writes_markdown_csv_xlsx_and_json(app, user, client, dirs):
    await _content(client)
    out = await backup.export_user(user.id)
    assert out["snapshot"] and out["counts"] == {"notes": 1, "lists": 1, "tables": 1}
    snap = backup.export_dir(user.id) / out["snapshot"]
    md = backup.cal.read_text(snap, "notes/Groceries.md")
    assert md.startswith("# Groceries") and "- [ ] milk ×2" in md and "- [ ] eggs" in md
    assert "fridge" in backup.cal.read_text(snap, "notes/Wifi.md")
    rows = list(csv.reader(io.StringIO(backup.cal.read_text(snap, "tables/Trip costs.csv").lstrip("﻿"))))
    assert rows[0][:2] == ["Item", "Cost"] and rows[1][0] == "Tent"
    wb = load_workbook(snap / "tables.xlsx")
    assert wb.sheetnames == ["Trip costs"]
    full = json.loads(backup.cal.read_text(snap, "tables.json"))["tables"][0]
    assert full["name"] == "Trip costs" and len(full["rows"]) == 1 and full["columns"]
    notes = json.loads(backup.cal.read_text(snap, "notes.json"))["notes"]
    assert {n["title"] for n in notes} == {"Groceries", "Wifi"}
    manifest = json.loads((snap / "manifest.json").read_text())
    assert "notes/Groceries.md" in manifest["files"] and manifest["format"] == backup.FORMAT
    assert mail_backup.last_run(backup.export_dir(user.id)) is not None

    # Nothing changed: no new snapshot, the run is still recorded.
    again = await backup.export_user(user.id)
    assert again["snapshot"] is None


async def test_the_copy_on_the_target(app, user, client, dirs, monkeypatch):
    await _content(client)
    tgt = dirs / "nas"
    tgt.mkdir()
    (tgt / mail_backup.TARGET_MARKER).write_text("")
    monkeypatch.setattr(get_settings(), "backup_target", str(tgt))
    out = await backup.export_user(user.id)
    assert out["copied"] == out["snapshot"]
    assert (tgt / "notes" / f"user-{user.id}" / out["snapshot"] / "notes" / "Groceries.md.gz").is_file()
    assert mail_backup.last_run(backup.target_dir(user.id)) is not None


def test_the_readiness_rule():
    now = datetime.now(UTC)
    old = now - timedelta(hours=30)
    assert health.evaluate_notes_runs([], None, now) == (True, "no notes or tables yet")
    assert health.evaluate_notes_runs([now, None], None, now) == (False, "1 of 2 notes exports not run in 26 h")
    assert health.evaluate_notes_runs([now], [old], now) == (False, "1 of 1 notes export not copied in 26 h")
    assert health.evaluate_notes_runs([now, now], [now, now], now) == (True, "2 notes exports in the last 26 h and copied")
    assert "notes_export" in health.CHECKS and "notes_export" in health.BACKUP_CHECKS


async def test_the_check_follows_the_runs(app, user, client, dirs, monkeypatch):
    await _content(client)

    async def only_this_user():
        return [user.id]

    monkeypatch.setattr(backup, "owners_with_data", only_this_user)
    # New notes wait for their first export (core/health.py _stale_waiting); a day later they fail.
    assert await health.check_notes_export() == (True, "0 of 1 notes export in the last 26 h, 1 new (first export pending)")
    from sqlalchemy import text

    from mailr.db import session_scope

    async with session_scope() as db:
        for t in ("notes", "tables"):
            await db.execute(text(f"UPDATE {t} SET created_at = now() - interval '30 hours' WHERE created_by = :u"),
                             {"u": user.id})
    assert await health.check_notes_export() == (False, "1 of 1 notes export not run in 26 h")
    await backup.export_user(user.id)
    assert await health.check_notes_export() == (True, "1 notes export in the last 26 h")
    res = await health.run_checks(("notes_export",))
    assert res["checks"]["notes_export"]["ok"] and res["checks"]["notes_export"]["required"]


async def _login(app, u, password: str = "test-password-123"):
    from httpx import ASGITransport, AsyncClient

    c = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
    r = await c.post(f"{API}/auth/login", json={"email": u.email, "password": password})
    assert r.status_code == 200, r.text
    c.headers["X-CSRF-Token"] = r.json()["csrf"]
    return c


async def _in_group(uid: int, group: str) -> None:
    from mailr.db import sessionmaker
    from mailr.models import User

    async with sessionmaker()() as db:
        u = await db.get(User, uid)
        u.assigned_groups = sorted({*(u.assigned_groups or []), group})
        await db.commit()


async def test_group_items_are_exported_once_per_group_and_stay_when_their_maker_goes(app, dirs):
    import uuid

    from conftest import make_db_user
    from sqlalchemy import delete

    from mailr.db import sessionmaker
    from mailr.models import User

    g = f"House {uuid.uuid4().hex[:6]}"
    maker, other = await make_db_user(), await make_db_user()
    for u in (maker, other):
        await _in_group(u.id, g)
    c = await _login(app, maker)
    try:
        r = await c.post(f"{API}/notes", json={"kind": "checklist", "title": "Shared shop", "lines": "bread", "group": g})
        assert r.status_code == 200, r.text
        r = await c.post(f"{API}/notes", json={"kind": "text", "title": "Mine", "body": "x"})
        assert r.status_code == 200, r.text
        r = await c.post(f"{API}/tables", json={"name": "Chores", "group": g, "columns": [{"name": "Task"}]})
        assert r.status_code == 200, r.text
    finally:
        await c.aclose()
    owners = await backup.owners_with_data()
    assert maker.id in owners and g in owners and other.id not in owners
    mine = await backup.export_user(maker.id)
    assert mine["counts"] == {"notes": 1, "lists": 0, "tables": 0}
    out = await backup.export_user(g)
    assert out["counts"] == {"notes": 0, "lists": 1, "tables": 1}
    snap = backup.export_dir(g) / out["snapshot"]
    assert backup.export_dir(g).name.startswith("group-House_")
    assert "bread" in backup.cal.read_text(snap, "notes/Shared shop.md")
    assert json.loads((snap / "manifest.json").read_text())["group"] == g

    # The maker's account goes (as Admin → Users does it): the group can still open the list and
    # its items are still exported, unchanged.
    from mailr.notes import sharing

    async with sessionmaker()() as db:
        await sharing.user_removed(db, await db.get(User, maker.id))
        await db.execute(delete(User).where(User.id == maker.id))
        await db.commit()
    c = await _login(app, other)
    try:
        r = await c.get(f"{API}/notes")
        assert r.status_code == 200, r.text
        nid = next(n["id"] for n in r.json()["notes"] if n["title"] == "Shared shop")
        r = await c.get(f"{API}/notes/{nid}")
        assert r.status_code == 200 and r.json()["items"][0]["text"] == "bread", r.text
    finally:
        await c.aclose()
    assert g in await backup.owners_with_data()
    again = await backup.export_user(g)
    assert again["counts"] == {"notes": 0, "lists": 1, "tables": 1}
    since = await backup.data_since([g])
    assert since[0] is not None


async def test_what_a_viewer_sees_makes_no_new_snapshot(app, user, client, dirs):
    """Pinning, labels or opening a note change only that viewer's state: the export stays."""
    await _content(client)
    first = await backup.export_user(user.id)
    assert first["snapshot"]
    snap = backup.export_dir(user.id) / first["snapshot"]
    notes = json.loads(backup.cal.read_text(snap, "notes.json"))["notes"]
    assert not {"state", "level", "changed", "can_delete"} & set(notes[0])
    nid = notes[0]["id"]
    r = await client.put(f"{API}/notes/{nid}/state", json={"pinned": True, "labels": ["Home"], "seen": True})
    assert r.status_code == 200, r.text
    assert (await backup.export_user(user.id))["snapshot"] is None


async def test_snapshots_are_gzipped_and_unchanged_files_are_links(app, user, client, dirs, monkeypatch):
    import os

    await _content(client)
    tgt = dirs / "nas"
    tgt.mkdir()
    (tgt / mail_backup.TARGET_MARKER).write_text("")
    monkeypatch.setattr(get_settings(), "backup_target", str(tgt))
    first = await backup.export_user(user.id)
    a = backup.export_dir(user.id) / first["snapshot"]
    assert (a / "notes" / "Wifi.md.gz").is_file() and not (a / "notes" / "Wifi.md").exists()
    assert (a / "tables.xlsx").is_file()  # compressed already
    ino = {p: os.stat(a / p).st_ino for p in ("notes/Wifi.md.gz", "notes.json.gz")}
    ta = backup.target_dir(user.id) / first["snapshot"]
    tino = os.stat(ta / "notes" / "Wifi.md.gz").st_ino
    r = await client.post(f"{API}/notes", json={"kind": "text", "title": "New one", "body": "changed"})
    assert r.status_code == 200, r.text
    second = await backup.export_user(user.id)
    b = backup.export_dir(user.id) / second["snapshot"]
    # The older snapshot of the same day is pruned; the unchanged file lives on as the same inode.
    assert os.stat(b / "notes" / "Wifi.md.gz").st_ino == ino["notes/Wifi.md.gz"]
    assert os.stat(b / "notes.json.gz").st_ino != ino["notes.json.gz"]
    assert "changed" in backup.cal.read_text(b, "notes/New one.md")
    tb = backup.target_dir(user.id) / second["snapshot"]
    assert os.stat(tb / "notes" / "Wifi.md.gz").st_ino == tino
    assert backup.cal.read_text(tb, "notes/Wifi.md") == backup.cal.read_text(b, "notes/Wifi.md")
