import app.api.health as health_module


def test_liveness_endpoint_reports_api_process(client) -> None:
    response = client.get("/api/v1/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_endpoint_reports_database_status(client) -> None:
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_endpoint_returns_503_when_database_is_unavailable(
    client, monkeypatch
) -> None:
    monkeypatch.setattr(health_module, "database_is_ready", lambda: False)

    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json() == {"detail": {"status": "database_unavailable"}}
