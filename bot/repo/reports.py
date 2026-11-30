from sqlalchemy import desc, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import Block, Report

REASONS = ("spam", "abuse", "fake", "other")


async def add_report(session: AsyncSession, reporter_id: int, target_id: int, reason: str) -> bool:
    """Returns False if this reporter already reported this target."""
    stmt = select(Report.id).where(Report.reporter_id == reporter_id, Report.target_id == target_id)
    if (await session.execute(stmt)).first():
        return False
    session.add(Report(reporter_id=reporter_id, target_id=target_id, reason=reason, status="open"))
    await session.flush()
    return True


async def open_count(session: AsyncSession, target_id: int) -> int:
    stmt = (
        select(func.count()).select_from(Report).where(Report.target_id == target_id, Report.status == "open")
    )
    return int((await session.execute(stmt)).scalar_one())


async def open_grouped(session: AsyncSession, limit: int = 10) -> list[tuple[int, int]]:
    stmt = (
        select(Report.target_id, func.count().label("n"))
        .where(Report.status == "open")
        .group_by(Report.target_id)
        .order_by(desc("n"))
        .limit(limit)
    )
    return [(r[0], int(r[1])) for r in (await session.execute(stmt)).all()]


async def reasons_for(session: AsyncSession, target_id: int) -> dict[str, int]:
    stmt = (
        select(Report.reason, func.count())
        .where(Report.target_id == target_id, Report.status == "open")
        .group_by(Report.reason)
    )
    return {r[0]: int(r[1]) for r in (await session.execute(stmt)).all()}


async def resolve(session: AsyncSession, target_id: int, status: str) -> None:
    await session.execute(
        update(Report).where(Report.target_id == target_id, Report.status == "open").values(status=status)
    )


async def add_block(session: AsyncSession, user_id: int, blocked_id: int) -> None:
    if await session.get(Block, (user_id, blocked_id)) is None:
        session.add(Block(user_id=user_id, blocked_id=blocked_id))
        await session.flush()
