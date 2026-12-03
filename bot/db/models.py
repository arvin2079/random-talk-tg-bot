from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Auto-increment ids: BIGINT on Postgres, INTEGER on SQLite (tests) so autoincrement works there.
BigId = BigInteger().with_variant(Integer(), "sqlite")


NAME_MAX_LEN = 32
MIN_CHOICES, MAX_CHOICES = 2, 6
CHOICE_MAX_LEN = 150
TITLE_MAX_LEN = 80
# Random quiz ids start at 4 digits. The range starts at 4–6 digits and gets one more digit whenever
# it would be over 10% full, so a free id is always found within a few tries, whatever the count
# (BIGINT allows up to 19 digits).
QUIZ_ID_MIN, QUIZ_ID_MAX = 1_000, 999_999
QUIZ_ID_FILL = 10  # keep the range at least this many times bigger than the number of quizzes
MAX_TAKERS_LIMIT = 100_000  # upper bound for a quiz's capacity
MAX_PRIZES = 5  # prize items per quiz


class Base(DeclarativeBase):
    pass


class Sex:
    MALE = "male"
    FEMALE = "female"
    ALL = (MALE, FEMALE)


class SeePref:
    MALE = "male"
    FEMALE = "female"
    BOTH = "both"
    ALL = (MALE, FEMALE, BOTH)


