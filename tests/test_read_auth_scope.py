"""Spec §14.2: public rota gölgelemesi ve okuma uçlarında kimlik + kurum kapsamı.

DB gerektirmeyen HTTP sözleşme testleri; `get_db` dependency'si sahte oturumla
override edilir. Böylece rota/DI davranışı gerçek TestClient üzerinden doğrulanır.
"""
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.config import ADMIN_API_KEY
from app.db import get_db
from app.main import app
from app.models.need import Need
from app.models.organization import Organization


class _Result:
    def __init__(self, items=()):
        self._items = list(items)

    def all(self):
        return self._items

    def scalars(self):
        return self

    def first(self):
        return self._items[0] if self._items else None


class _FakeSession:
    def __init__(self, need=None, org=None):
        self._need = need
        self._org = org

    async def get(self, model, _pk):
        if model is Need:
            return self._need
        if model is Organization:
            return self._org
        return None

    async def execute(self, _stmt):
        return _Result()


class _OrgSession(_FakeSession):
    """Kurum detayı `execute()` kullandığı için org satırı döndürür."""

    async def execute(self, _stmt):
        return _Result([self._org])


class _PublicSession(_FakeSession):
    """İlk sorgu VERIFIED satırları, sonraki sorgular review'ları döndürür."""

    def __init__(self, rows):
        super().__init__()
        self._rows = rows
        self._calls = 0

    async def execute(self, _stmt):
        self._calls += 1
        return _Result(self._rows) if self._calls == 1 else _Result()


def _headers(org_id):
    return {"X-Admin-Key": ADMIN_API_KEY, "X-Organization-Id": str(org_id)}


def _need(org_id):
    now = datetime.now(timezone.utc)
    return SimpleNamespace(
        id=uuid4(),
        organization_id=org_id,
        title="Test ihtiyaci",
        description="Test aciklamasi yeterince uzun.",
        quantity=1,
        unit="adet",
        cost_estimate=10.0,
        currency="EUR",
        source_type="organization_provided",
        source_url="https://example.org/need/1",
        source_snapshot_id=None,
        requester_ref="REQ-123",
        is_demo=False,
        status="SUBMITTED",
        created_at=now,
        updated_at=now,
    )


def _public_org(org_id):
    return SimpleNamespace(
        id=org_id,
        name="Test Kurum",
        source_url="https://example.org/org",
        is_partner=False,
    )


def _org(org_id):
    now = datetime.now(timezone.utc)
    return SimpleNamespace(
        id=org_id,
        name="Test Kurum",
        is_partner=False,
        source_url="https://example.org/org",
        source_snapshot_id=None,
        partnership_doc_url=None,
        partner_since=None,
        created_at=now,
        updated_at=now,
    )


@pytest.fixture
def client():
    test_client = TestClient(app)
    yield test_client
    app.dependency_overrides.clear()


def _use_db(fake_session):
    async def _override():
        yield fake_session

    app.dependency_overrides[get_db] = _override


def test_public_needs_route_is_not_shadowed(client):
    _use_db(_FakeSession())
    response = client.get("/api/v1/needs/public?include_demo=true&limit=5")
    assert response.status_code == 200
    assert response.json() == {
        "items": [],
        "pagination": {"limit": 5, "next_cursor": None, "has_more": False},
    }


def test_public_needs_returns_verified_card(client):
    org_id = uuid4()
    need = _need(org_id)
    _use_db(_PublicSession([(need, _public_org(org_id))]))
    response = client.get("/api/v1/needs/public")
    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == 1
    card = body["items"][0]
    assert card["id"] == str(need.id)
    assert card["organization_name"] == "Test Kurum"
    assert card["provenance"]["organization_id"] == str(org_id)
    assert card["provenance"]["is_demo"] is False


def test_need_read_requires_auth_headers(client):
    _use_db(_FakeSession())
    response = client.get(f"/api/v1/needs/{uuid4()}")
    assert response.status_code == 422
    assert response.json()["error_code"] == "VALIDATION_ERROR"


