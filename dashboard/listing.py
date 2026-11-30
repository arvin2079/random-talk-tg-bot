"""Generic server-side listing: search, filters, sorting, pagination and CSV export for dashboard tables."""

import csv
import io
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlencode

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.datastructures import QueryParams

PER_PAGE_OPTIONS = (25, 50, 100)
MAX_CSV_ROWS = 50_000


@dataclass
class ListParams:
    q: str = ""
    sort: str = ""
    dir: str = "desc"
    page: int = 1
    per: int = 25
    filters: dict[str, str] = field(default_factory=dict)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.per


def parse_params(
    qp: QueryParams,
    *,
    sorts: Iterable[str],
    default_sort: str,
    filters: Mapping[str, Iterable[str] | None],
    default_dir: str = "desc",
) -> ListParams:
    """Whitelist everything taken from the query string."""
    sort = qp.get("sort", default_sort)
    if sort not in set(sorts):
        sort = default_sort
    direction = qp.get("dir", default_dir)
    if direction not in ("asc", "desc"):
        direction = default_dir
    page_raw, per_raw = qp.get("page", "1"), qp.get("per", "25")
    page = max(int(page_raw), 1) if page_raw.isdigit() and len(page_raw) < 7 else 1
    per = int(per_raw) if per_raw.isdigit() and int(per_raw) in PER_PAGE_OPTIONS else 25
    chosen: dict[str, str] = {}
    for key, allowed in filters.items():
        value = qp.get(key, "").strip()[:64]
        if not value:
            continue
        if allowed is None or value in set(allowed):
            chosen[key] = value
    return ListParams(
        q=qp.get("q", "").strip()[:100], sort=sort, dir=direction, page=page, per=per, filters=chosen
    )


def like(col: Any, q: str) -> Any:
    """Case-insensitive substring match, with LIKE wildcards in user input escaped."""
    esc = q.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return func.lower(col).like(f"%{esc}%", escape="\\")


def apply_sort(stmt: Any, columns: Mapping[str, Any], p: ListParams) -> Any:
    col = columns[p.sort]
    return stmt.order_by(col.desc().nulls_last() if p.dir == "desc" else col.asc().nulls_last())


async def paginate(session: AsyncSession, stmt: Any, p: ListParams) -> tuple[list[Any], int]:
    total = int(
        (await session.execute(select(func.count()).select_from(stmt.order_by(None).subquery()))).scalar_one()
    )
    rows = (await session.execute(stmt.offset(p.offset).limit(p.per))).all()
    return list(rows), total


@dataclass
class Page:
    rows: list[Any]
    total: int
    params: ListParams

    @property
    def pages(self) -> int:
        return max((self.total + self.params.per - 1) // self.params.per, 1)


def query_string(p: ListParams, **overrides: Any) -> str:
    """Rebuild the current listing URL with some values changed (used by sort headers and pager)."""
    data: dict[str, Any] = {"q": p.q, "sort": p.sort, "dir": p.dir, "page": p.page, "per": p.per, **p.filters}
    data.update(overrides)
    return "?" + urlencode({k: v for k, v in data.items() if v not in ("", None)})


def _csv_safe(value: Any) -> str:
    """Prevent spreadsheet formula injection (cells starting with = + - @ or control chars)."""
    s = "" if value is None else str(value)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


def to_csv(header: list[str], rows: Iterable[Iterable[Any]]) -> str:
    buf = io.StringIO()
    buf.write("﻿")  # BOM so Excel opens UTF-8 Persian text correctly
    w = csv.writer(buf)
    w.writerow(header)
    for row in rows:
        w.writerow([_csv_safe(v) for v in row])
    return buf.getvalue()
