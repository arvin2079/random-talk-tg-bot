"""Typed callback data. Everything parsed from here is UNTRUSTED: handlers re-check ownership server-side."""

from aiogram.filters.callback_data import CallbackData

JOIN_CHECK = "join_check"


class OnboardCb(CallbackData, prefix="ob"):
    action: str  # sex | pref | consent
    value: str = ""


class CreateCb(CallbackData, prefix="qc"):
    # notitle | mc (make multiple choice) | optdone | optundo | correct | finish | review | cancel
    # fixq (fix question text) | keepq | fixlast (reopen last saved question) | keepans
    action: str
    value: int = 0


class EdCb(CallbackData, prefix="ed"):
    """Quiz editor (drafts and published quizzes). Ownership is re-checked for every action."""

    # quiz: show | title | msg | msgdel | k | setk | addq | publish | pause | resume | share | del | delok
    # vis: toggle public (random feed) / private (link only)
    # rewards: contact (toggle anonymous) | cap (pass-limit screen) | setcap (o: 0 = unlimited)
    # resume: asks the next round's pass limit, rsm (o: 0 = unlimited) starts the round
    # insights: ins (o = page) | insa (q = attempt id, o = page to go back to)
    # banner / prize: asset (o: 0 banner, 1 prize) | aset | aview | adel (prize items: q = asset id)
    # question: qshow | qtext | qans | tomc | totext | up | down | qdel | qdelok | oadd
    # option: oshow | otext | ocorrect | odel
    action: str
    quiz: int
    q: int = 0  # question id
    o: int = 0  # option index, or the pass mark for setk


class MyQuizCb(CallbackData, prefix="mq"):
    action: str  # list | view | pause | resume | del | delok | k | setk | edit | ans | setc | share
    quiz_id: int = 0
    extra: int = 0


class PlayCb(CallbackData, prefix="pl"):
    action: str  # next | prev | pick | qnav | review | submit | start | go (src: 1 show me, 0 anonymous) | skip | cancel | retry | save | unsave | saved | open | view | history
    quiz_id: int = 0
    src: str = ""  # where a card was shown: r=random feed, s=saved list, v=history/share link


class UnlockCb(CallbackData, prefix="ul"):
    action: str  # hide
    attempt_id: int


class PeerCb(CallbackData, prefix="pr"):
    action: str  # block | report | reason
    user_id: int
    reason: str = ""


class ProfileCb(CallbackData, prefix="pf"):
    action: str  # name | nameskip | nametg | sex | setsex | pref | setpref | prov | setprov | cprov | seeprov | delete | delok | back
    value: str = ""


class HubCb(CallbackData, prefix="hb"):
    """The «👤 من» hub: one message, edited in place as the user moves between sections."""

    action: str  # home | mine | unlocks | saved | history | profile | invite | invsend | create | help


class FlowCb(CallbackData, prefix="fl"):
    """Answer to «you're in the middle of something, leave?»."""

    action: str  # stay | leave
