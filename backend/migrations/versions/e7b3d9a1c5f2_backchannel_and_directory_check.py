"""Deprovisioning: the single sign-on session id, and accounts the directory check turned off

sessions.oidc_sid holds the `sid` claim of the single sign-on that opened a session, so the
provider's back-channel logout can end exactly that session (core/idp.backchannel_logout).
users.directory_disabled marks an account that the directory check (core/ldap.sync) turned off;
only such an account is turned on again by the check. Both start empty (NULL and false).

Time on production: two nullable or defaulted columns and one index on small tables; well
under a second.

Revision ID: e7b3d9a1c5f2
Revises: c4f1a8e2d6b9
Create Date: 2027-01-01 14:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'e7b3d9a1c5f2'
down_revision: str | Sequence[str] | None = 'c4f1a8e2d6b9'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("sessions", sa.Column("oidc_sid", sa.String(length=255), nullable=True))
    op.create_index("ix_sessions_oidc_sid", "sessions", ["oidc_sid"])
    op.add_column("users", sa.Column("directory_disabled", sa.Boolean(), server_default="false", nullable=False))


def downgrade() -> None:
    op.drop_column("users", "directory_disabled")
    op.drop_index("ix_sessions_oidc_sid", table_name="sessions")
    op.drop_column("sessions", "oidc_sid")
