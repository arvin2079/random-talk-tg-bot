"""End-to-end conversation tests: real dispatcher, middlewares and handlers; Telegram API simulated."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import pytest
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import GetMe, SendMessage, TelegramMethod
from aiogram.types import CallbackQuery, Chat, InlineKeyboardMarkup, Message, Update
from aiogram.types import User as TgUser
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from bot import strings_fa as S
from bot.db.models import Base, SeePref, User
from bot.keyboards.callbacks import OnboardCb, PlayCb
from bot.main import build_dispatcher
from bot.repo import quizzes as quiz_repo
from bot.repo.settings import RuntimeSettings
from bot.services.alerts import Alerter
from bot.services.limits import Clock, Limits
from bot.services.membership import MembershipService
from bot.services.normalize import normalize_answer
from tests.conftest import FakeRedis

BOT_ID, BOT_USERNAME = 999, "gapquiz_bot"
OWNER, NEWBIE, PLAYER = 100, 200, 300


class NoThrottleRedis(FakeRedis):
    async def incr(self, key: str) -> int:
        if key.startswith("rl:"):
            return 1  # tests send many updates per second
        return await super().incr(key)


class FakeJudge:
    async def judge(self, items: list[Any]) -> list[bool]:
        return [normalize_answer(i.given) == normalize_answer(i.expected) for i in items]


class RecordingSession(BaseSession):
    """Pretends to be the Telegram Bot API and records every call."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[TelegramMethod[Any]] = []
        self._msg_id = 1000

    async def make_request(self, bot: Bot, method: TelegramMethod[Any], timeout: int | None = None) -> Any:  # noqa: ASYNC109
        self.calls.append(method)
        if isinstance(method, GetMe):
            return TgUser(id=BOT_ID, is_bot=True, first_name="gapquiz", username=BOT_USERNAME)
        returning = getattr(method, "__returning__", None)
        if returning is Message or "Message" in str(returning):
            self._msg_id += 1
            chat_id = int(getattr(method, "chat_id", 0) or 0)
            markup = getattr(method, "reply_markup", None)
            return Message(
                message_id=self._msg_id,
                date=datetime.now(UTC),
                chat=Chat(id=chat_id, type="private"),
                text=getattr(method, "text", None),
                reply_markup=markup if isinstance(markup, InlineKeyboardMarkup) else None,
            ).as_(bot)
        return True

    async def close(self) -> None:
        pass

    async def stream_content(self, *args: Any, **kwargs: Any) -> AsyncIterator[bytes]:  # pragma: no cover
        raise NotImplementedError
        yield b""


class Sim:
    def __init__(self, dp: Dispatcher, bot: Bot, rec: RecordingSession, sm: async_sessionmaker[AsyncSession]):
        self.dp, self.bot, self.rec, self.sm = dp, bot, rec, sm
        self._uid = 1

    def _tg_user(self, uid: int) -> TgUser:
        return TgUser(id=uid, is_bot=False, first_name=f"user{uid}", username=f"user{uid}")

    async def send(self, uid: int, text: str) -> list[TelegramMethod[Any]]:
        start = len(self.rec.calls)
        self._uid += 1
        msg = Message(
            message_id=self._uid,
            date=datetime.now(UTC),
            chat=Chat(id=uid, type="private"),
            from_user=self._tg_user(uid),
            text=text,
        )
        await self.dp.feed_update(self.bot, Update(update_id=self._uid, message=msg))
        return self.rec.calls[start:]

    async def press(self, uid: int, data: str) -> list[TelegramMethod[Any]]:
        start = len(self.rec.calls)
        self._uid += 1
        msg = Message(
            message_id=self._uid,
            date=datetime.now(UTC),
            chat=Chat(id=uid, type="private"),
            from_user=TgUser(id=BOT_ID, is_bot=True, first_name="bot"),
            text="(card)",
        )
        cb = CallbackQuery(
            id=str(self._uid), from_user=self._tg_user(uid), chat_instance="ci", data=data, message=msg
        )
        await self.dp.feed_update(self.bot, Update(update_id=self._uid, callback_query=cb))
        return self.rec.calls[start:]


def texts(calls: list[TelegramMethod[Any]]) -> str:
    out = []
    for c in calls:
        for attr in ("text",):
            v = getattr(c, attr, None)
            if isinstance(v, str):
                out.append(v)
    return "\n---\n".join(out)


def buttons(calls: list[TelegramMethod[Any]]) -> list[tuple[str, str | None, str | None]]:
    out = []
    for c in calls:
        markup = getattr(c, "reply_markup", None)
        if isinstance(markup, InlineKeyboardMarkup):
            for row in markup.inline_keyboard:
                for b in row:
                    out.append((b.text, b.callback_data, b.url))
    return out


def sent_to(calls: list[TelegramMethod[Any]], chat_id: int) -> list[TelegramMethod[Any]]:
    return [c for c in calls if isinstance(c, SendMessage) and int(c.chat_id) == chat_id]