class QuizStatus:
    DRAFT = "draft"  # being built; only the owner sees it
    ACTIVE = "active"
    PAUSED = "paused"  # paused by owner
    HIDDEN = "hidden"  # hidden by moderation (reports / ban)
    DELETED = "deleted"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)  # Telegram user id
    username: Mapped[str | None] = mapped_column(String(64))
    first_name: Mapped[str | None] = mapped_column(String(128))  # from Telegram, kept in sync
    display_name: Mapped[str | None] = mapped_column(String(NAME_MAX_LEN))  # optional, chosen by the user
    sex: Mapped[str | None] = mapped_column(String(8), index=True)
    see_pref: Mapped[str] = mapped_column(String(8), default=SeePref.BOTH, server_default=SeePref.BOTH)
    bio: Mapped[str | None] = mapped_column(Text)  # legacy «message for others»; no longer asked or shown
    province: Mapped[str | None] = mapped_column(String(8), index=True)  # bot.provinces code, optional
    # Quiz-recommendation filter by the owner's province; empty/None = all provinces.
    see_provinces: Mapped[list[str] | None] = mapped_column(JSON)
    onboarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    referred_by: Mapped[int | None] = mapped_column(BigInteger, index=True)
    # Where the user first came from (bot.services.links.source_for); set once, on the first /start.
    source: Mapped[str | None] = mapped_column(String(40), index=True)
    referral_credited: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    referral_bonus: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    is_banned: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    bot_blocked: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    # Soft deletion: the row and all its data stay in the DB; the user just stops seeing it.
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set when an account is deleted: the user's own lists only show things created after this.
    data_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Audit: the profile as it was at each account deletion (the live fields are reset to start fresh).
    past_profiles: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON)
    # Admin-set limits for this user only ({setting key: value}); a missing key = the global setting.
    limit_overrides: Mapped[dict[str, int] | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    @property
    def is_onboarded(self) -> bool:
        return self.onboarded_at is not None and self.deleted_at is None


class Quiz(Base):
    __tablename__ = "quizzes"

    # Random (QUIZ_ID_MIN..QUIZ_ID_MAX), not a sequence: shown to users, so it mustn't reveal how many
    # quizzes exist or which came first. Set by repo.quizzes.new_quiz_id().
    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=False)
    owner_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), index=True)
    title: Mapped[str | None] = mapped_column(String(TITLE_MAX_LEN))  # optional name given by the owner
    # Optional message shown on this quiz's card before someone starts it (replaces the old per-user
    # «message for others», users.bio, which is kept in the DB only for the record).
    message: Mapped[str | None] = mapped_column(Text)
    min_correct: Mapped[int] = mapped_column(Integer)
    question_count: Mapped[int] = mapped_column(Integer)  # live (not deleted) questions
    status: Mapped[str] = mapped_column(String(16), default=QuizStatus.ACTIVE, index=True)
    # Random, unguessable code used in share links: t.me/<bot>?start=q_<share_code>
    share_code: Mapped[str | None] = mapped_column(String(16), unique=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # soft delete
    attempts_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    passes_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Reward for passing: the owner's Telegram contact (on by default) and/or a prize (QuizAsset).
    share_contact: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    # Public: dealt in the random feed. Private: only reachable through its link.
    is_public: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    # Pass limit: after this many passes in the current round the quiz pauses itself (None = unlimited).
    # A round starts when the quiz is published or resumed; resuming asks for a new limit.
    pass_limit: Mapped[int | None] = mapped_column(Integer)
    round_passes: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    takers_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # distinct people
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    @property
    def is_full(self) -> bool:
        return self.pass_limit is not None and self.round_passes >= self.pass_limit


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    quiz_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("quizzes.id", ondelete="CASCADE", onupdate="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)  # free-text reference answer, or the correct choice's text
    # Multiple choice: the options (2..MAX_CHOICES), checked by exact match without the AI judge.
    choices: Mapped[list[str] | None] = mapped_column(JSON)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # removed while editing


class AssetKind:
    BANNER = "banner"  # optional photo shown on the quiz card
    PRIZE = "prize"  # optional link / text / file sent to everyone who passes


class QuizAsset(Base):
    """Banners and prizes. Files stay on Telegram (only ids are stored). Never deleted: replacing or
    removing one only sets deleted_at (+ who), so the admin keeps a full audit trail."""

    __tablename__ = "quiz_assets"

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    quiz_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("quizzes.id", ondelete="CASCADE", onupdate="CASCADE"), index=True
    )
    owner_id: Mapped[int] = mapped_column(BigInteger, index=True)
    kind: Mapped[str] = mapped_column(String(8))
    media: Mapped[str] = mapped_column(
        String(16)
    )  # photo | document | video | audio | voice | animation | text
    file_id: Mapped[str | None] = mapped_column(String(512))
    file_unique_id: Mapped[str | None] = mapped_column(String(128))
    file_name: Mapped[str | None] = mapped_column(String(256))
    mime: Mapped[str | None] = mapped_column(String(128))
    size: Mapped[int | None] = mapped_column(BigInteger)
    text: Mapped[str | None] = mapped_column(Text)  # the link/text prize, or a file's caption
    archive_message_id: Mapped[int | None] = mapped_column(BigInteger)  # copy in the archive channel
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_by: Mapped[str | None] = mapped_column(String(16))  # owner | replaced | admin


class Attempt(Base):
    __tablename__ = "attempts"
    __table_args__ = (
        # attempt_no is 1..max_attempts_per_quiz; the unique key makes double-submits impossible.
        UniqueConstraint("user_id", "quiz_id", "attempt_no", name="uq_attempts_user_quiz_no"),
        Index("ix_attempts_owner_passed", "owner_id", "passed"),
        Index("ix_attempts_user_passed", "user_id", "passed"),
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    quiz_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("quizzes.id", ondelete="CASCADE", onupdate="CASCADE")
    )
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    owner_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    answers: Mapped[list[str] | None] = mapped_column(JSON)
    verdicts: Mapped[list[bool] | None] = mapped_column(JSON)
    correct_count: Mapped[int] = mapped_column(Integer)
    total: Mapped[int] = mapped_column(Integer)
    passed: Mapped[bool] = mapped_column(Boolean)
    attempt_no: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    # Snapshot of quiz.share_contact when passed: only then are the two «connected» (contacts swapped).
    contact_shared: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    # Chosen by the taker at the start: may the quiz owner see who they are in the quiz insights?
    # (Their answers are shown to the owner either way, anonymously unless this is true.)
    show_identity: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    # The questions as they were when answered (ids + texts), so insights stay right after edits.
    question_ids: Mapped[list[int] | None] = mapped_column(JSON)
    question_texts: Mapped[list[str] | None] = mapped_column(JSON)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # revoked by an admin
    # "Remove from my connections" (soft): hidden only for the side that removed it.
    user_hidden_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    owner_hidden_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )


class Bookmark(Base):
    """A quiz the user saved to answer later."""

    __tablename__ = "bookmarks"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    quiz_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("quizzes.id", ondelete="CASCADE", onupdate="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # soft delete


class Skip(Base):
    __tablename__ = "skips"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    quiz_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("quizzes.id", ondelete="CASCADE", onupdate="CASCADE"), primary_key=True
    )
    skipped_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Block(Base):
    __tablename__ = "blocks"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    blocked_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (UniqueConstraint("reporter_id", "target_id", name="uq_reports_reporter_target"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    reporter_id: Mapped[int] = mapped_column(BigInteger, index=True)
    target_id: Mapped[int] = mapped_column(BigInteger, index=True)
    reason: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="open", index=True)  # open | dismissed | actioned
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RequiredChat(Base):
    __tablename__ = "required_chats"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    title: Mapped[str] = mapped_column(String(256))
    invite_link: Mapped[str | None] = mapped_column(String(256))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON)
