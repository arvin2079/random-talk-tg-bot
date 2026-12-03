"""Dashboard pages against a seeded DB: auth, rendering, search/filter/sort, CSV export, escaping."""

import re
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from aiogram import Bot
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from bot.config import DashboardConfig
from bot.db.models import Attempt, Base, QuizAsset, Report, User
from bot.repo import quizzes as quiz_repo
from dashboard.app import create_app
from dashboard.fmt import gregorian_to_jalali
from dashboard.security import hash_password
from tests.conftest import FakeRedis

PASSWORD = "correct horse battery staple"


@pytest.fixture
async def client(tmp_path: Any) -> AsyncIterator[httpx.AsyncClient]:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/dash.db", poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sm = async_sessionmaker(engine, expire_on_commit=False)
    now = datetime.now(UTC)
    async with sm() as s, s.begin():
        s.add_all(
            [
                User(id=1, username="owner_one", first_name="Sara", sex="female", bio="عاشق کتاب", onboarded_at=now, display_name="سارا جون", source="src:insta1", province="thr"),
                User(id=2, username="player_two", first_name="Ali", sex="male", bio="=HYPERLINK(\"x\")", onboarded_at=now, province="thr"),
                User(id=3, username="evil", first_name="<script>alert(1)</script>", sex="male", bio="100% real", onboarded_at=now, is_banned=True, province="isf"),
            ]
        )  # fmt: skip
        await s.flush()
        # Quiz ids are random in production; the seed pins one so the pages below have a known URL.
        with patch.object(quiz_repo, "new_quiz_id", AsyncMock(return_value=1)):
            q = await quiz_repo.create_quiz(s, 1, [("پایتخت؟", "تهران"), ("رنگ؟", "آبی")], 1)
        s.add_all(
            [
                Attempt(quiz_id=q.id, user_id=2, owner_id=1, answers=["تهران", "قرمز"], verdicts=[True, False],
                        correct_count=1, total=2, passed=True, created_at=now - timedelta(hours=1)),
                Attempt(quiz_id=q.id, user_id=3, owner_id=1, answers=["x", "y"], verdicts=[False, False],
                        correct_count=0, total=2, passed=False, created_at=now - timedelta(days=10)),
                Report(reporter_id=1, target_id=3, reason="abuse", status="open"),
                QuizAsset(quiz_id=q.id, owner_id=1, kind="prize", media="text", text="کد تخفیف SECRET1",
                          deleted_at=now, deleted_by="owner"),
                QuizAsset(quiz_id=q.id, owner_id=1, kind="banner", media="photo", file_id="F1"),
            ]
        )  # fmt: skip
    config = DashboardConfig(
        _env_file=None,  # type: ignore[call-arg]
        bot_token="1:TEST",
        database_url="sqlite://",
        redis_url="redis://",
        dashboard_username="admin",
        dashboard_password_hash=hash_password(PASSWORD),
        dashboard_cookie_secure=False,
    )
    app = create_app(
        config, deps={"redis": FakeRedis(), "sm": sm, "bot": Bot("1:TEST"), "bot_username": "gapquiz_bot"}
    )
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            yield c
    await engine.dispose()


async def login(c: httpx.AsyncClient) -> None:
    page = await c.get("/login")
    token = re.search(r'name="csrf" value="([^"]+)"', page.text)
    assert token
    r = await c.post("/login", data={"csrf": token.group(1), "username": "admin", "password": PASSWORD})
    assert r.status_code == 303 and r.headers["location"] == "/"


async def test_requires_login(client: httpx.AsyncClient) -> None:
    for path in ("/", "/users", "/attempts", "/quizzes/1", "/users?export=csv"):
        r = await client.get(path)
        assert r.status_code == 303 and r.headers["location"].startswith("/login"), path


async def test_all_pages_render(client: httpx.AsyncClient) -> None:
    await login(client)
    for path in (
        "/", "/users", "/quizzes", "/attempts", "/attempts?result=passed", "/reports", "/chats",
        "/settings", "/broadcast", "/users/1", "/users/3", "/quizzes/1", "/sources", "/sources?period=7d", "/map", "/map?sex=female&period=30d",
    ):  # fmt: skip
        r = await client.get(path)
        assert r.status_code == 200, (path, r.text[:300])
        assert "Content-Security-Policy" in r.headers
    home = (await client.get("/")).text
    assert "فعالیت ۱۴ روز اخیر" in home and "owner_one" in home


async def test_attempts_show_who_answered_whose_quiz(client: httpx.AsyncClient) -> None:
    await login(client)
    html = (await client.get("/attempts")).text
    assert "player_two" in html and "owner_one" in html and "evil" in html
    passed = (await client.get("/attempts?result=passed")).text
    assert "player_two" in passed and "@evil" not in passed
    recent = (await client.get("/attempts?period=7d")).text
    assert "player_two" in recent and "@evil" not in recent  # evil's attempt was 10 days ago
    by_user = (await client.get("/attempts?user=3")).text
    assert "@evil" in by_user and "player_two" not in by_user


