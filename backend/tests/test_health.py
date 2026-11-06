from fastapi.testclient import TestClient

import app.api.health as health_module
from app.main import app

client = TestClient(app)


def test_liveness_endpoint_reports_api_process() -> None:
    response = client.get("/api/v1/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_endpoint_reports_database_status() -> None:
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_endpoint_returns_503_when_database_is_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(health_module, "database_is_ready", lambda: False)

    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json() == {"detail": {"status": "database_unavailable"}}
