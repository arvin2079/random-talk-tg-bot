"""optional display name; drop the removed points/rating system

Revision ID: e2b7d4a91c3f
Revises: c06b278c2c13
Create Date: 2026-11-30 20:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e2b7d4a91c3f"
down_revision: str | None = "c06b278c2c13"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("display_name", sa.String(length=32), nullable=True))
    op.drop_column("users", "points")


def downgrade() -> None:
    op.add_column("users", sa.Column("points", sa.Integer(), server_default="0", nullable=False))
    op.drop_column("users", "display_name")
