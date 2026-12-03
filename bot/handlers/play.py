import contextlib
import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from html import escape
from typing import Any

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InputMediaPhoto, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from redis.asyncio import Redis
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import AssetKind, Attempt, Bookmark, Question, Quiz, QuizStatus, SeePref, Skip, User
from bot.keyboards.callbacks import PlayCb, ProfileCb
from bot.keyboards.main import peer_kb, with_home
from bot.keyboards.quiz import (
    bookmarks_kb,
    choices_block,
    history_kb,
    identity_kb,
    play_card_kb,
    play_fail_kb,
    play_next_kb,
    play_question_kb,
    play_retry_kb,
    play_review_kb,
)
from bot.provinces import PROVINCES, clean_selection
from bot.provinces import name as province_name
from bot.repo import assets as asset_repo
from bot.repo import quizzes as quiz_repo
from bot.repo.settings import RuntimeSettings, user_override
from bot.services import feed_history, panel
from bot.services.assets import send as send_asset
from bot.services.judge import Judge, JudgeItem, JudgeUnavailable
from bot.services.limits import Limits
from bot.services.matching import (
    attempts_ever,
    attempts_used,
    bookmarked_quizzes,
    connected_with,
    get_eligible_quiz,
    history,
    pick_random_quiz,
)
from bot.services.text import validate_text
from bot.states import Play
from bot.views import contact_card, fa, prize_kinds, quiz_title, rewards_text, short, text_error

log = logging.getLogger(__name__)
router = Router(name="play")


async def daily_limit(user: User, rs: RuntimeSettings) -> int:
    own = user_override(user, "daily_attempts")
    if own is not None:  # set by the admin for this user: the whole quota
        return own
    return await rs.get_int("daily_attempts") + min(
        user.referral_bonus, await rs.get_int("referral_bonus_cap")
    )


async def _quota_text(user: User, rs: RuntimeSettings, limits: Limits) -> str:
    secs = limits.clock.seconds_until_reset()
    return S.PLAY_QUOTA_DONE.format(
        limit=fa(await daily_limit(user, rs)), hours=fa(secs // 3600), minutes=fa((secs % 3600) // 60)
    )


async def max_attempts(rs: RuntimeSettings, user: User) -> int:
    return await rs.user_int(user, "max_attempts_per_quiz")


CAPTION_MAX = 1024  # Telegram's limit for a photo caption


def card_text(
    quiz: Quiz,
    owner: User,
    left: int,
    mine: int,
    max_att: int,
    *,
    prizes: Sequence[str] = (),
    message_max: int | None = None,
) -> str:
    raw = quiz.message or ""
    body = short(raw, message_max) if message_max else escape(raw)  # always escaped
    message = S.CARD_MESSAGE.format(text=body) if raw and message_max != 0 else ""
    return S.PLAY_CARD.format(
        title=quiz_title(quiz),
        rewards=S.CARD_REWARDS.format(items=rewards_text(quiz.share_contact, prizes)),
        capacity=S.CARD_CAPACITY.format(
            left=fa(max(quiz.pass_limit - quiz.round_passes, 0)), max=fa(quiz.pass_limit)
        )
        if quiz.pass_limit is not None
        else "",
        sex=S.SEX_ICON.get(owner.sex or "", "❔"),
        province=province_name(owner.province) or S.NO_PROVINCE,
        message=message,
        n=fa(quiz.question_count),
        k=fa(quiz.min_correct),
        attempts=fa(quiz.attempts_count),
        passes=fa(quiz.passes_count),
        mine=fa(mine),
        max=fa(max_att),
        left=fa(max(left, 0)),
    ) + S.ATTEMPTS_NOTE.format(max=fa(max_att))


async def build_card(
    session: AsyncSession, quiz: Quiz, owner: User, left: int, mine: int, max_att: int, *, prefix: str = ""
) -> tuple[str, str | None]:
    """Card text + the banner's file id (if any). With a banner the text is a photo caption, so a long
    «message for others» is shortened to fit; if it still can't fit, the card goes out without it."""
    banner = await asset_repo.current(session, quiz.id, AssetKind.BANNER)
    prizes = prize_kinds(await asset_repo.prizes(session, quiz.id))
    text = prefix + card_text(quiz, owner, left, mine, max_att, prizes=prizes)
    if banner is None:
        return text, None
    if len(text) > CAPTION_MAX:
        keep = len(quiz.message or "") - (len(text) - CAPTION_MAX) - 10
        if keep < 40:  # too little room left: the card goes out as text, with the full message
            return text, None
        text = prefix + card_text(quiz, owner, left, mine, max_att, prizes=prizes, message_max=keep)
    return text, banner.file_id


async def put_text(target: Message, text: str, markup: Any, *, edit: bool) -> Message | None:
    """Edit a text message in place; a photo card can't become text, so it's replaced instead."""
    if edit and not target.photo:
        await target.edit_text(text, reply_markup=markup)
        return None
    if edit:
        with contextlib.suppress(TelegramBadRequest):
            await target.delete()
    return await target.answer(text, reply_markup=markup)


async def put_card(
    target: Message, text: str, markup: Any, banner: str | None, *, edit: bool
) -> Message | None:
    """Show a quiz card: a photo with caption when the quiz has a banner, else plain text."""
    if banner is None:
        return await put_text(target, text, markup, edit=edit)
    if edit and target.photo:
        await target.edit_media(InputMediaPhoto(media=banner, caption=text), reply_markup=markup)
        return None
    if edit:
        with contextlib.suppress(TelegramBadRequest):
            await target.delete()
    return await target.answer_photo(banner, caption=text, reply_markup=markup)


async def show_card(
    target: Message,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    quiz_id: int,
    *,
    edit: bool,
    source: str,
) -> bool:
    """Show one quiz's card (history / saved list / share link). Returns False if not answerable."""
    max_att = await max_attempts(rs, user)
    picked = await get_eligible_quiz(session, user, quiz_id, max_attempts=max_att)
    if picked is None:
        return False
    quiz, owner = picked
    left = await daily_limit(user, rs) - await limits.used("attempt", user.id)
    bm = await session.get(Bookmark, (user.id, quiz.id))
    saved = bm is not None and bm.removed_at is None
    connected = await session.scalar(select(connected_with(user.id, owner.id)))
    prefix = S.ALREADY_CONNECTED_NOTE + "\n\n" if connected else ""  # allowed, but say so first
    mine = await attempts_used(session, user, quiz.id)
    text, banner = await build_card(session, quiz, owner, left, mine, max_att, prefix=prefix)
    await put_card(target, text, play_card_kb(quiz.id, saved=saved, source=source), banner, edit=edit)
    return True


def no_quiz_view(user: User, *, can_go_back: bool = False) -> tuple[str, InlineKeyboardMarkup]:
    """«Nothing to offer» with the user's current filters and buttons to change them."""
    chosen = clean_selection(user.see_provinces)
    provinces = "، ".join(PROVINCES[c] for c in chosen) if chosen else S.ALL_PROVINCES
    narrow = user.see_pref != SeePref.BOTH or bool(chosen)
    text = S.PLAY_NONE.format(
        pref=S.PREF_LABEL.get(user.see_pref, S.PREF_LABEL[SeePref.BOTH]),
        provinces=provinces,
        hint=S.PLAY_NONE_NARROW if narrow else S.PLAY_NONE_WIDE,
    )
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_EDIT_PREF, callback_data=ProfileCb(action="pref"))
    b.button(text=S.BTN_EDIT_SEE_PROVINCES, callback_data=ProfileCb(action="seeprov"))
    if can_go_back:
        b.button(text=S.BTN_PREV, callback_data=PlayCb(action="prev", quiz_id=0))
    b.adjust(2, 1)
    return text, b.as_markup()


