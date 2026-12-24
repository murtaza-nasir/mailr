"""Daily plain-file export of notes, lists and tables.

Postgres is the store of record for notes and tables. This export gives
them the same safety net as mail (core/backup.py) and calendars (calendar/backup.py): plain files
that any program opens, written every day without anyone asking, and copied to the backup target.

Per user, the notes and tables they own; per group, the group-owned ones, once (`group-<name>/`),
so an item shared with several people is exported once and a group item stays in the export when
the person who made it leaves. Trashed items are left out; Trash keeps them for 30 days anyway.
What one viewer sees of an item (pinned, archived, labels, seen, their access) is not exported:
opening a shared note does not make a new snapshot.

Layout (`<data_dir>/exports/notes/`, and `<MAILR_BACKUP_TARGET>/notes/` when set):

    user-<id>/<snapshot>/manifest.json        counts, file list, format, a hash per file
    user-<id>/<snapshot>/notes/<title>.md.gz  one per note or list (notes/exporting.markdown)
    user-<id>/<snapshot>/notes.json.gz        every note in full (items, sections, links)
    user-<id>/<snapshot>/tables/<name>.csv.gz one per table, every row and column
    user-<id>/<snapshot>/tables.xlsx          every table, one sheet each, typed cells
    user-<id>/<snapshot>/tables.json.gz       every table in full (columns, views, rows with raw cells)
    user-<id>/LATEST                          the newest snapshot's name
    user-<id>/.last_run                       when a run last completed (core/health.py reads it)
    group-<name>/...                          the same for one group's items

Snapshots, retention (CALENDAR_EXPORT_KEEP_DAYS), gzipped files, hard links to unchanged files of
the previous snapshot and the copy to the target follow calendar/backup.py and reuse its helpers.
A run whose content equals the newest snapshot writes no new one (the xlsx file is left out of the
comparison: it is made from the same rows). local_only
items are exported like the others, as local-only mail is: the export stays on the server and the
admin's backup target and never reaches a model.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import select, text

from mailr.calendar import backup as cal
from mailr.config import get_settings
from mailr.core import private
from mailr.core.backup import LAST_RUN, _write_atomic, last_run, target_problem
from mailr.db import session_scope
from mailr.models import User

log = logging.getLogger("mailr.notes.backup")

FORMAT = "mailr-notes-export/1"
MANIFEST = cal.MANIFEST
NOT_IN_DIGEST = ("tables.xlsx",)


# Whose export: a user id, or the name of a group (its group-owned items).
Owner = int | str


def owner_name(owner: Owner) -> str:
    """The folder of one owner's export: user-<id>, or group-<name> (a name that is not safe as a
    folder name gets a short hash, so two groups never share a folder)."""
    if isinstance(owner, int):
        return f"user-{owner}"
    safe = re.sub(r"[^\w.-]+", "_", owner, flags=re.UNICODE).strip("._")[:60]
    if safe != owner:
        safe = f"{safe}-{hashlib.sha256(owner.encode()).hexdigest()[:8]}".lstrip("-")
    return f"group-{safe}"


def root() -> Path:
    return Path(get_settings().data_dir) / "exports" / "notes"


def export_dir(owner: Owner) -> Path:
    return root() / owner_name(owner)


def target_dir(owner: Owner) -> Path | None:
    t = get_settings().backup_target
    return Path(t) / "notes" / owner_name(owner) if t else None


def _ready_target_dir(owner: Owner) -> Path | None:
    tgt = target_dir(owner)
    if tgt is None or target_problem() is not None:
        return None
    try:
        private.mkdirs(tgt)
    except OSError as e:
        log.warning("backup target for the notes of %s: %s", owner_name(owner), e)
        return None
    return tgt


def _name(base: str, ext: str, used: set[str]) -> str:
    stem = re.sub(r"[^\w\- ]+", "", base or "", flags=re.UNICODE).strip()[:60] or "Untitled"
    name, n = f"{stem}{ext}", 2
    while name.lower() in used:
        name, n = f"{stem} ({n}){ext}", n + 1
    used.add(name.lower())
    return name


# ---------------- what ----------------

# What one viewer sees of an item: left out, so the export is the same whoever reads it.
VIEWER_KEYS = ("level", "state", "changed", "can_delete", "can_lower_local_only", "reminders", "next_reminder",
               "purge_at", "limits")


def _shared(data: dict[str, Any]) -> dict[str, Any]:
    out = {k: v for k, v in data.items() if k not in VIEWER_KEYS}
    if "sections" in out:
        out["sections"] = [{k: v for k, v in sec.items() if k != "collapsed"} for sec in out["sections"]]
    if isinstance(out.get("top"), dict):
        out["top"] = {k: v for k, v in out["top"].items() if k != "collapsed"}
    return out


async def _reader(db: Any, owner: Owner) -> User | None:
    """Whose access the items are read with: the user, or for a group's items an active member
    (else any user: what a viewer sees is not exported)."""
    if isinstance(owner, int):
        return await db.get(User, owner)
    from mailr.notes.acl import effective_groups

    users = (await db.execute(select(User).order_by(User.disabled, User.id))).scalars().all()
    return next((u for u in users if not u.disabled and owner in effective_groups(u)), users[0] if users else None)


async def collect(owner: Owner) -> tuple[dict[str, Any], dict[str, str | bytes]] | None:
    """(manifest, files) of the notes and tables of one owner (a user or a group), or None for an unknown user."""
    from mailr.notes import core as ncore
    from mailr.notes import exporting
    from mailr.notes.models import Note
    from mailr.tables import core as tcore
    from mailr.tables import csvio, query, xlsxio
    from mailr.tables.models import DataTable

    def owned(model: Any) -> Any:
        return model.owner_user_id == owner if isinstance(owner, int) else model.owner_group == owner

    files: dict[str, str | bytes] = {}
    async with session_scope() as db:
        user = await _reader(db, owner)
        if user is None:
            return None
        notes = list((await db.execute(select(Note).where(owned(Note), Note.deleted_at.is_(None))
                                       .order_by(Note.created_at, Note.id))).scalars())
        full_notes, used = [], set()
        for n in notes:
            data = await ncore.note_full(db, user, n)
            full_notes.append(_shared(data))
            files[f"notes/{exporting.filename(n, used)}"] = exporting.markdown(data)
        tables = list((await db.execute(select(DataTable).where(owned(DataTable), DataTable.deleted_at.is_(None))
                                        .order_by(DataTable.created_at, DataTable.id))).scalars())
        full_tables, sheets, used = [], [], set()
        nm: dict[int, str] = {}
        for t in tables:
            res = await query.run(db, user, t, spec={"filters": [], "sort": [], "hidden": [], "footers": {},
                                                     "group_by": None})
            titles = {k: v.get("title", "") for k, v in res.titles.items()}
            files[f"tables/{_name(t.name or 'Table', '.csv', used)}"] = csvio.export(res.ordered, res.rows, titles)
            sheets.append((t.name or "Table", res.ordered, res.rows, titles))
            data = _shared(await tcore.table_full(db, user, t))
            data["rows"] = [tcore.row_out(r, nm, None) for r in res.rows]
            full_tables.append(data)
        if sheets:  # made here: the rows are expired once the session ends
            files["tables.xlsx"] = await asyncio.to_thread(xlsxio.workbook, sheets)
        counts = {"notes": sum(1 for n in notes if n.kind != "checklist"),
                  "lists": sum(1 for n in notes if n.kind == "checklist"), "tables": len(tables)}
        await db.rollback()  # reading only (note_full may stamp a viewer state)
    files["notes.json"] = json.dumps({"format": FORMAT, "notes": full_notes}, indent=1, ensure_ascii=False,
                                     default=str)
    files["tables.json"] = json.dumps({"format": FORMAT, "tables": full_tables}, indent=1, ensure_ascii=False,
                                      default=str)
    who: dict[str, Any] = {"user_id": owner} if isinstance(owner, int) else {"group": owner}
    manifest = {"format": FORMAT, **who,
                "counts": counts,
                "files": sorted(files)}
    return manifest, files


# ---------------- where it goes ----------------


def digest(manifest: dict[str, Any], files: dict[str, str | bytes]) -> str:
    h = hashlib.sha256()
    meta = {k: v for k, v in manifest.items() if k not in cal.NOT_CONTENT}
    h.update(json.dumps(meta, sort_keys=True, default=str).encode())
    for name in sorted(files):
        if name in NOT_IN_DIGEST:
            continue
        v = files[name]
        h.update(b"\0" + name.encode() + b"\0" + (v if isinstance(v, bytes) else v.encode("utf-8", "replace")))
    return h.hexdigest()


def store_snapshot(base: Path, manifest: dict[str, Any], files: dict[str, str | bytes]) -> str | None:
    """A new snapshot unless the newest one holds the same content. Its name, or None."""
    private.mkdirs(base)
    d = digest(manifest, files)
    cur = cal.latest(base)
    if cur is not None and (cal.read_manifest(base / cur) or {}).get("digest") == d:
        return None
    now = datetime.now(UTC)
    name = now.strftime("%Y-%m-%dT%H%M%SZ")
    newest = (cal.snapshots(base) or [""])[-1]
    while (base / name).exists() or name <= newest:
        now += timedelta(seconds=1)
        name = now.strftime("%Y-%m-%dT%H%M%SZ")
    cal._write_tree(base / name, {**manifest, "snapshot": name, "exported_at": now.isoformat(), "digest": d}, files,
                    prev=base / cur if cur is not None else None)
    _write_atomic(base / cal.LATEST, name)
    cal.prune(base)
    return name


def _finish(owner: Owner, manifest: dict[str, Any], files: dict[str, str | bytes]) -> dict[str, Any]:
    base = export_dir(owner)
    who = {"user_id": owner} if isinstance(owner, int) else {"group": owner}
    out: dict[str, Any] = {**who, "snapshot": None, "copied": None, "counts": manifest["counts"]}
    # Nothing to keep and no earlier snapshot: no folder. With earlier snapshots an empty one is
    # written, so LATEST never shows notes that are gone.
    if any(manifest["counts"].values()) or cal.latest(base) is not None:
        out["snapshot"] = store_snapshot(base, manifest, files)
    tgt = None
    if target_dir(owner) is not None:
        tgt = _ready_target_dir(owner)
        if tgt is None:
            log.warning("backup target for the notes of %s: %s", owner_name(owner), target_problem())
        elif cal.latest(base) is not None:
            out["copied"] = cal.copy_to_target(base, tgt)
    now = datetime.now(UTC).isoformat()
    private.mkdirs(base)
    _write_atomic(base / LAST_RUN, now)
    if tgt is not None:
        _write_atomic(tgt / LAST_RUN, now)
    return out


async def export_user(owner: Owner) -> dict[str, Any]:
    """One user's notes and tables export, or one group's (a group name). Returns what was written."""
    got = await collect(owner)
    if got is None:
        return {"user_id": owner, "snapshot": None}
    manifest, files = got
    return await asyncio.to_thread(_finish, owner, manifest, files)



# ---------------- the readiness check ----------------


async def owners_with_data() -> list[Owner]:
    """Active users who own a note or a table, then the groups that own one (by name)."""
    async with session_scope() as db:
        users = list((await db.execute(text(
            "SELECT u.id FROM users u WHERE NOT u.disabled AND (EXISTS (SELECT 1 FROM notes n WHERE "
            "n.deleted_at IS NULL AND n.owner_user_id = u.id) "
            "OR EXISTS (SELECT 1 FROM tables t WHERE t.deleted_at IS NULL AND t.owner_user_id = u.id)) "
            "ORDER BY u.id"))).scalars())
        groups = list((await db.execute(text(
            "SELECT g FROM (SELECT owner_group AS g FROM notes WHERE deleted_at IS NULL AND owner_group IS NOT NULL "
            "UNION SELECT owner_group FROM tables WHERE deleted_at IS NULL AND owner_group IS NOT NULL) x "
            "ORDER BY g"))).scalars())
    return [*users, *groups]


def runs(owners: list[Owner], on_target: bool) -> list[datetime | None]:
    return [last_run(target_dir(o) if on_target else export_dir(o)) for o in owners]


async def data_since(owners: list[Owner]) -> list[datetime | None]:
    """When each owner's first note or table appeared (ownership as owners_with_data): the
    readiness check gives an owner that has never been exported until then plus EXPORT_STALE for
    its first export. None when unknown."""
    if not owners:
        return []
    ids = [o for o in owners if isinstance(o, int)]
    names = [o for o in owners if isinstance(o, str)]
    async with session_scope() as db:
        rows: dict[Owner, datetime | None] = dict((await db.execute(text(
            "SELECT u.id, LEAST((SELECT min(n.created_at) FROM notes n WHERE n.deleted_at IS NULL AND "
            "n.owner_user_id = u.id), (SELECT min(t.created_at) FROM tables t WHERE t.deleted_at IS NULL AND "
            "t.owner_user_id = u.id)) FROM users u WHERE u.id = ANY(:ids)"), {"ids": ids})).all()) if ids else {}
        if names:
            rows.update(dict((await db.execute(text(
                "SELECT g, min(c) FROM (SELECT owner_group AS g, created_at AS c FROM notes WHERE deleted_at IS NULL "
                "AND owner_group = ANY(:g) UNION ALL SELECT owner_group, created_at FROM tables WHERE deleted_at IS "
                "NULL AND owner_group = ANY(:g)) x GROUP BY g"), {"g": names})).all()))
    return [rows.get(o) for o in owners]
