"""Display helpers for the dashboard: Jalali (Persian) dates, Persian digits, relative times."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
JALALI_MONTHS = [
    "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
    "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند",
]  # fmt: skip


def gregorian_to_jalali(gy: int, gm: int, gd: int) -> tuple[int, int, int]:
    """Standard arithmetic conversion (valid for the modern era)."""
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = 355666 + 365 * gy + (gy2 + 3) // 4 - (gy2 + 99) // 100 + (gy2 + 399) // 400 + gd + g_d_m[gm - 1]
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm, jd = 1 + days // 31, 1 + days % 31
    else:
        jm, jd = 7 + (days - 186) // 30, 1 + (days - 186) % 30
    return jy, jm, jd


def fa(value: object) -> str:
    return str(value).translate(_FA_DIGITS)


class Formatter:
    def __init__(self, tz: str) -> None:
        self.tz = ZoneInfo(tz)

    def _local(self, dt: datetime) -> datetime:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(self.tz)

    def jdate(self, dt: datetime | date | None) -> str:
        if dt is None:
            return "—"
        d = self._local(dt) if isinstance(dt, datetime) else dt
        y, m, day = gregorian_to_jalali(d.year, d.month, d.day)
        return fa(f"{y}/{m:02d}/{day:02d}")

    def jdatetime(self, dt: datetime | None) -> str:
        if dt is None:
            return "—"
        local = self._local(dt)
        return f"{self.jdate(local)} {fa(local.strftime('%H:%M'))}"

    def jlong(self, d: date) -> str:
        y, m, day = gregorian_to_jalali(d.year, d.month, d.day)
        return fa(f"{day} {JALALI_MONTHS[m - 1]}")

    def ago(self, dt: datetime | None) -> str:
        if dt is None:
            return "—"
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        secs = int((datetime.now(UTC) - dt).total_seconds())
        if secs < 60:
            return "همین حالا"
        if secs < 3600:
            return fa(f"{secs // 60} دقیقه پیش")
        if secs < 86400:
            return fa(f"{secs // 3600} ساعت پیش")
        if secs < 30 * 86400:
            return fa(f"{secs // 86400} روز پیش")
        return self.jdate(dt)
