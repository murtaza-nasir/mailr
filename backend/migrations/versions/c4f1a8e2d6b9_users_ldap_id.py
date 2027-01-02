"""LDAP sign-in: the directory entry of an account

users.ldap_id holds the stable id of the account's LDAP entry (MAILR_LDAP_ID_ATTRIBUTE, such as
entryUUID or objectGUID), set at the first LDAP sign-in (core/ldap.py). NULL for every account
today.

Time on production: adds a nullable column and a unique index to users (a handful of rows).

Revision ID: c4f1a8e2d6b9
Revises: d5a1c8e3f7b2
Create Date: 2027-01-01 12:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'c4f1a8e2d6b9'
down_revision: str | Sequence[str] | None = 'd5a1c8e3f7b2'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("ldap_id", sa.String(length=255), nullable=True))
    op.create_unique_constraint("users_ldap_id_key", "users", ["ldap_id"])


def downgrade() -> None:
    op.drop_constraint("users_ldap_id_key", "users", type_="unique")
    op.drop_column("users", "ldap_id")
