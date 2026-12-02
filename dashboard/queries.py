"""Read-side queries for the admin dashboard (lists with search/filter/sort, details, activity)."""

import math
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import and_, case, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from bot.db.models import Attempt, Bookmark, Question, Quiz, QuizStatus, Report, User
from bot.provinces import PROVINCES
from dashboard.listing import ListParams, Page, apply_sort, like, paginate

PERIODS = {"1d": 1, "7d": 7, "30d": 30, "90d": 90}


def _since(p: ListParams) -> datetime | None:
    days = PERIODS.get(p.filters.get("period", ""))
    return datetime.now(UTC) - timedelta(days=days) if days else None


# ------------------------------------------------------------------------------------- users
USER_SORTS = (
    "id", "created", "seen", "quizzes", "attempts", "passes", "received", "refs", "reports",
)  # fmt: skip
USER_FILTERS: dict[str, Any] = {
    "sex": ("male", "female", "none"),
    "status": ("active", "banned", "deleted", "incomplete", "blocked_bot"),
    "pref": ("male", "female", "both"),
    "province": (*PROVINCES, "none"),
    "source": None,  # free value (campaign names), or "none" = before tracking
}


def _user_stats_columns() -> dict[str, Any]:
    referred = aliased(User)
    return {
        "quizzes": select(func.count())
        .select_from(Quiz)
        .where(Quiz.owner_id == User.id, Quiz.status != QuizStatus.DELETED)
        .scalar_subquery(),
        "attempts": select(func.count())
        .select_from(Attempt)
        .where(Attempt.user_id == User.id)
        .scalar_subquery(),
        "passes": select(func.count())
        .select_from(Attempt)
        .where(Attempt.user_id == User.id, Attempt.passed.is_(True), Attempt.revoked_at.is_(None))
        .scalar_subquery(),
        "received": select(func.count())
        .select_from(Attempt)
        .where(Attempt.owner_id == User.id)
        .scalar_subquery(),
        "refs": select(func.count())
        .select_from(referred)
        .where(referred.referred_by == User.id, referred.referral_credited.is_(True))
        .scalar_subquery(),
        "reports": select(func.count())
        .select_from(Report)
        .where(Report.target_id == User.id, Report.status == "open")
        .scalar_subquery(),
    }


async def list_users(session: AsyncSession, p: ListParams) -> Page:
    stats = _user_stats_columns()
    stmt = select(User, *[c.label(k) for k, c in stats.items()])
    if p.q:
        conds = [
            like(User.username, p.q.lstrip("@")),
            like(User.first_name, p.q),
            like(User.display_name, p.q),
            like(User.bio, p.q),
        ]
        if p.q.isdigit():
            conds.insert(0, User.id == int(p.q))
        stmt = stmt.where(or_(*conds))
    f = p.filters
    if f.get("sex") == "none":
        stmt = stmt.where(User.sex.is_(None))
    elif "sex" in f:
        stmt = stmt.where(User.sex == f["sex"])
    if "pref" in f:
        stmt = stmt.where(User.see_pref == f["pref"])
    if f.get("source") == "none":
        stmt = stmt.where(User.source.is_(None))
    elif "source" in f:
        stmt = stmt.where(User.source == f["source"])
    if f.get("province") == "none":
        stmt = stmt.where(User.province.is_(None))
    elif "province" in f:
        stmt = stmt.where(User.province == f["province"])
    status = f.get("status")
    if status == "active":
        stmt = stmt.where(
            User.onboarded_at.is_not(None), User.deleted_at.is_(None), User.is_banned.is_(False)
        )
    elif status == "banned":
        stmt = stmt.where(User.is_banned.is_(True))
    elif status == "deleted":
        stmt = stmt.where(User.deleted_at.is_not(None))
    elif status == "incomplete":
        stmt = stmt.where(User.onboarded_at.is_(None), User.deleted_at.is_(None))
    elif status == "blocked_bot":
        stmt = stmt.where(User.bot_blocked.is_(True))
    sorts = {
        "id": User.id,
        "created": User.created_at,
        "seen": User.last_seen_at,
        **stats,
    }
    rows, total = await paginate(session, apply_sort(stmt, sorts, p), p)
    return Page(rows, total, p)


# ------------------------------------------------------------------------------------- quizzes
QUIZ_SORTS = ("id", "created", "attempts", "passes", "rate", "questions", "k")
QUIZ_FILTERS: dict[str, Any] = {
    "status": tuple(vars(QuizStatus)[k] for k in ("DRAFT", "ACTIVE", "PAUSED", "HIDDEN", "DELETED")),
    "owner_sex": ("male", "female"),
    "owner": None,  # numeric user id
}