@pytest.fixture
async def sim(tmp_path: Any) -> AsyncIterator[Sim]:
    # A real file DB with separate connections per session, like Postgres in production.
    # (A single shared in-memory connection would let one session roll back another's work.)
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/flows.db", poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sm = async_sessionmaker(engine, expire_on_commit=False)
    rec = RecordingSession()
    bot = Bot("123:TEST", session=rec, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    redis = NoThrottleRedis()
    clock = Clock("Asia/Tehran")
    alerter = Alerter(bot, redis, None)  # type: ignore[arg-type]
    dp = build_dispatcher(
        Dispatcher(storage=MemoryStorage()),
        redis=redis,  # type: ignore[arg-type]
        sm=sm,
        rs=RuntimeSettings(sm, "test/model"),
        clock=clock,
        limits=Limits(redis, clock),  # type: ignore[arg-type]
        alerter=alerter,
        membership=MembershipService(bot, redis, sm, alerter),  # type: ignore[arg-type]
        judge=FakeJudge(),  # type: ignore[arg-type]
    )
    yield Sim(dp, bot, rec, sm)
    await engine.dispose()
    # Routers are module-level singletons; detach them so the next test can attach a fresh dispatcher.
    for r in list(dp.sub_routers):
        r._parent_router = None
    dp.sub_routers.clear()


async def make_owner_quiz(sim: Sim) -> tuple[int, str]:
    async with sim.sm() as s, s.begin():
        s.add(
            User(
                id=OWNER,
                username="the_owner",
                first_name="Owner",
                sex="female",
                see_pref="both",
                bio="عاشق کتاب و کوه",
                onboarded_at=datetime.now(UTC),
            )
        )
        await s.flush()
        quiz = await quiz_repo.create_quiz(
            s, OWNER, [("پایتخت ایران؟", "تهران"), ("رنگ مورد علاقه‌ام؟", "آبی")], 2
        )
        quiz.message = "عاشق کتاب و کوه"  # the card's own message
        return quiz.id, quiz.share_code or ""


async def default_rewards(sim: Sim, uid: int = PLAYER) -> list[TelegramMethod[Any]]:
    """Creation steps after the name, with the defaults: show my ID, no extra prize, unlimited."""
    from bot.keyboards.callbacks import CreateCb

    await sim.press(uid, CreateCb(action="nomsg").pack())
    await sim.press(uid, CreateCb(action="contact", value=1).pack())
    await sim.press(uid, CreateCb(action="prizedone").pack())
    await sim.press(uid, CreateCb(action="cap", value=0).pack())
    return await sim.press(uid, CreateCb(action="vis", value=1).pack())


async def make_player(sim: Sim, uid: int = PLAYER, pref: str = SeePref.BOTH) -> None:
    async with sim.sm() as s, s.begin():
        s.add(
            User(
                id=uid,
                username=f"user{uid}",
                sex="male",
                see_pref=pref,
                bio="برنامه‌نویس و چای‌دوست",
                onboarded_at=datetime.now(UTC),
            )
        )


def start_cb(quiz_id: int) -> str:
    return PlayCb(action="start", quiz_id=quiz_id).pack()


async def begin(sim: Sim, uid: int, quiz_id: int, *, reveal: bool = False) -> list[TelegramMethod[Any]]:
    """«شروع» then the identity question (anonymous by default) → the first question."""
    calls = await sim.press(uid, start_cb(quiz_id))
    assert S.BTN_SHOW_ME in [t for t, _, _ in buttons(calls)]
    return await sim.press(uid, PlayCb(action="go", quiz_id=quiz_id, src="1" if reveal else "0").pack())


async def answer_quiz(
    sim: Sim, uid: int, quiz_id: int, answers: list[str], *, reveal: bool = False
) -> list[TelegramMethod[Any]]:
    calls = await begin(sim, uid, quiz_id, reveal=reveal)
    assert "سؤال ۱ از" in texts(calls)
    for a in answers:
        calls = await sim.send(uid, a)
    assert "مرور جواب‌ها" in texts(calls)  # everything answered → review before sending
    return await sim.press(uid, PlayCb(action="submit").pack())


# ------------------------------------------------------------------------------------------ tests


async def test_new_user_from_link_signs_up_and_gets_the_quiz(sim: Sim) -> None:
    quiz_id, code = await make_owner_quiz(sim)

    calls = await sim.send(NEWBIE, f"/start q_{code}")
    out = texts(calls)
    assert "گپ‌کوییز" in out and "جنسیتت" in out  # welcome + step 1 (sex)

    calls = await sim.press(NEWBIE, OnboardCb(action="sex", value="male").pack())
    assert "استان" in texts(calls)  # step 2: optional province (no sex-preference step any more)
    assert any(cb == OnboardCb(action="prov", value="skip").pack() for _, cb, _ in buttons(calls))
    calls = await sim.press(NEWBIE, OnboardCb(action="prov", value="thr").pack())
    assert "اسمی" in texts(calls)  # step 3: optional name
    assert any(cb == OnboardCb(action="name", value="skip").pack() for _, cb, _ in buttons(calls))
    assert "شرایط را می‌پذیری" in texts(calls)  # the last step carries the terms
    calls = await sim.send(NEWBIE, "  علی\nرضا  ")  # sending the name finishes signup
    out = texts(calls)
    assert S.ONBOARD_DONE in out
    # The quiz from the link shows up right after signup, ready to start.
    assert "کوییز مرموز" in out and "عاشق کتاب و کوه" in out
    assert any(cb == start_cb(quiz_id) for _, cb, _ in buttons(calls))

    async with sim.sm() as s:
        u = await s.get(User, NEWBIE)
        assert u is not None and u.see_pref == SeePref.BOTH and u.is_onboarded
        assert u.province == "thr" and not u.see_provinces  # default: all provinces
        assert u.display_name == "علی رضا"  # one line, trimmed
        assert u.referred_by == OWNER  # joining through a quiz link credits its owner


async def test_pasted_link_opens_quiz_and_links_are_reusable(sim: Sim) -> None:
    quiz_id, code = await make_owner_quiz(sim)
    await make_player(sim, PLAYER, pref=SeePref.MALE)  # filter doesn't block share links
    await make_player(sim, PLAYER + 1)

    for uid in (PLAYER, PLAYER + 1):  # the same link works for several users
        calls = await sim.send(uid, f"ببین این کوییز رو https://t.me/{BOT_USERNAME}?start=q_{code} 😄")
        assert "کوییز مرموز" in texts(calls), texts(calls)
        assert any(cb == start_cb(quiz_id) for _, cb, _ in buttons(calls))

    # Bare code works too.
    assert "کوییز مرموز" in texts(await sim.send(PLAYER, f"q_{code}"))
    # Unknown code → clear message.
    assert S.SHARED_NOT_FOUND in texts(await sim.send(PLAYER, "q_doesnotexist"))
    # Owner opening their own link.
    async with sim.sm() as s, s.begin():
        pass
    assert S.SHARED_OWN in texts(await sim.send(OWNER, f"/start q_{code}"))


async def test_two_attempts_then_reason_and_result_wording(sim: Sim) -> None:
    quiz_id, code = await make_owner_quiz(sim)
    await make_player(sim)

    calls = await answer_quiz(sim, PLAYER, quiz_id, ["شیراز", "قرمز"])
    out = texts(calls)
    assert "قبول نشدی" in out
    assert "از ۲ سؤال، به ۰ سؤال درست جواب دادی" in out
    assert "حداقل ۲ جواب درست لازم بود" in out
    assert any(cb == PlayCb(action="view", quiz_id=quiz_id).pack() for _, cb, _ in buttons(calls))

    # Link still works: card shows 1 of 2 attempts used.
    out = texts(await sim.send(PLAYER, f"/start q_{code}"))
    assert "کوییز مرموز" in out and "۱ از ۲" in out

    calls = await answer_quiz(sim, PLAYER, quiz_id, ["تهران", "قرمز"])
    assert "به ۱ سؤال درست" in texts(calls) and "تمام شد" in texts(calls)

    # Attempts used up → the link explains why.
    out = texts(await sim.send(PLAYER, f"/start q_{code}"))
    assert "همهٔ فرصت‌هایت" in out


async def test_pass_shows_counts_contact_and_notifies_owner(sim: Sim) -> None:
    quiz_id, code = await make_owner_quiz(sim)
    await make_player(sim)
    await sim.send(PLAYER, f"/start q_{code}")
    calls = await answer_quiz(sim, PLAYER, quiz_id, ["تهران", "آبی"])
    out = texts(calls)
    assert "قبول شدی" in out and "از ۲ سؤال، به ۲ سؤال درست جواب دادی" in out
    assert "حداقل ۲ جواب درست لازم بود" in out
    assert "@the_owner" in out
    owner_msgs = texts(sent_to(calls, OWNER))
    assert "@user300" in owner_msgs
    # After passing, the link still opens the quiz, saying they're already connected.
    out = await sim.send(PLAYER, f"/start q_{code}")
    assert "قبلاً با سازندهٔ این کوییز آشنا شده‌ای" in texts(out)
    assert start_cb(quiz_id) in [cb for _, cb, _ in buttons(out)]


async def test_share_message_has_tappable_link(sim: Sim) -> None:
    quiz_id, code = await make_owner_quiz(sim)
    from bot.keyboards.callbacks import EdCb

    calls = await sim.press(OWNER, EdCb(action="share", quiz=quiz_id).pack())
    out = texts(calls)
    link = f"https://t.me/{BOT_USERNAME}?start=q_{code}"
    assert link in out
    assert "<code>" not in out  # <code> makes Telegram copy the link instead of opening it
    assert any(url and url.startswith("https://t.me/share/url") for _, _, url in buttons(calls))


async def test_link_pasted_during_signup_opens_after_signup(sim: Sim) -> None:
    quiz_id, code = await make_owner_quiz(sim)
    await sim.send(NEWBIE, "/start")
    await sim.press(NEWBIE, OnboardCb(action="sex", value="female").pack())
    await sim.press(NEWBIE, OnboardCb(action="prov", value="skip").pack())  # province is optional
    out = texts(await sim.send(NEWBIE, f"https://t.me/{BOT_USERNAME}?start=q_{code}"))
    assert S.ONBOARD_FIRST in out  # can't play before finishing signup…
    out = texts(await sim.press(NEWBIE, OnboardCb(action="name", value="skip").pack()))  # name is optional
    assert S.ONBOARD_DONE in out and "کوییز مرموز" in out  # …and it opens right after


async def test_history_lists_quiz_with_retry_button(sim: Sim) -> None:
    quiz_id, _ = await make_owner_quiz(sim)
    await make_player(sim)
    await answer_quiz(sim, PLAYER, quiz_id, ["شیراز", "قرمز"])
    calls = await sim.send(PLAYER, S.BTN_HISTORY)
    out = texts(calls)
    assert "کوییز " in out and "تلاش: ۱ از ۲" in out
    assert any(cb == PlayCb(action="view", quiz_id=quiz_id).pack() for _, cb, _ in buttons(calls))


async def test_rtl_guard_on_lines_starting_with_latin() -> None:
    rlm = "‏"
    for name in dir(S):
        value = getattr(S, name)
        if not name.isupper() or name.startswith("BTN_") or not isinstance(value, str):
            continue
        for line in value.split("\n"):
            if S._first_strong_is_latin(line):
                pytest.fail(f"{name}: line starts LTR without RLM: {line!r}")
    assert S._rtl("ok تو\nسلام").startswith(rlm)  # a line starting with Latin text gets an RLM


async def test_remove_connection_button_and_soft_account_deletion(sim: Sim) -> None:
    from sqlalchemy import func, select

    from bot.db.models import Attempt, Question
    from bot.keyboards.callbacks import ProfileCb, UnlockCb

    quiz_id, code = await make_owner_quiz(sim)
    await make_player(sim)
    await answer_quiz(sim, PLAYER, quiz_id, ["تهران", "آبی"])  # pass → connected

    # Connections list has a remove button; removing hides it for this user only.
    calls = await sim.send(PLAYER, S.BTN_UNLOCKS)
    assert "@the_owner" in texts(calls)
    remove = [cb for _, cb, _ in buttons(calls) if cb and cb.startswith("ul:")]
    assert len(remove) == 1
    calls = await sim.press(PLAYER, remove[0])
    assert "@the_owner" not in texts(calls)
    assert "@user300" in texts(await sim.send(OWNER, S.BTN_UNLOCKS))  # other side unaffected

    # Owner deletes their account (soft).
    await sim.press(OWNER, ProfileCb(action="delok").pack())
    assert S.UNLOCKS_EMPTY in texts(await sim.send(PLAYER, S.BTN_UNLOCKS))
    assert S.SHARED_NOT_FOUND in texts(await sim.send(PLAYER, f"/start q_{code}"))  # quiz looks deleted
    async with sim.sm() as s:  # …but nothing was removed from the DB
        assert (await s.execute(select(func.count()).select_from(Attempt))).scalar_one() == 1
        assert (await s.execute(select(func.count()).select_from(Question))).scalar_one() == 2
        owner = await s.get(User, OWNER)
        assert owner is not None and owner.deleted_at is not None
        # The live profile is reset; the old one is kept for the record.
        assert owner.sex is None and owner.past_profiles and owner.past_profiles[-1]["sex"] == "female"

    # Signing up again starts fresh: no old quizzes, no old connections.
    out = texts(await sim.send(OWNER, "/start"))
    assert "جنسیتت" in out  # everything is asked again, from the first step
    await sim.press(OWNER, OnboardCb(action="sex", value="male").pack())
    assert "اسمی" in texts(await sim.press(OWNER, OnboardCb(action="prov", value="skip").pack()))
    assert S.ONBOARD_DONE in texts(await sim.press(OWNER, OnboardCb(action="name", value="skip").pack()))
    assert S.MINE_EMPTY in texts(await sim.send(OWNER, S.BTN_MINE))
    assert S.UNLOCKS_EMPTY in texts(await sim.send(OWNER, S.BTN_UNLOCKS))
    _ = UnlockCb  # imported for clarity of the callback prefix used above


async def test_create_quiz_shows_guide_then_creates(sim: Sim) -> None:
    from sqlalchemy import select

    from bot.db.models import Quiz
    from bot.keyboards.callbacks import CreateCb, EdCb

    await make_player(sim)
    out = texts(await sim.send(PLAYER, S.BTN_CREATE))
    assert "هوش مصنوعی" in out and "مثال" in out and "اسم" in out
    assert out.index("مثال") < out.index("اسم")  # guide comes first, then the quiz name
    assert "پیام کوییز" in texts(await sim.send(PLAYER, "چقدر منو می‌شناسی؟"))
    assert "سؤال ۱" in texts(await default_rewards(sim))
    await sim.send(PLAYER, "غذای مورد علاقه‌ام چیه؟")
    out = await sim.send(PLAYER, "قرمه‌سبزی")
    assert "سؤال ۱ ذخیره شد" in texts(out)
    assert CreateCb(action="review").pack() in [cb for _, cb, _ in buttons(out)]  # can go back and edit
    async with sim.sm() as s:
        quiz = (await s.execute(select(Quiz))).scalar_one()
        assert quiz.status == "draft" and quiz.title == "چقدر منو می‌شناسی؟" and quiz.question_count == 1
    out = await sim.press(PLAYER, CreateCb(action="finish").pack())  # 1 question: pass mark is 1 → editor
    assert "پیش‌نویس" in texts(out) and EdCb(action="publish", quiz=quiz.id).pack() in [
        cb for _, cb, _ in buttons(out)
    ]
    out = await sim.press(PLAYER, EdCb(action="publish", quiz=quiz.id).pack())
    assert "منتشر شد" in texts(out) and f"start=q_{quiz.share_code}" in texts(out)


async def test_removed_connection_can_reconnect_via_link(sim: Sim) -> None:
    quiz_id, code = await make_owner_quiz(sim)
    await make_player(sim)
    await answer_quiz(sim, PLAYER, quiz_id, ["تهران", "آبی"])  # passed → connected (attempt 1 of 2)
    assert "قبلاً با سازندهٔ" in texts(await sim.send(PLAYER, f"/start q_{code}"))
    remove = [
        cb for _, cb, _ in buttons(await sim.send(PLAYER, S.BTN_UNLOCKS)) if cb and cb.startswith("ul:")
    ]
    await sim.press(PLAYER, remove[0])
    # After removing the connection the link opens the quiz again (1 attempt left) …
    out = texts(await sim.send(PLAYER, f"/start q_{code}"))
    assert "کوییز مرموز" in out and "۱ از ۲" in out and "قبلاً با سازندهٔ" not in out
    # … and passing again reconnects.
    out = texts(await answer_quiz(sim, PLAYER, quiz_id, ["تهران", "آبی"]))
    assert "قبول شدی" in out and "@the_owner" in out
    assert "@the_owner" in texts(await sim.send(PLAYER, S.BTN_UNLOCKS))


async def test_province_filter_in_profile_and_feed(sim: Sim) -> None:
    from bot.keyboards.callbacks import ProfileCb

    quiz_id, _ = await make_owner_quiz(sim)  # owner has no province yet
    await make_player(sim)
    async with sim.sm() as s, s.begin():
        owner = await s.get(User, OWNER)
        assert owner is not None
        owner.province = "isf"
    # Default: all provinces → the quiz is offered and its card shows the province.
    out = texts(await sim.send(PLAYER, S.BTN_PLAY))
    assert "کوییز مرموز" in out and "اصفهان" in out
    # Pick only «تهران» → Isfahan owner's quiz is no longer offered.
    out = texts(await sim.press(PLAYER, ProfileCb(action="seeprov", value="thr").pack()))
    assert "✅ تهران" in str(buttons(await sim.press(PLAYER, ProfileCb(action="seeprov").pack())))
    out = await sim.send(PLAYER, S.BTN_PLAY)
    assert S.PLAY_NONE.split("\n")[0] in texts(out)
    # The empty feed explains the active filters and links straight to them.
    assert "تهران" in texts(out) and S.PLAY_NONE_NARROW in texts(out)
    assert ProfileCb(action="seeprov").pack() in [cb for _, cb, _ in buttons(out)]
    assert ProfileCb(action="pref").pack() in [cb for _, cb, _ in buttons(out)]
    # Add «اصفهان» → offered again; «all» resets the filter.
    await sim.press(PLAYER, ProfileCb(action="seeprov", value="isf").pack())
    assert "کوییز مرموز" in texts(await sim.send(PLAYER, S.BTN_PLAY))
    await sim.press(PLAYER, ProfileCb(action="seeprov", value="all").pack())
    async with sim.sm() as s:
        u = await s.get(User, PLAYER)
        assert u is not None and u.see_provinces is None
    # Own province from the profile.
    await sim.press(PLAYER, ProfileCb(action="setprov", value="frs").pack())
    out = texts(await sim.send(PLAYER, S.BTN_PROFILE))
    assert "فارس" in out and "همهٔ استان‌ها" in out
    _ = (quiz_id, out)


def reply_buttons(calls: list[TelegramMethod[Any]]) -> list[str]:
    from aiogram.types import ReplyKeyboardMarkup

    out: list[str] = []
    for c in calls:
        markup = getattr(c, "reply_markup", None)
        if isinstance(markup, ReplyKeyboardMarkup):
            out += [b.text for row in markup.keyboard for b in row]
    return out


async def test_existing_user_gets_optional_complete_profile_button(sim: Sim) -> None:
    from bot.keyboards.callbacks import ProfileCb

    await make_player(sim)  # signed up before provinces existed: province is empty
    out = await sim.send(PLAYER, "/start")
    assert S.BTN_COMPLETE_PROFILE in reply_buttons(out)
    # Not forced: everything else keeps working.
    assert "کوییز" in texts(await sim.send(PLAYER, S.BTN_PLAY))
    out = await sim.send(PLAYER, S.BTN_COMPLETE_PROFILE)
    assert "تکمیل پروفایل" in texts(out) and any(t == "اصفهان" for t, _, _ in buttons(out))
    out = await sim.press(PLAYER, ProfileCb(action="cprov", value="isf").pack())
    assert "اسمی" in texts(out) and S.COMPLETE_PROFILE_DONE not in texts(out)  # next: optional name
    out = await sim.send(PLAYER, "https://spam.example")
    assert S.COMPLETE_PROFILE_DONE not in texts(out)  # links are rejected
    out = await sim.send(PLAYER, "آرش")
    assert S.COMPLETE_PROFILE_DONE in texts(out)
    menu = reply_buttons(out)
    assert S.BTN_PLAY in menu and S.BTN_COMPLETE_PROFILE not in menu
    async with sim.sm() as s:
        u = await s.get(User, PLAYER)
        assert u is not None and u.province == "isf" and u.display_name == "آرش"
    assert S.BTN_COMPLETE_PROFILE not in reply_buttons(await sim.send(PLAYER, "/start"))
    # No points/levels/leaderboard anywhere; the name shows in the profile.
    assert "🏆 برترین‌ها" not in reply_buttons(await sim.send(PLAYER, "/start"))
    profile = texts(await sim.send(PLAYER, S.BTN_PROFILE))
    assert "آرش" in profile and "امتیاز" not in profile and "سطح" not in profile


async def test_pass_shows_chosen_name_without_level(sim: Sim) -> None:
    quiz_id, code = await make_owner_quiz(sim)
    await make_player(sim)
    async with sim.sm() as s, s.begin():
        owner = await s.get(User, OWNER)
        assert owner is not None
        owner.display_name = "سارا"
    await sim.send(PLAYER, f"/start q_{code}")
    calls = await answer_quiz(sim, PLAYER, quiz_id, ["تهران", "آبی"])
    out = texts(calls)
    assert "سارا" in out and "سطح" not in out and "امتیاز" not in out


def card_quiz(calls: list[TelegramMethod[Any]]) -> int:
    """The quiz id of the card in these calls (from its «start» button); 0 if there is no card."""
    for _, cb, _ in buttons(calls):
        if cb and cb.startswith("pl:start:"):
            return PlayCb.unpack(cb).quiz_id
    return 0


async def test_prev_next_walk_the_same_line_and_play_starts_a_new_one(sim: Sim) -> None:
    first, _ = await make_owner_quiz(sim)
    async with sim.sm() as s, s.begin():
        others = [await quiz_repo.create_quiz(s, OWNER, [(f"سؤال {i}؟", "جواب")], 1) for i in range(2)]
    all_ids = {first, *(q.id for q in others)}
    await make_player(sim)

    out = await sim.send(PLAYER, S.BTN_PLAY)
    a = card_quiz(out)
    assert a in all_ids and S.BTN_PREV not in [t for t, _, _ in buttons(out)]  # start of the line
    out = await sim.press(PLAYER, PlayCb(action="skip", quiz_id=a).pack())
    b = card_quiz(out)
    assert b in all_ids - {a} and S.BTN_PREV in [t for t, _, _ in buttons(out)]
    # Back, then forward again: the same quiz comes next (the line is kept, not re-randomised).
    assert card_quiz(await sim.press(PLAYER, PlayCb(action="prev", quiz_id=b).pack())) == a
    assert card_quiz(await sim.press(PLAYER, PlayCb(action="skip", quiz_id=a).pack())) == b
    # A double tap on «بعدی» must not crash (the same skip is recorded twice).
    await sim.press(PLAYER, PlayCb(action="skip", quiz_id=b).pack())
    out = await sim.press(PLAYER, PlayCb(action="skip", quiz_id=b).pack())
    assert "مشکلی پیش آمد" not in texts(out)
    c = (all_ids - {a, b}).pop()
    # End of the line: «no more quizzes», with «قبلی» back into the line.
    out = await sim.press(PLAYER, PlayCb(action="skip", quiz_id=c).pack())
    assert card_quiz(out) == 0 and PlayCb(action="prev", quiz_id=0).pack() in [
        cb for _, cb, _ in buttons(out)
    ]
    assert card_quiz(await sim.press(PLAYER, PlayCb(action="prev", quiz_id=0).pack())) == c
    # «🎲 حل کوییز» starts a fresh line: no «قبلی» on its first card.
    out = await sim.send(PLAYER, S.BTN_PLAY)
    assert S.BTN_PREV not in [t for t, _, _ in buttons(out)]


async def test_main_menu_is_small_and_hub_navigates_in_place(sim: Sim) -> None:
    from aiogram.methods import EditMessageReplyMarkup, EditMessageText

    from bot.keyboards.callbacks import HubCb

    await make_player(sim)
    async with sim.sm() as s, s.begin():
        u = await s.get(User, PLAYER)
        assert u is not None
        u.province, u.display_name = "thr", "آرش"  # complete profile → no extra button
    menu = reply_buttons(await sim.send(PLAYER, "/start"))
    assert menu == [S.BTN_PLAY, S.BTN_CREATE, S.BTN_ME, S.BTN_HELP]

    out = await sim.send(PLAYER, S.BTN_ME)
    assert "آرش" in texts(out) and S.BTN_MINE in [t for t, _, _ in buttons(out)]
    # Sections edit the same message and always lead back to the hub.
    out = await sim.press(PLAYER, HubCb(action="unlocks").pack())
    assert all(not isinstance(c, SendMessage) for c in out) and any(
        isinstance(c, EditMessageText) for c in out
    )
    assert S.UNLOCKS_EMPTY in texts(out) and HubCb(action="home").pack() in [cb for _, cb, _ in buttons(out)]
    assert "سهمیهٔ امروز" in texts(await sim.press(PLAYER, HubCb(action="home").pack()))
    for section in ("mine", "saved", "history", "profile", "invite"):
        out = await sim.press(PLAYER, HubCb(action=section).pack())
        assert HubCb(action="home").pack() in [cb for _, cb, _ in buttons(out)], section
    # Opening the hub again strips the buttons of the previous live screen.
    out = await sim.send(PLAYER, S.BTN_ME)
    assert any(isinstance(c, EditMessageReplyMarkup) for c in out)
    # Old menu buttons still work and refresh the keyboard.
    out = await sim.send(PLAYER, S.BTN_UNLOCKS)
    assert S.UNLOCKS_EMPTY in texts(out) and "منو ساده‌تر" not in texts(out)
    assert "👤 من" in texts(await sim.send(PLAYER, S.BTN_HELP))  # help explains the new menu


async def test_menu_tap_mid_quiz_asks_before_leaving(sim: Sim) -> None:
    from bot.keyboards.callbacks import FlowCb

    quiz_id, code = await make_owner_quiz(sim)
    await make_player(sim)
    await sim.send(PLAYER, f"/start q_{code}")
    await begin(sim, PLAYER, quiz_id)
    await sim.send(PLAYER, "تهران")  # answered 1 of 2
    out = await sim.send(PLAYER, S.BTN_ME)
    assert S.LEAVE_PLAY in texts(out) and "سهمیهٔ امروز" not in texts(out)
    # «ادامه»: the current question comes back and answering continues normally.
    out = await sim.press(PLAYER, FlowCb(action="stay").pack())
    assert "سؤال ۲ از ۲" in texts(out)
    await sim.send(PLAYER, S.BTN_ME)
    # «خروج»: the quiz is dropped and the requested screen opens.
    out = await sim.press(PLAYER, FlowCb(action="leave").pack())
    assert "سهمیهٔ امروز" in texts(out)
    assert "متوجه نشدم" in texts(await sim.send(PLAYER, "آبی"))  # no longer answering


async def test_menu_tap_mid_creation_confirms_only_with_unsaved_work(sim: Sim) -> None:
    from bot.keyboards.callbacks import CreateCb, FlowCb

    await make_player(sim)
    await sim.send(PLAYER, S.BTN_CREATE)
    assert S.LEAVE_CREATE not in texts(await sim.send(PLAYER, S.BTN_ME))  # nothing typed yet: just leave
    await sim.send(PLAYER, S.BTN_CREATE)
    await sim.press(PLAYER, CreateCb(action="notitle").pack())
    await default_rewards(sim)
    await sim.send(PLAYER, "پایتخت ایران کجاست؟")
    out = await sim.send(PLAYER, S.BTN_PLAY)
    assert S.LEAVE_CREATE in texts(out)
    out = await sim.press(PLAYER, FlowCb(action="stay").pack())
    assert "جواب درستِ" in texts(out)  # back at «send the answer of question 1»


async def test_profile_text_edit_has_cancel_and_returns_to_profile(sim: Sim) -> None:
    from bot.keyboards.callbacks import ProfileCb

    await make_player(sim)
    out = await sim.press(PLAYER, ProfileCb(action="name").pack())
    assert ProfileCb(action="back").pack() in [cb for _, cb, _ in buttons(out)]  # «❌ انصراف»
    out = await sim.press(PLAYER, ProfileCb(action="back").pack())
    assert "پروفایل تو" in texts(out)
    assert "متوجه نشدم" in texts(await sim.send(PLAYER, "یک متن معمولی برای تست"))  # edit ended
    # A real edit: confirmation + the refreshed profile in one message.
    await sim.press(PLAYER, ProfileCb(action="name").pack())
    out = texts(await sim.send(PLAYER, "سارا"))
    assert S.NAME_UPDATED in out and "سارا" in out and "پروفایل تو" in out
    assert "پیام تو برای دیگران" not in out  # the per-user message is gone (each quiz has its own)


async def test_create_multiple_choice_question(sim: Sim) -> None:
    from sqlalchemy import select

    from bot.db.models import Question
    from bot.keyboards.callbacks import CreateCb

    await make_player(sim)
    await sim.send(PLAYER, S.BTN_CREATE)
    await sim.press(PLAYER, CreateCb(action="notitle").pack())
    await default_rewards(sim)
    out = await sim.send(PLAYER, "غذای مورد علاقه‌ام چیه؟")
    assert CreateCb(action="mc").pack() in [cb for _, cb, _ in buttons(out)]
    out = await sim.press(PLAYER, CreateCb(action="mc").pack())
    assert "گزینهٔ ۱" in texts(out) and "یکی‌یکی" in texts(out)
    out = await sim.send(PLAYER, "کباب")  # options one by one, with a running count
    assert "۱ از حداکثر ۶" in texts(out)
    assert CreateCb(action="optdone").pack() not in [cb for _, cb, _ in buttons(out)]  # needs ≥2
    assert S.CREATE_CHOICES_DUP in texts(await sim.send(PLAYER, "کباب"))
    out = await sim.send(PLAYER, "قرمه‌سبزی")
    assert "۲ از حداکثر ۶" in texts(out) and "۴ گزینهٔ دیگر" in texts(out)
    await sim.send(PLAYER, "پیتزا")
    out = await sim.press(PLAYER, CreateCb(action="optdone").pack())
    labels = [t for t, cb, _ in buttons(out) if cb and cb.startswith("qc:correct")]
    assert labels == ["۱. کباب", "۲. قرمه‌سبزی", "۳. پیتزا"]  # the creator's order
    out = await sim.press(PLAYER, CreateCb(action="correct", value=1).pack())
    assert "سؤال ۱ ذخیره شد" in texts(out)
    await sim.press(PLAYER, CreateCb(action="finish").pack())
    async with sim.sm() as s:
        q = (await s.execute(select(Question))).scalar_one()
        assert q.choices == ["کباب", "قرمه‌سبزی", "پیتزا"] and q.answer == "قرمه‌سبزی"


async def test_answer_mixed_quiz_with_choice_buttons(sim: Sim) -> None:
    async with sim.sm() as s, s.begin():
        s.add(
            User(
                id=OWNER,
                username="the_owner",
                sex="female",
                bio="عاشق کتاب و کوه",
                onboarded_at=datetime.now(UTC),
            )
        )
        await s.flush()
        quiz = await quiz_repo.create_quiz(
            s, OWNER, [("رنگ محبوبم؟", "آبی", ["قرمز", "آبی", "سبز"]), ("پایتخت ایران؟", "تهران")], 2
        )
        qid, code = quiz.id, quiz.share_code
    await make_player(sim)
    await sim.send(PLAYER, f"/start q_{code}")
    out = await begin(sim, PLAYER, qid)
    picks = {t.split(". ", 1)[1]: cb for t, cb, _ in buttons(out) if cb and cb.startswith("pl:pick")}
    assert set(picks) == {"قرمز", "آبی", "سبز"}
    assert S.PICK_A_CHOICE in texts(await sim.send(PLAYER, "آبی"))  # typing doesn't answer a choice question
    out = await sim.press(PLAYER, picks["آبی"])
    assert "انتخاب تو: آبی" in texts(out) and "سؤال ۲ از ۲" in texts(out)
    assert S.NOT_FOUND in str(await sim.press(PLAYER, picks["قرمز"]))  # old buttons can't change the answer
    out = await sim.send(PLAYER, "تهران")
    assert "مرور جواب‌ها" in texts(out) and "☑️ آبی" in texts(out) and "☑️ تهران" in texts(out)
    # Back from the review to question 1: the current choice is shown and «بعدی» is available.
    out = await sim.press(PLAYER, PlayCb(action="qnav", quiz_id=0).pack())
    assert "انتخاب فعلی تو:</b> آبی" in texts(out)
    assert PlayCb(action="qnav", quiz_id=1).pack() in [cb for _, cb, _ in buttons(out)]
    # Can't jump past the first unanswered question (here: all answered, so only 0..1 are valid).
    assert S.NOT_FOUND in str(await sim.press(PLAYER, PlayCb(action="qnav", quiz_id=5).pack()))
    out = await sim.press(PLAYER, PlayCb(action="review").pack())
    out = await sim.press(PLAYER, PlayCb(action="submit").pack())
    assert "قبول شدی" in texts(out)


async def test_multiple_choice_never_reaches_the_ai_judge() -> None:
    from bot.db.models import Question
    from bot.handlers.play import score_answers

    class RecordingJudge:
        def __init__(self) -> None:
            self.seen: list[Any] = []

        async def judge(self, items: list[Any]) -> list[bool]:
            self.seen.extend(items)
            return [True for _ in items]

    mc = Question(text="رنگ؟", answer="آبی", choices=["قرمز", "آبی"])
    free = Question(text="شهر؟", answer="تهران", choices=None)
    j = RecordingJudge()
    assert await score_answers(j, [mc, mc], ["آبی", "قرمز"]) == [True, False]  # type: ignore[arg-type]
    assert j.seen == []  # all multiple choice: no AI call at all
    assert await score_answers(j, [mc, free], ["سبز", "tehran"]) == [False, True]  # type: ignore[arg-type]
    assert [i.question for i in j.seen] == ["شهر؟"]  # only the free-text question went to the AI


async def inline(sim: Sim, uid: int) -> list[TelegramMethod[Any]]:
    from aiogram.types import InlineQuery

    start = len(sim.rec.calls)
    sim._uid += 1
    q = InlineQuery(id=str(sim._uid), from_user=sim._tg_user(uid), query="", offset="")
    await sim.dp.feed_update(sim.bot, Update(update_id=sim._uid, inline_query=q))
    return sim.rec.calls[start:]


async def test_first_start_records_the_source_once(sim: Sim) -> None:
    quiz_id, code = await make_owner_quiz(sim)
    await sim.send(NEWBIE, "/start src_Insta-Meme1")
    await sim.send(NEWBIE, "/start src_other")  # later links don't overwrite the first source
    await sim.send(PLAYER + 1, f"/start qi_{code}")  # a card sent with inline mode
    await sim.send(PLAYER + 2, f"/start q_{code}")
    await sim.send(PLAYER + 3, "/start")
    async with sim.sm() as s:
        got = {uid: (await s.get(User, uid)).source for uid in (NEWBIE, PLAYER + 1, PLAYER + 2, PLAYER + 3)}  # type: ignore[union-attr]
        assert got == {
            NEWBIE: "src:insta-meme1",
            PLAYER + 1: "inline",
            PLAYER + 2: "quiz_link",
            PLAYER + 3: "direct",
        }
        inline_user = await s.get(User, PLAYER + 1)
        assert inline_user is not None and inline_user.referred_by == OWNER  # qi_ works like a quiz link
    _ = quiz_id


async def test_inline_mode_offers_quiz_cards(sim: Sim) -> None:
    from aiogram.methods import AnswerInlineQuery

    quiz_id, code = await make_owner_quiz(sim)
    calls = await inline(sim, OWNER)
    answer = next(c for c in calls if isinstance(c, AnswerInlineQuery))
    texts_ = [r.input_message_content.message_text for r in answer.results]  # type: ignore[union-attr]
    assert any(f"start=qi_{code}" in t and "عاشق کتاب و کوه" in t for t in texts_)
    assert any(f"start=ref_{OWNER}" in t for t in texts_)  # plus an invite card
    assert answer.is_personal
    # Someone who never used the bot: just an invite, and no user row is created.
    calls = await inline(sim, 777)
    answer = next(c for c in calls if isinstance(c, AnswerInlineQuery))
    assert [r.id for r in answer.results] == ["invite"] and answer.button is not None
    async with sim.sm() as s:
        assert await s.get(User, 777) is None
    _ = quiz_id


def test_source_and_payload_parsing() -> None:
    from bot.services.links import find_payload, source_for

    assert source_for("") == "direct" and source_for("q_abcd") == "quiz_link"
    assert source_for("qi_abcd") == "inline" and source_for("inline") == "inline"
    assert source_for("ref_12") == "invite" and source_for("src_TG_movies") == "src:tg_movies"
    assert source_for("src_" + "x" * 40) == "other" and source_for("hello") == "other"
    assert find_payload("https://t.me/gapquiz_bot?start=qi_AbC12") == "q_AbC12"


async def test_connected_owner_quiz_can_be_retaken_but_not_in_feed(sim: Sim) -> None:
    quiz_id, code = await make_owner_quiz(sim)
    async with sim.sm() as s, s.begin():
        other = await quiz_repo.create_quiz(s, OWNER, [("فصل محبوبم؟", "پاییز"), ("رنگ؟", "سبز")], 1)
        other_id, other_code = other.id, other.share_code
    await make_player(sim)
    await answer_quiz(sim, PLAYER, quiz_id, ["تهران", "آبی"])  # connected
    # Not in the random feed any more (neither quiz of this owner)…
    assert S.PLAY_NONE.split("\n")[0] in texts(await sim.send(PLAYER, S.BTN_PLAY))
    # …but the other quiz opens from its link with the note, and can be taken.
    out = texts(await sim.send(PLAYER, f"/start q_{other_code}"))
    assert "قبلاً با سازندهٔ" in out
    out = texts(await answer_quiz(sim, PLAYER, other_id, ["پاییز", "سبز"]))
    assert "قبول شدی" in out
    # Two passes with the same person: listed once.
    assert texts(await sim.send(PLAYER, S.BTN_UNLOCKS)).count("@the_owner") == 1
    _ = code


async def test_long_options_are_listed_in_full_and_shortened_on_buttons(sim: Sim) -> None:
    long_opt = "یک گزینهٔ خیلی خیلی طولانی که روی دکمه جا نمی‌شود و باید کامل در متن پیام بیاید"
    async with sim.sm() as s, s.begin():
        s.add(
            User(
                id=OWNER,
                username="the_owner",
                sex="female",
                bio="عاشق کتاب و کوه",
                onboarded_at=datetime.now(UTC),
            )
        )
        await s.flush()
        quiz = await quiz_repo.create_quiz(
            s, OWNER, [("کدام؟", long_opt, [long_opt, "کوتاه"]), ("شهر؟", "تهران")], 1
        )
        qid, code = quiz.id, quiz.share_code
    await make_player(sim)
    await sim.send(PLAYER, f"/start q_{code}")
    out = await begin(sim, PLAYER, qid)
    assert long_opt in texts(out)  # the whole option is readable in the message
    labels = [t for t, cb, _ in buttons(out) if cb and cb.startswith("pl:pick")]
    assert any(t.endswith("…") and len(t) <= 32 for t in labels)  # its button is shortened
    assert any(t.endswith("کوتاه") for t in labels)


async def test_answering_has_prev_but_no_skipping_ahead(sim: Sim) -> None:
    quiz_id, code = await make_owner_quiz(sim)
    await make_player(sim)
    await sim.send(PLAYER, f"/start q_{code}")
    out = await begin(sim, PLAYER, quiz_id)
    cbs = [cb for _, cb, _ in buttons(out)]
    assert PlayCb(action="qnav", quiz_id=1).pack() not in cbs  # no «next» on an unanswered question
    assert "▱" in texts(out)  # progress bar
    out = await sim.send(PLAYER, "شیراز")  # wrong on purpose
    assert "سؤال ۲ از ۲" in texts(out)
    assert PlayCb(action="qnav", quiz_id=0).pack() in [cb for _, cb, _ in buttons(out)]  # «previous»
    out = await sim.press(PLAYER, PlayCb(action="qnav", quiz_id=0).pack())
    assert "جواب فعلی تو:</b> شیراز" in texts(out)
    out = await sim.send(PLAYER, "تهران")  # change it → back to question 2 (still unanswered)
    assert "سؤال ۲ از ۲" in texts(out)
    out = await sim.send(PLAYER, "آبی")
    assert "☑️ تهران" in texts(out)  # review shows the changed answer
    assert "قبول شدی" in texts(await sim.press(PLAYER, PlayCb(action="submit").pack()))


async def test_editor_full_crud(sim: Sim) -> None:
    from sqlalchemy import select

    from bot.db.models import Question
    from bot.keyboards.callbacks import CreateCb, EdCb

    quiz_id, _ = await make_owner_quiz(sim)  # active, 2 free-text questions
    async with sim.sm() as s:
        q1, q2 = (await s.execute(select(Question).order_by(Question.position))).scalars().all()
    ed = lambda a, **kw: EdCb(action=a, quiz=quiz_id, **kw).pack()  # noqa: E731
    # Rename the quiz (in-place prompt, then the updated screen).
    await sim.press(OWNER, ed("title"))
    assert "بهترین کوییز" in texts(await sim.send(OWNER, "بهترین کوییز"))
    # Edit question text and answer.
    await sim.press(OWNER, ed("qtext", q=q1.id))
    assert "پایتخت کشور ما؟" in texts(await sim.send(OWNER, "پایتخت کشور ما؟"))
    await sim.press(OWNER, ed("qans", q=q1.id))
    assert "تهران بزرگ" in texts(await sim.send(OWNER, "تهران بزرگ"))
    # Convert question 2 to multiple choice: its answer becomes option 1; add two more; pick correct.
    out = await sim.press(OWNER, ed("tomc", q=q2.id))
    assert "۱ از حداکثر ۶" in texts(out) and "آبی" in texts(out)
    await sim.send(OWNER, "قرمز")
    await sim.send(OWNER, "سبز")
    await sim.press(OWNER, CreateCb(action="optdone").pack())
    out = await sim.press(OWNER, CreateCb(action="correct", value=0).pack())
    assert "چندگزینه‌ای" in texts(out)
    # Option CRUD: rename option 2, add one, make option 3 correct, delete option 1.
    await sim.press(OWNER, ed("otext", q=q2.id, o=1))
    await sim.send(OWNER, "قرمز آتشی")
    await sim.press(OWNER, ed("oadd", q=q2.id))
    await sim.send(OWNER, "زرد")
    await sim.press(OWNER, ed("ocorrect", q=q2.id, o=2))
    assert S.ED_CANT_DEL_CORRECT in str(await sim.press(OWNER, ed("odel", q=q2.id, o=2)))
    await sim.press(OWNER, ed("odel", q=q2.id, o=0))
    async with sim.sm() as s:
        q = await s.get(Question, q2.id)
        assert q is not None and q.choices == ["قرمز آتشی", "سبز", "زرد"] and q.answer == "سبز"
    # Reorder, add a question from the editor, delete one, back to free text.
    await sim.press(OWNER, ed("up", q=q2.id))
    await sim.press(OWNER, ed("addq"))
    await sim.send(OWNER, "فصل محبوبم؟")
    await sim.send(OWNER, "پاییز")
    out = await sim.press(OWNER, CreateCb(action="finish").pack())  # published quiz → back to the editor
    assert "بهترین کوییز" in texts(out) and "فصل محبوبم" in texts(out)
    await sim.press(OWNER, ed("qdelok", q=q1.id))
    await sim.press(OWNER, ed("totext", q=q2.id))
    async with sim.sm() as s:
        live = (
            (
                await s.execute(
                    select(Question).where(Question.deleted_at.is_(None)).order_by(Question.position)
                )
            )
            .scalars()
            .all()
        )
        assert [x.text for x in live] == ["رنگ مورد علاقه‌ام؟", "فصل محبوبم؟"] and live[0].choices is None
        assert (await s.get(Question, q1.id)).deleted_at is not None  # type: ignore[union-attr]  # soft
    # The pass mark follows the question count.
    await sim.press(OWNER, ed("setk", o=2))
    out = await sim.press(OWNER, ed("show"))
    assert "حد قبولی: ۲ از ۲" in texts(out)


async def send_media(sim: Sim, uid: int, **media: Any) -> list[TelegramMethod[Any]]:
    """A user message carrying a photo/document/… (Telegram objects passed as keyword arguments)."""
    start = len(sim.rec.calls)
    sim._uid += 1
    msg = Message(
        message_id=sim._uid,
        date=datetime.now(UTC),
        chat=Chat(id=uid, type="private"),
        from_user=sim._tg_user(uid),
        **media,
    )
    await sim.dp.feed_update(sim.bot, Update(update_id=sim._uid, message=msg))
    return sim.rec.calls[start:]


async def test_banner_and_prize_with_audit_trail(sim: Sim) -> None:
    from aiogram.methods import SendDocument, SendPhoto
    from aiogram.types import Document, PhotoSize
    from sqlalchemy import select

    from bot.db.models import QuizAsset
    from bot.keyboards.callbacks import EdCb

    quiz_id, code = await make_owner_quiz(sim)
    ed = lambda a, **kw: EdCb(action=a, quiz=quiz_id, **kw).pack()  # noqa: E731
    # Banner: must be a photo.
    await sim.press(OWNER, ed("aset", o=0))
    assert S.BANNER_NEED_PHOTO in texts(await sim.send(OWNER, "این عکس نیست"))
    photo = [PhotoSize(file_id="BANNER1", file_unique_id="u1", width=640, height=360, file_size=1234)]
    assert S.ASSET_SAVED in texts(await send_media(sim, OWNER, photo=photo))
    # Prizes: several items, any mix (a link, then a file).
    await sim.press(OWNER, ed("aset", o=1))
    await sim.send(OWNER, "https://example.com/gift")
    await sim.press(OWNER, ed("aset", o=1))
    doc = Document(file_id="PRIZEDOC", file_unique_id="u2", file_name="gift.pdf", mime_type="application/pdf")
    assert S.ASSET_SAVED in texts(await send_media(sim, OWNER, document=doc, caption="مبارکه!"))

    # The card is a photo listing the rewards, and every prize item is delivered on a pass.
    await make_player(sim)
    out = await sim.send(PLAYER, f"/start q_{code}")
    card = next(c for c in out if isinstance(c, SendPhoto))
    # The card says what kind of prizes there are, before starting.
    assert card.photo == "BANNER1"
    assert "آیدی تلگرام سازنده + جایزه از سازنده: 🔗 لینک، 📄 فایل" in (card.caption or "")
    out = await answer_quiz(sim, PLAYER, quiz_id, ["تهران", "آبی"])
    assert S.PRIZE_INTRO in texts(out) and "https://example.com/gift" in texts(out)
    sent = next(c for c in out if isinstance(c, SendDocument))
    assert sent.document == "PRIZEDOC" and int(sent.chat_id) == PLAYER

    # Owner removes the link: nothing is deleted, every item stays with its tag.
    async with sim.sm() as s:
        link_id = (await s.execute(select(QuizAsset.id).where(QuizAsset.media == "text"))).scalar_one()
    await sim.press(OWNER, ed("adel", o=1, q=link_id))
    async with sim.sm() as s:
        rows = (await s.execute(select(QuizAsset).order_by(QuizAsset.id))).scalars().all()
        assert [(r.kind, r.media, r.deleted_by) for r in rows] == [
            ("banner", "photo", None),
            ("prize", "text", "owner"),
            ("prize", "document", None),
        ]
    out = await sim.press(OWNER, ed("asset", o=1))
    assert "gift.pdf" in texts(out) and "example.com" not in texts(out)


async def test_anonymous_quiz_with_prizes_and_capacity(sim: Sim) -> None:
    from aiogram.methods import SendDocument
    from aiogram.types import Document
    from sqlalchemy import select

    from bot.db.models import Attempt, Quiz
    from bot.keyboards.callbacks import CreateCb, EdCb

    await make_player(sim, OWNER)
    await sim.send(OWNER, S.BTN_CREATE)
    await sim.press(OWNER, CreateCb(action="notitle").pack())
    await sim.send(OWNER, "فقط برای سینمایی‌ها 🎬")  # the card's message
    out = await sim.press(OWNER, CreateCb(action="contact", value=0).pack())  # anonymous
    assert "ناشناس" in texts(out)
    assert CreateCb(action="prizedone").pack() not in [cb for _, cb, _ in buttons(out)]  # a prize is required
    out = await sim.press(OWNER, CreateCb(action="prizedone").pack())  # forged: still refused
    assert S.NEED_REWARD in [getattr(c, "text", None) for c in out]
    await sim.send(OWNER, "کد تخفیف: GAP50")  # a piece of text
    doc = Document(file_id="GIFT", file_unique_id="g1", file_name="gift.pdf")
    out = await send_media(sim, OWNER, document=doc)
    assert "۲ از حداکثر" in texts(out)
    out = await sim.press(OWNER, CreateCb(action="prizedone").pack())
    assert "ظرفیت" in texts(out)
    out = await sim.send(OWNER, "۱")  # capacity typed in Persian digits
    assert S.CREATE_ASK_VISIBILITY in texts(out)
    out = await sim.press(OWNER, CreateCb(action="vis", value=1).pack())
    assert "سؤال ۱" in texts(out)
    await sim.send(OWNER, "پایتخت ایران کجاست؟")
    await sim.send(OWNER, "تهران")
    await sim.press(OWNER, CreateCb(action="finish").pack())
    async with sim.sm() as s:
        quiz = (await s.execute(select(Quiz))).scalar_one()
        assert quiz.share_contact is False and quiz.pass_limit == 1
        quiz_id = quiz.id
    await sim.press(OWNER, EdCb(action="publish", quiz=quiz_id).pack())
    async with sim.sm() as s:
        quiz = await s.get(Quiz, quiz_id)
        assert quiz is not None and quiz.status == "active"
        code = quiz.share_code

    # The card says it's anonymous and has one place; passing gives only the prizes, no IDs swapped.
    await make_player(sim)
    out = await sim.send(PLAYER, f"/start q_{code}")
    assert "ناشناس" in texts(out) and "فقط ۱ قبولی دیگر" in texts(out)
    assert "جایزه از سازنده: 📝 متن، 📄 فایل" in texts(out)
    out = await answer_quiz(sim, PLAYER, quiz_id, ["تهران"])
    to_player = texts(sent_to(out, PLAYER))
    assert S.PASS_NO_CONTACT in to_player and "GAP50" in to_player and "the_owner" not in to_player
    assert any(isinstance(c, SendDocument) and c.document == "GIFT" for c in out)
    to_owner = texts(sent_to(out, OWNER))
    assert "ناشناس" in to_owner and f"user{PLAYER}" not in to_owner
    assert "به ۱ قبولی رسید و متوقف شد" in to_owner  # pass limit reached → paused
    async with sim.sm() as s:
        a = (await s.execute(select(Attempt))).scalar_one()
        assert a.passed and a.contact_shared is False and a.show_identity is False
        assert a.question_texts == ["پایتخت ایران کجاست؟"]
        quiz = await s.get(Quiz, quiz_id)
        assert quiz is not None and quiz.status == "paused" and quiz.round_passes == 1
    # Not a connection: nobody appears in «آشنایی‌ها».
    from bot.repo import attempts as attempt_repo

    async with sim.sm() as s:
        assert await attempt_repo.unlocked_by(s, PLAYER) == []

    # Full: a new person can't open it any more.
    await make_player(sim, NEWBIE)
    out = await sim.send(NEWBIE, f"/start q_{code}")
    assert S.SHARED_REASONS["full"] in texts(out)

    # Turning it on again asks the new round's limit; unlimited this time, counting from zero.
    out = await sim.press(OWNER, EdCb(action="resume", quiz=quiz_id).pack())
    assert S.ED_RESUME_ASK in texts(out)
    await sim.press(OWNER, EdCb(action="rsm", quiz=quiz_id, o=0).pack())
    async with sim.sm() as s:
        quiz = await s.get(Quiz, quiz_id)
        assert quiz is not None and (quiz.status, quiz.round_passes, quiz.pass_limit) == ("active", 0, None)
    out = await sim.send(NEWBIE, f"/start q_{code}")
    assert S.SHARED_REASONS["full"] not in texts(out) and start_cb(quiz_id) in [
        cb for _, cb, _ in buttons(out)
    ]
    # Turning the ID back on from the editor.
    await sim.press(OWNER, EdCb(action="contact", quiz=quiz_id).pack())
    async with sim.sm() as s:
        quiz = await s.get(Quiz, quiz_id)
        assert quiz is not None and quiz.share_contact is True


async def test_anonymous_needs_a_prize_in_the_editor(sim: Sim) -> None:
    from bot.keyboards.callbacks import EdCb

    quiz_id, _ = await make_owner_quiz(sim)
    out = await sim.press(OWNER, EdCb(action="contact", quiz=quiz_id).pack())
    assert S.NEED_PRIZE_FOR_HIDDEN in [getattr(c, "text", None) for c in out]
    await sim.press(OWNER, EdCb(action="aset", quiz=quiz_id, o=1).pack())
    await sim.send(OWNER, "یک متن جایزه")
    await sim.press(OWNER, EdCb(action="contact", quiz=quiz_id).pack())  # now allowed
    out = await sim.press(OWNER, EdCb(action="asset", quiz=quiz_id, o=1).pack())
    from sqlalchemy import select

    from bot.db.models import QuizAsset

    async with sim.sm() as s:
        pid = (await s.execute(select(QuizAsset.id))).scalar_one()
    out = await sim.press(OWNER, EdCb(action="adel", quiz=quiz_id, o=1, q=pid).pack())
    assert S.CANT_REMOVE_LAST_REWARD in [getattr(c, "text", None) for c in out]


async def test_profile_can_change_sex(sim: Sim) -> None:
    from bot.keyboards.callbacks import ProfileCb

    await make_player(sim)  # male
    out = await sim.press(PLAYER, ProfileCb(action="sex").pack())
    assert "✅ " + S.BTN_MALE in [t for t, _, _ in buttons(out)]
    out = await sim.press(PLAYER, ProfileCb(action="setsex", value="female").pack())
    assert "پروفایل تو" in texts(out)
    await sim.press(PLAYER, ProfileCb(action="setsex", value="robot").pack())  # forged value ignored
    async with sim.sm() as s:
        u = await s.get(User, PLAYER)
        assert u is not None and u.sex == "female"


async def test_descriptive_answer_step_explains_ai_checking(sim: Sim) -> None:
    from bot.keyboards.callbacks import CreateCb

    await make_player(sim)
    await sim.send(PLAYER, S.BTN_CREATE)
    await sim.press(PLAYER, CreateCb(action="notitle").pack())
    await default_rewards(sim)
    out = texts(await sim.send(PLAYER, "غذای مورد علاقه‌ام چیه؟"))
    assert "هوش مصنوعی" in out and "مثال" in out and "قیمه هم قبول است" in out


async def test_pass_gives_message_buttons_to_both_sides(sim: Sim) -> None:
    quiz_id, code = await make_owner_quiz(sim)
    await make_player(sim)
    await sim.send(PLAYER, f"/start q_{code}")
    calls = await answer_quiz(sim, PLAYER, quiz_id, ["تهران", "آبی"])
    to_player = [url for _, _, url in buttons(sent_to(calls, PLAYER)) if url]
    to_owner = [url for _, _, url in buttons(sent_to(calls, OWNER)) if url]
    assert "https://t.me/the_owner" in to_player  # «💬 پیام دادن» opens the owner's chat
    assert f"https://t.me/user{PLAYER}" in to_owner  # and the owner can message the player


async def test_name_step_offers_telegram_name(sim: Sim) -> None:
    await sim.send(NEWBIE, "/start")
    await sim.press(NEWBIE, OnboardCb(action="sex", value="male").pack())
    out = await sim.press(NEWBIE, OnboardCb(action="prov", value="skip").pack())
    assert S.BTN_USE_TG_NAME.format(name=f"user{NEWBIE}") in [t for t, _, _ in buttons(out)]
    out = await sim.press(NEWBIE, OnboardCb(action="name", value="tg").pack())
    assert S.ONBOARD_DONE in texts(out)  # the name was the last step
    async with sim.sm() as s:
        u = await s.get(User, NEWBIE)
        assert u is not None and u.display_name == f"user{NEWBIE}"


async def test_create_can_fix_typos_in_question_answer_and_options(sim: Sim) -> None:
    from bot.db.models import Question
    from bot.keyboards.callbacks import CreateCb

    await make_player(sim)
    await sim.send(PLAYER, S.BTN_CREATE)
    await sim.press(PLAYER, CreateCb(action="notitle").pack())
    await default_rewards(sim)
    out = await sim.send(PLAYER, "غذای مورد علاقه‌ام چیهه؟")
    assert S.BTN_FIX_Q in [t for t, _, _ in buttons(out)]
    # fix the question text, then carry on at the answer step
    out = await sim.press(PLAYER, CreateCb(action="fixq").pack())
    assert "چیهه" in texts(out)
    out = await sim.send(PLAYER, "غذای مورد علاقه‌ام چیه؟")
    assert "جواب درستِ" in texts(out)
    out = await sim.send(PLAYER, "قورمه")
    assert S.BTN_FIX_LAST.format(n="۱") in [t for t, _, _ in buttons(out)]
    # reopen the saved question: keep the text, fix the answer → updated in place
    out = await sim.press(PLAYER, CreateCb(action="fixlast").pack())
    assert "قورمه" in texts(out) and S.BTN_KEEP_ANSWER in [t for t, _, _ in buttons(out)]
    await sim.send(PLAYER, "قرمه‌سبزی")
    # second question, multiple choice, with a wrong option fixed
    await sim.send(PLAYER, "فصل محبوبم؟")
    await sim.press(PLAYER, CreateCb(action="mc").pack())
    await sim.send(PLAYER, "پاییز")
    await sim.send(PLAYER, "زمستونن")
    out = await sim.press(PLAYER, CreateCb(action="optundo").pack())
    assert "زمستونن" in texts(out)
    await sim.send(PLAYER, "زمستان")
    await sim.press(PLAYER, CreateCb(action="optdone").pack())
    out = await sim.press(PLAYER, CreateCb(action="fixq").pack())  # from the correct-option step
    out = await sim.press(PLAYER, CreateCb(action="keepq").pack())
    assert S.CREATE_ASK_CORRECT in texts(out)
    await sim.press(PLAYER, CreateCb(action="correct", value=0).pack())
    # reopen the MC question and pick another correct option
    await sim.press(PLAYER, CreateCb(action="fixlast").pack())
    await sim.press(PLAYER, CreateCb(action="correct", value=1).pack())
    async with sim.sm() as s:
        from sqlalchemy import select

        qs = list((await s.execute(select(Question).order_by(Question.id))).scalars())
        assert [(q.text, q.answer, q.choices) for q in qs] == [
            ("غذای مورد علاقه‌ام چیه؟", "قرمه‌سبزی", None),
            ("فصل محبوبم؟", "زمستان", ["پاییز", "زمستان"]),
        ]
        assert all(q.deleted_at is None for q in qs)


async def test_each_quiz_has_its_own_optional_message(sim: Sim) -> None:
    from sqlalchemy import select

    from bot.db.models import Quiz
    from bot.keyboards.callbacks import CreateCb, EdCb

    await make_player(sim, OWNER)
    await sim.send(OWNER, S.BTN_CREATE)
    await sim.press(OWNER, CreateCb(action="notitle").pack())
    assert "لینک" in texts(await sim.send(OWNER, "ببین https://x.com"))  # no links in the message
    out = await sim.send(OWNER, "فقط فیلم‌بازها؛ سؤال‌ها دربارهٔ نولان است")
    assert "آیدی تلگرامت" in texts(out)  # → reward step
    async with sim.sm() as s:
        quiz = (await s.execute(select(Quiz))).scalar_one()
        assert quiz.message == "فقط فیلم‌بازها؛ سؤال‌ها دربارهٔ نولان است"
        quiz_id = quiz.id
    # Editor: change it, then remove it.
    await sim.press(OWNER, EdCb(action="msg", quiz=quiz_id).pack())
    out = await sim.send(OWNER, "کوییز دوم من")
    assert "کوییز دوم من" in texts(out)
    await sim.press(OWNER, EdCb(action="msgdel", quiz=quiz_id).pack())
    async with sim.sm() as s:
        quiz = await s.get(Quiz, quiz_id)
        assert quiz is not None and quiz.message is None


async def test_voice_and_round_video_prizes(sim: Sim) -> None:
    from aiogram.methods import SendVideoNote, SendVoice
    from aiogram.types import VideoNote, Voice

    from bot.keyboards.callbacks import EdCb

    quiz_id, code = await make_owner_quiz(sim)
    await sim.press(OWNER, EdCb(action="aset", quiz=quiz_id, o=1).pack())
    await send_media(sim, OWNER, voice=Voice(file_id="VOICE1", file_unique_id="v1", duration=3))
    await sim.press(OWNER, EdCb(action="aset", quiz=quiz_id, o=1).pack())
    await send_media(
        sim, OWNER, video_note=VideoNote(file_id="ROUND1", file_unique_id="r1", length=240, duration=5)
    )
    out = await sim.press(OWNER, EdCb(action="asset", quiz=quiz_id, o=1).pack())
    assert "ویس" in texts(out) and "ویدیو پیام" in texts(out)
    await make_player(sim)
    await sim.send(PLAYER, f"/start q_{code}")
    out = await answer_quiz(sim, PLAYER, quiz_id, ["تهران", "آبی"])
    assert any(isinstance(c, SendVoice) and c.voice == "VOICE1" for c in out)
    assert any(isinstance(c, SendVideoNote) and c.video_note == "ROUND1" for c in out)


async def test_deleted_account_starts_fully_fresh(sim: Sim) -> None:
    """After deleting the account and signing up again nothing from before shows up — although
    every row is still in the DB (soft deletion, audit)."""
    from sqlalchemy import func, select

    from bot.db.models import Attempt, Bookmark, Quiz, Skip
    from bot.keyboards.callbacks import ProfileCb

    quiz_a, code_a = await make_owner_quiz(sim)
    await make_player(sim, NEWBIE)
    async with sim.sm() as s, s.begin():
        quiz_b = (await quiz_repo.create_quiz(s, NEWBIE, [("رنگ آسمان؟", "آبی")], 1)).id
    await make_player(sim)
    # Use the account: all tries on quiz A used up, quiz B skipped and saved, an own quiz, a name.
    for _ in range(2):
        await sim.send(PLAYER, f"/start q_{code_a}")
        await answer_quiz(sim, PLAYER, quiz_a, ["شیراز", "قرمز"])
    assert "همهٔ فرصت‌هایت" in texts(await sim.send(PLAYER, f"/start q_{code_a}"))
    async with sim.sm() as s, s.begin():
        s.add(Skip(user_id=PLAYER, quiz_id=quiz_b))
        s.add(Bookmark(user_id=PLAYER, quiz_id=quiz_b))
        await quiz_repo.create_quiz(s, PLAYER, [("غذای محبوبم؟", "قرمه‌سبزی")], 1)
    await sim.press(PLAYER, ProfileCb(action="name").pack())
    await sim.send(PLAYER, "علی")

    # Delete, then sign up again: every step is asked from scratch.
    await sim.press(PLAYER, ProfileCb(action="delok").pack())
    assert "جنسیتت" in texts(await sim.send(PLAYER, "/start"))
    await sim.press(PLAYER, OnboardCb(action="sex", value="female").pack())
    await sim.press(PLAYER, OnboardCb(action="prov", value="skip").pack())
    assert S.ONBOARD_DONE in texts(await sim.press(PLAYER, OnboardCb(action="name", value="skip").pack()))

    # Nothing from before: lists empty, profile fresh, old tries/skips don't count.
    assert S.MINE_EMPTY in texts(await sim.send(PLAYER, S.BTN_MINE))
    assert S.UNLOCKS_EMPTY in texts(await sim.send(PLAYER, S.BTN_UNLOCKS))
    assert S.BOOKMARKS_EMPTY in texts(await sim.send(PLAYER, S.BTN_BOOKMARKS))
    assert S.HISTORY_EMPTY in texts(await sim.send(PLAYER, S.BTN_HISTORY))
    profile = texts(await sim.send(PLAYER, S.BTN_PROFILE))
    assert "علی" not in profile and S.NO_NAME in profile and "👩" in profile
    out = await sim.send(PLAYER, f"/start q_{code_a}")
    assert "۰ از ۲ استفاده شده" in texts(out) and start_cb(quiz_a) in [cb for _, cb, _ in buttons(out)]
    dealt = set()
    for _ in range(2):  # both quizzes come up in the feed again (old attempts and skip forgotten)
        out = await sim.send(PLAYER, S.BTN_PLAY)
        dealt |= {q for q in (quiz_a, quiz_b) if start_cb(q) in [cb for _, cb, _ in buttons(out)]}
        await sim.press(PLAYER, PlayCb(action="skip", quiz_id=next(iter(dealt))).pack())
    assert dealt == {quiz_a, quiz_b}
    # A fresh try works (attempt numbers stay unique in the DB).
    out = await answer_quiz(sim, PLAYER, quiz_a, ["تهران", "آبی"])
    assert "قبول شدی" in texts(out)

    # …while everything is still in the DB, the old profile included.
    async with sim.sm() as s:
        assert (await s.execute(select(func.count()).select_from(Attempt))).scalar_one() == 3
        assert (
            await s.execute(select(func.count()).select_from(Quiz).where(Quiz.owner_id == PLAYER))
        ).scalar_one() == 1
        u = await s.get(User, PLAYER)
        assert u is not None and u.past_profiles and u.past_profiles[-1]["display_name"] == "علی"
        assert u.past_profiles[-1]["sex"] == "male"


async def test_creator_insights_hide_takers_unless_they_choose(sim: Sim) -> None:
    from bot.keyboards.callbacks import EdCb

    quiz_id, code = await make_owner_quiz(sim)
    await make_player(sim)  # stays anonymous, fails
    await sim.send(PLAYER, f"/start q_{code}")
    await answer_quiz(sim, PLAYER, quiz_id, ["تهران", "قرمز"])
    await make_player(sim, NEWBIE)  # shows themself, passes
    await sim.send(NEWBIE, f"/start q_{code}")
    await answer_quiz(sim, NEWBIE, quiz_id, ["تهران", "آبی"], reveal=True)

    out = texts(await sim.press(OWNER, EdCb(action="ins", quiz=quiz_id).pack()))
    assert "افراد: ۲" in out and "تلاش‌ها: ۲" in out and "قبولی‌ها: ۱ (۵۰٪)" in out
    assert "— ۱۰۰٪" in out and "— ۵۰٪" in out  # per question: Q1 all right, Q2 half
    assert f"user{NEWBIE}" in out and f"user{PLAYER}" not in out and "ناشناس ۱" in out

    async with sim.sm() as s:
        from sqlalchemy import select

        from bot.db.models import Attempt

        anon = (await s.execute(select(Attempt).where(Attempt.user_id == PLAYER))).scalar_one()
    out = texts(await sim.press(OWNER, EdCb(action="insa", quiz=quiz_id, q=anon.id).pack()))
    assert "قرمز" in out and "ناشناس ۱" in out and f"user{PLAYER}" not in out

    # Someone else can't open the insights (ownership is checked).
    out = texts(await sim.press(PLAYER, EdCb(action="ins", quiz=quiz_id).pack()))
    assert "قرمز" not in out and "افراد" not in out


async def test_lowering_the_pass_limit_pauses_and_resume_asks_a_new_one(sim: Sim) -> None:
    from bot.db.models import Quiz
    from bot.keyboards.callbacks import EdCb

    quiz_id, code = await make_owner_quiz(sim)
    await make_player(sim)
    await sim.send(PLAYER, f"/start q_{code}")
    await answer_quiz(sim, PLAYER, quiz_id, ["تهران", "آبی"])  # one pass this round

    out = await sim.press(OWNER, EdCb(action="setcap", quiz=quiz_id, o=1).pack())
    assert S.ED_LIMIT_REACHED_NOW in [getattr(c, "text", None) for c in out]
    async with sim.sm() as s:
        quiz = await s.get(Quiz, quiz_id)
        assert quiz is not None and quiz.status == "paused"

    await sim.press(OWNER, EdCb(action="resume", quiz=quiz_id).pack())
    out = await sim.send(OWNER, "۵")  # a typed limit for the new round
    assert S.ED_RESUMED in texts(out)
    async with sim.sm() as s:
        quiz = await s.get(Quiz, quiz_id)
        assert quiz is not None and (quiz.status, quiz.round_passes, quiz.pass_limit) == ("active", 0, 5)


async def test_private_quiz_only_opens_through_its_link(sim: Sim) -> None:
    from bot.db.models import Quiz
    from bot.keyboards.callbacks import EdCb

    quiz_id, code = await make_owner_quiz(sim)
    out = await sim.press(OWNER, EdCb(action="vis", quiz=quiz_id).pack())
    assert S.ED_VIS_PRIVATE in [getattr(c, "text", None) for c in out]
    async with sim.sm() as s:
        quiz = await s.get(Quiz, quiz_id)
        assert quiz is not None and quiz.is_public is False

    await make_player(sim)
    out = await sim.send(PLAYER, S.BTN_PLAY)  # the random feed never deals it
    assert start_cb(quiz_id) not in [cb for _, cb, _ in buttons(out)]
    out = await sim.send(PLAYER, f"/start q_{code}")  # the link still works
    assert start_cb(quiz_id) in [cb for _, cb, _ in buttons(out)]

    await sim.press(OWNER, EdCb(action="vis", quiz=quiz_id).pack())  # public again
    await make_player(sim, NEWBIE)
    out = await sim.send(NEWBIE, S.BTN_PLAY)
    assert start_cb(quiz_id) in [cb for _, cb, _ in buttons(out)]


async def test_admin_limit_override_applies_to_that_user_only(sim: Sim) -> None:
    from bot.db.models import User as U

    quiz_id, code = await make_owner_quiz(sim)
    await make_player(sim)
    await make_player(sim, NEWBIE)
    async with sim.sm() as s, s.begin():
        player = await s.get(U, PLAYER)
        assert player is not None
        player.limit_overrides = {"daily_attempts": 0, "max_active_quizzes": 7}

    out = await sim.send(PLAYER, f"/start q_{code}")
    out = await sim.press(PLAYER, start_cb(quiz_id))
    assert "سهمیهٔ امروزت (۰ کوییز)" in texts(out)  # their own quota
    await sim.send(NEWBIE, f"/start q_{code}")
    out = await sim.press(NEWBIE, start_cb(quiz_id))
    assert S.BTN_SHOW_ME in [t for t, _, _ in buttons(out)]  # everyone else: the global quota
    from bot.repo.settings import RuntimeSettings

    rs = RuntimeSettings(sim.sm, "model")
    async with sim.sm() as s:
        player = await s.get(U, PLAYER)
        assert await rs.user_int(player, "max_active_quizzes") == 7
        assert await rs.user_int(player, "max_questions") == await rs.get_int("max_questions")


async def test_quiz_ids_are_random_and_not_sequential(sim: Sim) -> None:
    from bot.db.models import QUIZ_ID_MAX, QUIZ_ID_MIN

    async with sim.sm() as s, s.begin():
        s.add(User(id=OWNER, first_name="O", sex="female", onboarded_at=datetime.now(UTC)))
        await s.flush()
        ids = [(await quiz_repo.create_quiz(s, OWNER, [(f"سؤال {i}؟", "جواب")], 1)).id for i in range(8)]
    assert all(QUIZ_ID_MIN <= i <= QUIZ_ID_MAX for i in ids)  # at least 4 digits
    assert len(set(ids)) == 8
    assert ids != sorted(ids) or ids != list(range(ids[0], ids[0] + 8))  # not a running sequence


def test_quiz_id_range_grows_before_it_fills_up() -> None:
    from bot.repo.quizzes import quiz_id_ceiling

    assert quiz_id_ceiling(0) == 999_999  # 4–6 digits while there are few quizzes
    assert quiz_id_ceiling(99_000) == 999_999
    assert quiz_id_ceiling(100_000) == 9_999_999  # one more digit before 10% full
    assert quiz_id_ceiling(50_000_000) == 999_999_999
    for n in (0, 10**5, 10**7, 10**9):
        assert quiz_id_ceiling(n) - 1_000 >= (n + 1) * 10  # always ≥10x room
        assert quiz_id_ceiling(n) < 2**63  # fits BIGINT
