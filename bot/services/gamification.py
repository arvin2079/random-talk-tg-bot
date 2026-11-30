"""Quiz difficulty badge from pass rate (there are no user points or levels)."""

from enum import StrEnum

MIN_ATTEMPTS_FOR_DIFFICULTY = 5


class Difficulty(StrEnum):
    NEW = "new"
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"
    LEGENDARY = "legendary"


def difficulty(attempts: int, passes: int) -> Difficulty:
    if attempts < MIN_ATTEMPTS_FOR_DIFFICULTY:
        return Difficulty.NEW
    rate = passes / attempts
    if rate >= 0.6:
        return Difficulty.EASY
    if rate >= 0.3:
        return Difficulty.MEDIUM
    if rate >= 0.1:
        return Difficulty.HARD
    return Difficulty.LEGENDARY
