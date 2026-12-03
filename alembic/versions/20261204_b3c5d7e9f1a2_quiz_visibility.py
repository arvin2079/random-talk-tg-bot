"""public / private quizzes (private = link only, never in the random feed)

Revision ID: b3c5d7e9f1a2
Revises: a2b4c6d8e0f1
Create Date: 2026-12-04 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b3c5d7e9f1a2"
down_revision: str | None = "a2b4c6d8e0f1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Every existing quiz stays public.
    op.add_column("quizzes", sa.Column("is_public", sa.Boolean(), server_default="true", nullable=False))


def downgrade() -> None:
    op.drop_column("quizzes", "is_public")
