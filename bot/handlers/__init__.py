from aiogram import Router

from bot.handlers import inline, menu, onboarding, peer, play, profile, quiz_create, quiz_mine, start


def all_routers() -> list[Router]:
    """Order matters: commands and menu buttons first (so they win over in-progress flows),
    then state-based flows, then the catch-all fallback."""
    return [
        inline.router,
        start.router,
        menu.router,
        profile.router,
        onboarding.router,
        quiz_create.router,
        quiz_mine.router,
        play.router,
        peer.router,
        menu.fallback_router,
    ]
