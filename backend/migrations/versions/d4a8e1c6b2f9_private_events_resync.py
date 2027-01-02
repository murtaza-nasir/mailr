"""Private events on calendars shared with a person or a group: fetch them again as blocks

calendar/private_events.py now writes someone else's private event to a person's mirror as a block
(times only). Rows mirrored before that are full copies. This clears their ETags and their
calendars' sync tokens, so the next sync fetches them again and stores the blocks
(`private_events.RESYNC_SQL`; the owner's own rows are fetched again unchanged).

Time on production: only rows of built-in accounts whose text holds CLASS:PRIVATE; well under a
second.

Revision ID: d4a8e1c6b2f9
Revises: b7e4d2a9c1f3
Create Date: 2027-01-01 12:00:00

"""
from collections.abc import Sequence

from alembic import op

revision: str = 'd4a8e1c6b2f9'
down_revision: str | Sequence[str] | None = 'b7e4d2a9c1f3'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# A copy of private_events.RESYNC_SQL as of this revision (a migration never imports app code).
RESYNC_SQL = (
    "WITH hit AS (SELECT o.id, o.collection_id FROM cal_objects o JOIN connectors c ON c.id = o.connector_id "
    "WHERE c.builtin AND o.deleted_at IS NULL AND o.kind = 'event' AND o.ics ILIKE '%CLASS:PRIVATE%' "
    "AND o.ics NOT ILIKE '%X-MAILR-PRIVATE%'), "
    "o AS (UPDATE cal_objects SET etag = NULL WHERE id IN (SELECT id FROM hit) RETURNING id) "
    "UPDATE cal_collections SET sync_token = NULL, ctag = NULL "
    "WHERE id IN (SELECT collection_id FROM hit)")


def upgrade() -> None:
    op.execute(RESYNC_SQL)


def downgrade() -> None:
    pass
