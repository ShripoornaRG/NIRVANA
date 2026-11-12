"""
Async SQLAlchemy engine + session factory.
Tables are created / migrated via Alembic; this module only manages
the connection pool used at runtime.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

try:
    engine = create_async_engine(
        settings.DATABASE_URL,
        echo=False,
        pool_pre_ping=True,
        connect_args={"timeout": 1.0, "command_timeout": 2.0},
    )
    AsyncSessionLocal = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )
except Exception:
    engine = None
    AsyncSessionLocal = None

# ---------------------------------------------------------------------------
# Base model class for all ORM models
# ---------------------------------------------------------------------------


class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# FastAPI dependency
# ---------------------------------------------------------------------------

class DummyAsyncSession:
    """Fallback session used when database is offline or unconfigured."""
    is_offline: bool = True
    async def execute(self, *args, **kwargs):
        raise ConnectionError("Database is offline or not configured.")
    async def commit(self):
        pass
    async def rollback(self):
        pass
    async def close(self):
        pass
    def add(self, *args, **kwargs):
        pass
    def add_all(self, *args, **kwargs):
        pass


async def get_db() -> AsyncSession:  # type: ignore[return]
    """Yield an async database session and close it when the request ends."""
    if AsyncSessionLocal is None:
        yield DummyAsyncSession()  # type: ignore[misc]
        return
    try:
        async with AsyncSessionLocal() as session:
            yield session
    except Exception:
        yield DummyAsyncSession()  # type: ignore[misc]
