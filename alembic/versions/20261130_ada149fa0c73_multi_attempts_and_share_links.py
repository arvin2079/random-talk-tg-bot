"""multi attempts and share links

Revision ID: ada149fa0c73
Revises: 7d36bae541dd
Create Date: 2026-11-30 15:04:11.972133
"""

import secrets
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "ada149fa0c73"
down_revision: str | None = "7d36bae541dd"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Multiple attempts per quiz: numbered attempts, unique per (user, quiz, number).
    op.add_column("attempts", sa.Column("attempt_no", sa.Integer(), server_default="1", nullable=False))
    op.drop_constraint("uq_attempts_user_quiz", "attempts", type_="unique")
    op.create_unique_constraint("uq_attempts_user_quiz_no", "attempts", ["user_id", "quiz_id", "attempt_no"])

    # Share links: random code per quiz; backfill existing quizzes.
    op.add_column("quizzes", sa.Column("share_code", sa.String(length=16), nullable=True))
    conn = op.get_bind()
    ids = [row[0] for row in conn.execute(sa.text("SELECT id FROM quizzes WHERE share_code IS NULL"))]
    for quiz_id in ids:
        conn.execute(
            sa.text("UPDATE quizzes SET share_code = :code WHERE id = :id"),
            {"code": secrets.token_urlsafe(6), "id": quiz_id},
        )
    op.create_unique_constraint("uq_quizzes_share_code", "quizzes", ["share_code"])


def downgrade() -> None:
    op.drop_constraint("uq_quizzes_share_code", "quizzes", type_="unique")
    op.drop_column("quizzes", "share_code")
    op.drop_constraint("uq_attempts_user_quiz_no", "attempts", type_="unique")
    op.execute("DELETE FROM attempts WHERE attempt_no > 1")
    op.create_unique_constraint("uq_attempts_user_quiz", "attempts", ["user_id", "quiz_id"])
    op.drop_column("attempts", "attempt_no")
