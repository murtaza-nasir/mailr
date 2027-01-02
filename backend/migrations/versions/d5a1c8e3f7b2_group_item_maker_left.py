"""Group notes and tables: mark the ones whose maker was deleted

When the person who made a group's note, list or table is deleted, another member takes over its
`created_by` so the version history has a home (notes/sharing._hand_over_group_items). Until now
that member then had the maker's rights too (share level, delete, Move out of the group). The new
flag says the maker is gone: `created_by` then only names whose version store holds the item, and
nobody has the maker's rights (notes/acl.maker_id); an admin still deletes and moves it out.

Items handed over before this revision cannot be told apart and keep their heir as the maker.

Time on production: an added column with a constant default; well under a second.

Revision ID: d5a1c8e3f7b2
Revises: d4a8e1c6b2f9
Create Date: 2027-01-01 12:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'd5a1c8e3f7b2'
down_revision: str | Sequence[str] | None = 'd4a8e1c6b2f9'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for table in ("notes", "tables"):
        op.add_column(table, sa.Column("maker_left", sa.Boolean(), nullable=False, server_default="false"))


def downgrade() -> None:
    for table in ("notes", "tables"):
        op.drop_column(table, "maker_left")
