import logging
from datetime import UTC, datetime
from html import escape

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramForbiddenError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import Attempt, Bookmark, Quiz, Skip, User
from bot.keyboards.callbacks import PlayCb
from bot.keyboards.main import peer_kb
from bot.keyboards.quiz import bookmarks_kb, play_cancel_kb, play_card_kb, play_next_kb, play_retry_kb
from bot.repo import quizzes as quiz_repo
from bot.repo.settings import RuntimeSettings
from bot.services.gamification import POINTS_ATTEMPTED, POINTS_PASS, POINTS_PASSED, difficulty
from bot.services.judge import Judge, JudgeItem, JudgeUnavailable
from bot.services.limits import Limits
from bot.services.matching import bookmarked_quizzes, get_eligible_quiz, pick_random_quiz
from bot.services.text import validate_text
from bot.states import Play
from bot.views import contact_card, fa, text_error

log = logging.getLogger(__name__)
router = Router(name="play")


async def daily_limit(user: User, rs: RuntimeSettings) -> int:
    return await rs.get_int("daily_attempts") + min(
        user.referral_bonus, await rs.get_int("referral_bonus_cap")
    )


async def _quota_text(user: User, rs: RuntimeSettings, limits: Limits) -> str:
    secs = limits.clock.seconds_until_reset()
    return S.PLAY_QUOTA_DONE.format(
        limit=fa(await daily_limit(user, rs)), hours=fa(secs // 3600), minutes=fa((secs % 3600) // 60)
    )


def card_text(quiz: Quiz, owner: User, left: int) -> str:
    return (
        S.PLAY_CARD.format(
            sex=S.SEX_ICON.get(owner.sex or "", "❔"),
            bio=escape(owner.bio or "—"),  # owner text → always HTML-escaped
            n=fa(quiz.question_count),
            k=fa(quiz.min_correct),
            difficulty=S.DIFFICULTY[difficulty(quiz.attempts_count, quiz.passes_count).value],
            left=fa(max(left, 0)),
        )
        + S.ONE_SHOT_NOTE
    )


async def deal(
    target: Message,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    *,
    edit: bool = False,
) -> None:
    limit = await daily_limit(user, rs)
    used = await limits.used("attempt", user.id)
    if used >= limit:
        text, markup = await _quota_text(user, rs, limits), None
    else:
        picked = await pick_random_quiz(
            session,
            user,
            skip_cooldown_days=await rs.get_int("skip_cooldown_days"),
        )
        if picked is None:
            text, markup = S.PLAY_NONE, None
        else:
            quiz, owner = picked
            text = card_text(quiz, owner, limit - used)
            markup = play_card_kb(quiz.id)
    if edit:
        await target.edit_text(text, reply_markup=markup)
    else:
        await target.answer(text, reply_markup=markup)


@router.callback_query(PlayCb.filter(F.action == "next"))
async def cb_next(
    cb: CallbackQuery, user: User, session: AsyncSession, rs: RuntimeSettings, limits: Limits
) -> None:
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_reply_markup(reply_markup=None)
        await deal(cb.message, user, session, rs, limits)


@router.callback_query(PlayCb.filter(F.action == "skip"))
async def cb_skip(
    cb: CallbackQuery,
    callback_data: PlayCb,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
) -> None:
    if not await limits.try_consume("skip", user.id, await rs.get_int("daily_skips")):
        await cb.answer(S.SKIP_LIMIT, show_alert=True)
        return
    await cb.answer()
    if await session.get(Quiz, callback_data.quiz_id) is not None:
        await session.merge(
            Skip(user_id=user.id, quiz_id=callback_data.quiz_id, skipped_at=datetime.now(UTC))
        )
        await session.flush()
    if isinstance(cb.message, Message):
        await deal(cb.message, user, session, rs, limits, edit=True)


@router.callback_query(PlayCb.filter(F.action == "save"))
async def cb_save(
    cb: CallbackQuery,
    callback_data: PlayCb,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
) -> None:
    # Only quizzes the user could actually answer can be saved (callback data is untrusted).
    if await get_eligible_quiz(session, user, callback_data.quiz_id) is None:
        await cb.answer(S.QUIZ_GONE, show_alert=True)
        return
    if await session.get(Bookmark, (user.id, callback_data.quiz_id)) is None:
        max_saved = await rs.get_int("max_bookmarks")
        count_stmt = select(func.count()).select_from(Bookmark).where(Bookmark.user_id == user.id)
        if int((await session.execute(count_stmt)).scalar_one()) >= max_saved:
            await cb.answer(S.BOOKMARK_LIMIT.format(n=fa(max_saved)), show_alert=True)
            return
        session.add(Bookmark(user_id=user.id, quiz_id=callback_data.quiz_id))
        await session.flush()
    await cb.answer(S.SAVED, show_alert=True)
    if isinstance(cb.message, Message):
        await deal(cb.message, user, session, rs, limits, edit=True)


async def show_bookmarks(target: Message, user: User, session: AsyncSession, *, edit: bool = False) -> None:
    rows = await bookmarked_quizzes(session, user)
    # Drop saved quizzes that are no longer answerable (deleted, paused, owner banned/blocked…).
    keep = [q.id for q, _ in rows]
    await session.execute(
        delete(Bookmark).where(Bookmark.user_id == user.id, Bookmark.quiz_id.not_in(keep or [0]))
    )
    if not rows:
        text, markup = S.BOOKMARKS_EMPTY, None
    else:
        labels = [
            (
                q.id,
                S.BOOKMARK_ITEM.format(
                    sex=S.SEX_ICON.get(o.sex or "", "❔"),
                    n=fa(q.question_count),
                    k=fa(q.min_correct),
                    difficulty=S.DIFFICULTY[difficulty(q.attempts_count, q.passes_count).value],
                ),
            )
            for q, o in rows
        ]
        text, markup = S.BOOKMARKS_TITLE.format(n=fa(len(rows))), bookmarks_kb(labels)
    if edit:
        await target.edit_text(text, reply_markup=markup)
    else:
        await target.answer(text, reply_markup=markup)


@router.callback_query(PlayCb.filter(F.action == "saved"))
async def cb_saved_list(cb: CallbackQuery, user: User, session: AsyncSession) -> None:
    await cb.answer()
    if isinstance(cb.message, Message):
        await show_bookmarks(cb.message, user, session, edit=True)


@router.callback_query(PlayCb.filter(F.action == "open"))
async def cb_open_saved(
    cb: CallbackQuery,
    callback_data: PlayCb,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
) -> None:
    picked = await get_eligible_quiz(session, user, callback_data.quiz_id)
    if picked is None or await session.get(Bookmark, (user.id, callback_data.quiz_id)) is None:
        await cb.answer(S.QUIZ_GONE, show_alert=True)
        return
    await cb.answer()
    quiz, owner = picked
    left = await daily_limit(user, rs) - await limits.used("attempt", user.id)
    if isinstance(cb.message, Message):
        await cb.message.edit_text(
            card_text(quiz, owner, left), reply_markup=play_card_kb(quiz.id, saved=True)
        )


@router.callback_query(PlayCb.filter(F.action == "unsave"))
async def cb_unsave(cb: CallbackQuery, callback_data: PlayCb, user: User, session: AsyncSession) -> None:
    await session.execute(
        delete(Bookmark).where(Bookmark.user_id == user.id, Bookmark.quiz_id == callback_data.quiz_id)
    )
    await cb.answer(S.UNSAVED)
    if isinstance(cb.message, Message):
        await show_bookmarks(cb.message, user, session, edit=True)


@router.callback_query(PlayCb.filter(F.action == "start"))
async def cb_start(
    cb: CallbackQuery,
    callback_data: PlayCb,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
) -> None:
    if not isinstance(cb.message, Message):
        await cb.answer()
        return
    if await limits.used("attempt", user.id) >= await daily_limit(user, rs):
        await cb.answer()
        await cb.message.edit_text(await _quota_text(user, rs, limits))
        return
    picked = await get_eligible_quiz(session, user, callback_data.quiz_id)
    if picked is None:
        await cb.answer(S.QUIZ_GONE, show_alert=True)
        return
    quiz, _ = picked
    questions = await quiz_repo.get_questions(session, quiz.id)
    if not questions:
        await cb.answer(S.QUIZ_GONE, show_alert=True)
        return
    await state.clear()
    await state.set_state(Play.answering)
    # Correct answers are never put in FSM storage; only question ids/texts.
    await state.update_data(
        quiz_id=quiz.id, qids=[q.id for q in questions], texts=[q.text for q in questions], answers=[]
    )
    await cb.answer()
    await cb.message.edit_reply_markup(reply_markup=None)
    await cb.message.answer(
        S.QUESTION_N.format(i=fa(1), n=fa(len(questions)), q=escape(questions[0].text)),
        reply_markup=play_cancel_kb(),
    )


@router.message(Play.answering)
async def on_answer(
    message: Message,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    judge: Judge,
    bot: Bot,
) -> None:
    hi = await rs.get_int("answer_max_len")
    if not message.text:
        await message.answer(S.SEND_TEXT_ONLY)
        return
    answer, err = validate_text(message.text, min_len=1, max_len=hi, forbid_links=False)
    if err:
        await message.answer(text_error(err, min_len=1, max_len=hi))
        return
    data = await state.get_data()
    texts: list[str] = data.get("texts", [])
    answers: list[str] = data.get("answers", [])
    answers.append(answer)
    await state.update_data(answers=answers)
    if len(answers) < len(texts):
        i = len(answers)
        await message.answer(
            S.QUESTION_N.format(i=fa(i + 1), n=fa(len(texts)), q=escape(texts[i])),
            reply_markup=play_cancel_kb(),
        )
        return
    await finish_attempt(message, state, user, session, rs, limits, judge, bot)


@router.callback_query(Play.review, PlayCb.filter(F.action == "retry"))
async def cb_retry(
    cb: CallbackQuery,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    judge: Judge,
    bot: Bot,
) -> None:
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_reply_markup(reply_markup=None)
        await finish_attempt(cb.message, state, user, session, rs, limits, judge, bot)


@router.callback_query(PlayCb.filter(F.action == "cancel"))
async def cb_cancel(cb: CallbackQuery, state: FSMContext) -> None:
    current = await state.get_state()
    if current and current.startswith("Play:"):
        await state.clear()
    await cb.answer(S.CANCELLED)
    if isinstance(cb.message, Message):
        await cb.message.edit_reply_markup(reply_markup=None)


@router.callback_query(PlayCb.filter())
async def stale(cb: CallbackQuery) -> None:
    await cb.answer(S.NOT_FOUND)


async def finish_attempt(
    message: Message,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    judge: Judge,
    bot: Bot,
) -> None:
    lock = f"attempt:{user.id}"
    if not await limits.acquire_lock(lock):
        await message.answer(S.BUSY)
        return
    try:
        data = await state.get_data()
        quiz_id = int(data.get("quiz_id", 0))
        qids: list[int] = data.get("qids", [])
        answers: list[str] = data.get("answers", [])

        # Re-check everything server-side: quiz may have been paused/deleted, quota may be gone.
        picked = await get_eligible_quiz(session, user, quiz_id)
        questions = await quiz_repo.get_questions(session, quiz_id) if picked else []
        if picked is None or [q.id for q in questions] != qids or len(answers) != len(qids):
            await state.clear()
            await message.answer(S.QUIZ_GONE, reply_markup=play_next_kb())
            return
        quiz, owner = picked
        if await limits.used("attempt", user.id) >= await daily_limit(user, rs):
            await state.clear()
            await message.answer(await _quota_text(user, rs, limits))
            return

        status = await message.answer(S.CHECKING)
        try:
            verdicts = await judge.judge(
                [
                    JudgeItem(question=q.text, expected=q.answer, given=a)
                    for q, a in zip(questions, answers, strict=True)
                ]
            )
        except JudgeUnavailable:
            await state.set_state(Play.review)
            await status.edit_text(S.JUDGE_DOWN, reply_markup=play_retry_kb())
            return

        correct = sum(verdicts)
        passed = correct >= quiz.min_correct
        session.add(
            Attempt(
                quiz_id=quiz.id,
                user_id=user.id,
                owner_id=owner.id,
                answers=answers,
                verdicts=verdicts,
                correct_count=correct,
                total=len(verdicts),
                passed=passed,
            )
        )
        try:
            await session.flush()  # DB unique (user_id, quiz_id): one attempt per quiz, ever
        except IntegrityError:
            await session.rollback()
            await state.clear()
            await status.edit_text(S.QUIZ_GONE, reply_markup=play_next_kb())
            return
        await session.execute(
            delete(Bookmark).where(Bookmark.user_id == user.id, Bookmark.quiz_id == quiz.id)
        )
        await session.execute(
            update(Quiz)
            .where(Quiz.id == quiz.id)
            .values(attempts_count=Quiz.attempts_count + 1, passes_count=Quiz.passes_count + int(passed))
        )
        await session.execute(
            update(User)
            .where(User.id == owner.id)
            .values(points=User.points + POINTS_ATTEMPTED + (POINTS_PASSED if passed else 0))
        )
        if passed:
            await session.execute(
                update(User).where(User.id == user.id).values(points=User.points + POINTS_PASS)
            )
        await session.commit()
        await limits.consume("attempt", user.id)
        await state.clear()
        await session.refresh(user)
        await session.refresh(owner)

        n, k = fa(len(verdicts)), fa(quiz.min_correct)
        if not passed:
            await status.edit_text(S.RESULT_FAIL.format(c=fa(correct), n=n, k=k), reply_markup=play_next_kb())
            return

        await status.edit_text(S.RESULT_PASS.format(c=fa(correct), n=n, p=fa(POINTS_PASS)))
        await message.answer(contact_card(owner), reply_markup=peer_kb(owner.id))
        await message.answer("👇", reply_markup=play_next_kb())
        try:
            await bot.send_message(
                owner.id,
                S.OWNER_NOTIFY.format(quiz_id=quiz.id, c=fa(correct), n=n) + contact_card(user),
                reply_markup=peer_kb(user.id),
            )
        except TelegramForbiddenError:
            await session.execute(update(User).where(User.id == owner.id).values(bot_blocked=True))
            await session.commit()
        except Exception:
            log.exception("failed to notify quiz owner %s", owner.id)
    finally:
        await limits.release_lock(lock)
