"""user acquisition source (campaign tracking)

Revision ID: a91d5e0c4b62
Revises: f3a8c1d27b90
Create Date: 2026-12-01 11:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a91d5e0c4b62"
down_revision: str | None = "f3a8c1d27b90"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("source", sa.String(length=40), nullable=True))
    op.create_index(op.f("ix_users_source"), "users", ["source"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_users_source"), table_name="users")
    op.drop_column("users", "source")
