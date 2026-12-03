"""GapQuiz admin web dashboard (FastAPI, server-rendered, no JavaScript)."""

import asyncio
import logging
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

from aiogram import Bot
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from bot import strings_fa as S
from bot.config import DashboardConfig
from bot.db.models import Attempt, Question, Quiz, QuizAsset, QuizStatus, RequiredChat, Sex, User
from bot.db.session import make_engine, make_sessionmaker
from bot.provinces import PROVINCES
from bot.repo import assets as asset_repo
from bot.repo import attempts as attempt_repo
from bot.repo import quizzes as quiz_repo
from bot.repo import reports as report_repo
from bot.repo.settings import SPEC_BY_KEY, SPECS, USER_LIMIT_KEYS, RuntimeSettings, SettingError, parse_value
from bot.services import broadcast, moderation, stats
from bot.services.alerts import Alerter
from bot.services.limits import Clock
from bot.services.required_chats import ChatError, add_chat, reset_membership_cache
from dashboard import iran_map, listing, queries
from dashboard.fmt import Formatter
from dashboard.fmt import fa as fa_digits
from dashboard.security import LoginGuard, LoginResult, Session, SessionStore, csrf_ok, verify_password_async

log = logging.getLogger("dashboard")
TELEGRAM_DOWNLOAD_LIMIT = 20 * 1024 * 1024  # Bot API getFile limit
HERE = Path(__file__).parent
COOKIE = "gq_session"
LOGIN_CSRF_COOKIE = "gq_login_csrf"
MAX_BODY = 64 * 1024

# Fixed flash messages (never reflect user input into the page).
FLASH = {
    "saved": "✅ ذخیره شد.",
    "done": "✅ انجام شد.",
    "chat_added": "✅ کانال/گروه اضافه شد.",
    "chat_nolink": "⚠️ اضافه شد، ولی لینک دعوت ساخته نشد؛ به ربات دسترسی «دعوت کاربران» بده.",
    "chat_removed": "🗑 حذف شد.",
    "chat_not_found": "❌ کانال/گروه پیدا نشد.",
    "chat_not_admin": "❌ ربات در این کانال/گروه ادمین نیست.",
    "chat_bad_ref": "❌ آیدی یا یوزرنیم نامعتبر است.",
    "bc_started": "📨 ارسال همگانی شروع شد.",
    "bc_running": "⏳ یک ارسال همگانی در حال اجراست.",
    "bc_empty": "❌ متن پیام خالی یا خیلی طولانی است.",
    "user_not_found": "❌ کاربر پیدا نشد.",
    "invalid": "❌ مقدار نامعتبر.",
    "banned": "🔨 کاربر بن شد؛ دیگر نمی‌تواند از ربات استفاده کند و سؤال‌هایش مخفی شد.",
    "unbanned": "♻️ بن کاربر برداشته شد.",
    "asset_removed": "🗑 بنر/جایزه از دسترس کاربران خارج شد (در تاریخچه می‌ماند).",
    "revoked": "🚫 دسترسی این کاربر به این سؤال لغو شد (آشنایی حذف شد).",
    "bad_login": "نام کاربری یا رمز عبور اشتباه است.",
    "locked": "⛔️ به دلیل تلاش‌های ناموفق زیاد، ورود از این آدرس موقتاً مسدود است.",
    "expired": "نشست شما منقضی شد؛ دوباره وارد شوید.",
}


class SecurityHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        length = request.headers.get("content-length")
        if length and (not length.isdigit() or int(length) > MAX_BODY):
            return Response("payload too large", status_code=413)
        resp = await call_next(request)
        h = resp.headers
        h["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'self'; img-src 'self'; font-src 'self'; form-action 'self'; "
            "frame-ancestors 'none'; base-uri 'none'"
        )
        h["X-Frame-Options"] = "DENY"
        h["X-Content-Type-Options"] = "nosniff"
        h["Referrer-Policy"] = "no-referrer"
        h["Cross-Origin-Opener-Policy"] = "same-origin"
        h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        h["Cache-Control"] = "no-store"
        if request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https":
            h["Strict-Transport-Security"] = "max-age=31536000"
        return resp


class NeedLogin(Exception):
    pass


