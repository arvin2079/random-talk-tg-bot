from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import Attempt, Block, Bookmark, Quiz, QuizStatus, Skip, User
from bot.repo import quizzes as quiz_repo
from bot.repo.attempts import are_connected
from bot.repo.users import delete_account
from bot.services.matching import bookmarked_quizzes, get_eligible_quiz, history, pick_random_quiz

NOW = datetime.now(UTC)


def mk_user(uid: int, sex: str, pref: str = "both", **kw: object) -> User:
    return User(id=uid, sex=sex, see_pref=pref, bio="bio", onboarded_at=NOW, **kw)


async def mk_quiz(s: AsyncSession, owner: int, status: str = QuizStatus.ACTIVE) -> Quiz:
    q = await quiz_repo.create_quiz(s, owner, [("q1", "a1"), ("q2", "a2")], 1)
    q.status = status
    await s.flush()
    return q


async def eligible_ids(s: AsyncSession, user: User, skip_days: int = 7) -> set[int]:
    seen: set[int] = set()
    for _ in range(40):  # random pick → sample a few times
        r = await pick_random_quiz(s, user, skip_cooldown_days=skip_days)
        if r:
            seen.add(r[0].id)
    return seen


async def test_filters(session: AsyncSession) -> None:
    me = mk_user(1, "male", "female")
    f1, f2, m1 = mk_user(2, "female"), mk_user(3, "female"), mk_user(4, "male")
    banned = mk_user(5, "female", is_banned=True)
    not_onboarded = User(id=6, sex="female", see_pref="both")
    session.add_all([me, f1, f2, m1, banned, not_onboarded])
    await session.flush()

    q_f1 = await mk_quiz(session, 2)
    q_f2 = await mk_quiz(session, 3)
    await mk_quiz(session, 4)  # male: filtered by pref
    await mk_quiz(session, 5)  # banned owner
    await mk_quiz(session, 6)  # owner not onboarded
    await mk_quiz(session, 1)  # own quiz
    await mk_quiz(session, 2, QuizStatus.PAUSED)
    await mk_quiz(session, 3, QuizStatus.HIDDEN)

    assert await eligible_ids(session, me) == {q_f1.id, q_f2.id}

    me.see_pref = "both"
    assert len(await eligible_ids(session, me)) == 3  # + male quiz


async def test_attempts_skips_blocks(session: AsyncSession) -> None:
    me = mk_user(1, "male")
    a, b, c, d = mk_user(2, "female"), mk_user(3, "female"), mk_user(4, "female"), mk_user(5, "male")
    session.add_all([me, a, b, c, d])
    await session.flush()
    qa = await mk_quiz(session, 2)
    qa2 = await mk_quiz(session, 2)
    qb = await mk_quiz(session, 3)
    qc = await mk_quiz(session, 4)
    qd = await mk_quiz(session, 5)

    # Passed one of a's quizzes → none of a's quizzes are dealt again.
    session.add(
        Attempt(quiz_id=qa.id, user_id=1, owner_id=2, correct_count=2, total=2, passed=True, created_at=NOW)
    )
    # Failed b's quiz → b's quiz not dealt (no retry configured).
    session.add(
        Attempt(
            quiz_id=qb.id,
            user_id=1,
            owner_id=3,
            correct_count=0,
            total=2,
            passed=False,
            created_at=NOW - timedelta(hours=5),
        )
    )
    session.add(Skip(user_id=1, quiz_id=qc.id, skipped_at=NOW))  # recently skipped
    session.add(Block(user_id=5, blocked_id=1))  # d blocked me
    await session.flush()

    assert await eligible_ids(session, me) == set()
    # A tried quiz never comes back in the random feed; skip expires at 0 days.
    assert await eligible_ids(session, me, skip_days=0) == {qc.id}
    # …but with attempts left (max 2) it can be retried from history; with max 1 it can't.
    assert await get_eligible_quiz(session, me, qb.id, max_attempts=2) is not None
    assert await get_eligible_quiz(session, me, qb.id, max_attempts=1) is None

    # Opened directly, a connected owner's other quiz is allowed (the card says they're connected);
    # the random feed still never offers it (checked above). Blocked owner → refused.
    assert await get_eligible_quiz(session, me, qa2.id, max_attempts=2) is not None
    assert await get_eligible_quiz(session, me, qd.id, max_attempts=2) is None
    assert await get_eligible_quiz(session, me, 999, max_attempts=2) is None


