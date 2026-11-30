"""Dashboard authentication: password hashing, anti-dictionary login rule, lockouts, sessions, CSRF."""

import asyncio
import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass

from redis.asyncio import Redis

# ---------------------------------------------------------------- password hashing (scrypt, stdlib)
# Format avoids "$" so it is safe inside .env files read by docker compose.
_N, _R, _P = 2**15, 8, 1
_MAXMEM = 64 * 1024 * 1024


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, maxmem=_MAXMEM, dklen=32)
    return f"scrypt:{_N}:{_R}:{_P}:{_b64(salt)}:{_b64(dk)}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algo, n, r, p, salt, expected = encoded.split(":")
        if algo != "scrypt":
            return False
        dk = hashlib.scrypt(
            password.encode(), salt=_unb64(salt), n=int(n), r=int(r), p=int(p), maxmem=_MAXMEM, dklen=32
        )
        return hmac.compare_digest(dk, _unb64(expected))
    except (ValueError, TypeError):
        return False


async def verify_password_async(password: str, encoded: str) -> bool:
    # scrypt is deliberately slow; keep it off the event loop.
    return await asyncio.to_thread(verify_password, password, encoded)


# ---------------------------------------------------------------- login guard
class LoginResult:
    OK = "ok"
    REJECTED = "rejected"  # wrong credentials, or first correct password after a wrong one
    LOCKED = "locked"  # this IP made too many failed attempts


@dataclass(frozen=True)
class GuardPolicy:
    ip_max_failures: int = 5  # failed attempts per IP …
    ip_window: int = 15 * 60  # … within this window …
    ip_lock: int = 15 * 60  # … lock that IP for this long
    taint_ttl: int = 24 * 3600  # how long a wrong attempt keeps the "enter it twice" rule active
    fail_delay: float = 1.0  # slow down every failed attempt


class LoginGuard:
    """Anti-dictionary rule (requested): after ANY wrong password, the next correct password is
    rejected with the same generic error; only a second correct entry in a row logs in.
    An attacker who happens to hit the right password sees "wrong" and moves on.

    Combined with per-IP lockout, a delay on failures, and alerts.
    The "taint" is global (not per IP) so rotating IPs doesn't bypass it.
    """

    TAINT_KEY = "dash:login:tainted"

    def __init__(self, redis: Redis, policy: GuardPolicy | None = None) -> None:
        self.redis = redis
        self.p = policy or GuardPolicy()

    def _ip_fail_key(self, ip: str) -> str:
        return f"dash:login:fail:{ip}"

    def _ip_lock_key(self, ip: str) -> str:
        return f"dash:login:lock:{ip}"

    async def is_locked(self, ip: str) -> bool:
        return bool(await self.redis.exists(self._ip_lock_key(ip)))

    async def attempt(self, ip: str, credentials_ok: bool) -> str:
        if await self.is_locked(ip):
            return LoginResult.LOCKED

        if credentials_ok:
            tainted = await self.redis.delete(self.TAINT_KEY)  # consume the taint, if any
            if not tainted:
                await self.redis.delete(self._ip_fail_key(ip))
                return LoginResult.OK
            # First correct password after a wrong one: reject, but don't count it as a failure
            # (so the real admin isn't locked out by entering it twice).
            await asyncio.sleep(self.p.fail_delay)
            return LoginResult.REJECTED

        await self.redis.set(self.TAINT_KEY, "1", ex=self.p.taint_ttl)
        key = self._ip_fail_key(ip)
        fails = await self.redis.incr(key)
        if fails == 1:
            await self.redis.expire(key, self.p.ip_window)
        await asyncio.sleep(self.p.fail_delay)
        if fails >= self.p.ip_max_failures:
            await self.redis.set(self._ip_lock_key(ip), "1", ex=self.p.ip_lock)
            await self.redis.delete(key)
            return LoginResult.LOCKED
        return LoginResult.REJECTED


# ---------------------------------------------------------------- sessions
@dataclass
class Session:
    token_hash: str
    created: int
    csrf: str


class SessionStore:
    """Server-side sessions in Redis. The cookie holds a random token; Redis stores only its hash."""

    def __init__(self, redis: Redis, *, absolute_seconds: int, idle_seconds: int) -> None:
        self.redis = redis
        self.absolute = absolute_seconds
        self.idle = idle_seconds

    @staticmethod
    def _hash(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    async def create(self) -> tuple[str, Session]:
        token = secrets.token_urlsafe(32)
        s = Session(token_hash=self._hash(token), created=int(time.time()), csrf=secrets.token_urlsafe(32))
        await self.redis.set(
            f"dash:sess:{s.token_hash}", json.dumps({"created": s.created, "csrf": s.csrf}), ex=self.idle
        )
        return token, s

    async def get(self, token: str | None) -> Session | None:
        if not token or len(token) > 100:
            return None
        h = self._hash(token)
        raw = await self.redis.get(f"dash:sess:{h}")
        if not raw:
            return None
        data = json.loads(raw)
        if time.time() - int(data["created"]) > self.absolute:
            await self.redis.delete(f"dash:sess:{h}")
            return None
        await self.redis.expire(f"dash:sess:{h}", self.idle)  # sliding idle timeout
        return Session(token_hash=h, created=int(data["created"]), csrf=str(data["csrf"]))

    async def destroy(self, token: str | None) -> None:
        if token:
            await self.redis.delete(f"dash:sess:{self._hash(token)}")


def csrf_ok(expected: str, given: str | None) -> bool:
    return bool(given) and hmac.compare_digest(expected.encode(), (given or "").encode())
