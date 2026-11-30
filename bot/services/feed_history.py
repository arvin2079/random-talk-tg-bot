"""The user's current «line» of random quizzes, so «⏮ قبلی» / «⏭ بعدی» walk the same sequence.

Each tap on «🎲 حل کوییز» starts a new line (a fresh random order, using the user's filters).
Within a line, going back and then forward again shows the same quizzes in the same order; a new
random quiz is only drawn when the user moves past the end. Kept in Redis for a day.
"""

import json
from dataclasses import dataclass, field

from redis.asyncio import Redis

MAX_ITEMS = 50
TTL_SECONDS = 24 * 3600


@dataclass
class Line:
    items: list[int] = field(default_factory=list)
    pos: int = -1  # index of the card currently shown; -1 = nothing yet

    def locate(self, quiz_id: int) -> None:
        """Sync the cursor with the card the user pressed a button on (they may use an older message)."""
        if quiz_id in self.items:
            self.pos = len(self.items) - 1 - self.items[::-1].index(quiz_id)

    def append(self, quiz_id: int) -> None:
        del self.items[self.pos + 1 :]  # moving past the end: nothing ahead to keep
        self.items.append(quiz_id)
        if len(self.items) > MAX_ITEMS:
            self.items = self.items[-MAX_ITEMS:]
        self.pos = len(self.items) - 1


def _key(user_id: int) -> str:
    return f"feed_line:{user_id}"


async def load(redis: Redis, user_id: int) -> Line:
    raw = await redis.get(_key(user_id))
    if not raw:
        return Line()
    try:
        data = json.loads(raw)
        items = [int(x) for x in data["items"]][-MAX_ITEMS:]
        pos = int(data["pos"])
    except (ValueError, KeyError, TypeError):
        return Line()
    return Line(items, min(max(pos, -1), len(items)))  # len(items) = past the end


async def save(redis: Redis, user_id: int, line: Line) -> None:
    await redis.set(_key(user_id), json.dumps({"items": line.items, "pos": line.pos}), ex=TTL_SECONDS)


async def reset(redis: Redis, user_id: int) -> None:
    await redis.delete(_key(user_id))
