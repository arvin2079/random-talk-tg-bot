"""quiz rewards (share contact on/off) and capacity (max distinct takers)

Revision ID: d6e9a4b2f835
Revises: c5d8f3a1e724
Create Date: 2026-12-02 16:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d6e9a4b2f835"
down_revision: str | None = "c5d8f3a1e724"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("quizzes", sa.Column("share_contact", sa.Boolean(), server_default="true", nullable=False))
    op.add_column("quizzes", sa.Column("max_takers", sa.Integer(), nullable=True))
    op.add_column("quizzes", sa.Column("takers_count", sa.Integer(), server_default="0", nullable=False))
    op.add_column(
        "attempts", sa.Column("contact_shared", sa.Boolean(), server_default="true", nullable=False)
    )
    # Existing quizzes: count the different people who already took them.
    op.execute(
        "UPDATE quizzes SET takers_count = "
        "(SELECT COUNT(DISTINCT a.user_id) FROM attempts a WHERE a.quiz_id = quizzes.id)"
    )


def downgrade() -> None:
    op.drop_column("attempts", "contact_shared")
    op.drop_column("quizzes", "takers_count")
    op.drop_column("quizzes", "max_takers")
    op.drop_column("quizzes", "share_contact")