def test_need_read_rejects_wrong_admin_key(client):
    _use_db(_FakeSession())
    response = client.get(
        f"/api/v1/needs/{uuid4()}",
        headers={"X-Admin-Key": "wrong", "X-Organization-Id": str(uuid4())},
    )
    assert response.status_code == 403
    assert response.json()["detail"]["error_code"] == "ADMIN_KEY_INVALID"


def test_need_read_requires_org_scope(client):
    _use_db(_FakeSession())
    response = client.get(f"/api/v1/needs/{uuid4()}", headers={"X-Admin-Key": ADMIN_API_KEY})
    assert response.status_code == 422


def test_need_read_rejects_invalid_org_uuid(client):
    _use_db(_FakeSession())
    response = client.get(
        f"/api/v1/needs/{uuid4()}",
        headers={"X-Admin-Key": ADMIN_API_KEY, "X-Organization-Id": "not-a-uuid"},
    )
    assert response.status_code == 422
    assert response.json()["error_code"] == "VALIDATION_ERROR"


def test_need_path_requires_uuid(client):
    _use_db(_FakeSession())
    response = client.get("/api/v1/needs/not-a-uuid")
    assert response.status_code == 404


def test_need_read_hides_other_organization(client):
    need = _need(uuid4())
    _use_db(_FakeSession(need=need))
    response = client.get(f"/api/v1/needs/{need.id}", headers=_headers(uuid4()))
    assert response.status_code == 404
    assert response.json()["detail"]["error_code"] == "NEED_NOT_FOUND"


def test_need_read_returns_same_organization_need(client):
    org_id = uuid4()
    need = _need(org_id)
    _use_db(_FakeSession(need=need))
    response = client.get(f"/api/v1/needs/{need.id}", headers=_headers(org_id))
    assert response.status_code == 200
    assert response.json()["organization_id"] == str(org_id)


def test_organization_read_requires_auth(client):
    _use_db(_FakeSession())
    response = client.get(f"/api/v1/organizations/{uuid4()}")
    assert response.status_code == 422


def test_organization_read_hides_other_scope(client):
    _use_db(_FakeSession())
    response = client.get(f"/api/v1/organizations/{uuid4()}", headers=_headers(uuid4()))
    assert response.status_code == 404
    assert response.json()["detail"]["error_code"] == "ORG_NOT_FOUND"


def test_organization_read_returns_scoped_org(client):
    org_id = uuid4()
    _use_db(_OrgSession(org=_org(org_id)))
    response = client.get(f"/api/v1/organizations/{org_id}", headers=_headers(org_id))
    assert response.status_code == 200
    assert response.json()["id"] == str(org_id)


def test_dossier_requires_auth(client):
    _use_db(_FakeSession())
    response = client.get(f"/api/v1/needs/{uuid4()}/dossier")
    assert response.status_code == 422


@pytest.mark.parametrize("suffix", ["dossier", "export"])
def test_dossier_hides_other_organization(client, suffix):
    need = _need(uuid4())
    _use_db(_FakeSession(need=need))
    response = client.get(f"/api/v1/needs/{need.id}/{suffix}", headers=_headers(uuid4()))
    assert response.status_code == 404
    assert response.json()["detail"]["error_code"] == "NEED_NOT_FOUND"


@pytest.mark.parametrize("suffix", ["dossier", "export"])
def test_dossier_returns_markdown_for_same_organization(client, suffix):
    org_id = uuid4()
    need = _need(org_id)
    _use_db(_FakeSession(need=need, org=_org(org_id)))
    response = client.get(f"/api/v1/needs/{need.id}/{suffix}", headers=_headers(org_id))
    assert response.status_code == 200
    body = response.json()
    assert body["filename"].startswith("fecr-")
    assert "Test ihtiyaci" in body["markdown"]