async def test_ownership_check(session: AsyncSession) -> None:
    session.add_all([mk_user(1, "male"), mk_user(2, "female")])
    await session.flush()
    q = await mk_quiz(session, 1)
    assert await quiz_repo.get_owned(session, q.id, 1) is not None
    assert await quiz_repo.get_owned(session, q.id, 2) is None  # forged mq:delok:<id> from another user
    await quiz_repo.soft_delete(session, q)
    assert await quiz_repo.get_owned(session, q.id, 1) is None
    assert len(await quiz_repo.get_questions(session, q.id)) == 2  # soft delete: data kept in DB


async def test_connection_and_account_deletion(session: AsyncSession) -> None:
    session.add_all([mk_user(1, "male"), mk_user(2, "female"), mk_user(3, "female")])
    await session.flush()
    q = await mk_quiz(session, 2)
    session.add(
        Attempt(quiz_id=q.id, user_id=1, owner_id=2, correct_count=1, total=2, passed=True, created_at=NOW)
    )
    await session.flush()
    assert await are_connected(session, 1, 2)
    assert await are_connected(session, 2, 1)
    assert not await are_connected(session, 1, 3)  # can't report/block strangers

    from sqlalchemy import func, select

    from bot.repo.attempts import unlocked_by, unlocked_me

    assert [u.id for u, _ in await unlocked_by(session, 1)] == [2]

    owner = await session.get(User, 2)
    assert owner is not None
    await delete_account(session, owner)
    await session.flush()
    qid = q.id
    session.expire_all()
    owner = await session.get(User, 2, populate_existing=True)
    # Soft: the row and data stay in the DB …
    assert owner is not None and owner.deleted_at is not None
    assert owner.bio is None and owner.past_profiles and owner.past_profiles[-1]["bio"] == "bio"
    assert owner.onboarded_at is None and owner.sex is None  # asked again on the next signup
    assert len(await quiz_repo.get_questions(session, qid)) == 2
    assert (await session.execute(select(func.count()).select_from(Attempt))).scalar_one() == 1
    # … but for users everything is gone.
    assert await quiz_repo.list_owned(session, 2) == []
    assert await unlocked_by(session, 1) == [] and await unlocked_me(session, 2) == []


async def test_remove_connection_is_soft_and_one_sided(session: AsyncSession) -> None:
    from bot.repo.attempts import hide_connection, unlocked_by, unlocked_me

    session.add_all([mk_user(1, "male"), mk_user(2, "female"), mk_user(3, "female")])
    await session.flush()
    q = await mk_quiz(session, 2)
    a = Attempt(quiz_id=q.id, user_id=1, owner_id=2, correct_count=2, total=2, passed=True, created_at=NOW)
    session.add(a)
    await session.flush()

    assert not await hide_connection(session, a.id, 3)  # strangers can't touch it
    assert await hide_connection(session, a.id, 1)  # answerer removes it from their list
    await session.flush()
    assert await unlocked_by(session, 1) == []
    assert [u.id for u, _ in await unlocked_me(session, 2)] == [1]  # owner still sees it
    assert a.passed and a.revoked_at is None  # nothing else changed


async def test_bookmarks(session: AsyncSession) -> None:
    me = mk_user(1, "male")
    session.add_all([me, mk_user(2, "female"), mk_user(3, "female")])
    await session.flush()
    qa = await mk_quiz(session, 2)
    qb = await mk_quiz(session, 3)
    session.add(Bookmark(user_id=1, quiz_id=qa.id))
    await session.flush()

    # Saved quiz leaves the random feed but stays answerable from the bookmark list.
    assert await eligible_ids(session, me) == {qb.id}
    assert [q.id for q, _ in await bookmarked_quizzes(session, me, max_attempts=2)] == [qa.id]
    assert await get_eligible_quiz(session, me, qa.id, max_attempts=2) is not None

    # Owner pauses it → disappears from the bookmark list.
    qa.status = QuizStatus.PAUSED
    await session.flush()
    assert await bookmarked_quizzes(session, me, max_attempts=2) == []

    # One failed attempt of 2: still answerable from the saved list; after the 2nd it's used up.
    qa.status = QuizStatus.ACTIVE
    session.add(Attempt(quiz_id=qa.id, user_id=1, owner_id=2, correct_count=0, total=2, passed=False))
    await session.flush()
    assert [q.id for q, _ in await bookmarked_quizzes(session, me, max_attempts=2)] == [qa.id]
    session.add(
        Attempt(quiz_id=qa.id, user_id=1, owner_id=2, correct_count=0, total=2, passed=False, attempt_no=2)
    )
    await session.flush()
    assert await bookmarked_quizzes(session, me, max_attempts=2) == []
    assert await get_eligible_quiz(session, me, qa.id, max_attempts=2) is None


