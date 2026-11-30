from aiogram import Router

from bot.handlers.admin import broadcast, chats, moderation, panel


def admin_routers() -> list[Router]:
    return [panel.router, chats.router, broadcast.router, moderation.router]