async def list_quizzes(session: AsyncSession, p: ListParams) -> Page:
    rate = case((Quiz.attempts_count > 0, Quiz.passes_count * 1.0 / Quiz.attempts_count), else_=None)
    stmt = select(Quiz, User, rate.label("rate")).join(User, User.id == Quiz.owner_id)
    if p.q:
        q = p.q.lstrip("#")
        conds = [
            like(Quiz.share_code, q.removeprefix("q_")),
            like(Quiz.title, q),
            like(User.username, q.lstrip("@")),
            like(User.first_name, q),
            like(User.display_name, q),
            exists().where(
                Question.quiz_id == Quiz.id, or_(like(Question.text, q), like(Question.answer, q))
            ),
        ]
        if q.isdigit():
            conds[:0] = [Quiz.id == int(q), Quiz.owner_id == int(q)]
        stmt = stmt.where(or_(*conds))
    f = p.filters
    if "status" in f:
        stmt = stmt.where(Quiz.status == f["status"])
    if "owner_sex" in f:
        stmt = stmt.where(User.sex == f["owner_sex"])
    if f.get("owner", "").isdigit():
        stmt = stmt.where(Quiz.owner_id == int(f["owner"]))
    sorts = {
        "id": Quiz.id,
        "created": Quiz.created_at,
        "attempts": Quiz.attempts_count,
        "passes": Quiz.passes_count,
        "rate": rate,
        "questions": Quiz.question_count,
        "k": Quiz.min_correct,
    }
    rows, total = await paginate(session, apply_sort(stmt, sorts, p), p)
    return Page(rows, total, p)


# ------------------------------------------------------------------------------------- attempts
ATTEMPT_SORTS = ("date", "score", "quiz", "no")
ATTEMPT_FILTERS: dict[str, Any] = {
    "result": ("passed", "failed", "revoked", "hidden"),
    "period": tuple(PERIODS),
    "answerer_sex": ("male", "female"),
    "owner_sex": ("male", "female"),
    "quiz": None,  # numeric quiz id
    "user": None,  # numeric user id (as answerer or owner)
}


async def list_attempts(session: AsyncSession, p: ListParams) -> Page:
    answerer, owner = aliased(User), aliased(User)
    stmt = (
        select(Attempt, answerer, owner, Quiz)
        .join(answerer, answerer.id == Attempt.user_id)
        .join(owner, owner.id == Attempt.owner_id)
        .join(Quiz, Quiz.id == Attempt.quiz_id)
    )
    if p.q:
        q = p.q.lstrip("@#")
        conds = [
            like(answerer.username, q),
            like(owner.username, q),
            like(answerer.first_name, q),
            like(answerer.display_name, q),
            like(owner.first_name, q),
            like(owner.display_name, q),
        ]
        if q.isdigit():
            n = int(q)
            conds[:0] = [Attempt.user_id == n, Attempt.owner_id == n, Attempt.quiz_id == n]
        stmt = stmt.where(or_(*conds))
    f = p.filters
    result = f.get("result")
    if result == "passed":
        stmt = stmt.where(Attempt.passed.is_(True), Attempt.revoked_at.is_(None))
    elif result == "failed":
        stmt = stmt.where(Attempt.passed.is_(False), Attempt.revoked_at.is_(None))
    elif result == "revoked":
        stmt = stmt.where(Attempt.revoked_at.is_not(None))
    elif result == "hidden":
        stmt = stmt.where(or_(Attempt.user_hidden_at.is_not(None), Attempt.owner_hidden_at.is_not(None)))
    if since := _since(p):
        stmt = stmt.where(Attempt.created_at > since)
    if "answerer_sex" in f:
        stmt = stmt.where(answerer.sex == f["answerer_sex"])
    if "owner_sex" in f:
        stmt = stmt.where(owner.sex == f["owner_sex"])
    if f.get("quiz", "").isdigit():
        stmt = stmt.where(Attempt.quiz_id == int(f["quiz"]))
    if f.get("user", "").isdigit():
        uid = int(f["user"])
        stmt = stmt.where(or_(Attempt.user_id == uid, Attempt.owner_id == uid))
    sorts = {
        "date": Attempt.created_at,
        "score": Attempt.correct_count,
        "quiz": Attempt.quiz_id,
        "no": Attempt.attempt_no,
    }
    rows, total = await paginate(session, apply_sort(stmt, sorts, p), p)
    return Page(rows, total, p)


# ------------------------------------------------------------------------------------- reports
REPORT_SORTS = ("date", "target")
REPORT_FILTERS: dict[str, Any] = {
    "status": ("open", "dismissed", "actioned"),
    "reason": ("spam", "abuse", "fake", "other"),
    "period": tuple(PERIODS),
}


