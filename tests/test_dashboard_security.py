import pytest

from dashboard.security import (
    GuardPolicy,
    LoginGuard,
    LoginResult,
    SessionStore,
    csrf_ok,
    hash_password,
    verify_password,
)
from tests.conftest import FakeRedis

FAST = GuardPolicy(fail_delay=0)


def test_hash_roundtrip_and_format() -> None:
    h = hash_password("correct horse battery")
    assert "$" not in h  # safe inside docker-compose .env files
    assert verify_password("correct horse battery", h)
    assert not verify_password("correct horse batterY", h)
    assert not verify_password("x", "garbage")
    assert hash_password("same") != hash_password("same")  # salted


async def test_clean_login_ok(redis: FakeRedis) -> None:
    g = LoginGuard(redis, FAST)  # type: ignore[arg-type]
    assert await g.attempt("1.1.1.1", True) == LoginResult.OK


async def test_first_correct_after_wrong_is_rejected(redis: FakeRedis) -> None:
    """The requested anti-dictionary rule."""
    g = LoginGuard(redis, FAST)  # type: ignore[arg-type]
    assert await g.attempt("1.1.1.1", False) == LoginResult.REJECTED  # wrong
    assert await g.attempt("1.1.1.1", True) == LoginResult.REJECTED  # correct, but rejected
    assert await g.attempt("1.1.1.1", True) == LoginResult.OK  # correct again → in


async def test_rule_repeats_after_every_wrong(redis: FakeRedis) -> None:
    g = LoginGuard(redis, FAST)  # type: ignore[arg-type]
    for _ in range(2):
        assert await g.attempt("1.1.1.1", False) == LoginResult.REJECTED
        assert await g.attempt("1.1.1.1", True) == LoginResult.REJECTED
        assert await g.attempt("1.1.1.1", False) == LoginResult.REJECTED
        assert await g.attempt("1.1.1.1", True) == LoginResult.REJECTED
        await redis.delete("dash:login:fail:1.1.1.1")  # stay under the lockout for this test
    assert await g.attempt("1.1.1.1", True) == LoginResult.OK


async def test_taint_is_global_not_per_ip(redis: FakeRedis) -> None:
    """A dictionary attack from one IP also protects against a hit from another IP."""
    g = LoginGuard(redis, FAST)  # type: ignore[arg-type]
    assert await g.attempt("6.6.6.6", False) == LoginResult.REJECTED
    assert await g.attempt("7.7.7.7", True) == LoginResult.REJECTED
    assert await g.attempt("7.7.7.7", True) == LoginResult.OK


async def test_ip_lockout(redis: FakeRedis) -> None:
    g = LoginGuard(redis, FAST)  # type: ignore[arg-type]
    for _ in range(FAST.ip_max_failures - 1):
        assert await g.attempt("6.6.6.6", False) == LoginResult.REJECTED
    assert await g.attempt("6.6.6.6", False) == LoginResult.LOCKED
    # Even the right password from a locked IP is refused.
    assert await g.attempt("6.6.6.6", True) == LoginResult.LOCKED
    # Another IP isn't locked (but must enter the right password twice, see above).
    assert await g.attempt("1.1.1.1", True) == LoginResult.REJECTED
    assert await g.attempt("1.1.1.1", True) == LoginResult.OK


async def test_double_correct_does_not_count_toward_lockout(redis: FakeRedis) -> None:
    g = LoginGuard(redis, FAST)  # type: ignore[arg-type]
    for _ in range(FAST.ip_max_failures - 1):
        await g.attempt("1.1.1.1", False)
    assert await g.attempt("1.1.1.1", True) == LoginResult.REJECTED  # not a failure
    assert await g.attempt("1.1.1.1", True) == LoginResult.OK


async def test_sessions(redis: FakeRedis) -> None:
    store = SessionStore(redis, absolute_seconds=3600, idle_seconds=600)  # type: ignore[arg-type]
    token, s = await store.create()
    got = await store.get(token)
    assert got is not None and got.csrf == s.csrf
    assert not any(token in k for k in redis.data)  # only the hash is stored
    assert await store.get("forged") is None
    assert await store.get(None) is None
    await store.destroy(token)
    assert await store.get(token) is None


async def test_session_absolute_expiry(redis: FakeRedis) -> None:
    store = SessionStore(redis, absolute_seconds=-1, idle_seconds=600)  # type: ignore[arg-type]
    token, _ = await store.create()
    assert await store.get(token) is None


@pytest.mark.parametrize(
    ("expected", "given", "ok"),
    [("abc", "abc", True), ("abc", "abd", False), ("abc", None, False), ("abc", "", False)],
)
def test_csrf(expected: str, given: str | None, ok: bool) -> None:
    assert csrf_ok(expected, given) is ok
