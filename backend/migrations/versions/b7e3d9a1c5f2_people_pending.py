"""people_pending: counts that wait for a busy person row

Ingest adds each message to its sender's (or recipients') row in `people`. When another
transaction holds that row, the message's share goes to this table instead and the scheduler adds
it a minute later (core/people.py). Production logged ingests waiting up to 306 s on such a lock.

Revision ID: b7e3d9a1c5f2
Revises: e2a7c4f9b1d3
Create Date: 2026-12-22 18:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'b7e3d9a1c5f2'
down_revision: str | Sequence[str] | None = 'e2a7c4f9b1d3'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "people_pending",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("organization", sa.String(300), nullable=False),
        sa.Column("received", sa.Integer(), nullable=False),
        sa.Column("sent", sa.Integer(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("strength", sa.Float(), nullable=False),
    )
    op.create_index("ix_people_pending_user_id", "people_pending", ["user_id"])


def downgrade() -> None:
    op.drop_table("people_pending")
