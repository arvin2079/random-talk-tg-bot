"""per-quiz message shown on the card (replaces the per-user «message for others»)

Revision ID: e7f0b5c3a946
Revises: d6e9a4b2f835
Create Date: 2026-12-02 18:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e7f0b5c3a946"
down_revision: str | None = "d6e9a4b2f835"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("quizzes", sa.Column("message", sa.Text(), nullable=True))
    # Existing quizzes keep showing what their cards showed until now: the owner's old message.
    op.execute(
        "UPDATE quizzes SET message = (SELECT u.bio FROM users u WHERE u.id = quizzes.owner_id) "
        "WHERE message IS NULL"
    )


def downgrade() -> None:
    op.drop_column("quizzes", "message")
