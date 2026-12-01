"""multiple-choice questions

Revision ID: f3a8c1d27b90
Revises: e2b7d4a91c3f
Create Date: 2026-12-01 09:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f3a8c1d27b90"
down_revision: str | None = "e2b7d4a91c3f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("questions", sa.Column("choices", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("questions", "choices")
