from app.main import app
from fastapi.testclient import TestClient


def test_health_endpoint_is_available() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_readiness_endpoint_is_available() -> None:
    response = TestClient(app).get("/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_response_includes_a_request_id() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.headers["X-Request-ID"]
