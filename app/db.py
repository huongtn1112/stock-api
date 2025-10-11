"""Database configuration and utilities."""
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    create_async_engine,
    async_sessionmaker,
)
from sqlalchemy.orm import declarative_base

from app.settings import settings

# Convert postgres:// to postgresql+psycopg://
database_url = settings.DATABASE_URL.replace(
    "postgres://", "postgresql+psycopg://"
)

# Create async engine - OPTIMIZED FOR FREE TIER
# Free tier: 1 CPU, 1GB RAM → Keep connections minimal
engine = create_async_engine(
    database_url,
    echo=False,
    pool_pre_ping=True,
    pool_size=3,           # Giảm từ 10 → 3 (free tier)
    max_overflow=5,        # Giảm từ 20 → 5
    pool_timeout=30,       # Timeout sau 30s
    pool_recycle=3600,     # Recycle connections sau 1h
)

# Create async session factory
async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

Base = declarative_base()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency for getting async database session."""
    async with async_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()


@asynccontextmanager
async def run_in_tx():
    """Context manager for running operations in a transaction."""
    async with async_session_maker() as session:
        async with session.begin():
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
