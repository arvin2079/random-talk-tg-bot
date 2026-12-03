"""pass limit per round (replaces the takers limit); attempt identity choice and question snapshot

Revision ID: a2b4c6d8e0f1
Revises: f8a1c6d4b057
Create Date: 2026-12-03 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a2b4c6d8e0f1"
down_revision: str | None = "f8a1c6d4b057"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("quizzes", sa.Column("pass_limit", sa.Integer(), nullable=True))
    op.add_column("quizzes", sa.Column("round_passes", sa.Integer(), server_default="0", nullable=False))
    # A capacity set under the old meaning (people) carries over as a pass limit for a new round.
    op.execute("UPDATE quizzes SET pass_limit = max_takers WHERE max_takers IS NOT NULL")
    op.drop_column("quizzes", "max_takers")
    op.add_column(
        "attempts", sa.Column("show_identity", sa.Boolean(), server_default="false", nullable=False)
    )
    op.add_column("attempts", sa.Column("question_ids", sa.JSON(), nullable=True))
    op.add_column("attempts", sa.Column("question_texts", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("attempts", "question_texts")
    op.drop_column("attempts", "question_ids")
    op.drop_column("attempts", "show_identity")
    op.add_column("quizzes", sa.Column("max_takers", sa.Integer(), nullable=True))
    op.execute("UPDATE quizzes SET max_takers = pass_limit")
    op.drop_column("quizzes", "round_passes")
    op.drop_column("quizzes", "pass_limit")
