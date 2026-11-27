from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from database.session import get_db as _get_db

__all__ = ["get_db"]


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async for session in _get_db():
        yield session