async def test_attempt_number_unique_constraint(session: AsyncSession) -> None:
    import pytest
    from sqlalchemy.exc import IntegrityError

    session.add_all([mk_user(1, "male"), mk_user(2, "female")])
    await session.flush()
    q = await mk_quiz(session, 2)
    session.add(Attempt(quiz_id=q.id, user_id=1, owner_id=2, correct_count=0, total=2, passed=False))
    await session.flush()
    # A second attempt with its own number is fine…
    session.add(
        Attempt(quiz_id=q.id, user_id=1, owner_id=2, correct_count=1, total=2, passed=False, attempt_no=2)
    )
    await session.flush()
    # …but the same attempt number twice (double-submit) is rejected by the DB.
    session.add(
        Attempt(quiz_id=q.id, user_id=1, owner_id=2, correct_count=2, total=2, passed=True, attempt_no=2)
    )
    with pytest.raises(IntegrityError):
        await session.flush()


async def test_revoke_attempt(session: AsyncSession) -> None:
    from bot.repo.attempts import unlocked_by, unlocked_me
    from bot.services.moderation import revoke_attempt

    me, owner = mk_user(1, "male"), mk_user(2, "female")
    session.add_all([me, owner])
    await session.flush()
    q = await mk_quiz(session, 2)
    q2 = await mk_quiz(session, 2)
    q.attempts_count, q.passes_count = 1, 1
    a = Attempt(quiz_id=q.id, user_id=1, owner_id=2, correct_count=2, total=2, passed=True, created_at=NOW)
    session.add(a)
    await session.flush()
    assert await are_connected(session, 1, 2)

    assert await revoke_attempt(session, a)
    assert not await revoke_attempt(session, a)  # idempotent
    await session.flush()
    qid, q2id = q.id, q2.id
    session.expire_all()

    assert not await are_connected(session, 1, 2)  # can't report/block anymore
    assert await unlocked_by(session, 1) == [] and await unlocked_me(session, 2) == []
    refreshed = await session.get(Quiz, qid, populate_existing=True)
    assert refreshed is not None and refreshed.passes_count == 0
    u1 = await session.get(User, 1, populate_existing=True)
    u2 = await session.get(User, 2, populate_existing=True)
    assert u1 is not None and u2 is not None
    # Still one attempt per quiz: the revoked quiz is not answerable again,
    # but the owner's other quizzes become available again.
    assert await get_eligible_quiz(session, u1, qid, max_attempts=2) is None
    assert await get_eligible_quiz(session, u1, q2id, max_attempts=2) is not None


async def test_history_and_retry(session: AsyncSession) -> None:
    me = mk_user(1, "male", "female")
    session.add_all([me, mk_user(2, "female"), mk_user(3, "female"), mk_user(4, "male")])
    await session.flush()
    q_fail = await mk_quiz(session, 2)
    q_pass = await mk_quiz(session, 3)
    q_male = await mk_quiz(session, 4)  # not in my sex filter, but reachable via share link
    session.add_all(
        [
            Attempt(quiz_id=q_fail.id, user_id=1, owner_id=2, correct_count=0, total=2, passed=False),
            Attempt(quiz_id=q_pass.id, user_id=1, owner_id=3, correct_count=2, total=2, passed=True),
        ]
    )
    await session.flush()

    rows = {r.quiz.id: r for r in await history(session, me, max_attempts=2)}
    assert rows[q_fail.id].tries == 1 and rows[q_fail.id].can_retry and not rows[q_fail.id].passed
    assert rows[q_pass.id].passed and not rows[q_pass.id].can_retry
    rows1 = {r.quiz.id: r for r in await history(session, me, max_attempts=1)}
    assert not rows1[q_fail.id].can_retry

    # Share links ignore the sex filter but keep every other rule.
    assert await get_eligible_quiz(session, me, q_male.id, max_attempts=2) is not None
    assert q_male.id not in await eligible_ids(session, me)


async def test_share_codes(session: AsyncSession) -> None:
    session.add(mk_user(2, "female"))
    await session.flush()
    q1, q2 = await mk_quiz(session, 2), await mk_quiz(session, 2)
    assert q1.share_code and q2.share_code and q1.share_code != q2.share_code
    assert len(q1.share_code) <= 16 and q1.share_code.replace("_", "").replace("-", "").isalnum()
    found = await quiz_repo.get_by_share_code(session, q1.share_code)
    assert found is not None and found.id == q1.id
    assert await quiz_repo.get_by_share_code(session, "nope") is None
    await quiz_repo.soft_delete(session, q1)
    assert await quiz_repo.get_by_share_code(session, q1.share_code) is None