async def _line_card(
    session: AsyncSession, user: User, rs: RuntimeSettings, limits: Limits, line: feed_history.Line, step: int
) -> tuple[str, InlineKeyboardMarkup, str | None] | None:
    """Move the cursor by `step` (+1/-1) along the stored line, dropping quizzes that are no longer
    answerable. Returns the card, or None when the line has nothing in that direction."""
    max_att = await max_attempts(rs, user)
    while 0 <= line.pos + step < len(line.items):
        idx = line.pos + step
        picked = await get_eligible_quiz(session, user, line.items[idx], max_attempts=max_att)
        if picked is None:
            del line.items[idx]
            if step < 0:
                line.pos -= 1
            continue
        line.pos = idx
        quiz, owner = picked
        limit, used = await daily_limit(user, rs), await limits.used("attempt", user.id)
        mine = await attempts_used(session, user, quiz.id)
        text, banner = await build_card(session, quiz, owner, max(limit - used, 0), mine, max_att)
        return text, play_card_kb(quiz.id, source="r", has_prev=line.pos > 0), banner
    return None


async def deal(
    target: Message,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    *,
    edit: bool = False,
    redis: Redis | None = None,
    fresh: bool = False,
    current: int = 0,
) -> Message | None:
    """Show the next quiz of the user's line: one already in the line (after going back), else a new
    random one that matches their filters. `fresh` starts a new line (a tap on «🎲 حل کوییز»)."""
    limit = await daily_limit(user, rs)
    used = await limits.used("attempt", user.id)
    line = feed_history.Line()
    if redis is not None and not fresh:
        line = await feed_history.load(redis, user.id)
        if current:
            line.locate(current)
    card: tuple[str, InlineKeyboardMarkup | None, str | None] | None = None
    if used >= limit:
        card = await _quota_text(user, rs, limits), None, None
    else:
        card = await _line_card(session, user, rs, limits, line, +1)
        if card is None:
            picked = await pick_random_quiz(
                session,
                user,
                skip_cooldown_days=await rs.get_int("skip_cooldown_days"),
                exclude_ids=line.items,
            )
            if picked is None:
                card = (*no_quiz_view(user, can_go_back=bool(line.items)), None)
                line.pos = len(line.items)  # past the end: «قبلی» returns to the last card
            else:
                quiz, owner = picked
                line.append(quiz.id)
                text, banner = await build_card(
                    session, quiz, owner, limit - used, 0, await max_attempts(rs, user)
                )
                card = text, play_card_kb(quiz.id, source="r", has_prev=line.pos > 0), banner
    if redis is not None:
        await feed_history.save(redis, user.id, line)
    assert card is not None
    text, markup, banner = card
    return await put_card(target, text, markup, banner, edit=edit)


