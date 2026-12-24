"""Learned list order: the last check id each section has taken in

notes/learn.py took in only checks whose device time is after the section's `learned_through`.
A check from a phone that was offline arrives with an older time and was never learned. The new
columns hold the highest check id taken in, so a check that arrives later with an older time is
still learned (in a trip of its own).

The columns start at the highest id of the checks at or before `learned_through`, which keeps
the checks already learned from being learned again.

Time on production: 45 rows in checkitem_checks and 33 in note_sections; well under a second.

Revision ID: b7e4d2a9c1f3
Revises: a3b035e2c7d4
Create Date: 2026-12-24 12:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'b7e4d2a9c1f3'
down_revision: str | Sequence[str] | None = 'a3b035e2c7d4'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("notes", sa.Column("top_learned_id", sa.BigInteger(), nullable=True))
    op.add_column("note_sections", sa.Column("learned_id", sa.BigInteger(), nullable=True))
    op.execute("""
        UPDATE note_sections s SET learned_id = (
            SELECT max(c.id) FROM checkitem_checks c
            WHERE c.note_id = s.note_id AND c.section_id = s.id AND c.device_at <= s.learned_through)
        WHERE s.learned_through IS NOT NULL""")
    op.execute("""
        UPDATE notes n SET top_learned_id = (
            SELECT max(c.id) FROM checkitem_checks c
            WHERE c.note_id = n.id AND c.section_id IS NULL AND c.device_at <= n.top_learned_through)
        WHERE n.top_learned_through IS NOT NULL""")


def downgrade() -> None:
    op.drop_column("note_sections", "learned_id")
    op.drop_column("notes", "top_learned_id")
