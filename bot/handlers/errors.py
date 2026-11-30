import logging

from aiogram import Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import ErrorEvent

from bot import strings_fa as S
from bot.services.alerts import Alerter

log = logging.getLogger(__name__)
router = Router(name="errors")


@router.errors()
async def on_error(event: ErrorEvent, alerter: Alerter) -> bool:
    update = event.update
    log.error("unhandled error in update %s", update.update_id, exc_info=event.exception)
    await alerter.alert(
        f"خطای داخلی: {type(event.exception).__name__} (update {update.update_id})",
        key=f"error:{type(event.exception).__name__}",
        every_seconds=300,
    )
    try:
        if update.callback_query:
            await update.callback_query.answer(S.GENERIC_ERROR, show_alert=True)
        elif update.message:
            await update.message.answer(S.GENERIC_ERROR)
    except TelegramAPIError:
        pass
    return True