async def list_reports(session: AsyncSession, p: ListParams) -> Page:
    reporter, target = aliased(User), aliased(User)
    stmt = (
        select(Report, reporter, target)
        .outerjoin(reporter, reporter.id == Report.reporter_id)
        .outerjoin(target, target.id == Report.target_id)
    )
    if p.q:
        q = p.q.lstrip("@")
        conds = [like(reporter.username, q), like(target.username, q)]
        if q.isdigit():
            conds[:0] = [Report.reporter_id == int(q), Report.target_id == int(q)]
        stmt = stmt.where(or_(*conds))
    f = p.filters
    if "status" in f:
        stmt = stmt.where(Report.status == f["status"])
    if "reason" in f:
        stmt = stmt.where(Report.reason == f["reason"])
    if since := _since(p):
        stmt = stmt.where(Report.created_at > since)
    sorts = {"date": Report.created_at, "target": Report.target_id}
    rows, total = await paginate(session, apply_sort(stmt, sorts, p), p)
    return Page(rows, total, p)


# ------------------------------------------------------------------------------------- user detail
async def user_detail(session: AsyncSession, user_id: int) -> dict[str, Any] | None:
    u = await session.get(User, user_id)
    if u is None:
        return None
    stats = _user_stats_columns()
    row = (
        await session.execute(
            select(*[c.label(k) for k, c in stats.items()]).select_from(User).where(User.id == user_id)
        )
    ).one()
    referred = (
        (
            await session.execute(
                select(User).where(User.referred_by == user_id).order_by(User.created_at.desc()).limit(50)
            )
        )
        .scalars()
        .all()
    )
    reports_made = int(
        (
            await session.execute(
                select(func.count()).select_from(Report).where(Report.reporter_id == user_id)
            )
        ).scalar_one()
    )
    saved = int(
        (
            await session.execute(
                select(func.count())
                .select_from(Bookmark)
                .where(Bookmark.user_id == user_id, Bookmark.removed_at.is_(None))
            )
        ).scalar_one()
    )
    referrer = await session.get(User, u.referred_by) if u.referred_by else None
    return {"u": u, "stats": dict(row._mapping), "referred": referred, "referrer": referrer,
            "reports_made": reports_made, "saved": saved}  # fmt: skip


# ------------------------------------------------------------------------------------- activity chart
async def activity(session: AsyncSession, tz: str, days: int = 14) -> list[dict[str, Any]]:
    """Per-day counts (in the bot's timezone) for the last `days` days."""
    zone = ZoneInfo(tz)
    today = datetime.now(zone).date()
    start_local = datetime.combine(today - timedelta(days=days - 1), datetime.min.time(), zone)
    since = start_local.astimezone(UTC)

    def bucket(values: list[Any]) -> Counter[date]:
        c: Counter[date] = Counter()
        for dt in values:
            if dt is None:
                continue
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=UTC)
            c[dt.astimezone(zone).date()] += 1
        return c

    signups = bucket(
        list((await session.execute(select(User.created_at).where(User.created_at >= since))).scalars())
    )
    att_rows = (
        await session.execute(
            select(Attempt.created_at, Attempt.passed, Attempt.revoked_at).where(Attempt.created_at >= since)
        )
    ).all()
    attempts = bucket([r[0] for r in att_rows])
    passes = bucket([r[0] for r in att_rows if r[1] and r[2] is None])
    quizzes = bucket(
        list((await session.execute(select(Quiz.created_at).where(Quiz.created_at >= since))).scalars())
    )
    out = []
    for i in range(days):
        d = today - timedelta(days=days - 1 - i)
        out.append(
            {
                "day": d,
                "signups": signups[d],
                "attempts": attempts[d],
                "passes": passes[d],
                "quizzes": quizzes[d],
            }
        )
    return out


async def top_users(session: AsyncSession, limit: int = 5) -> dict[str, list[Any]]:
    stats = _user_stats_columns()
    base = select(User, stats["passes"].label("v")).where(User.deleted_at.is_(None))
    unlockers = (await session.execute(base.order_by(stats["passes"].desc()).limit(limit))).all()
    makers = (
        await session.execute(
            select(User, stats["received"].label("v"))
            .where(User.deleted_at.is_(None))
            .order_by(stats["received"].desc())
            .limit(limit)
        )
    ).all()
    return {"unlockers": [r for r in unlockers if r.v], "makers": [r for r in makers if r.v]}


