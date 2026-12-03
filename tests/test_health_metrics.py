
from fastapi.testclient import TestClient
from unittest.mock import patch

def test_health_live():
    from app.main import app
    client = TestClient(app)
    r = client.get("/health/live")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["probe"] == "live"

def test_metrics_endpoint():
    from app.main import app
    client = TestClient(app)
    r = client.get("/metrics")
    assert r.status_code == 200
    # prometheus format contains HELP
    assert "fecr_requests_total" in r.text or "HELP" in r.text

def test_root_includes_observability():
    from app.main import app
    client = TestClient(app)
    r = client.get("/")
    assert r.status_code == 200
    assert "observability" in r.json()

@patch("app.routers.health.check_db_health")
def test_health_ready_ok(mock_health):
    async def ok():
        return True
    mock_health.side_effect = ok
    from app.main import app
    client = TestClient(app)
    r = client.get("/health/ready")
    assert r.status_code == 200
    assert r.json()["status"] == "ready"

@patch("app.routers.health.check_db_health")
def test_health_ready_unreachable(mock_health):
    async def bad():
        return False
    mock_health.side_effect = bad
    from app.main import app
    client = TestClient(app)
    r = client.get("/health/ready")
    assert r.status_code == 503


def test_docs_csp_allows_swagger_assets():
    from app.main import app
    client = TestClient(app)
    docs = client.get("/docs")
    assert docs.status_code == 200
    csp = docs.headers["Content-Security-Policy"]
    assert "default-src 'none'" in csp
    assert "https://cdn.jsdelivr.net" in csp
    assert "https://fastapi.tiangolo.com" in csp
    assert "'unsafe-inline'" in csp
    assert "connect-src 'self'" in csp
    assert "data:" in csp
    assert "SwaggerUIBundle" in docs.text

    api = client.get("/")
    assert "cdn.jsdelivr.net" not in api.headers["Content-Security-Policy"]
