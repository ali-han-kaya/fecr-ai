"""ULTRA DB — pool hardening, pre_ping, pool recycle, sağlık kontrolü."""
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text
from .config import DATABASE_URL, IS_PROD

# ULTRA: prod pool ayarları sıkı, dev rahat
_engine_kwargs = dict(echo=False, pool_pre_ping=True)
if IS_PROD:
    _engine_kwargs.update(pool_size=10, max_overflow=20, pool_recycle=3600, pool_timeout=30)
else:
    _engine_kwargs.update(pool_size=5, max_overflow=10)

engine = create_async_engine(DATABASE_URL, **_engine_kwargs)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with SessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def check_db_health() -> bool:
    """ULTRA: /health DB ping."""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False