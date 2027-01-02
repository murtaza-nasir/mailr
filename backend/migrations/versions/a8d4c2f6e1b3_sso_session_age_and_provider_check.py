"""Single sign-on: the session age and the provider check

sessions.sso_at is when the provider last signed the person in for a session (a web or phone
sign-in through single sign-on, and a hand-over from such a session); after
MAILR_OIDC_MAX_SESSION_HOURS a web session ends (core/auth); sessions.sso_native marks a session that
the server opened for a phone app (native single sign-on, a hand-over), which the limit leaves alone. users.oidc_refresh_enc holds the
provider's refresh token (offline access only), encrypted with the user's key, for the hourly
provider check (core/oidc_check.py); users.oidc_checked_at is the time of its last answer. All
start empty.

Time on production: four nullable or defaulted columns on small tables; well under a second.

Revision ID: a8d4c2f6e1b3
Revises: e7b3d9a1c5f2
Create Date: 2027-01-01 20:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'a8d4c2f6e1b3'
down_revision: str | Sequence[str] | None = 'e7b3d9a1c5f2'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("sessions", sa.Column("sso_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("sessions", sa.Column("sso_native", sa.Boolean(), server_default="false", nullable=False))
    op.add_column("users", sa.Column("oidc_refresh_enc", sa.LargeBinary(), nullable=True))
    op.add_column("users", sa.Column("oidc_checked_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "oidc_checked_at")
    op.drop_column("users", "oidc_refresh_enc")
    op.drop_column("sessions", "sso_native")
    op.drop_column("sessions", "sso_at")