@router.callback_query(PlayCb.filter(F.action == "next"))
async def cb_next(
    cb: CallbackQuery, user: User, session: AsyncSession, rs: RuntimeSettings, limits: Limits, redis: Redis
) -> None:
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_reply_markup(reply_markup=None)
        await deal(cb.message, user, session, rs, limits, redis=redis)


@router.callback_query(PlayCb.filter(F.action == "prev"))
async def cb_prev(
    cb: CallbackQuery,
    callback_data: PlayCb,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    redis: Redis,
) -> None:
    """Back along the current line (skipping quizzes that can't be answered any more)."""
    line = await feed_history.load(redis, user.id)
    card = None
    if callback_data.quiz_id == 0:  # from the «no more quizzes» message at the end of the line
        line.pos = len(line.items)
        card = await _line_card(session, user, rs, limits, line, -1)
    elif callback_data.quiz_id in line.items:
        line.locate(callback_data.quiz_id)
        card = await _line_card(session, user, rs, limits, line, -1)
    await feed_history.save(redis, user.id, line)
    if card is None:
        await cb.answer(S.NO_PREVIOUS, show_alert=True)
        return
    await cb.answer()
    if isinstance(cb.message, Message):
        await put_card(cb.message, card[0], card[1], card[2], edit=True)


@router.callback_query(PlayCb.filter(F.action == "skip"))
async def cb_skip(
    cb: CallbackQuery,
    callback_data: PlayCb,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    redis: Redis,
) -> None:
    if not await limits.try_consume("skip", user.id, await rs.user_int(user, "daily_skips")):
        await cb.answer(S.SKIP_LIMIT, show_alert=True)
        return
    await cb.answer()
    if await session.get(Quiz, callback_data.quiz_id) is not None:
        try:
            async with session.begin_nested():  # a double tap may insert the same skip twice
                await session.merge(
                    Skip(user_id=user.id, quiz_id=callback_data.quiz_id, skipped_at=datetime.now(UTC))
                )
        except IntegrityError:
            pass
    if isinstance(cb.message, Message):
        await deal(
            cb.message, user, session, rs, limits, edit=True, redis=redis, current=callback_data.quiz_id
        )


@router.callback_query(PlayCb.filter(F.action == "save"))
async def cb_save(
    cb: CallbackQuery,
    callback_data: PlayCb,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    redis: Redis,
) -> None:
    # Only quizzes the user could actually answer can be saved (callback data is untrusted).
    max_att = await max_attempts(rs, user)
    if await get_eligible_quiz(session, user, callback_data.quiz_id, max_attempts=max_att) is None:
        await cb.answer(S.QUIZ_GONE, show_alert=True)
        return
    bm = await session.get(Bookmark, (user.id, callback_data.quiz_id))
    if bm is None or bm.removed_at is not None:
        max_saved = await rs.user_int(user, "max_bookmarks")
        count_stmt = (
            select(func.count())
            .select_from(Bookmark)
            .where(Bookmark.user_id == user.id, Bookmark.removed_at.is_(None))
        )
        if int((await session.execute(count_stmt)).scalar_one()) >= max_saved:
            await cb.answer(S.BOOKMARK_LIMIT.format(n=fa(max_saved)), show_alert=True)
            return
        if bm is None:
            session.add(Bookmark(user_id=user.id, quiz_id=callback_data.quiz_id))
        else:  # re-saving a previously removed bookmark
            bm.removed_at, bm.created_at = None, datetime.now(UTC)
        await session.flush()
    await cb.answer(S.SAVED, show_alert=True)
    if isinstance(cb.message, Message):
        if callback_data.src == "r":
            await deal(
                cb.message, user, session, rs, limits, edit=True, redis=redis, current=callback_data.quiz_id
            )
        else:
            await show_card(
                cb.message, user, session, rs, limits, callback_data.quiz_id, edit=True, source="v"
            )


