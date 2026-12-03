"""Screens of the quiz editor (text + keyboard), shared by quiz creation and «کوییزهای من»."""

from datetime import UTC, datetime
from html import escape

from aiogram.types import InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import (
    MAX_PRIZES,
    MAX_TAKERS_LIMIT,
    AssetKind,
    Attempt,
    Question,
    Quiz,
    QuizAsset,
    QuizStatus,
    User,
)
from bot.keyboards.editor import asset_kb, attempt_kb, insights_kb, option_kb, prizes_kb, question_kb, quiz_kb
from bot.keyboards.quiz import choices_block
from bot.repo import assets as asset_repo
from bot.repo import attempts as attempt_repo
from bot.repo import quizzes as quiz_repo
from bot.services.assets import archive as archive_asset
from bot.services.normalize import _DIGIT_MAP
from bot.services.text import validate_text
from bot.views import contact, fa, prize_kind, prize_kinds, quiz_title, rewards_text, short, text_error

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
    if quiz.pass_limit is None:
        return S.ED_CAPACITY_UNLIMITED
    fmt = S.ED_CAPACITY_FULL if quiz.is_full else S.ED_CAPACITY_OF
    return fmt.format(passes=fa(quiz.round_passes), max=fa(quiz.pass_limit))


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
        visibility=S.VIS_PUBLIC if quiz.is_public else S.VIS_PRIVATE,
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


# ---------------------------------------------------------------- insights (creator only)
INSIGHTS_PAGE = 8


