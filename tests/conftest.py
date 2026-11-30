import os
import time
from collections.abc import AsyncIterator
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from bot.db.models import Base


class FakeRedis:
    """Minimal async Redis stand-in for unit tests."""

    def __init__(self) -> None:
        self.data: dict[str, Any] = {}
        self.expiry: dict[str, float] = {}

    def _alive(self, key: str) -> bool:
        exp = self.expiry.get(key)
        if exp is not None and exp < time.monotonic():
            self.data.pop(key, None)
            self.expiry.pop(key, None)
        return key in self.data

    async def get(self, key: str) -> Any:
        return self.data.get(key) if self._alive(key) else None

    async def set(self, key: str, value: Any, nx: bool = False, ex: int | None = None) -> bool | None:
        if nx and self._alive(key):
            return None
        self.data[key] = value
        if ex:
            self.expiry[key] = time.monotonic() + ex
        return True

    async def incr(self, key: str) -> int:
        v = int(await self.get(key) or 0) + 1
        self.data[key] = str(v)
        return v

    async def decr(self, key: str) -> int:
        v = int(await self.get(key) or 0) - 1
        self.data[key] = str(v)
        return v

    async def expire(self, key: str, seconds: int) -> bool:
        self.expiry[key] = time.monotonic() + seconds
        return True

    async def delete(self, *keys: str) -> int:
        n = 0
        for k in keys:
            n += int(self.data.pop(k, None) is not None)
        return n

    async def exists(self, key: str) -> int:
        return int(self._alive(key))

    def pipeline(self) -> "FakePipeline":
        return FakePipeline(self)


class FakePipeline:
    def __init__(self, r: FakeRedis) -> None:
        self.r = r
        self.ops: list[tuple[str, tuple[Any, ...]]] = []

    def incr(self, key: str) -> "FakePipeline":
        self.ops.append(("incr", (key,)))
        return self

    def expire(self, key: str, seconds: int) -> "FakePipeline":
        self.ops.append(("expire", (key, seconds)))
        return self

    async def execute(self) -> list[Any]:
        return [await getattr(self.r, name)(*args) for name, args in self.ops]


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    # SQLite by default; set TEST_DATABASE_URL (a throwaway Postgres DB!) to run against Postgres.
    engine = create_async_engine(os.environ.get("TEST_DATABASE_URL", "sqlite+aiosqlite:///:memory:"))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    sm = async_sessionmaker(engine, expire_on_commit=False)
    async with sm() as s:
        yield s
    await engine.dispose()
