"""Redis-backed daily quotas, cooldowns and locks."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from redis.asyncio import Redis


class Clock:
    def __init__(self, tz: str) -> None:
        self.tz = ZoneInfo(tz)

    def now_local(self) -> datetime:
        return datetime.now(self.tz)

    def day_key(self) -> str:
        return self.now_local().strftime("%Y%m%d")

    def seconds_until_reset(self) -> int:
        now = self.now_local()
        tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        return max(int((tomorrow - now).total_seconds()), 1)


class Limits:
    def __init__(self, redis: Redis, clock: Clock) -> None:
        self.redis = redis
        self.clock = clock

    def _key(self, kind: str, user_id: int) -> str:
        return f"quota:{kind}:{user_id}:{self.clock.day_key()}"

    async def used(self, kind: str, user_id: int) -> int:
        v = await self.redis.get(self._key(kind, user_id))
        return int(v) if v else 0

    async def consume(self, kind: str, user_id: int) -> int:
        key = self._key(kind, user_id)
        pipe = self.redis.pipeline()
        pipe.incr(key)
        pipe.expire(key, 2 * 86400)
        count, _ = await pipe.execute()
        return int(count)

    async def try_consume(self, kind: str, user_id: int, limit: int) -> bool:
        """Atomically consume one unit if under the limit."""
        count = await self.consume(kind, user_id)
        if count > limit:
            await self.redis.decr(self._key(kind, user_id))
            return False
        return True

    async def cooldown(self, key: str, seconds: int) -> bool:
        """True if allowed (and starts the cooldown), False while cooling down."""
        return bool(await self.redis.set(f"cd:{key}", "1", nx=True, ex=max(seconds, 1)))

    async def acquire_lock(self, key: str, ttl: int = 90) -> bool:
        return bool(await self.redis.set(f"lock:{key}", "1", nx=True, ex=ttl))

    async def release_lock(self, key: str) -> None:
        await self.redis.delete(f"lock:{key}")
