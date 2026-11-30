"""Typed callback data. Everything parsed from here is UNTRUSTED: handlers re-check ownership server-side."""

from aiogram.filters.callback_data import CallbackData

JOIN_CHECK = "join_check"


class OnboardCb(CallbackData, prefix="ob"):
    action: str  # sex | pref | consent
    value: str = ""


class CreateCb(CallbackData, prefix="qc"):
    action: str  # finish | cancel | k | publish
    value: int = 0


class MyQuizCb(CallbackData, prefix="mq"):
    action: str  # list | view | pause | resume | del | delok | k | setk | edit | ans
    quiz_id: int = 0
    extra: int = 0


class PlayCb(CallbackData, prefix="pl"):
    action: str  # next | start | skip | cancel | retry | save | unsave | saved | open
    quiz_id: int = 0


class PeerCb(CallbackData, prefix="pr"):
    action: str  # block | report | reason
    user_id: int
    reason: str = ""


class ProfileCb(CallbackData, prefix="pf"):
    action: str  # bio | pref | setpref | delete | delok | back
    value: str = ""


class AdminCb(CallbackData, prefix="ad"):
    action: str
    arg: int = 0
    extra: str = ""