def create_app(config: DashboardConfig, *, deps: dict[str, Any] | None = None) -> FastAPI:
    """deps (tests only) may provide ready-made "redis", "sm" and "bot" instead of connecting."""
    state: dict[str, Any] = {}

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = None
        if deps:
            redis, sm, bot = deps["redis"], deps["sm"], deps["bot"]
        else:
            redis = Redis.from_url(config.redis_url.get_secret_value(), decode_responses=True)
            await redis.ping()
            engine = make_engine(config.database_url.get_secret_value())
            sm = make_sessionmaker(engine)
            bot = Bot(config.bot_token.get_secret_value())
        state.update(
            redis=redis,
            sm=sm,
            bot=bot,
            rs=RuntimeSettings(sm, config.openrouter_model),
            clock=Clock(config.timezone),
            guard=LoginGuard(redis),
            sessions=SessionStore(
                redis,
                absolute_seconds=config.dashboard_session_hours * 3600,
                idle_seconds=config.dashboard_idle_minutes * 60,
            ),
            alerter=Alerter(bot, redis, config.admin_alert_chat_id),
            tasks=set(),
        )
        if deps and deps.get("bot_username"):
            state["bot_username"] = deps["bot_username"]
        yield
        if engine is not None:
            await bot.session.close()
            await redis.aclose()
            await engine.dispose()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(SecurityHeaders)
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    templates = Jinja2Templates(directory=HERE / "templates")  # autoescape on for .html

    # ------------------------------------------------------------ helpers
    def client_ip(request: Request) -> str:
        if config.dashboard_trust_proxy:
            fwd = request.headers.get("x-forwarded-for", "")
            parts = [p.strip() for p in fwd.split(",") if p.strip()]
            if parts:
                return parts[-1][:64]  # the entry appended by our own proxy
        return request.client.host if request.client else "unknown"

    def set_cookie(resp: Response, name: str, value: str, max_age: int) -> None:
        resp.set_cookie(
            name,
            value,
            max_age=max_age,
            httponly=True,
            secure=config.dashboard_cookie_secure,
            samesite="strict",
            path="/",
        )

    def redirect(url: str, flash: str | None = None) -> RedirectResponse:
        if flash:
            url += ("&" if "?" in url else "?") + f"m={flash}"
        return RedirectResponse(url, status_code=303)

    def render(request: Request, name: str, sess: Session | None, **ctx: Any) -> HTMLResponse:
        return templates.TemplateResponse(
            request,
            name,
            {"csrf": sess.csrf if sess else "", "flash": FLASH.get(request.query_params.get("m", "")), **ctx},
        )

    async def auth(request: Request) -> Session:
        sess = await state["sessions"].get(request.cookies.get(COOKIE))
        if sess is None:
            raise NeedLogin
        return sess

    async def auth_post(request: Request) -> tuple[Session, dict[str, str]]:
        sess = await auth(request)
        form = await request.form()
        data = {k: str(v) for k, v in form.items() if isinstance(v, str)}
        if not csrf_ok(sess.csrf, data.get("csrf")):
            raise NeedLogin
        return sess, data

    def safe_back(raw: str, default: str) -> str:
        """Only redirect back to our own dashboard pages (no open redirect)."""
        allowed = ("/quizzes", "/users", "/reports", "/attempts")
        if raw.startswith(allowed) and "//" not in raw and "\\" not in raw and len(raw) < 200:
            return raw
        return default

    def db() -> async_sessionmaker[AsyncSession]:
        sm: async_sessionmaker[AsyncSession] = state["sm"]
        return sm

    @app.exception_handler(NeedLogin)
    async def _need_login(request: Request, exc: NeedLogin) -> Response:
        resp = redirect("/login", "expired" if request.cookies.get(COOKIE) else None)
        resp.delete_cookie(COOKIE, path="/")
        return resp

    # ------------------------------------------------------------ auth pages
    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/login", response_class=HTMLResponse)
    async def login_page(request: Request) -> Response:
        token = secrets.token_urlsafe(32)
        resp = templates.TemplateResponse(
            request,
            "login.html",
            {"csrf": token, "flash": FLASH.get(request.query_params.get("m", ""))},
        )
        set_cookie(resp, LOGIN_CSRF_COOKIE, token, 900)
        return resp

    @app.post("/login")
    async def login(request: Request) -> Response:
        form = await request.form()
        username = str(form.get("username", ""))[:128]
        password = str(form.get("password", ""))[:256]
        if not csrf_ok(request.cookies.get(LOGIN_CSRF_COOKIE, ""), str(form.get("csrf", ""))):
            return redirect("/login")
        ip = client_ip(request)
        guard: LoginGuard = state["guard"]
        alerter: Alerter = state["alerter"]
        if await guard.is_locked(ip):
            return redirect("/login", "locked")

        # Always run the (slow) hash check so timing doesn't reveal whether the username exists.
        pw_ok = await verify_password_async(password, config.dashboard_password_hash.get_secret_value())
        user_ok = secrets.compare_digest(username.encode(), config.dashboard_username.encode())
        result = await guard.attempt(ip, user_ok and pw_ok)

        if result == LoginResult.LOCKED:
            log.warning("dashboard login locked for ip=%s", ip)
            await alerter.alert(
                f"داشبورد: ورود از IP {ip} به دلیل تلاش‌های ناموفق مسدود شد.", key=f"dashlock:{ip}"
            )
            return redirect("/login", "locked")
        if result != LoginResult.OK:
            log.info("dashboard login rejected ip=%s", ip)
            return redirect("/login", "bad_login")

        token, _ = await state["sessions"].create()
        log.info("dashboard login ok ip=%s", ip)
        await alerter.alert(f"داشبورد: ورود موفق از IP {ip}", key=f"dashok:{secrets.token_hex(4)}")
        resp = redirect("/")
        set_cookie(resp, COOKIE, token, config.dashboard_session_hours * 3600)
        resp.delete_cookie(LOGIN_CSRF_COOKIE, path="/")
        return resp

    @app.post("/logout")
    async def logout(request: Request) -> Response:
        await auth_post(request)
        await state["sessions"].destroy(request.cookies.get(COOKIE))
        resp = redirect("/login")
        resp.delete_cookie(COOKIE, path="/")
        return resp

    # ------------------------------------------------------------ overview
    @app.get("/", response_class=HTMLResponse)
    async def home(request: Request) -> Response:
        sess = await auth(request)
        async with db()() as s:
            data = await stats.collect(s, state["redis"], state["clock"].day_key())
            days = await queries.activity(s, config.timezone)
            top = await queries.top_users(s)
            recent = await queries.recent_attempts(s)
        peak = max([max(d["signups"], d["attempts"], d["passes"]) for d in days] + [1])
        return render(
            request, "home.html", sess, stats=data, days=days, peak=peak, top=top, recent=recent, nav="home"
        )

    async def bot_username() -> str:
        """Asked from Telegram once (3 s limit), then cached; a fallback keeps the page working."""
        if "bot_username" not in state:
            try:
                me = await asyncio.wait_for(state["bot"].me(), timeout=3)
                state["bot_username"] = me.username or "gapquiz_bot"
            except Exception:
                return "gapquiz_bot"
        return str(state["bot_username"])

    # ------------------------------------------------------------ acquisition sources
    @app.get("/sources", response_class=HTMLResponse)
    async def sources(request: Request) -> Response:
        sess = await auth(request)
        period = request.query_params.get("period", "")
        days = queries.PERIODS.get(period)
        since = datetime.now(UTC) - timedelta(days=days) if days else None
        async with db()() as s:
            rows = await queries.source_stats(s, since)
        return render(
            request, "sources.html", sess, rows=rows, period=period, bot=await bot_username(), nav="sources"
        )

    # ------------------------------------------------------------ users by province (heat map)
    @app.get("/map", response_class=HTMLResponse)
    async def province_map(request: Request) -> Response:
        sess = await auth(request)
        period = request.query_params.get("period", "")
        period = period if period in queries.PERIODS else ""
        sex = request.query_params.get("sex", "")
        sex = sex if sex in ("male", "female") else ""
        days = queries.PERIODS.get(period)
        since = datetime.now(UTC) - timedelta(days=days) if days else None
        async with db()() as s:
            stats = await queries.province_stats(s, since, sex or None)
        return render(
            request, "map.html", sess, stats=stats, shapes=iran_map.SHAPES, viewbox=iran_map.VIEWBOX,
            period=period, sex=sex, nav="map",
        )  # fmt: skip

    # ------------------------------------------------------------ required chats
    @app.get("/chats", response_class=HTMLResponse)
    async def chats(request: Request) -> Response:
        sess = await auth(request)
        async with db()() as s:
            rows = (await s.execute(select(RequiredChat).order_by(RequiredChat.added_at))).scalars().all()
        return render(request, "chats.html", sess, chats=rows, nav="chats")

    @app.post("/chats/add")
    async def chats_add(request: Request) -> Response:
        _, form = await auth_post(request)
        try:
            async with db()() as s, s.begin():
                _, has_link = await add_chat(s, state["bot"], form.get("ref", "")[:128])
        except ChatError as e:
            return redirect("/chats", f"chat_{e.code}")
        await reset_membership_cache(state["redis"])
        return redirect("/chats", "chat_added" if has_link else "chat_nolink")

    @app.post("/chats/{chat_id}/delete")
    async def chats_delete(request: Request, chat_id: int) -> Response:
        await auth_post(request)
        async with db()() as s, s.begin():
            row = await s.get(RequiredChat, chat_id)
            if row is not None:
                await s.delete(row)
        await reset_membership_cache(state["redis"])
        return redirect("/chats", "chat_removed")

    # ------------------------------------------------------------ settings
    @app.get("/settings", response_class=HTMLResponse)
    async def settings_page(request: Request) -> Response:
        sess = await auth(request)
        values = await state["rs"].all()
        return render(request, "settings.html", sess, specs=SPECS, values=values, nav="settings")

    @app.post("/settings")
    async def settings_save(request: Request) -> Response:
        _, form = await auth_post(request)
        rs: RuntimeSettings = state["rs"]
        current = await rs.all()
        try:
            for spec in SPECS:
                raw = form.get(spec.key)
                if raw is not None and raw.strip() != str(current.get(spec.key)):
                    await rs.set(spec.key, raw)
        except SettingError:
            return redirect("/settings", "invalid")
        return redirect("/settings", "saved")

    # ------------------------------------------------------------ users
    def csv_response(name: str, header: list[str], rows: list[list[Any]]) -> Response:
        return Response(
            listing.to_csv(header, rows),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="gapquiz-{name}.csv"'},
        )

    def want_csv(request: Request, p: listing.ListParams) -> bool:
        if request.query_params.get("export") == "csv":
            p.page, p.per = 1, listing.MAX_CSV_ROWS
            return True
        return False

    @app.get("/users", response_class=HTMLResponse)
    async def users(request: Request) -> Response:
        sess = await auth(request)
        p = listing.parse_params(
            request.query_params,
            sorts=queries.USER_SORTS,
            default_sort="created",
            filters=queries.USER_FILTERS,
        )
        export = want_csv(request, p)
        async with db()() as s:
            page = await queries.list_users(s, p)
        if export:
            return csv_response(
                "users",
                ["id", "username", "telegram_name", "chosen_name", "sex", "province", "source", "pref", "quizzes", "attempts", "passes",
                 "received", "referrals", "open_reports", "banned", "deleted", "created", "last_seen", "bio"],
                [[r.User.id, r.User.username, r.User.first_name, r.User.display_name, r.User.sex, r.User.province, r.User.source, r.User.see_pref,
                  r.quizzes, r.attempts, r.passes, r.received, r.refs, r.reports, r.User.is_banned,
                  r.User.deleted_at, r.User.created_at, r.User.last_seen_at, r.User.bio] for r in page.rows],
            )  # fmt: skip
        return render(request, "users.html", sess, page=page, nav="users")

    @app.get("/users/{user_id}", response_class=HTMLResponse)
    async def user_page(request: Request, user_id: int) -> Response:
        sess = await auth(request)
        async with db()() as s:
            detail = await queries.user_detail(s, user_id)
            if detail is None:
                return redirect("/users", "user_not_found")
            quizzes = await quiz_repo.list_owned(s, user_id)
            questions = {q.id: await quiz_repo.get_questions(s, q.id) for q in quizzes}
            made = await queries.list_attempts(
                s, listing.ListParams(sort="date", per=100, filters={"user": str(user_id)})
            )
            reasons = await report_repo.reasons_for(s, user_id)
        globals_ = await state["rs"].all()
        own = detail["u"].limit_overrides or {}
        limits = [
            {
                "key": k,
                "label": SPEC_BY_KEY[k].label,
                "default": globals_.get(k),
                "own": own.get(k),
                "min": SPEC_BY_KEY[k].min,
                "max": SPEC_BY_KEY[k].max,
            }
            for k in USER_LIMIT_KEYS
        ]
        return render(
            request,
            "user.html",
            sess,
            nav="users",
            S=S,
            quizzes=quizzes,
            questions=questions,
            attempts=made,
            reports=reasons,
            limits=limits,
            **detail,
        )

    @app.post("/users/{user_id}/action")
    async def user_action(request: Request, user_id: int) -> Response:
        _, form = await auth_post(request)
        action = form.get("action", "")
        back = safe_back(form.get("back", ""), f"/users/{user_id}")
        async with db()() as s, s.begin():
            u = await s.get(User, user_id)
            if u is None:
                return redirect("/users", "user_not_found")
            if action == "ban":
                await moderation.ban(s, u)
            elif action == "unban":
                await moderation.unban(s, u)
            elif action in ("sex_male", "sex_female"):
                await moderation.set_sex(s, u, Sex.MALE if action == "sex_male" else Sex.FEMALE)
            elif action == "limits":
                # Per-user limits: an empty field = back to the global setting.
                overrides: dict[str, int] = {}
                try:
                    for key in USER_LIMIT_KEYS:
                        raw = form.get(f"lim_{key}", "").strip()
                        if raw:
                            overrides[key] = int(parse_value(SPEC_BY_KEY[key], raw))
                except SettingError:
                    return redirect(f"/users/{user_id}", "invalid")
                u.limit_overrides = overrides or None  # a new dict, so the JSON change is saved
            elif action == "dismiss":
                await moderation.dismiss_reports(s, u)
            elif action == "delete_quiz":
                qid = form.get("quiz_id", "")
                quiz = await s.get(Quiz, int(qid)) if qid.isdigit() else None
                if quiz is None or quiz.owner_id != u.id:
                    return redirect(f"/users/{user_id}", "invalid")
                await moderation.delete_quiz(s, quiz)
            else:
                return redirect(f"/users/{user_id}", "invalid")
        flash = {"ban": "banned", "unban": "unbanned"}.get(action, "done")
        log.info("admin action %s on user %s", action, user_id)
        return redirect(back, flash)

    # ------------------------------------------------------------ reports
    @app.get("/reports", response_class=HTMLResponse)
    async def reports(request: Request) -> Response:
        sess = await auth(request)
        p = listing.parse_params(
            request.query_params,
            sorts=queries.REPORT_SORTS,
            default_sort="date",
            filters=queries.REPORT_FILTERS,
        )
        if not request.query_params.get("status") and "status" not in request.query_params:
            p.filters.setdefault("status", "open")
        export = want_csv(request, p)
        async with db()() as s:
            page = await queries.list_reports(s, p)
        if export:
            return csv_response(
                "reports",
                ["id", "date", "reporter_id", "reporter", "target_id", "target", "reason", "status"],
                [[r.Report.id, r.Report.created_at, r.Report.reporter_id, r[1].username if r[1] else None,
                  r.Report.target_id, r[2].username if r[2] else None, r.Report.reason, r.Report.status]
                 for r in page.rows],
            )  # fmt: skip
        return render(request, "reports.html", sess, page=page, reasons=S.REPORT_REASONS, nav="reports")

    # ------------------------------------------------------------ broadcast
    @app.get("/broadcast", response_class=HTMLResponse)
    async def broadcast_page(request: Request) -> Response:
        sess = await auth(request)
        async with db()() as s:
            n = await broadcast.count_recipients(s)
        return render(
            request,
            "broadcast.html",
            sess,
            recipients=n,
            running=await broadcast.is_running(state["redis"]),
            last=await broadcast.last_result(state["redis"]),
            nav="broadcast",
        )

    @app.post("/broadcast")
    async def broadcast_send(request: Request) -> Response:
        _, form = await auth_post(request)
        text = form.get("text", "").strip()
        if not text or len(text) > broadcast.MAX_TEXT or form.get("confirm") != "yes":
            return redirect("/broadcast", "bc_empty")
        if not await broadcast.try_start_lock(state["redis"]):
            return redirect("/broadcast", "bc_running")
        task = asyncio.create_task(broadcast.run_broadcast(state["bot"], state["redis"], state["sm"], text))
        state["tasks"].add(task)
        task.add_done_callback(state["tasks"].discard)
        return redirect("/broadcast", "bc_started")

    # ------------------------------------------------------------ quizzes, attempts, revoke
    @app.get("/quizzes", response_class=HTMLResponse)
    async def quizzes(request: Request) -> Response:
        sess = await auth(request)
        p = listing.parse_params(
            request.query_params, sorts=queries.QUIZ_SORTS, default_sort="id", filters=queries.QUIZ_FILTERS
        )
        export = want_csv(request, p)
        async with db()() as s:
            page = await queries.list_quizzes(s, p)
        if export:
            return csv_response(
                "quizzes",
                ["id", "owner_id", "owner", "status", "questions", "min_correct", "attempts", "passes",
                 "pass_rate", "share_code", "created"],
                [[r.Quiz.id, r.User.id, r.User.username, r.Quiz.status, r.Quiz.question_count,
                  r.Quiz.min_correct, r.Quiz.attempts_count, r.Quiz.passes_count,
                  round(r.rate, 3) if r.rate is not None else None, r.Quiz.share_code, r.Quiz.created_at]
                 for r in page.rows],
            )  # fmt: skip
        return render(request, "quizzes.html", sess, page=page, nav="quizzes")

    @app.get("/attempts", response_class=HTMLResponse)
    async def attempts(request: Request) -> Response:
        sess = await auth(request)
        p = listing.parse_params(
            request.query_params,
            sorts=queries.ATTEMPT_SORTS,
            default_sort="date",
            filters=queries.ATTEMPT_FILTERS,
        )
        export = want_csv(request, p)
        async with db()() as s:
            page = await queries.list_attempts(s, p)
        if export:
            return csv_response(
                "attempts",
                ["id", "date", "quiz_id", "attempt_no", "answerer_id", "answerer", "owner_id", "owner",
                 "correct", "total", "min_correct", "passed", "revoked", "answers", "verdicts"],
                [[r.Attempt.id, r.Attempt.created_at, r.Attempt.quiz_id, r.Attempt.attempt_no, r[1].id,
                  r[1].username, r[2].id, r[2].username, r.Attempt.correct_count, r.Attempt.total,
                  r.Quiz.min_correct, r.Attempt.passed, r.Attempt.revoked_at, r.Attempt.answers,
                  r.Attempt.verdicts] for r in page.rows],
            )  # fmt: skip
        nav = "connections" if p.filters.get("result") == "passed" and len(p.filters) == 1 else "attempts"
        return render(request, "attempts.html", sess, page=page, nav=nav)

    @app.get("/quizzes/{quiz_id}", response_class=HTMLResponse)
    async def quiz_page(request: Request, quiz_id: int) -> Response:
        sess = await auth(request)
        async with db()() as s:
            quiz = await s.get(Quiz, quiz_id)
            if quiz is None:
                return redirect("/quizzes", "invalid")
            owner = await s.get(User, quiz.owner_id)
            questions = await quiz_repo.get_questions(s, quiz.id)
            all_questions = list(
                (
                    await s.execute(
                        select(Question)
                        .where(Question.quiz_id == quiz.id)
                        .order_by(Question.position, Question.id)
                    )
                ).scalars()
            )
            assets = await asset_repo.history(s, quiz.id)
            attempts = await attempt_repo.for_quiz(s, quiz.id)
        return render(
            request,
            "quiz.html",
            sess,
            quiz=quiz,
            owner=owner,
            questions=questions,
            all_questions=all_questions,
            assets=assets,
            attempts=attempts,
            nav="quizzes",
        )

    # ------------------------------------------------------------ banners / prizes (audit)
    @app.get("/assets/{asset_id}")
    async def asset_file(request: Request, asset_id: int) -> Response:
        """Stream a banner/prize file from Telegram (never stored here). Images open inline; anything
        else downloads as an attachment, so an uploaded HTML/SVG can't run in the dashboard."""
        await auth(request)
        async with db()() as s:
            asset = await s.get(QuizAsset, asset_id)
        if asset is None or not asset.file_id:
            return Response("not found", status_code=404)
        if asset.size and asset.size > TELEGRAM_DOWNLOAD_LIMIT:
            return Response(
                "فایل بزرگ‌تر از ۲۰ مگابایت است؛ از کانال آرشیو یا خود تلگرام ببینید.".encode(),
                status_code=413,
                media_type="text/plain; charset=utf-8",
            )
        try:
            bot: Bot = state["bot"]
            tg_file = await bot.get_file(asset.file_id)
            buf = await bot.download_file(tg_file.file_path or "")
            data = buf.read() if buf is not None else b""
        except Exception:
            log.warning("could not fetch asset %s from Telegram", asset_id, exc_info=True)
            return Response("Telegram unavailable", status_code=502)
        is_image = asset.media == "photo"
        media_type = "image/jpeg" if is_image else "application/octet-stream"
        name = (asset.file_name or f"asset-{asset.id}").replace('"', "")
        headers = {"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"}
        if not is_image:
            headers["Content-Disposition"] = f'attachment; filename="{quote(name)}"'
        return Response(data, media_type=media_type, headers=headers)

    @app.post("/assets/{asset_id}/remove")
    async def asset_remove(request: Request, asset_id: int) -> Response:
        _, form = await auth_post(request)
        async with db()() as s, s.begin():
            asset = await s.get(QuizAsset, asset_id)
            if asset is None:
                return redirect("/quizzes", "invalid")
            if asset.deleted_at is None:
                asset.deleted_at, asset.deleted_by = datetime.now(UTC), "admin"
            quiz_id = asset.quiz_id
        log.info("admin removed asset %s", asset_id)
        return redirect(f"/quizzes/{quiz_id}", "asset_removed")

    @app.post("/quizzes/{quiz_id}/action")
    async def quiz_action(request: Request, quiz_id: int) -> Response:
        _, form = await auth_post(request)
        action = form.get("action", "")
        async with db()() as s, s.begin():
            quiz = await s.get(Quiz, quiz_id)
            if quiz is None:
                return redirect("/quizzes", "invalid")
            if action == "hide":
                await moderation.set_quiz_hidden(s, quiz, True)
            elif action == "unhide":
                await moderation.set_quiz_hidden(s, quiz, False)
            elif action == "delete":
                await moderation.delete_quiz(s, quiz)
            else:
                return redirect(f"/quizzes/{quiz_id}", "invalid")
        return redirect(f"/quizzes/{quiz_id}", "done")

    @app.post("/attempts/{attempt_id}/revoke")
    async def attempt_revoke(request: Request, attempt_id: int) -> Response:
        _, form = await auth_post(request)
        back = safe_back(form.get("back", ""), "/quizzes")
        async with db()() as s, s.begin():
            attempt = await s.get(Attempt, attempt_id)
            if attempt is None:
                return redirect(back, "invalid")
            await moderation.revoke_attempt(s, attempt)
        log.info("admin revoked attempt %s", attempt_id)
        return redirect(back, "revoked")

    # Template helpers
    f = Formatter(config.timezone)
    templates.env.globals.update(
        STATUS=S.STATUS,
        SEX=S.SEX_ICON,
        PREF=S.PREF_LABEL,
        REASONS=S.REPORT_REASONS,
        PROVINCES=PROVINCES,
        source_label=queries.source_label,
        QuizStatus=QuizStatus,
        Sex=Sex,
        qs=listing.query_string,
        PER_PAGE=listing.PER_PAGE_OPTIONS,
    )
    templates.env.filters.update(jdate=f.jdate, jdt=f.jdatetime, jlong=f.jlong, ago=f.ago, fa=fa_digits)
    return app
