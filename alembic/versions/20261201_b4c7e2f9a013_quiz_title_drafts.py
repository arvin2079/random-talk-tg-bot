"""quiz title, drafts and soft-deleted questions (quiz editor)

Revision ID: b4c7e2f9a013
Revises: a91d5e0c4b62
Create Date: 2026-12-01 14:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b4c7e2f9a013"
down_revision: str | None = "a91d5e0c4b62"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("quizzes", sa.Column("title", sa.String(length=80), nullable=True))
    op.add_column("questions", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("questions", "deleted_at")
    op.drop_column("quizzes", "title")
