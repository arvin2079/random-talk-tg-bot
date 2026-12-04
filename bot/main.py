import asyncio
import contextlib
import logging
import time
from pathlib import Path

import httpx
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramUnauthorizedError
from aiogram.fsm.storage.base import DefaultKeyBuilder
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.types import BotCommand, BotCommandScopeDefault
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from bot.config import Config
from bot.db.session import make_engine, make_sessionmaker
from bot.handlers import all_routers
from bot.handlers.errors import router as errors_router
from bot.logging_setup import setup_logging
from bot.middlewares.core import (
    DbSessionMiddleware,
    PrivateOnlyMiddleware,
    ThrottlingMiddleware,
    UserMiddleware,
)
from bot.middlewares.gates import ForceJoinMiddleware, OnboardingGateMiddleware
from bot.repo.settings import RuntimeSettings
from bot.services.alerts import Alerter
from bot.services.judge import Judge
from bot.services.limits import Clock, Limits
from bot.services.membership import MembershipService

log = logging.getLogger("bot")


async def _heartbeat(path: str) -> None:
    p = Path(path)
    while True:
        await asyncio.to_thread(p.write_text, str(int(time.time())))
        await asyncio.sleep(30)


async def _periodic_rights_check(membership: MembershipService) -> None:
    while True:
        await asyncio.sleep(1800)
        try:
            await membership.check_bot_rights()
        except Exception:
            log.exception("bot rights check failed")


def build_dispatcher(
    dp: Dispatcher,
    *,
    redis: Redis,
    sm: async_sessionmaker[AsyncSession],
    rs: RuntimeSettings,
    clock: Clock,
    limits: Limits,
    alerter: Alerter,
    membership: MembershipService,
    judge: Judge,
    config: Config | None = None,
) -> Dispatcher:
    """Wire services, middlewares and routers. Shared by production and the end-to-end tests."""
    dp.workflow_data.update(
        config=config,
        redis=redis,
        sessionmaker=sm,
        rs=rs,
        clock=clock,
        limits=limits,
        alerter=alerter,
        membership=membership,
        judge=judge,
    )
    for observer in (dp.message, dp.callback_query):
        observer.outer_middleware(PrivateOnlyMiddleware())
        observer.outer_middleware(ThrottlingMiddleware(redis))
        observer.outer_middleware(DbSessionMiddleware(sm))
        observer.outer_middleware(UserMiddleware(redis))
        observer.outer_middleware(ForceJoinMiddleware(membership))
        observer.outer_middleware(OnboardingGateMiddleware())
    # Inline queries come from any chat and from people who may never have started the bot:
    # only a DB session (no user row is created, no join gate).
    dp.inline_query.outer_middleware(DbSessionMiddleware(sm))
    dp.include_router(errors_router)
    dp.include_routers(*all_routers())
    return dp


async def main() -> None:
    config = Config()
    setup_logging(config.log_level, config.secrets())

    redis = Redis.from_url(config.redis_url.get_secret_value(), decode_responses=True)
    await redis.ping()
    engine = make_engine(config.database_url.get_secret_value())
    sm = make_sessionmaker(engine)

    bot = Bot(config.bot_token.get_secret_value(), default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    storage = RedisStorage(
        redis, key_builder=DefaultKeyBuilder(prefix="fsm"), state_ttl=86400, data_ttl=86400
    )
    dp = Dispatcher(storage=storage)

    clock = Clock(config.timezone)
    limits = Limits(redis, clock)
    rs = RuntimeSettings(sm, config.openrouter_model)
    alerter = Alerter(bot, redis, config.admin_alert_chat_id)
    membership = MembershipService(bot, redis, sm, alerter)
    http = httpx.AsyncClient(headers={"User-Agent": "singim-bot/1.0"})

    async def _cap() -> int:
        return await rs.get_int("ai_daily_cap")

    async def _model() -> str:
        return await rs.get_str("ai_model")

    judge = Judge(
        client=http,
        api_key=config.openrouter_api_key.get_secret_value(),
        base_url=config.openrouter_base_url,
        redis=redis,
        get_model=_model,
        get_daily_cap=_cap,
        day_key=clock.day_key,
    )

    build_dispatcher(
        dp,
        redis=redis,
        sm=sm,
        rs=rs,
        clock=clock,
        limits=limits,
        alerter=alerter,
        membership=membership,
        judge=judge,
        config=config,
    )

    background: list[asyncio.Task[None]] = []
    try:
        try:
            me = await bot.me()
        except TelegramUnauthorizedError:
            log.critical("BOT_TOKEN is invalid (Telegram returned Unauthorized)")
            raise SystemExit(1) from None
        log.info("starting bot @%s", me.username)
        await bot.set_my_commands(
            [
                BotCommand(command="start", description="🏠 منوی اصلی"),
                BotCommand(command="help", description="🤔 سین جیم چطوریه؟"),
                BotCommand(command="cancel", description="❌ بی‌خیال کار فعلی"),
            ],
            scope=BotCommandScopeDefault(),
        )
        background = [
            asyncio.create_task(_heartbeat(config.heartbeat_file)),
            asyncio.create_task(_periodic_rights_check(membership)),
        ]
        await bot.delete_webhook(drop_pending_updates=False)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types(), handle_signals=True)
    finally:
        for t in background:
            t.cancel()
        for t in background:
            with contextlib.suppress(asyncio.CancelledError):
                await t
        await http.aclose()
        await bot.session.close()
        await storage.close()
        await redis.aclose()
        await engine.dispose()
        log.info("bot stopped")


if __name__ == "__main__":
    asyncio.run(main())
