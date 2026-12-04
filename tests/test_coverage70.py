
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4, UUID
from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient

# Helper to create mock Need etc
def make_need():
    from app.models.enums import NeedStatus, CheckType, CheckStatus, Decision
    m = MagicMock()
    m.id = uuid4()
    m.organization_id = uuid4()
    m.title = "Test ihtiyaci"
    m.description = "Aciklama"
    m.quantity = 10
    m.unit = "ogun"
    m.cost_estimate = 100
    m.currency = "EUR"
    m.source_type = MagicMock(value="organization_provided")
    m.source_type.value = "organization_provided"
    m.source_url = "https://example.org/needs/1"
    m.source_snapshot_id = uuid4()
    m.requester_ref = "REQ-123"
    m.is_demo = False
    m.status = MagicMock(value="SUBMITTED")
    m.status.value = "SUBMITTED"
    m.created_at = datetime.now(timezone.utc)
    m.updated_at = datetime.now(timezone.utc)
    return m

def make_org():
    m = MagicMock()
    m.id = uuid4()
    m.name = "Test Kurum"
    m.is_partner = False
    m.source_url = "https://example.org/org"
    m.source_snapshot_id = uuid4()
    return m

def make_snapshot():
    m = MagicMock()
    m.id = uuid4()
    m.url = "https://example.org/needs/1"
    m.content_hash = "abc123def456"
    m.fetch_status = "manual"
    m.fetch_error = None
    return m

@pytest.mark.asyncio
async def test_dossier_helper_slugify():
    from app.routers.dossier import _slugify, _format_date, _bullet_lines, STAGE_TR
    assert _slugify("Sukran ihtiyaci") == "sukran-ihtiyaci"
    assert _slugify("ISTANBUL Gida") == "istanbul-gida"
    assert _slugify("12 ogun ihtiyaci") == "12-ogun-ihtiyaci"
    assert _slugify("") == "ihtiyac"
    dt = datetime(2026,8,30,17,44)
    assert "30.08.2026" in _format_date(dt)
    assert _bullet_lines("- a\n- b\n c") == ["a","b","c"]
    assert STAGE_TR["SUBMITTED"] == "Gönderildi"

@pytest.mark.asyncio
async def test_dossier_endpoint_mocked():
    from app.routers.dossier import get_dossier
    from app.services.auth import OrgScope
    need = make_need()
    org = make_org()
    snap = make_snapshot()
    # Mock DB
    db = AsyncMock()
    db.get = AsyncMock(side_effect=lambda model, id: {type(need): need, type(org): org, type(snap): snap}.get(model, None) if model.__name__ in ["Need","Organization","SourceSnapshot"] else None)
    # Actually need to handle correctly: db.get(Need, id) -> need, db.get(Organization, ...) -> org, db.get(SourceSnapshot, ...) -> snap
    async def mock_get(model, id):
        if model.__name__ == "Need":
            return need
        if model.__name__ == "Organization":
            return org
        if model.__name__ == "SourceSnapshot":
            return snap
        return None
    db.get = AsyncMock(side_effect=mock_get)
    # Mock execute for checks/reviews/impacts -> empty lists
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    db.execute = AsyncMock(return_value=mock_result)
    result = await get_dossier(need.id, db, OrgScope(need.organization_id))
    assert "markdown" in result
    assert "filename" in result
    assert "Test ihtiyaci" in result["markdown"]

@pytest.mark.asyncio
async def test_needs_create_validation():
    from app.utils.pii import contains_pii
    from app.utils.idempotency import is_valid_key
    from app.utils.pagination import encode_cursor, decode_cursor
    # PII already tested but cover more
    ok,_ = contains_pii("BER-2024-001")
    assert ok is False
    # pagination with real datetime+uuid
    from datetime import datetime, timezone
    from uuid import uuid4
    dt = datetime.now(timezone.utc)
    uid = uuid4()
    cur = encode_cursor(dt, uid)
    dec = decode_cursor(cur)
    assert dec is not None
    assert dec[1] == uid

def test_rate_limit_utils():
    from app.utils.rate_limit import check_rate_limit
    from fastapi import Request
    # Mock request with client
    mock_req = MagicMock()
    mock_req.client.host = "127.0.0.1"
    mock_req.headers = {}
    mock_req.url.path = "/api/v1/needs"
    # First call should be ok (within limit)
    ok, retry = check_rate_limit(mock_req, key="test", limit=100, window_ms=60000)
    assert ok is True

def test_source_utils():
    from app.utils.source import create_snapshot
    assert callable(create_snapshot)
    # test hash function if exists
    import app.utils.source as src_mod
    assert hasattr(src_mod, 'create_snapshot')

def test_demo_seed_callable():
    from app.utils.demo import seed_demo
    assert callable(seed_demo)

def test_auth_helpers():
    from app.services.auth import get_admin, get_reviewer
    assert callable(get_admin)
    assert callable(get_reviewer)

def test_state_machine_helpers():
    from app.services.state_machine import is_fresh, can_transition
    from datetime import datetime, timezone, timedelta
    from app.models.enums import NeedStatus
    # fresh: now
    assert is_fresh(datetime.now(timezone.utc)) is True
    # expired: 10 days ago
    assert is_fresh(datetime.now(timezone.utc) - timedelta(days=10)) is False
    assert can_transition(NeedStatus.SUBMITTED, NeedStatus.IN_REVIEW) is True

def test_verification_helpers():
    from app.services.verification import ensure_checks_exist, all_checks_passed
    assert callable(ensure_checks_exist)
    assert callable(all_checks_passed)

def test_organization_model():
    from app.models.organization import Organization
    assert hasattr(Organization, "is_partner")

def test_audit_log():
    from app.services.audit import log_audit
    assert callable(log_audit)

def test_impact_model():
    from app.models.impact import ImpactEvent
    assert hasattr(ImpactEvent, "action_type")

def test_reviewer_model():
    from app.models.reviewer import Reviewer
    assert hasattr(Reviewer, "email")

def test_need_model():
    from app.models.need import Need
    assert hasattr(Need, "is_demo")

def test_middleware_security():
    from app.middleware.security import SecurityHeadersMiddleware, RateLimitMiddleware
    assert SecurityHeadersMiddleware is not None
    assert RateLimitMiddleware is not None

def test_db_helpers():
    from app.db import check_db_health, get_db
    assert callable(check_db_health)
    assert callable(get_db)

def test_config_values():
    from app import config
    assert hasattr(config, "DATABASE_URL")
    assert hasattr(config, "CORS_ALLOW_ORIGINS")

def test_schemas():
    from app.schemas.need import NeedCreate, NeedOut
    from app.schemas.organization import OrganizationCreate
    assert NeedCreate is not None
    assert OrganizationCreate is not None

def test_public_router_exists():
    from app.routers.public import public_needs
    assert callable(public_needs)

def test_reviewers_router():
    from app.routers.reviewers import router as rev_router
    assert rev_router is not None

def test_snapshots_router():
    from app.routers.snapshots import router as snap_router
    assert snap_router is not None

def test_impact_router():
    from app.routers.impact import router as imp_router
    assert imp_router is not None

def test_audit_router():
    from app.routers.audit import router as audit_router
    assert audit_router is not None