async def recent_attempts(session: AsyncSession, limit: int = 8) -> list[Any]:
    answerer, owner = aliased(User), aliased(User)
    stmt = (
        select(Attempt, answerer, owner)
        .join(answerer, answerer.id == Attempt.user_id)
        .join(owner, owner.id == Attempt.owner_id)
        .order_by(Attempt.created_at.desc())
        .limit(limit)
    )
    return list((await session.execute(stmt)).all())


_ = and_  # re-exported helper for callers composing extra conditions


# ------------------------------------------------------------------------------------- sources
SOURCE_LABELS = {
    "direct": "🔗 مستقیم (بدون لینک)",
    "quiz_link": "🧩 لینک کوییز",
    "inline": "📤 کارت درون‌خطی (inline)",
    "invite": "🎁 دعوت دوستان",
    "other": "❔ سایر",
}


def source_label(source: str | None) -> str:
    if source is None:
        return "⏳ قبل از ردیابی"
    if source.startswith("src:"):
        return f"📣 کمپین: {source[4:]}"
    return SOURCE_LABELS.get(source, source)


async def source_stats(session: AsyncSession, since: datetime | None) -> list[dict[str, Any]]:
    """Funnel per acquisition source: joined → finished signup → made a quiz / played / connected →
    came back on a later day. Aggregated in Python (one row per user, small columns)."""
    made = exists().where(Quiz.owner_id == User.id)
    played = exists().where(Attempt.user_id == User.id)
    passed = exists().where(Attempt.user_id == User.id, Attempt.passed.is_(True))
    stmt = select(
        User.source,
        User.created_at,
        User.last_seen_at,
        User.onboarded_at.is_not(None).label("onboarded"),
        made.label("made"),
        played.label("played"),
        passed.label("passed"),
    )
    if since is not None:
        stmt = stmt.where(User.created_at >= since)
    rows: dict[str | None, dict[str, Any]] = {}
    for r in (await session.execute(stmt)).all():
        d = rows.setdefault(
            r.source,
            {"source": r.source, "label": source_label(r.source), "joined": 0, "onboarded": 0,
             "made": 0, "played": 0, "passed": 0, "returned": 0},
        )  # fmt: skip
        d["joined"] += 1
        d["onboarded"] += int(bool(r.onboarded))
        d["made"] += int(bool(r.made))
        d["played"] += int(bool(r.played))
        d["passed"] += int(bool(r.passed))
        created, seen = r.created_at, r.last_seen_at
        if created is not None and seen is not None:
            if created.tzinfo is None:
                created = created.replace(tzinfo=UTC)
            if seen.tzinfo is None:
                seen = seen.replace(tzinfo=UTC)
            d["returned"] += int(seen - created >= timedelta(days=1))
    out = sorted(rows.values(), key=lambda d: d["joined"], reverse=True)
    for d in out:
        n = d["joined"] or 1
        d["rates"] = {k: round(100 * d[k] / n) for k in ("onboarded", "made", "played", "passed", "returned")}
    return out


MAP_LEVELS = 5


async def province_stats(session: AsyncSession, since: datetime | None, sex: str | None) -> dict[str, Any]:
    """Users per province for the heat map (deleted accounts left out). Colour level 0..5 uses a
    square-root scale so a big province (Tehran) doesn't wash out every other one."""
    stmt = select(User.province, func.count()).where(User.deleted_at.is_(None)).group_by(User.province)
    if since is not None:
        stmt = stmt.where(User.created_at >= since)
    if sex in ("male", "female"):
        stmt = stmt.where(User.sex == sex)
    counts: dict[str | None, int] = {p: n for p, n in (await session.execute(stmt)).all()}
    unknown = sum(n for p, n in counts.items() if p not in PROVINCES)
    known = {code: counts.get(code, 0) for code in PROVINCES}
    total = sum(known.values())
    top = max(known.values(), default=0)

    def level(n: int) -> int:
        return 0 if n == 0 or top == 0 else max(1, math.ceil(MAP_LEVELS * math.sqrt(n / top) - 1e-9))

    rows = [
        {"code": c, "name": PROVINCES[c], "count": n, "level": level(n),
         "share": round(100 * n / total, 1) if total else 0.0}
        for c, n in sorted(known.items(), key=lambda kv: (-kv[1], PROVINCES[kv[0]]))
    ]  # fmt: skip
    # Legend: the smallest count that reaches each level.
    legend = [
        (lv, max(1, math.floor(top * ((lv - 1) / MAP_LEVELS) ** 2) + 1)) for lv in range(1, MAP_LEVELS + 1)
    ] if top else []  # fmt: skip
    return {"rows": rows, "by_code": {r["code"]: r for r in rows}, "total": total, "unknown": unknown,
            "top": top, "legend": legend, "covered": sum(1 for r in rows if r["count"])}  # fmt: skip
