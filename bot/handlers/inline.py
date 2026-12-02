"""Inline mode: typing «@gapquiz_bot» in any chat offers the user's active quizzes as cards to send.

Quiz cards link with `?start=qi_<code>` (counted as source «inline»); people who have never used the bot
get a plain invite. Inline queries never create user rows (only the DB session middleware runs).
"""

from html import escape

from aiogram import Bot, Router
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQuery,
    InlineQueryResultArticle,
    InlineQueryResultCachedPhoto,
    InlineQueryResultsButton,
    InputTextMessageContent,
    LinkPreviewOptions,
)
from aiogram.types.inline_query_result_union import InlineQueryResultUnion
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import AssetKind, QuizStatus, User
from bot.repo import assets as asset_repo
from bot.repo import quizzes as quiz_repo
from bot.views import fa, quiz_title, short

router = Router(name="inline")

MAX_RESULTS = 20


def _inline_message(text: str | None, limit: int | None = None) -> str:
    if not text:
        return ""
    return S.INLINE_MESSAGE.format(text=short(text, limit) if limit else escape(text))


def _article(
    result_id: str, title: str, description: str, text: str, button: str, link: str
) -> InlineQueryResultArticle:
    return InlineQueryResultArticle(
        id=result_id,
        title=title,
        description=description,
        input_message_content=InputTextMessageContent(
            message_text=text, parse_mode="HTML", link_preview_options=LinkPreviewOptions(is_disabled=True)
        ),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=button, url=link)]]),
    )


@router.inline_query()
async def on_inline_query(query: InlineQuery, session: AsyncSession, bot: Bot) -> None:
    me = await bot.me()
    base = f"https://t.me/{me.username}"
    user = await session.get(User, query.from_user.id)
    active = user is not None and user.is_onboarded and not user.is_banned and user.deleted_at is None

    results: list[InlineQueryResultUnion] = []
    if active and user is not None:
        quizzes = [q for q in await quiz_repo.list_owned(session, user.id) if q.status == QuizStatus.ACTIVE]
        for quiz in quizzes[:MAX_RESULTS]:
            if not quiz.share_code:  # quizzes created before share links existed
                quiz.share_code = quiz_repo.new_share_code()
                await session.flush()
            link = f"{base}?start=qi_{quiz.share_code}"
            n, k = fa(quiz.question_count), fa(quiz.min_correct)
            banner = await asset_repo.current(session, quiz.id, AssetKind.BANNER)
            if banner is not None and banner.file_id:
                caption = S.INLINE_QUIZ_MSG.format(
                    title=quiz_title(quiz), message=_inline_message(quiz.message, 400), n=n, k=k, link=link
                )
                results.append(
                    InlineQueryResultCachedPhoto(
                        id=f"q{quiz.id}",
                        photo_file_id=banner.file_id,
                        title=S.INLINE_QUIZ_TITLE.format(
                            title=quiz.title or S.UNTITLED.format(id=fa(quiz.id)), n=n
                        ),
                        description=S.INLINE_QUIZ_DESC.format(k=k),
                        caption=caption[:1024],
                        parse_mode="HTML",
                        reply_markup=InlineKeyboardMarkup(
                            inline_keyboard=[[InlineKeyboardButton(text=S.BTN_INLINE_SOLVE, url=link)]]
                        ),
                    )
                )
                continue
            results.append(
                _article(
                    f"q{quiz.id}",
                    S.INLINE_QUIZ_TITLE.format(title=quiz.title or S.UNTITLED.format(id=fa(quiz.id)), n=n),
                    S.INLINE_QUIZ_DESC.format(k=k),
                    S.INLINE_QUIZ_MSG.format(
                        title=quiz_title(quiz), message=_inline_message(quiz.message), n=n, k=k, link=link
                    ),
                    S.BTN_INLINE_SOLVE,
                    link,
                )
            )
        invite_link = f"{base}?start=ref_{user.id}"
    else:
        invite_link = f"{base}?start=inline"
    invite_post = S.INVITE_POST.format(link=invite_link)
    results.append(
        _article(
            "invite", S.INLINE_INVITE_TITLE, S.INLINE_INVITE_DESC, invite_post, S.BTN_INLINE_JOIN, invite_link
        )
    )

    button = None
    if not active:
        button = InlineQueryResultsButton(text=S.INLINE_JOIN, start_parameter="inline")
    elif len(results) == 1:  # only the invite: nudge towards making a quiz
        button = InlineQueryResultsButton(text=S.INLINE_NO_QUIZ, start_parameter="inline")
    await query.answer(results, cache_time=10, is_personal=True, button=button)
