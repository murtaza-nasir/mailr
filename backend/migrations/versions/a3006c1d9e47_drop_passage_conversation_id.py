"""Drop message_passages.conversation_id: written, never read, and stale after merges

Searches find a passage's conversation through its message. 11 % of the column (23,282 of 213,666
rows on production) named a conversation other than the message's, after merges and rethreads.

DROP COLUMN only marks the column dropped in the catalogue: instant on any size (a brief ACCESS
EXCLUSIVE lock); the 8 bytes a row are reused as rows are rewritten.

Revision ID: a3006c1d9e47
Revises: a3013e5f8b21
Create Date: 2026-12-23 15:30:00

"""
from collections.abc import Sequence

from alembic import op

revision: str = 'a3006c1d9e47'
down_revision: str | Sequence[str] | None = 'a3013e5f8b21'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE message_passages DROP COLUMN IF EXISTS conversation_id")


def downgrade() -> None:
    op.execute("ALTER TABLE message_passages ADD COLUMN conversation_id BIGINT")
    op.execute("UPDATE message_passages p SET conversation_id = m.conversation_id FROM messages m WHERE m.id = p.message_id")
