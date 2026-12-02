"""users.past_profiles: the profile as it was at each account deletion (audit)

Revision ID: f8a1c6d4b057
Revises: e7f0b5c3a946
Create Date: 2026-12-02 20:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f8a1c6d4b057"
down_revision: str | None = "e7f0b5c3a946"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("past_profiles", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "past_profiles")
