"""Startup şema kapısı ve .env bağlama sözleşmesi."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app import db
from app import config
from app import main
from app.routers import health
from app.services import state_machine
from app.utils import idempotency, source


class _FakeResult:
    def __init__(self, rows=None, value=None):
        self._rows = rows or []
        self._value = value

    def scalars(self):
        return self

    def all(self):
        return list(self._rows)

    def scalar_one_or_none(self):
        return self._value


class _FakeConn:
    def __init__(self, tables, version, error=None):
        self._tables = tables
        self._version = version
        self._error = error
        self._calls = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def execute(self, stmt):
        if self._error:
            raise self._error
        self._calls += 1
        if self._calls == 1:
            return _FakeResult(rows=self._tables)
        return _FakeResult(value=self._version)


class _FakeEngine:
    def __init__(self, conn):
        self._conn = conn

    def connect(self):
        return self._conn


def _patch_engine(monkeypatch, tables, version, error=None):
    monkeypatch.setattr(db, "engine", _FakeEngine(_FakeConn(tables, version, error)))
    monkeypatch.setattr(db, "_alembic_head", lambda: "0001_initial")


def test_alembic_head_is_readable():
    assert db._alembic_head() == "0001_initial"


@pytest.mark.asyncio
async def test_schema_check_ok(monkeypatch):
    _patch_engine(monkeypatch, db.REQUIRED_TABLES, "0001_initial")
    assert await db.check_schema() == (True, "ok")


@pytest.mark.asyncio
async def test_schema_check_missing_table(monkeypatch):
    _patch_engine(monkeypatch, db.REQUIRED_TABLES - {"needs"}, "0001_initial")
    assert await db.check_schema() == (False, "missing_tables:needs")


@pytest.mark.asyncio
async def test_schema_check_migration_mismatch(monkeypatch):
    _patch_engine(monkeypatch, db.REQUIRED_TABLES, "0000_old")
    assert await db.check_schema() == (
        False,
        "migration_mismatch:db=0000_old,head=0001_initial",
    )


@pytest.mark.asyncio
async def test_schema_check_db_error(monkeypatch):
    _patch_engine(monkeypatch, set(), None, error=RuntimeError("boom"))
    assert await db.check_schema() == (False, "schema_check_error:RuntimeError")


@pytest.mark.asyncio
async def test_schema_check_head_unreadable(monkeypatch):
    _patch_engine(monkeypatch, db.REQUIRED_TABLES, "0001_initial")
    monkeypatch.setattr(db, "_alembic_head", lambda: None)
    assert await db.check_schema() == (False, "alembic_head_unreadable")


@pytest.mark.asyncio
async def test_lifespan_marks_startup_when_schema_ok(monkeypatch):
    async def ok():
        return True, "ok"

    monkeypatch.setattr(main, "check_schema", ok)
    monkeypatch.setattr(main, "IS_PROD", False)
    monkeypatch.setattr(health, "_startup_complete", False)

    async with main.lifespan(main.app):
        assert health._startup_complete is True


@pytest.mark.asyncio
async def test_lifespan_prod_fails_closed_on_bad_schema(monkeypatch):
    async def bad():
        return False, "missing_tables:needs"

    monkeypatch.setattr(main, "check_schema", bad)
    monkeypatch.setattr(main, "IS_PROD", True)
    monkeypatch.setattr(config, "ADMIN_API_KEY", "test-admin-key")
    monkeypatch.setattr(health, "_startup_complete", False)

    with pytest.raises(RuntimeError, match="schema not ready"):
        async with main.lifespan(main.app):
            pass
    assert health._startup_complete is False


@pytest.mark.asyncio
async def test_lifespan_dev_continues_on_bad_schema(monkeypatch):
    async def bad():
        return False, "missing_tables:needs"

    monkeypatch.setattr(main, "check_schema", bad)
    monkeypatch.setattr(main, "IS_PROD", False)
    monkeypatch.setattr(health, "_startup_complete", False)

    async with main.lifespan(main.app):
        assert health._startup_complete is False


def test_env_limits_are_bound_to_config():
    assert state_machine.FRESHNESS_DAYS == config.FRESHNESS_DAYS
    assert idempotency.IDEMPOTENCY_TTL_HOURS == config.IDEMPOTENCY_TTL_HOURS
    assert source.SNAPSHOT_FETCH_TIMEOUT == config.SNAPSHOT_FETCH_TIMEOUT
    assert source.SNAPSHOT_MAX_BYTES == config.SNAPSHOT_MAX_BYTES
    assert "API_KEY" not in dir(config)
    assert config.FRESHNESS_DAYS > 0
    assert config.IDEMPOTENCY_TTL_HOURS > 0
    assert config.SNAPSHOT_FETCH_TIMEOUT > 0
    assert config.SNAPSHOT_MAX_BYTES > 0


def test_positive_int_rejects_non_positive(monkeypatch):
    monkeypatch.setenv("FECR_TEST_LIMIT", "0")
    with pytest.raises(ValueError, match="FECR_TEST_LIMIT"):
        config._positive_int("FECR_TEST_LIMIT", "1")

    monkeypatch.setenv("FECR_TEST_LIMIT", "-3")
    with pytest.raises(ValueError, match="FECR_TEST_LIMIT"):
        config._positive_int("FECR_TEST_LIMIT", "1")

    monkeypatch.setenv("FECR_TEST_LIMIT", "abc")
    with pytest.raises(ValueError, match="FECR_TEST_LIMIT"):
        config._positive_int("FECR_TEST_LIMIT", "1")

    monkeypatch.setenv("FECR_TEST_LIMIT", "5")
    assert config._positive_int("FECR_TEST_LIMIT", "1") == 5


def test_probe_paths_are_exempt_from_rate_limit(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    async def ok():
        return True

    monkeypatch.setattr(db, "check_db_health", ok)
    monkeypatch.setattr(health, "check_db_health", ok)
    client = TestClient(app)

    for _ in range(70):
        assert client.get("/ready").status_code == 200
    for _ in range(70):
        assert client.get("/health/ready").status_code == 200
        assert client.get("/health/live").status_code == 200


def test_freshness_uses_configured_days(monkeypatch):
    monkeypatch.setattr(state_machine, "FRESHNESS_DAYS", 2)
    now = datetime.now(timezone.utc)
    assert state_machine.is_fresh(now - timedelta(days=2), now) is True
    assert state_machine.is_fresh(now - timedelta(days=2, seconds=1), now) is False


@pytest.mark.asyncio
async def test_idempotency_uses_configured_ttl(monkeypatch):
    monkeypatch.setattr(idempotency, "IDEMPOTENCY_TTL_HOURS", 2)
    session = AsyncMock()
    session.add = MagicMock()
    session.flush = AsyncMock()

    before = datetime.now(timezone.utc)
    await idempotency.store_response(session, "a" * 16, "POST /api/v1/needs", {}, 201)
    record = session.add.call_args.args[0]
    assert (
        timedelta(hours=1, minutes=59)
        < record.expires_at - before
        <= timedelta(hours=2, seconds=1)
    )


@pytest.mark.asyncio
async def test_snapshot_uses_configured_limits(monkeypatch):
    class _Response:
        status_code = 200
        content = b"abcdefghij"

    class _Client:
        def __init__(self, *args, **kwargs):
            assert kwargs["timeout"] == 3

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def get(self, *args, **kwargs):
            return _Response()

    monkeypatch.setattr(source, "SNAPSHOT_FETCH_TIMEOUT", 3)
    monkeypatch.setattr(source, "SNAPSHOT_MAX_BYTES", 4)
    monkeypatch.setattr(source.httpx, "AsyncClient", _Client)

    content, error = await source._auto_fetch("https://example.org")
    assert error == ""
    assert content == "abcd"
