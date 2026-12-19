"""Tests for Phase 1 healthcheck, CORS, and structured error handling."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint_returns_expected_fields() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200

    data = response.json()
    assert data["application"] == "TRACEX AI"
    assert data["status"] == "ok"
    assert data["api_version"] == "v1"
    assert "timestamp" in data
    assert data["integrations"]["supabase"] in {"not_configured", "configured_untested"}
    assert data["integrations"]["gemini"] in {"not_configured", "configured_untested"}


def test_cors_allows_configured_frontend_origin() -> None:
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_structured_404_error_format() -> None:
    response = client.get("/api/v1/nonexistent")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "HTTP_404"
    assert "timestamp" in body["error"]
