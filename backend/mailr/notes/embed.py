"""Embeddings of long notes, for the assistant's semantic search.
Notes of at least MIN_CHARS characters (title, body or items) are embedded in batches
by the worker, never on the request path. A local-only note is embedded only by a local endpoint.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from mailr.core.jobs import enqueue
from mailr.intel import embed as emb
from mailr.notes.models import Note, NoteItem

MIN_CHARS = 300
BATCH = 64


async def text_of(db: AsyncSession, note: Note) -> str:
    if note.kind == "checklist":
        rows = (await db.execute(select(NoteItem.text).where(NoteItem.note_id == note.id,
                                                              NoteItem.deleted_at.is_(None)).order_by(NoteItem.order)
                                 )).scalars().all()
        return "\n".join([note.title or "", *rows]).strip()
    return f"{note.title or ''}\n{note.body or ''}".strip()


async def _texts_of(db: AsyncSession, notes: list[Note]) -> list[str]:
    checklist_ids = [n.id for n in notes if n.kind == "checklist"]
    items_by_note: dict[int, list[str]] = {}
    if checklist_ids:
        q = (select(NoteItem.note_id, NoteItem.text)
             .where(NoteItem.note_id.in_(checklist_ids), NoteItem.deleted_at.is_(None))
             .order_by(NoteItem.note_id, NoteItem.order))
        for nid, txt in (await db.execute(q)).all():
            items_by_note.setdefault(nid, []).append(txt)
    out: list[str] = []
    for n in notes:
        if n.kind == "checklist":
            out.append("\n".join([n.title or "", *items_by_note.get(n.id, ())]).strip())
        else:
            out.append(f"{n.title or ''}\n{n.body or ''}".strip())
    return out


def digest(text: str) -> str:
    return emb.text_digest(text)


async def queue(db: AsyncSession, owner_id: int | None, group: str | None = None) -> None:
    """Queue the embedding of an owner's changed notes: a user's, or a group's (a group-owned
    note has no owning user)."""
    if owner_id:
        await enqueue(db, "notes.embed", {"user_id": owner_id}, user_id=owner_id,
                      run_at=datetime.now(UTC) + timedelta(seconds=30), dedupe_key=f"notes.embed:{owner_id}")
    elif group:
        await enqueue(db, "notes.embed", {"group": group},
                      run_at=datetime.now(UTC) + timedelta(seconds=30), dedupe_key=f"notes.embed:g:{group}"[:200])


async def embed_pending(db: AsyncSession, user_id: int | None, *, group: str | None = None) -> int:
    """Embed this user's notes whose text changed since their last embedding."""
    owner = Note.owner_user_id == user_id if user_id is not None else Note.owner_group == group

    async def load_rows(local_only: bool, key: str) -> list[Note]:
        return list((await db.execute(select(Note).where(
            owner, Note.deleted_at.is_(None), Note.local_only.is_(local_only),
            or_(Note.embed_hash.is_(None), Note.embed_model.is_(None), Note.embed_model != key,
                Note.updated_at > Note.created_at)).limit(500))).scalars())

    return await emb.embed_owned_records(
        db, user_id, group,
        load_rows=load_rows,
        load_texts=lambda rows: _texts_of(db, rows),
        min_chars=MIN_CHARS,
        batch_size=BATCH,
    )
