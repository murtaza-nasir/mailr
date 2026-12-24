"""Drop 13 indexes that repeat the start of another index; fillfactor 90 on messages

Each dropped index is the leading column(s) of a unique or composite index on the same table,
which serves the same lookups, so no query plan changes; each was written on every insert. The
trigram indexes for cc:, bcc:, list: and filename: searches stay.

messages gets fillfactor 90: pages filled from now on keep a tenth free, so a new version of a
row (mark read, a label) fits on its page and most such updates become HOT updates that write no
index entry. Existing pages take the setting as they are rewritten (VACUUM FULL would do all at
once; not needed).

Time on production: the drops are catalogue changes of indexes of 8 to 96 kB each, the ALTER
TABLE ... SET only changes the catalogue. Under a second in all; each statement takes a brief
ACCESS EXCLUSIVE lock on its table.

Revision ID: a3013e5f8b21
Revises: a3014b7d2c50
Create Date: 2026-12-23 15:00:00

"""
from collections.abc import Sequence

from alembic import op

revision: str = 'a3013e5f8b21'
down_revision: str | Sequence[str] | None = 'a3014b7d2c50'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# index -> (table, columns), for the downgrade.
_DUPLICATES = {
    "ix_labels_user_id": ("labels", "user_id"),
    "ix_identities_user_id": ("identities", "user_id"),
    "ix_permission_rules_user_id": ("permission_rules", "user_id"),
    "ix_forward_addresses_user_id": ("forward_addresses", "user_id"),
    "ix_chat_sessions_user_id": ("chat_sessions", "user_id"),
    "ix_assistant_skills_user_id": ("assistant_skills", "user_id"),
    "ix_kb_memories_user_id": ("kb_memories", "user_id"),
    "ix_assistant_runs_order_id": ("assistant_runs", "order_id"),
    "ix_reminder_states_user_id": ("reminder_states", "user_id"),
    "ix_cal_collections_user_id": ("cal_collections", "user_id"),
    "ix_speakr_participant_aliases_conn": ("speakr_participant_aliases", "connector_id, name"),
    "ix_trusted_addresses_user_id": ("trusted_addresses", "user_id"),
    "ix_review_sender_choices_user_id": ("review_sender_choices", "user_id"),
}


def upgrade() -> None:
    for name in _DUPLICATES:
        op.execute(f"DROP INDEX IF EXISTS {name}")
    op.execute("ALTER TABLE messages SET (fillfactor = 90)")


def downgrade() -> None:
    op.execute("ALTER TABLE messages RESET (fillfactor)")
    for name, (table, cols) in _DUPLICATES.items():
        op.execute(f"CREATE INDEX IF NOT EXISTS {name} ON {table} ({cols})")
