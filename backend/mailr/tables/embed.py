"""Embeddings of tables for the assistant's semantic search.
A table's text is its name, description, column names and the text of its rows (text cells,
option names and kept-as-text values), cut at 8,000 characters. Tables of at least MIN_CHARS
characters are embedded in batches by the worker, never on the request path. A local-only table is
embedded only by a local endpoint, exactly as a local-only note.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from mailr.core.jobs import enqueue
from mailr.intel import embed as emb
from mailr.tables.models import DataTable, TableColumn, TableRow

MIN_CHARS = 300
BATCH = 32
MAX_CHARS = 8000


async def text_of(db: AsyncSession, t: DataTable, *, cols: list[str] | None = None) -> str:
    if cols is None:
        cols = list((await db.execute(select(TableColumn.name).where(TableColumn.table_id == t.id,
                                                                     TableColumn.deleted_at.is_(None))
                                      .order_by(TableColumn.order))).scalars().all())
    parts = [t.name or "", t.description or "", " · ".join(cols)]
    size = sum(len(p) for p in parts)
    for (txt,) in (await db.execute(select(TableRow.search_text).where(TableRow.table_id == t.id,
                                                                        TableRow.deleted_at.is_(None))
                                    .order_by(TableRow.order).limit(2000))).all():
        if size >= MAX_CHARS:
            break
        parts.append(txt)
        size += len(txt) + 1
    return "\n".join(p for p in parts if p).strip()[:MAX_CHARS]


async def _texts_of(db: AsyncSession, tables: list[DataTable]) -> list[str]:
    tids = [t.id for t in tables]
    cols_by_table: dict[int, list[str]] = {}
    if tids:
        q = (select(TableColumn.table_id, TableColumn.name)
             .where(TableColumn.table_id.in_(tids), TableColumn.deleted_at.is_(None))
             .order_by(TableColumn.table_id, TableColumn.order))
        for tid, name in (await db.execute(q)).all():
            cols_by_table.setdefault(tid, []).append(name)
    return [await text_of(db, t, cols=cols_by_table.get(t.id, [])) for t in tables]


def digest(text: str) -> str:
    return emb.text_digest(text)


async def queue(db: AsyncSession, owner_id: int | None, group: str | None = None) -> None:
    """Queue the embedding of an owner's changed tables: a user's, or a group's (a group-owned
    table has no owning user)."""
    if owner_id:
        await enqueue(db, "tables.embed", {"user_id": owner_id}, user_id=owner_id,
                      run_at=datetime.now(UTC) + timedelta(seconds=60), dedupe_key=f"tables.embed:{owner_id}")
    elif group:
        await enqueue(db, "tables.embed", {"group": group},
                      run_at=datetime.now(UTC) + timedelta(seconds=60), dedupe_key=f"tables.embed:g:{group}"[:200])


async def embed_pending(db: AsyncSession, user_id: int | None, *, group: str | None = None) -> int:
    """Embed this user's tables whose text changed since their last embedding."""
    owner = DataTable.owner_user_id == user_id if user_id is not None else DataTable.owner_group == group

    async def load_rows(local_only: bool, _key: str) -> list[DataTable]:
        return list((await db.execute(select(DataTable).where(
            owner, DataTable.deleted_at.is_(None),
            DataTable.local_only.is_(local_only)).limit(500))).scalars())

    return await emb.embed_owned_records(
        db, user_id, group,
        load_rows=load_rows,
        load_texts=lambda rows: _texts_of(db, rows),
        min_chars=MIN_CHARS,
        batch_size=BATCH,
        max_chars=MAX_CHARS,
    )
