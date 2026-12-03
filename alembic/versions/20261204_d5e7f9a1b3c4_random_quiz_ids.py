"""random quiz ids: existing quizzes get random 4-6 digit ids; references follow (ON UPDATE CASCADE)

Quiz ids are shown to users, so a sequence would reveal how many quizzes exist and their order.

Revision ID: d5e7f9a1b3c4
Revises: c4d6e8f0a2b3
Create Date: 2026-12-04 14:00:00
"""

import secrets
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d5e7f9a1b3c4"
down_revision: str | None = "c4d6e8f0a2b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ID_MIN, ID_MAX = 1_000, 999_999  # same as bot.db.models.QUIZ_ID_MIN/MAX
REFERENCING = ("questions", "quiz_assets", "attempts", "bookmarks", "skips")


def _recreate_fks(on_update: str | None) -> None:
    for table in REFERENCING:
        name = f"{table}_quiz_id_fkey"
        op.drop_constraint(name, table, type_="foreignkey")
        op.create_foreign_key(
            name, table, "quizzes", ["quiz_id"], ["id"], ondelete="CASCADE", onupdate=on_update
        )


def upgrade() -> None:
    _recreate_fks("CASCADE")
    bind = op.get_bind()
    old_ids = [row[0] for row in bind.execute(sa.text("SELECT id FROM quizzes ORDER BY id"))]
    taken = set(old_ids)
    for old in old_ids:
        new = old
        while new in taken:
            new = ID_MIN + secrets.randbelow(ID_MAX - ID_MIN + 1)
        taken.add(new)
        # Questions, prizes, attempts, bookmarks and skips follow through ON UPDATE CASCADE.
        bind.execute(sa.text("UPDATE quizzes SET id = :new WHERE id = :old"), {"new": new, "old": old})
    # New ids come from the app (random), never from the old sequence.
    op.execute("ALTER TABLE quizzes ALTER COLUMN id DROP DEFAULT")


def downgrade() -> None:
    # The old sequential ids are not restored (nothing depends on them); only the schema goes back.
    op.execute("ALTER TABLE quizzes ALTER COLUMN id SET DEFAULT nextval('quizzes_id_seq')")
    _recreate_fks(None)