async def show_bookmarks(
    target: Message, user: User, session: AsyncSession, rs: RuntimeSettings, *, edit: bool = False
) -> Message | None:
    rows = await bookmarked_quizzes(session, user, max_attempts=await max_attempts(rs, user))
    # Drop saved quizzes that are no longer answerable (deleted, paused, owner banned/blocked…).
    keep = [q.id for q, _ in rows]
    await session.execute(
        update(Bookmark)
        .where(
            Bookmark.user_id == user.id,
            Bookmark.removed_at.is_(None),
            Bookmark.quiz_id.not_in(keep or [0]),
        )
        .values(removed_at=datetime.now(UTC))
    )
    if not rows:
        text, markup = S.BOOKMARKS_EMPTY, with_home(None, extra=[(S.BTN_GO_PLAY, PlayCb(action="next"))])
    else:
        labels = [
            (
                q.id,
                S.BOOKMARK_ITEM.format(
                    title=q.title or S.UNTITLED.format(id=fa(q.id)),
                    sex=S.SEX_ICON.get(o.sex or "", "❔"),
                    n=fa(q.question_count),
                    k=fa(q.min_correct),
                ),
            )
            for q, o in rows
        ]
        text, markup = S.BOOKMARKS_TITLE.format(n=fa(len(rows))), with_home(bookmarks_kb(labels))
    return await put_text(target, text, markup, edit=edit)


@router.callback_query(PlayCb.filter(F.action == "saved"))
async def cb_saved_list(cb: CallbackQuery, user: User, session: AsyncSession, rs: RuntimeSettings) -> None:
    await cb.answer()
    if isinstance(cb.message, Message):
        await show_bookmarks(cb.message, user, session, rs, edit=True)


@router.callback_query(PlayCb.filter(F.action.in_({"open", "view"})))
async def cb_open_card(
    cb: CallbackQuery,
    callback_data: PlayCb,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
) -> None:
    if not isinstance(cb.message, Message):
        await cb.answer()
        return
    source = "s" if callback_data.action == "open" else "v"
    if not await show_card(
        cb.message, user, session, rs, limits, callback_data.quiz_id, edit=True, source=source
    ):
        quiz = await session.get(Quiz, callback_data.quiz_id)
        reason = (
            await unavailable_reason(session, user, quiz, await max_attempts(rs, user))
            if quiz
            else S.QUIZ_GONE
        )
        await cb.answer(reason, show_alert=True)
        return
    await cb.answer()


@router.callback_query(PlayCb.filter(F.action == "unsave"))
async def cb_unsave(
    cb: CallbackQuery, callback_data: PlayCb, user: User, session: AsyncSession, rs: RuntimeSettings
) -> None:
    await session.execute(
        update(Bookmark)
        .where(
            Bookmark.user_id == user.id,
            Bookmark.quiz_id == callback_data.quiz_id,
            Bookmark.removed_at.is_(None),
        )
        .values(removed_at=datetime.now(UTC))
    )
    await cb.answer(S.UNSAVED)
    if isinstance(cb.message, Message):
        await show_bookmarks(cb.message, user, session, rs, edit=True)


async def show_history(
    target: Message, user: User, session: AsyncSession, rs: RuntimeSettings, *, edit: bool = False
) -> Message | None:
    max_att = await max_attempts(rs, user)
    rows = await history(session, user, max_attempts=max_att)
    if not rows:
        text, markup = S.HISTORY_EMPTY, with_home(None, extra=[(S.BTN_GO_PLAY, PlayCb(action="next"))])
    else:
        lines = [S.HISTORY_TITLE, ""]
        for r in rows:
            status = (
                "passed" if r.passed else "revoked" if r.revoked else "retry" if r.can_retry else "failed"
            )
            lines.append(
                S.HISTORY_LINE.format(
                    status=S.HISTORY_STATUS[status],
                    title=quiz_title(r.quiz),
                    sex=S.SEX_ICON.get(r.owner.sex or "", ""),
                    best=fa(r.best),
                    n=fa(r.quiz.question_count),
                    tries=fa(r.tries),
                    max=fa(max_att),
                )
            )
        retry_ids = [r.quiz.id for r in rows if r.can_retry]
        if retry_ids:
            lines.append(S.HISTORY_HINT)
        text, markup = "\n".join(lines), with_home(history_kb(retry_ids))
    return await put_text(target, text, markup, edit=edit)


@router.callback_query(PlayCb.filter(F.action == "history"))
async def cb_history(cb: CallbackQuery, user: User, session: AsyncSession, rs: RuntimeSettings) -> None:
    await cb.answer()
    if isinstance(cb.message, Message):
        await show_history(cb.message, user, session, rs, edit=True)


PENDING_KEY = "pending_quiz:{uid}"


async def remember_shared_quiz(redis: Redis, user_id: int, code: str) -> None:
    """A user opened a share link but must join channels / sign up first: open it afterwards."""
    if code and len(code) <= 16:
        await redis.set(PENDING_KEY.format(uid=user_id), code, ex=86400)


async def open_shared_quiz(
    target: Message,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    redis: Redis,
    code: str | None = None,
) -> bool:
    """Open the quiz from a share link (or the one remembered from before signup). True if handled."""
    key = PENDING_KEY.format(uid=user.id)
    if code is None:
        raw = await redis.get(key)
        if not raw:
            return False
        code = str(raw)
    await redis.delete(key)
    quiz = await quiz_repo.get_by_share_code(session, code)
    if quiz is None:
        await target.answer(S.SHARED_NOT_FOUND)
        return True
    if quiz.owner_id == user.id:
        await target.answer(S.SHARED_OWN)
        return True
    # Links are reusable by anyone, as long as the quiz is active and the user has attempts left.
    if not await show_card(target, user, session, rs, limits, quiz.id, edit=False, source="v"):
        await target.answer(await unavailable_reason(session, user, quiz, await max_attempts(rs, user)))
    return True


