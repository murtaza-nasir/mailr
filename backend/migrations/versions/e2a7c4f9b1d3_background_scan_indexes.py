"""Indexes for three background scans; the provider thread-key index goes

Production's pg_stat_statements (14 Oct to 22 Dec 2026) put these among the costliest queries:
- ix_msg_orphan: a mirror account's orphan check (connectors/runner.py finalize_orphans),
  37,504 calls at 43 ms, each a scan of the user's messages.
- ix_people_user_lower_name: the Speakr speaker-name lookup by lower(name), 131,163 calls at 7 ms.
- ix_msg_retention: a store-mode account's retention batch (connectors/tasks.py retention),
  5,012 calls at 91 ms.

The predicates say `IS FALSE`, as the queries do (SQLAlchemy's `.is_(False)`): Postgres cannot
prove `deleted IS FALSE` from `NOT deleted`, so an index with `WHERE NOT deleted` is never used.

ix_messages_thread_key: nothing reads the provider thread key since 0.40.64 (mail joins a
conversation only through reply headers); the index was still written on every message change.

The indexes are built and dropped CONCURRENTLY, outside a transaction. Re-runnable: an index an
interrupted build left invalid is dropped and built again.

Based on the unmerged dev/perf-backend commit d86906e8.

Revision ID: e2a7c4f9b1d3
Revises: c5d8e2a9f3b7
Create Date: 2026-12-22 12:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'e2a7c4f9b1d3'
down_revision: str | Sequence[str] | None = 'c5d8e2a9f3b7'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ADD = [
    ("ix_msg_orphan",
     "CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_msg_orphan "
     "ON messages (user_id, ((upstream->'orphan'->>'connector'))) "
     "WHERE upstream ? 'orphan' AND deleted IS FALSE"),
    ("ix_people_user_lower_name",
     "CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_people_user_lower_name "
     "ON people (user_id, lower(name)) WHERE blocked IS FALSE"),
    ("ix_msg_retention",
     "CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_msg_retention ON messages (connector_id, id) "
     "WHERE upstream_deleted_at IS NULL AND deleted IS FALSE AND draft IS FALSE "
     "AND jmap_id IS NOT NULL AND blob_id IS NOT NULL"),
]
_THREAD_KEY = ("CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_messages_thread_key ON messages "
               "(user_id, ((upstream->>'thread_key'))) WHERE (upstream->>'thread_key') IS NOT NULL")


def _create(name: str, ddl: str) -> None:
    valid = op.get_bind().execute(sa.text(
        "SELECT i.indisvalid FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = :n"),
        {"n": name}).scalar()
    if valid is False:
        op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
    op.execute(ddl)


def upgrade() -> None:
    with op.get_context().autocommit_block():
        for name, ddl in _ADD:
            _create(name, ddl)
        op.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_messages_thread_key")


def downgrade() -> None:
    with op.get_context().autocommit_block():
        _create("ix_messages_thread_key", _THREAD_KEY)
        for name, _ in reversed(_ADD):
            op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
