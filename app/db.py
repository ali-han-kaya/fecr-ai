"""ULTRA DB — pool hardening, pre_ping, pool recycle, sağlık ve şema kontrolü."""
import asyncio
from pathlib import Path

from alembic.config import Config as AlembicConfig
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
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


# Lifespan şema kapısı: DB erişimi + Alembic head + zorunlu tablolar.
SCHEMA_CHECK_TIMEOUT_SECONDS = 10.0
REQUIRED_TABLES = frozenset({
    "alembic_version",
    "audit_logs",
    "human_reviews",
    "idempotency_keys",
    "impact_events",
    "needs",
    "organizations",
    "reviewers",
    "source_snapshots",
    "verification_checks",
})


def _alembic_head() -> str | None:
    """Diskteki Alembic head revizyonu; okunamazsa None (fail-closed)."""
    try:
        ini = Path(__file__).resolve().parent.parent / "alembic.ini"
        config = AlembicConfig(str(ini))
        config.set_main_option("script_location", str(ini.parent / "alembic"))
        return ScriptDirectory.from_config(config).get_current_head()
    except Exception:  # noqa: BLE001
        return None


async def check_schema() -> tuple[bool, str]:
    """Şema hazır mı? Ayrıntı sır içermez: durum + tablo/revizyon adları."""
    try:
        async with asyncio.timeout(SCHEMA_CHECK_TIMEOUT_SECONDS):
            async with engine.connect() as conn:
                result = await conn.execute(
                    text(
                        "SELECT tablename FROM pg_tables "
                        "WHERE schemaname = ANY(current_schemas(false))"
                    )
                )
                tables = set(result.scalars().all())
                missing = sorted(REQUIRED_TABLES - tables)
                if missing:
                    return False, "missing_tables:" + ",".join(missing)
                current = (
                    await conn.execute(text("SELECT version_num FROM alembic_version"))
                ).scalar_one_or_none()
    except TimeoutError:
        return False, "timeout"
    except Exception as exc:  # noqa: BLE001
        return False, f"schema_check_error:{type(exc).__name__}"

    head = _alembic_head()
    if head is None:
        return False, "alembic_head_unreadable"
    if current != head:
        return False, f"migration_mismatch:db={current or 'none'},head={head}"
    return True, "ok"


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