async def unavailable_reason(session: AsyncSession, user: User, quiz: Quiz, max_att: int) -> str:
    """Tell the user *why* a quiz can't be opened, instead of a generic error."""
    from sqlalchemy import and_, exists, or_

    from bot.db.models import Block, QuizStatus

    owner = await session.get(User, quiz.owner_id)
    if quiz.status == QuizStatus.PAUSED and quiz.is_full:  # paused by its pass limit
        return S.SHARED_REASONS["full"]
    if quiz.status != QuizStatus.ACTIVE:
        return S.SHARED_REASONS["inactive"]
    if owner is None or owner.is_banned or owner.deleted_at is not None or owner.onboarded_at is None:
        return S.SHARED_REASONS["unavailable"]
    blocked = await session.scalar(
        select(
            exists().where(
                or_(
                    and_(Block.user_id == user.id, Block.blocked_id == owner.id),
                    and_(Block.user_id == owner.id, Block.blocked_id == user.id),
                )
            )
        )
    )
    if blocked:
        return S.SHARED_REASONS["unavailable"]
    revoked = await session.scalar(
        select(
            exists().where(
                Attempt.user_id == user.id, Attempt.quiz_id == quiz.id, Attempt.revoked_at.is_not(None)
            )
        )
    )
    if revoked:
        return S.SHARED_REASONS["revoked"]
    used = await attempts_used(session, user, quiz.id)
    if used >= max_att:
        return S.SHARED_REASONS["no_attempts"].format(max=fa(max_att))
    if quiz.is_full:
        return S.SHARED_REASONS["full"]
    return S.SHARED_REASONS["unavailable"]


async def _notify_full(bot: Bot, session: AsyncSession, quiz: Quiz, owner: User) -> None:
    """Tell the owner their quiz reached its pass limit and paused itself."""
    try:
        await bot.send_message(
            owner.id, S.OWNER_FULL.format(title=quiz_title(quiz), max=fa(quiz.pass_limit or 0))
        )
    except TelegramForbiddenError:
        await session.execute(update(User).where(User.id == owner.id).values(bot_blocked=True))
        await session.commit()
    except Exception:
        log.exception("failed to tell owner %s that quiz %s is full", owner.id, quiz.id)


def _progress(done: int, n: int) -> str:
    seg = min(n, 10)
    filled = round(seg * done / n) if n else 0
    return "▰" * filled + "▱" * (seg - filled)


async def _place(target: Message, state: FSMContext, text: str, markup: Any, *, edit: bool) -> None:
    """Edit the quiz message in place, or send a new one (after a typed answer) and strip the old one."""
    if edit:
        await target.edit_text(text, reply_markup=markup)
        await state.update_data(qmsg=target.message_id)
        return
    old = (await state.get_data()).get("qmsg")
    sent = await target.answer(text, reply_markup=markup)
    if isinstance(old, int) and old != sent.message_id and target.bot is not None:
        await panel.strip_buttons(target.bot, target.chat.id, old)
    await state.update_data(qmsg=sent.message_id)


async def show_question(
    target: Message, state: FSMContext, data: dict[str, Any], i: int, *, edit: bool
) -> None:
    """Question i with progress, the current answer if any, options (in the creator's order) and
    navigation: «قبلی» always, «بعدی» only on questions already answered (no skipping ahead)."""
    texts: list[str] = data.get("texts", [])
    answers: list[str] = data.get("answers", [])
    choices: list[list[str] | None] = data.get("choices") or [None] * len(texts)
    n = len(texts)
    text = S.PLAY_QUESTION.format(
        bar=_progress(len(answers), n), done=fa(len(answers)), n=fa(n), i=fa(i + 1), q=escape(texts[i])
    )
    options = choices[i]
    current = answers[i] if i < len(answers) else None
    if options:
        text += "\n\n" + choices_block(options)
        text += "\n\n" + (S.PLAY_CURRENT_CHOICE.format(a=escape(current)) if current else S.CHOICES_HINT)
    else:
        text += "\n\n" + (S.PLAY_CURRENT_ANSWER.format(a=escape(current)) if current else S.PLAY_TYPE_ANSWER)
    await state.update_data(cur=i)
    markup = play_question_kb(i, n, len(answers), options, current)
    await _place(target, state, text, markup, edit=edit)


async def show_review(target: Message, state: FSMContext, data: dict[str, Any], *, edit: bool) -> None:
    texts: list[str] = data.get("texts", [])
    answers: list[str] = data.get("answers", [])
    items = "\n".join(
        S.PLAY_REVIEW_ITEM.format(i=fa(n), q=short(q, 70), a=escape(a))
        for n, (q, a) in enumerate(zip(texts, answers, strict=False), start=1)
    )
    await state.update_data(cur=len(texts))
    await _place(target, state, S.PLAY_REVIEW.format(items=items), play_review_kb(len(texts)), edit=edit)


