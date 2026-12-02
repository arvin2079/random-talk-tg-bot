"""Quiz banners and prizes. Rows are never deleted: the current one has deleted_at = NULL."""

from datetime import UTC, datetime

from aiogram.types import Message
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import AssetKind, Quiz, QuizAsset

FILE_MEDIA = ("photo", "document", "video", "audio", "voice", "video_note", "animation")


async def current(session: AsyncSession, quiz_id: int, kind: str) -> QuizAsset | None:
    stmt = (
        select(QuizAsset)
        .where(QuizAsset.quiz_id == quiz_id, QuizAsset.kind == kind, QuizAsset.deleted_at.is_(None))
        .order_by(desc(QuizAsset.id))
        .limit(1)
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def prizes(session: AsyncSession, quiz_id: int) -> list[QuizAsset]:
    """A quiz can have several prize items (any mix of text, links and files), in the order added."""
    stmt = (
        select(QuizAsset)
        .where(
            QuizAsset.quiz_id == quiz_id, QuizAsset.kind == AssetKind.PRIZE, QuizAsset.deleted_at.is_(None)
        )
        .order_by(QuizAsset.id)
    )
    return list((await session.execute(stmt)).scalars().all())


async def add(session: AsyncSession, quiz: Quiz, asset: QuizAsset) -> QuizAsset:
    """Add one more item (prizes); nothing is replaced."""
    asset.quiz_id, asset.owner_id = quiz.id, quiz.owner_id
    session.add(asset)
    await session.flush()
    return asset


async def remove_item(session: AsyncSession, quiz_id: int, asset_id: int, *, by: str) -> bool:
    """Soft-remove one specific current item of this quiz (the row and the file stay)."""
    asset = await session.get(QuizAsset, asset_id)
    if asset is None or asset.quiz_id != quiz_id or asset.deleted_at is not None:
        return False
    asset.deleted_at, asset.deleted_by = datetime.now(UTC), by
    await session.flush()
    return True


async def history(session: AsyncSession, quiz_id: int) -> list[QuizAsset]:
    """Every banner/prize the quiz ever had, newest first (admin audit)."""
    stmt = select(QuizAsset).where(QuizAsset.quiz_id == quiz_id).order_by(desc(QuizAsset.id))
    return list((await session.execute(stmt)).scalars().all())


async def remove(session: AsyncSession, quiz_id: int, kind: str, *, by: str) -> bool:
    asset = await current(session, quiz_id, kind)
    if asset is None:
        return False
    asset.deleted_at, asset.deleted_by = datetime.now(UTC), by
    await session.flush()
    return True


def from_message(message: Message, *, kind: str, text_max: int) -> QuizAsset | None:
    """Build an (unsaved) asset from what the user sent; None if the message type isn't accepted.
    Banners must be photos; prizes may be text/link or any file."""
    caption = (message.caption or "")[:text_max] or None
    if message.photo:
        p = message.photo[-1]  # largest size
        return QuizAsset(kind=kind, media="photo", file_id=p.file_id, file_unique_id=p.file_unique_id,
                         size=p.file_size, text=caption)  # fmt: skip
    if kind == AssetKind.BANNER:
        return None
    for media in ("document", "video", "audio", "voice", "video_note", "animation"):
        obj = getattr(message, media, None)
        if obj is not None:
            return QuizAsset(
                kind=kind,
                media=media,
                file_id=obj.file_id,
                file_unique_id=obj.file_unique_id,
                file_name=getattr(obj, "file_name", None),
                mime=getattr(obj, "mime_type", None),
                size=getattr(obj, "file_size", None),
                text=caption,
            )
    if message.text:
        return QuizAsset(kind=kind, media="text", text=message.text[:text_max])
    return None


async def put(session: AsyncSession, quiz: Quiz, asset: QuizAsset) -> QuizAsset:
    """Make `asset` the current banner/prize; the previous one is kept, tagged «replaced»."""
    await remove(session, quiz.id, asset.kind, by="replaced")
    asset.quiz_id, asset.owner_id = quiz.id, quiz.owner_id
    session.add(asset)
    await session.flush()
    return asset
