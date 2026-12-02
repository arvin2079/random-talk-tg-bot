"""Screens of the quiz editor (text + keyboard), shared by quiz creation and «کوییزهای من»."""

from html import escape

from aiogram.types import InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import MAX_PRIZES, MAX_TAKERS_LIMIT, AssetKind, Question, Quiz, QuizAsset, QuizStatus, User
from bot.keyboards.editor import asset_kb, option_kb, prizes_kb, question_kb, quiz_kb
from bot.keyboards.quiz import choices_block
from bot.repo import assets as asset_repo
from bot.repo import quizzes as quiz_repo
from bot.services.assets import archive as archive_asset
from bot.services.normalize import _DIGIT_MAP
from bot.services.text import validate_text
from bot.views import fa, prize_kind, prize_kinds, quiz_title, rewards_text, short, text_error

PRIZE_TEXT_MAX = 1000

View = tuple[str, InlineKeyboardMarkup]


async def prize_count(session: AsyncSession, quiz: Quiz) -> int:
    return len(await asset_repo.prizes(session, quiz.id))


def prize_items(prizes: list[QuizAsset]) -> str:
    lines = []
    for i, a in enumerate(prizes, start=1):
        detail = a.file_name or (a.text if a.media == "text" else a.text)
        lines.append(
            S.PRIZE_ITEM.format(
                i=fa(i),
                kind=prize_kind(a.media, a.text),
                detail=f" — <i>{escape(short_raw(detail, 60))}</i>" if detail else "",
            )
        )
    return "\n".join(lines)


def short_raw(text: str, n: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1] + "…"


def capacity_text(quiz: Quiz) -> str:
    takers = fa(quiz.takers_count)
    if quiz.max_takers is None:
        return S.ED_CAPACITY_UNLIMITED.format(takers=takers)
    fmt = S.ED_CAPACITY_FULL if quiz.is_full else S.ED_CAPACITY_OF
    return fmt.format(takers=takers, max=fa(quiz.max_takers))


def parse_capacity(raw: str) -> int | None:
    """A typed capacity (Persian or Latin digits) → 1..MAX_TAKERS_LIMIT, else None."""
    text = raw.strip().translate(_DIGIT_MAP).replace(",", "").replace("٬", "")
    if not text.isdigit():
        return None
    n = int(text)
    return n if 1 <= n <= MAX_TAKERS_LIMIT else None


async def store_asset(
    message: Message, session: AsyncSession, quiz: Quiz, user: User, kind: str, archive_chat_id: int | None
) -> str | None:
    """Save a banner/prize sent as a message (kept on Telegram, audited). Returns an error text or None."""
    banner = kind == AssetKind.BANNER
    asset = asset_repo.from_message(message, kind=kind, text_max=PRIZE_TEXT_MAX)
    if asset is None:
        return S.BANNER_NEED_PHOTO if banner else S.PRIZE_UNSUPPORTED
    if asset.media == "text":
        text, err = validate_text(asset.text, min_len=1, max_len=PRIZE_TEXT_MAX, forbid_links=False)
        if err:
            return text_error(err, min_len=1, max_len=PRIZE_TEXT_MAX)
        asset.text = text
    if banner:
        await asset_repo.put(session, quiz, asset)  # one banner: the old one is kept, tagged «replaced»
    else:
        await asset_repo.add(session, quiz, asset)  # prizes: several items
    if message.bot is not None:
        note = S.ARCHIVE_NOTE.format(kind=kind, quiz=quiz.id, owner=user.id, username=user.username or "—")
        await archive_asset(message.bot, archive_chat_id, asset, note)
    await session.flush()
    return None


async def quiz_view(session: AsyncSession, quiz: Quiz, note: str = "") -> View:
    questions = await quiz_repo.get_questions(session, quiz.id)
    lines = [
        S.ED_QUIZ_LINE.format(i=fa(n), icon="🔘" if q.choices else "✍️", q=short(q.text, 70))
        for n, q in enumerate(questions, start=1)
    ]
    text = S.ED_QUIZ.format(
        title=quiz_title(quiz),
        status=S.STATUS.get(quiz.status, quiz.status),
        k=fa(quiz.min_correct),
        n=fa(len(questions)),
        attempts=fa(quiz.attempts_count),
        passes=fa(quiz.passes_count),
        message=short(quiz.message, 60) if quiz.message else S.ED_MESSAGE_NONE,
        rewards=rewards_text(quiz.share_contact, prize_kinds(await asset_repo.prizes(session, quiz.id)))
        or S.ED_REWARD_NONE,
        capacity=capacity_text(quiz),
        questions="\n".join(lines) if lines else S.ED_NO_QUESTIONS,
    )
    if quiz.status == QuizStatus.DRAFT:
        text += S.ED_DRAFT_HINT
    elif lines:
        text += S.ED_EDIT_HINT
    return (f"{note}\n\n" if note else "") + text, quiz_kb(quiz, questions)


async def question_view(session: AsyncSession, quiz: Quiz, q: Question, note: str = "") -> View:
    questions = await quiz_repo.get_questions(session, quiz.id)
    index = next((n for n, x in enumerate(questions) if x.id == q.id), 0)
    if q.choices:
        kind, answer = S.ED_KIND_MC, choices_block(q.choices, correct=q.answer)
    else:
        kind, answer = S.ED_KIND_TEXT, S.ED_TEXT_ANSWER.format(a=escape(q.answer))
    text = S.ED_QUESTION.format(
        i=fa(index + 1), n=fa(len(questions)), kind=kind, q=escape(q.text), answer=answer
    )
    return (f"{note}\n\n" if note else "") + text, question_kb(quiz, q, index, len(questions))


async def option_view(session: AsyncSession, quiz: Quiz, q: Question, o: int) -> View:
    questions = await quiz_repo.get_questions(session, quiz.id)
    index = next((n for n, x in enumerate(questions) if x.id == q.id), 0)
    choice = (q.choices or [""])[o]
    state = S.ED_OPTION_IS_CORRECT if choice == q.answer else S.ED_OPTION_NOT_CORRECT
    text = S.ED_OPTION.format(o=fa(o + 1), i=fa(index + 1), text=escape(choice), state=state)
    return text, option_kb(quiz, q, o)


KINDS = (AssetKind.BANNER, AssetKind.PRIZE)  # EdCb.o: 0 = banner, 1 = prize


async def asset_view(session: AsyncSession, quiz: Quiz, which: int, note: str = "") -> View:
    if which == 1:
        items = await asset_repo.prizes(session, quiz.id)
        text = S.ED_PRIZE.format(
            k=fa(len(items)), max=fa(MAX_PRIZES), items=prize_items(items) or S.ED_PRIZE_EMPTY
        )
        return (f"{note}\n\n" if note else "") + text, prizes_kb(quiz, items)
    asset = await asset_repo.current(session, quiz.id, KINDS[which])
    if asset is None:
        state = S.ASSET_NONE
    else:
        state = S.ASSET_STATE.get(asset.media, asset.media)
        detail = asset.file_name or (asset.text if asset.media == "text" else None)
        if detail:
            state += f" — <i>{escape(detail[:80])}</i>"
    text = (S.ED_BANNER if which == 0 else S.ED_PRIZE).format(state=state)
    return (f"{note}\n\n" if note else "") + text, asset_kb(quiz, which, asset is not None)


async def show(target: Message, view: View, *, edit: bool) -> Message | None:
    text, markup = view
    if edit:
        await target.edit_text(text, reply_markup=markup)
        return None
    return await target.answer(text, reply_markup=markup)