async def _advance(target: Message, state: FSMContext, i: int, *, edit: bool) -> None:
    """After answering question i: the review once everything is answered, else the next question."""
    data = await state.get_data()
    if len(data.get("answers", [])) >= len(data.get("texts", [])):
        await show_review(target, state, data, edit=edit)
    else:
        await show_question(target, state, data, i + 1, edit=edit)


async def _set_answer(state: FSMContext, i: int, value: str) -> bool:
    data = await state.get_data()
    answers: list[str] = list(data.get("answers", []))
    if i < len(answers):
        answers[i] = value  # changing an earlier answer
    elif i == len(answers):
        answers.append(value)
    else:
        return False  # can't skip ahead
    await state.update_data(answers=answers)
    return True


async def _startable(
    cb: CallbackQuery, quiz_id: int, user: User, session: AsyncSession, rs: RuntimeSettings, limits: Limits
) -> list[Question] | None:
    """Server-side checks before starting (callback data is untrusted); answers the callback on failure."""
    assert isinstance(cb.message, Message)
    if await limits.used("attempt", user.id) >= await daily_limit(user, rs):
        await cb.answer()
        await put_text(cb.message, await _quota_text(user, rs, limits), None, edit=True)
        return None
    max_att = await max_attempts(rs, user)
    picked = await get_eligible_quiz(session, user, quiz_id, max_attempts=max_att)
    if picked is None:
        gone = await session.get(Quiz, quiz_id)
        await cb.answer(
            await unavailable_reason(session, user, gone, max_att) if gone else S.QUIZ_GONE, show_alert=True
        )
        return None
    questions = await quiz_repo.get_questions(session, quiz_id)
    if not questions:
        await cb.answer(S.QUIZ_GONE, show_alert=True)
        return None
    return questions


@router.callback_query(PlayCb.filter(F.action == "start"))
async def cb_start(
    cb: CallbackQuery,
    callback_data: PlayCb,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
) -> None:
    """First: may the owner see who took the quiz in their insights? (Answers are shown either way.)"""
    if not isinstance(cb.message, Message):
        await cb.answer()
        return
    if await _startable(cb, callback_data.quiz_id, user, session, rs, limits) is None:
        return
    await cb.answer()
    await cb.message.edit_reply_markup(reply_markup=None)
    await cb.message.answer(S.PLAY_ASK_IDENTITY, reply_markup=identity_kb(callback_data.quiz_id))


