import asyncio
from collections.abc import AsyncGenerator
from typing import Any

import structlog
from pgvector.sqlalchemy import Vector
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from database.config import get_database_settings

logger = structlog.get_logger()


# Allow Vector column compilation in SQLite fallback
@compiles(Vector, "sqlite")
def compile_vector_sqlite(element, compiler, **kw):
    return "JSON"


class Base(DeclarativeBase):
    pass


settings = get_database_settings()

engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,
    pool_pre_ping=True,
)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

sync_engine = None
sync_session_factory = None
is_fallback = False


class AsyncWrapperSession:
    """Wraps synchronous SQLite session to provide async interface compatible with AsyncSession."""

    def __init__(self, sync_session):
        self._sync = sync_session

    async def execute(self, statement, *args, **kwargs):
        return self._sync.execute(statement, *args, **kwargs)

    async def commit(self):
        return self._sync.commit()

    async def delete(self, instance):
        return self._sync.delete(instance)

    async def flush(self):
        return self._sync.flush()

    def add(self, instance):
        return self._sync.add(instance)

    def get_bind(self):
        return self._sync.get_bind()

    def close(self):
        return self._sync.close()


async def get_db() -> AsyncGenerator[Any, None]:
    if is_fallback and sync_session_factory:
        sync_sess = sync_session_factory()
        wrapper = AsyncWrapperSession(sync_sess)
        try:
            yield wrapper
        finally:
            wrapper.close()
    else:
        async with async_session_factory() as session:
            try:
                yield session
            finally:
                await session.close()


async def init_db() -> None:
    """Verify database connectivity, enable pgvector if Postgres, or fallback to SQLite."""
    global engine, async_session_factory, sync_engine, sync_session_factory, is_fallback
    import database.models  # noqa: F401

    try:
        # Try quick connection check to configured Postgres
        async with asyncio.timeout(1.5):
            async with engine.begin() as conn:
                await conn.execute(text("SELECT 1"))
                await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                await conn.run_sync(Base.metadata.create_all)
                logger.info("database_connected", dialect="postgresql")
    except Exception as exc:
        logger.warning("postgres_unavailable_using_sqlite_fallback", error=str(exc))
        # Fallback using built-in sqlite3 driver (no external dependencies required)
        sync_engine = create_engine("sqlite:///./ares_dev.db", echo=settings.debug)
        sync_session_factory = sessionmaker(sync_engine, expire_on_commit=False)
        Base.metadata.create_all(sync_engine)
        is_fallback = True
        logger.info("database_initialized", dialect="sqlite")


async def check_db_connection() -> bool:
    if is_fallback:
        return True
    try:
        async with asyncio.timeout(1.5):
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return True
    except Exception:
        return False