def ago(when: datetime, now: datetime | None = None) -> str:
    now = now or datetime.now(UTC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    minutes = int((now - when).total_seconds() // 60)
    if minutes < 1:
        return S.AGO_NOW
    if minutes < 60:
        return S.AGO_MIN.format(n=fa(minutes))
    if minutes < 24 * 60:
        return S.AGO_HOUR.format(n=fa(minutes // 60))
    return S.AGO_DAY.format(n=fa(minutes // (24 * 60)))


def _taker_label(attempt: Attempt, user: User, anon_no: dict[int, int]) -> str:
    """Who took it — only when the taker chose to be shown, and only if that account still exists
    as it was then (a deleted account, even if it signed up again, is not shown)."""
    since = user.data_since
    if since is not None and since.tzinfo is None:
        since = since.replace(tzinfo=UTC)
    created = attempt.created_at if attempt.created_at.tzinfo else attempt.created_at.replace(tzinfo=UTC)
    gone = user.deleted_at is not None or (since is not None and created < since)
    if attempt.show_identity and not gone:
        name = f"{escape(user.display_name)} " if user.display_name else ""
        return name + contact(user)
    if gone and attempt.show_identity:
        return S.INSIGHTS_DELETED
    return S.INSIGHTS_ANON_N.format(n=fa(anon_no.get(attempt.user_id, 0)))


def _anon_numbers(rows: list[tuple[Attempt, User]]) -> dict[int, int]:
    """«ناشناس ۳» stays the same person across the list: numbered by first attempt."""
    numbers: dict[int, int] = {}
    for a, _ in reversed(rows):  # rows are newest first
        numbers.setdefault(a.user_id, len(numbers) + 1)
    return numbers


def _answered_ids(attempt: Attempt, questions: list[Question]) -> list[int]:
    """Question ids in the order this attempt answered them (old attempts: the current order)."""
    if attempt.question_ids:
        return [int(i) for i in attempt.question_ids]
    return [q.id for q in questions][: attempt.total]


def _mark(attempt: Attempt) -> str:
    return S.INSIGHT_PASS if attempt.passed else S.INSIGHT_FAIL


def _score(attempt: Attempt) -> str:
    return S.INSIGHT_SCORE.format(c=fa(attempt.correct_count), t=fa(attempt.total))


async def insights_view(session: AsyncSession, quiz: Quiz, page: int = 0) -> View:
    rows = await attempt_repo.of_quiz(session, quiz.id)
    questions = await quiz_repo.get_questions(session, quiz.id)
    passes = sum(1 for a, _ in rows if a.passed)
    right: dict[int, int] = {}
    seen: dict[int, int] = {}
    for a, _ in rows:
        for qid, ok in zip(_answered_ids(a, questions), a.verdicts or [], strict=False):
            seen[qid] = seen.get(qid, 0) + 1
            right[qid] = right.get(qid, 0) + (1 if ok else 0)
    per_q = [
        S.INSIGHTS_Q_LINE.format(
            i=fa(n),
            q=short(q.text, 40),
            rate=fa(round(100 * right.get(q.id, 0) / seen[q.id])) if seen.get(q.id) else S.INSIGHTS_NONE,
        )
        for n, q in enumerate(questions, start=1)
    ]
    anon_no = _anon_numbers(rows)
    pages = max(1, -(-len(rows) // INSIGHTS_PAGE))
    page = min(page, pages - 1)
    chunk = rows[page * INSIGHTS_PAGE : (page + 1) * INSIGHTS_PAGE]
    numbered = [(len(rows) - page * INSIGHTS_PAGE - i, a, u) for i, (a, u) in enumerate(chunk)]
    lines = [
        S.INSIGHTS_ROW.format(
            n=fa(n), who=_taker_label(a, u, anon_no), score=_score(a), mark=_mark(a), when=ago(a.created_at)
        )
        for n, a, u in numbered
    ]
    text = S.INSIGHTS.format(
        title=quiz_title(quiz),
        takers=fa(len(anon_no)),
        attempts=fa(len(rows)),
        passes=fa(passes),
        rate=fa(round(100 * passes / len(rows))) if rows else fa(0),
        round=capacity_text(quiz),
        per_question="\n".join(per_q) if per_q else S.INSIGHTS_NONE,
        rows="\n".join(lines) if lines else S.INSIGHTS_EMPTY,
    )
    kb = insights_kb(quiz, [(n, a.id) for n, a, _ in numbered], page, page < pages - 1)
    return text, kb


async def attempt_view(session: AsyncSession, quiz: Quiz, attempt_id: int, page: int = 0) -> View:
    got = await attempt_repo.get_on_quiz(session, quiz.id, attempt_id)
    if got is None:
        return await insights_view(session, quiz, page)
    attempt, user = got
    rows = await attempt_repo.of_quiz(session, quiz.id)
    n = next((len(rows) - i for i, (a, _) in enumerate(rows) if a.id == attempt.id), 0)
    questions = await quiz_repo.get_questions(session, quiz.id)
    by_id = {q.id: q.text for q in questions}
    ids = _answered_ids(attempt, questions)
    texts = list(attempt.question_texts or [])
    answers = list(attempt.answers or [])
    verdicts = list(attempt.verdicts or [])
    lines = []
    for i in range(max(len(answers), len(ids))):
        if i < len(texts):
            q = short(texts[i], 120)
        elif i < len(ids) and ids[i] in by_id:
            q = short(by_id[ids[i]], 120)
        else:
            q = S.INSIGHT_OLD_QUESTION
        ok = verdicts[i] if i < len(verdicts) else None
        lines.append(
            S.INSIGHT_ANSWER.format(
                i=fa(i + 1),
                q=q,
                mark=S.INSIGHT_PASS if ok else (S.INSIGHT_FAIL if ok is False else "▫️"),
                a=short(answers[i], 300) if i < len(answers) and answers[i] else S.INSIGHT_NO_ANSWER,
            )
        )
    text = S.INSIGHT_ATTEMPT.format(
        n=fa(n),
        who=_taker_label(attempt, user, _anon_numbers(rows)),
        score=_score(attempt),
        mark=_mark(attempt),
        when=ago(attempt.created_at),
        answers="\n\n".join(lines),
    )
    return text, attempt_kb(quiz, page)
