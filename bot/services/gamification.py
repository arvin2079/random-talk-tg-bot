from enum import StrEnum
from math import isqrt

POINTS_PASS = 10  # answerer passed a quiz
POINTS_ATTEMPTED = 2  # someone attempted your quiz
POINTS_PASSED = 5  # someone passed your quiz
POINTS_REFERRAL = 5  # a friend you invited finished onboarding

_LEVEL_STEP = 25
MIN_ATTEMPTS_FOR_DIFFICULTY = 5


def level_for(points: int) -> int:
    """Level 1 at 0 pts, 2 at 25, 3 at 100, 4 at 225 … (quadratic thresholds)."""
    return 1 + isqrt(max(points, 0) // _LEVEL_STEP)


def points_for_level(level: int) -> int:
    return _LEVEL_STEP * (max(level, 1) - 1) ** 2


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
