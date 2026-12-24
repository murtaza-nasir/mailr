"""People by domain: an index for the Screener's colleague and known-domain counts

core/screener.py `_colleagues` and `_domain_known` count a user's people at one domain
(`split_part(email, '@', 2) = :d`) for each message from an undecided sender; without this index
each count reads all of the user's people.

Time on production: 9,460 rows in people (2.4 MB): the index builds in well under a second. It
takes a SHARE lock on people meanwhile (inserts wait; reads go on).

Revision ID: a3b035e2c7d4
Revises: a3006c1d9e47
Create Date: 2026-12-23 18:00:00

"""
from collections.abc import Sequence

from alembic import op

revision: str = 'a3b035e2c7d4'
down_revision: str | Sequence[str] | None = 'a3006c1d9e47'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE INDEX IF NOT EXISTS ix_people_user_domain ON people (user_id, split_part(email, '@', 2))")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_people_user_domain")
