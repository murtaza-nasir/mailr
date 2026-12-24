"""permission_rules.updated_at: account recovery also takes back rules changed in its window

Recovery (a password change, Sign out everywhere, an admin reset) paused Allow rules made since the
oldest ended session, by created_at. A rule made long ago and switched to Allow in that window kept
its old created_at and stayed Allow. The new column is set on every change of a rule.

A nullable column without a default: a change to the catalogue only, instant on any table size.

Revision ID: a3b017c4e2d1
Revises: f3b9d2e7a1c4
Create Date: 2026-12-23 12:00:00

"""
from collections.abc import Sequence

from alembic import op

revision: str = 'a3b017c4e2d1'
down_revision: str | Sequence[str] | None = 'f3b9d2e7a1c4'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE permission_rules ADD COLUMN updated_at TIMESTAMPTZ")


def downgrade() -> None:
    op.execute("ALTER TABLE permission_rules DROP COLUMN updated_at")