async def test_user_search_filter_sort(client: httpx.AsyncClient) -> None:
    await login(client)
    html = (await client.get("/users?q=owner")).text
    assert "owner_one" in html and "player_two" not in html
    assert "owner_one" not in (await client.get("/users?status=banned")).text
    # Sorting by id, descending: player_two (2) appears before owner_one (1).
    desc = (await client.get("/users?sort=id&dir=desc&status=active")).text
    assert desc.index("player_two") < desc.index("owner_one")
    # The optional chosen name is searchable and shown.
    named = (await client.get("/users?q=سارا")).text
    assert "owner_one" in named and "player_two" not in named
    # Unknown sort/filter values are ignored, not errors.
    assert (await client.get("/users?sort=DROP%20TABLE&status=hax&per=7")).status_code == 200
    # LIKE wildcards in the search box are literal characters.
    pct = (await client.get("/users?q=%25")).text
    assert "evil" in pct and "owner_one" not in pct  # only the bio containing a real "%"


async def test_quiz_search_by_question_text(client: httpx.AsyncClient) -> None:
    await login(client)
    assert "#1" in (await client.get("/quizzes?q=پایتخت")).text
    assert "کوییزی پیدا نشد" in (await client.get("/quizzes?q=ناموجود")).text
    detail = (await client.get("/quizzes/1")).text
    assert "تهران" in detail and "قرمز" in detail  # owner's answer and player's answer


async def test_csv_export_is_safe(client: httpx.AsyncClient) -> None:
    await login(client)
    r = await client.get("/users?export=csv")
    assert r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    assert "'=HYPERLINK" in r.text  # formula injection neutralised
    att = await client.get("/attempts?export=csv")
    assert "player_two" in att.text and "owner_one" in att.text


async def test_user_text_is_escaped(client: httpx.AsyncClient) -> None:
    await login(client)
    html = (await client.get("/users/3")).text
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html


def test_jalali_conversion() -> None:
    assert gregorian_to_jalali(2025, 3, 21) == (1404, 1, 1)
    assert gregorian_to_jalali(2026, 11, 30) == (1405, 9, 9)
    assert gregorian_to_jalali(2024, 3, 20) == (1403, 1, 1)
    assert date(2026, 11, 30)  # sanity


async def test_sources_page_counts_campaigns(client: httpx.AsyncClient) -> None:
    await login(client)
    html = (await client.get("/sources")).text
    assert "کمپین: insta1" in html and "قبل از ردیابی" in html and "?start=src_" in html
    only = (await client.get("/users?source=src:insta1")).text
    assert "owner_one" in only and "player_two" not in only


async def test_quiz_page_keeps_deleted_prizes_and_admin_can_remove(client: httpx.AsyncClient) -> None:
    await login(client)
    html = (await client.get("/quizzes/1")).text
    assert "کد تخفیف SECRET1" in html and "حذف‌شده (سازنده)" in html  # still visible to the admin
    token = re.search(r'name="csrf" value="([^"]+)"', html)
    assert token
    r = await client.post("/assets/2/remove", data={"csrf": token.group(1)})
    assert r.status_code == 303
    assert "حذف‌شده (مدیر)" in (await client.get("/quizzes/1")).text
    assert (await client.get("/assets/1")).status_code == 404  # a text prize has no file to stream
    assert (await client.post("/assets/2/remove", data={"csrf": "bad"})).status_code == 303  # CSRF → login


async def test_province_map(client: httpx.AsyncClient) -> None:
    await login(client)
    html = (await client.get("/map")).text
    assert html.count("<path ") == 31  # every province drawn
    assert "تهران: ۲ کاربر" in html and "اصفهان: ۱ کاربر" in html and "یزد: ۰ کاربر" in html
    assert 'class="lv5"' in html and 'href="/users?province=thr"' in html
    female = (await client.get("/map?sex=female")).text
    assert "تهران: ۱ کاربر" in female and "اصفهان: ۰ کاربر" in female
    assert (await client.get("/map?sex=robot&period=x")).status_code == 200  # bad filters ignored


def test_activity_chart_bars_are_not_restyled_by_other_pages() -> None:
    """The home chart sizes `.bar` with `.hNN`; a later bare `.bar {height: …}` rule broke it once."""
    from pathlib import Path

    css = (Path(__file__).parents[1] / "dashboard/static/style.css").read_text()
    assert not re.search(r"(^|\})\s*\.bar\s*[{,]", css, re.MULTILINE)


async def test_admin_sets_limits_for_one_user(client: httpx.AsyncClient) -> None:
    await login(client)
    html = (await client.get("/users/3")).text
    assert "محدودیت‌های اختصاصی" in html and 'name="lim_daily_attempts" value=""' in html
    token = re.search(r'name="csrf" value="([^"]+)"', html)
    assert token
    data = {"csrf": token.group(1), "action": "limits", "lim_daily_attempts": "۵۰", "lim_max_questions": ""}
    assert (await client.post("/users/3/action", data=data)).status_code == 303
    html = (await client.get("/users/3")).text
    assert 'name="lim_daily_attempts" value="50"' in html and 'name="lim_max_questions" value=""' in html
    assert 'name="lim_daily_attempts" value=""' in (await client.get("/users/2")).text  # others untouched
    bad = {**data, "lim_daily_attempts": "100000"}  # outside the setting's range
    r = await client.post("/users/3/action", data=bad)
    assert "m=invalid" in r.headers["location"]
    data["lim_daily_attempts"] = ""  # cleared → back to the global setting
    await client.post("/users/3/action", data=data)
    assert 'name="lim_daily_attempts" value=""' in (await client.get("/users/3")).text