@router.callback_query(PlayCb.filter(F.action == "go"))
async def cb_go(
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
    questions = await _startable(cb, callback_data.quiz_id, user, session, rs, limits)
    if questions is None:
        return
    await state.clear()
    await state.set_state(Play.answering)
    # Correct answers are never put in FSM storage; only question ids/texts.
    # Multiple-choice options are public; which one is correct never leaves the DB.
    data: dict[str, Any] = {
        "quiz_id": callback_data.quiz_id,
        "qids": [q.id for q in questions],
        "texts": [q.text for q in questions],
        "choices": [q.choices or None for q in questions],
        "answers": [],
        "cur": 0,
        "qmsg": None,
        "reveal": callback_data.src == "1",  # the taker's choice, saved on the attempt
    }
    await state.update_data(data)
    await cb.answer()
    await show_question(cb.message, state, data, 0, edit=True)  # replaces the question in place


@router.message(Play.answering)
async def on_answer(message: Message, state: FSMContext, rs: RuntimeSettings) -> None:
    data = await state.get_data()
    texts: list[str] = data.get("texts", [])
    choices = data.get("choices") or [None] * len(texts)
    i = int(data.get("cur") or 0)
    if i >= len(texts):
        await message.answer(S.PLAY_ON_REVIEW)
        return
    if choices[i]:
        await message.answer(S.PICK_A_CHOICE)  # multiple choice: answered with the buttons only
        return
    hi = await rs.get_int("answer_max_len")
    if not message.text:
        await message.answer(S.SEND_TEXT_ONLY)
        return
    answer, err = validate_text(message.text, min_len=1, max_len=hi, forbid_links=False)
    if err:
        await message.answer(text_error(err, min_len=1, max_len=hi))
        return
    if await _set_answer(state, i, answer):
        await _advance(message, state, i, edit=False)


@router.callback_query(Play.answering, PlayCb.filter(F.action == "pick"))
async def cb_pick(cb: CallbackQuery, callback_data: PlayCb, state: FSMContext) -> None:
    """A multiple-choice option was tapped (only on the question currently shown)."""
    data = await state.get_data()
    texts: list[str] = data.get("texts", [])
    choices = data.get("choices") or [None] * len(texts)
    i = callback_data.quiz_id  # question index
    options = choices[i] if 0 <= i < len(choices) else None
    idx = int(callback_data.src) if callback_data.src.isdigit() else -1
    if i != data.get("cur") or not options or not 0 <= idx < len(options):
        await cb.answer(S.NOT_FOUND)
        return
    await cb.answer(S.PICKED.format(choice=options[idx])[:190])
    if await _set_answer(state, i, options[idx]) and isinstance(cb.message, Message):
        await _advance(cb.message, state, i, edit=True)


@router.callback_query(Play.answering, PlayCb.filter(F.action == "qnav"))
async def cb_qnav(cb: CallbackQuery, callback_data: PlayCb, state: FSMContext) -> None:
    """«قبلی» / «بعدی» / a number on the review screen: any question up to the first unanswered one."""
    data = await state.get_data()
    n, done = len(data.get("texts", [])), len(data.get("answers", []))
    i = callback_data.quiz_id
    if not 0 <= i <= min(done, n - 1):
        await cb.answer(S.NOT_FOUND)
        return
    await cb.answer()
    if isinstance(cb.message, Message):
        await show_question(cb.message, state, data, i, edit=True)


@router.callback_query(Play.answering, PlayCb.filter(F.action == "review"))
async def cb_review(cb: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    if len(data.get("answers", [])) < len(data.get("texts", [])):
        await cb.answer(S.NOT_FOUND)
        return
    await cb.answer()
    if isinstance(cb.message, Message):
        await show_review(cb.message, state, data, edit=True)


@router.callback_query(Play.answering, PlayCb.filter(F.action == "submit"))
async def cb_submit(
    cb: CallbackQuery,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    judge: Judge,
    bot: Bot,
) -> None:
    data = await state.get_data()
    if len(data.get("answers", [])) != len(data.get("texts", [])):
        await cb.answer(S.NOT_FOUND)
        return
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_reply_markup(reply_markup=None)
        await finish_attempt(cb.message, state, user, session, rs, limits, judge, bot)


async def resume_play(message: Message, state: FSMContext) -> None:
    """«▶️ ادامه» after a menu tap mid-quiz: show where the user was (question or review)."""
    if await state.get_state() == Play.review.state:
        await message.answer(S.JUDGE_DOWN, reply_markup=play_retry_kb())
        return
    data = await state.get_data()
    n = len(data.get("texts", []))
    i = int(data.get("cur") or 0)
    if i >= n and len(data.get("answers", [])) >= n:
        await show_review(message, state, data, edit=False)
    elif n:
        await show_question(message, state, data, min(i, n - 1), edit=False)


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
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_text(S.PLAY_CANCELLED, reply_markup=play_next_kb())


@router.callback_query(PlayCb.filter())
async def stale(cb: CallbackQuery) -> None:
    await cb.answer(S.NOT_FOUND)


async def score_answers(judge: Judge, questions: list[Question], answers: list[str]) -> list[bool]:
    """Multiple choice: exact match with the correct option (no AI). Free text: the AI judge,
    called only when the quiz has free-text questions."""
    verdicts: list[bool | None] = [
        (a == q.answer and a in q.choices) if q.choices else None
        for q, a in zip(questions, answers, strict=True)
    ]
    open_idx = [i for i, v in enumerate(verdicts) if v is None]
    if open_idx:
        ai = await judge.judge(
            [
                JudgeItem(question=questions[i].text, expected=questions[i].answer, given=answers[i])
                for i in open_idx
            ]
        )
        for i, ok in zip(open_idx, ai, strict=True):
            verdicts[i] = ok
    return [bool(v) for v in verdicts]


async def send_contact(bot: Bot, chat_id: int, text: str, peer: User) -> None:
    """A contact card with «💬 پیام دادن». A tg://user link (no username) can be refused because of the
    person's privacy settings; then the card is sent without that button (the card's text link stays)."""
    try:
        await bot.send_message(
            chat_id, text, reply_markup=peer_kb(peer.id, username=peer.username, chat=True)
        )
    except TelegramBadRequest:
        await bot.send_message(chat_id, text, reply_markup=peer_kb(peer.id))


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
        max_att = await max_attempts(rs, user)
        picked = await get_eligible_quiz(session, user, quiz_id, max_attempts=max_att)
        questions = await quiz_repo.get_questions(session, quiz_id) if picked else []
        if picked is None or [q.id for q in questions] != qids or len(answers) != len(qids):
            await state.clear()
            gone = await session.get(Quiz, quiz_id) if picked is None else None
            reason = await unavailable_reason(session, user, gone, max_att) if gone else S.QUIZ_GONE
            await message.answer(reason, reply_markup=play_next_kb())
            return
        quiz, owner = picked
        if await limits.used("attempt", user.id) >= await daily_limit(user, rs):
            await state.clear()
            await message.answer(await _quota_text(user, rs, limits))
            return

        status = await message.answer(S.CHECKING)
        try:
            verdicts = await score_answers(judge, questions, answers)
        except JudgeUnavailable:
            await state.set_state(Play.review)
            await status.edit_text(S.JUDGE_DOWN, reply_markup=play_retry_kb())
            return

        correct = sum(verdicts)
        passed = correct >= quiz.min_correct
        try_no = await attempts_used(session, user, quiz.id) + 1  # since the user's (last) signup
        attempt_no = await attempts_ever(session, user.id, quiz.id) + 1  # unique per user+quiz forever
        reached_limit = False
        if passed:
            # Take one pass of this round (atomic: two people passing at once can't both get the last).
            taken = await session.execute(
                update(Quiz)
                .where(
                    Quiz.id == quiz.id, or_(Quiz.pass_limit.is_(None), Quiz.round_passes < Quiz.pass_limit)
                )
                .values(round_passes=Quiz.round_passes + 1)
                .returning(Quiz.round_passes, Quiz.pass_limit)
            )
            row = taken.first()
            if row is None:  # the last pass went to someone else meanwhile: this try isn't counted
                await session.rollback()
                await state.clear()
                await status.edit_text(S.SHARED_REASONS["full"], reply_markup=play_next_kb())
                return
            if row[1] is not None and row[0] >= row[1]:  # limit reached: the quiz pauses itself
                reached_limit = True
                await session.execute(
                    update(Quiz)
                    .where(Quiz.id == quiz.id, Quiz.status == QuizStatus.ACTIVE)
                    .values(status=QuizStatus.PAUSED)
                )
        if try_no == 1:
            await session.execute(
                update(Quiz).where(Quiz.id == quiz.id).values(takers_count=Quiz.takers_count + 1)
            )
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
                attempt_no=attempt_no,
                contact_shared=quiz.share_contact,
                show_identity=bool(data.get("reveal")),
                question_ids=[q.id for q in questions],
                question_texts=[q.text for q in questions],
            )
        )
        try:
            await session.flush()  # DB unique (user_id, quiz_id, attempt_no): no double-submits
        except IntegrityError:
            await session.rollback()
            await state.clear()
            await status.edit_text(S.QUIZ_GONE, reply_markup=play_next_kb())
            return
        tries_left = max_att - try_no
        if passed or tries_left <= 0:
            await session.execute(
                update(Bookmark)
                .where(
                    Bookmark.user_id == user.id, Bookmark.quiz_id == quiz.id, Bookmark.removed_at.is_(None)
                )
                .values(removed_at=datetime.now(UTC))
            )
        await session.execute(
            update(Quiz)
            .where(Quiz.id == quiz.id)
            .values(attempts_count=Quiz.attempts_count + 1, passes_count=Quiz.passes_count + int(passed))
        )
        await session.commit()
        await limits.consume("attempt", user.id)
        await state.clear()
        await session.refresh(user)
        await session.refresh(owner)
        await session.refresh(quiz)
        if reached_limit:
            await _notify_full(bot, session, quiz, owner)

        n, k = fa(len(verdicts)), fa(quiz.min_correct)
        if not passed:
            text = S.RESULT_FAIL.format(c=fa(correct), n=n, k=k)
            if tries_left > 0:
                text += S.RESULT_FAIL_LEFT.format(left=fa(tries_left))
                await status.edit_text(text, reply_markup=play_fail_kb(quiz.id))
            else:
                await status.edit_text(text + S.RESULT_FAIL_NONE, reply_markup=play_next_kb())
            return

        # The result goes out as one new message with the ID in it (not an edit of «⏳…», which some
        # clients show late), so the contact is never in a separate message that can be missed.
        with contextlib.suppress(TelegramBadRequest):
            await status.delete()
        result = S.RESULT_PASS.format(c=fa(correct), n=n, k=k)
        anonymous = not quiz.share_contact
        if anonymous:
            await message.answer(result + "\n\n" + S.PASS_NO_CONTACT)
        else:
            await send_contact(bot, message.chat.id, result + "\n" + contact_card(owner), owner)
        prizes = await asset_repo.prizes(session, quiz.id)
        if prizes:
            try:
                if not anonymous:
                    await message.answer(S.PRIZE_INTRO)
                for prize in prizes:
                    await send_asset(bot, message.chat.id, prize)
            except Exception:
                log.exception("failed to deliver the prize of quiz %s", quiz.id)
        await message.answer(S.PASS_NEXT_ANON if anonymous else S.PASS_NEXT, reply_markup=play_next_kb())
        try:
            if anonymous:  # nobody's ID is swapped: the owner only hears that someone passed
                await bot.send_message(
                    owner.id, S.OWNER_NOTIFY_ANON.format(quiz_id=fa(quiz.id), c=fa(correct), n=n)
                )
            else:
                await send_contact(
                    bot,
                    owner.id,
                    S.OWNER_NOTIFY.format(quiz_id=fa(quiz.id), c=fa(correct), n=n) + contact_card(user),
                    user,
                )
        except TelegramForbiddenError:
            await session.execute(update(User).where(User.id == owner.id).values(bot_blocked=True))
            await session.commit()
        except Exception:
            log.exception("failed to notify quiz owner %s", owner.id)
    finally:
        await limits.release_lock(lock)
