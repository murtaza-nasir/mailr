"""instance_settings.backfills_done: one-off backfills run once on their own after an upgrade

core/backfills.py queues each registered backfill that this setting does not list. The backfills
that existed before were upgrade steps run by hand (`mailr langid-backfill` and the others, now
`mailr maintenance ...`): they are recorded as done here, so an upgrade does not read a year of
stored mail again for them. A fresh install has nothing for them to do either.

One small row: instant.

Revision ID: a3014b7d2c50
Revises: a3b017c4e2d1
Create Date: 2026-12-23 14:00:00

"""
import json
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision: str = 'a3014b7d2c50'
down_revision: str | Sequence[str] | None = 'a3b017c4e2d1'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_EXISTING = ("langid-backfill", "share-origin-backfill", "address-clean-backfill", "auth-results-backfill",
             "unplaced-images-backfill", "delivered-to-backfill", "embed-model-backfill", "reattribute-orders")


def upgrade() -> None:
    at = datetime.now(UTC).isoformat()
    op.get_bind().execute(sa.text(
        "INSERT INTO instance_settings (key, value) VALUES ('backfills_done', CAST(:v AS jsonb)) "
        "ON CONFLICT (key) DO NOTHING"), {"v": json.dumps({n: at for n in _EXISTING})})


def downgrade() -> None:
    op.execute("DELETE FROM instance_settings WHERE key = 'backfills_done'")
