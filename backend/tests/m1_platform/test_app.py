# Owner: M1 (Platform)
"""Step 1d: the app skeleton: health, standard error shape, request id, body size limit."""
import pytest
from fastapi.testclient import TestClient

from app.core.errors import Conflict
from app.main import create_app

pytestmark = pytest.mark.m1


@pytest.fixture
def client(settings):
    app = create_app(settings)

    @app.get("/boom-conflict")
    def boom_conflict():
        raise Conflict("stale", [{"field": "version", "issue": "changed"}])

    @app.get("/boom-crash")
    def boom_crash():
        raise RuntimeError("secret internal detail")

    @app.post("/echo")
    def echo(payload: dict):
        return payload

    return TestClient(app, raise_server_exceptions=False)


def test_health_is_ok_and_reports_wiring(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok" and r.json()["llm_provider"] == "template"


def test_app_error_uses_standard_shape(client):
    r = client.get("/boom-conflict")
    assert r.status_code == 409
    assert r.json() == {"error": {"code": "CONFLICT", "message": "stale", "details": [{"field": "version", "issue": "changed"}]}}


def test_unexpected_error_is_500_without_leaking_details(client):
    r = client.get("/boom-crash")
    assert r.status_code == 500 and "secret" not in r.text
    assert r.json()["error"]["code"] == "INTERNAL_ERROR"


def test_validation_error_is_422_standard_shape(client):
    r = client.post("/echo", content="not json", headers={"content-type": "application/json"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_FAILED"


def test_request_id_is_returned_and_echoed(client):
    assert client.get("/api/v1/health").headers["X-Request-ID"]
    assert client.get("/api/v1/health", headers={"X-Request-ID": "abc"}).headers["X-Request-ID"] == "abc"


def test_oversized_body_is_rejected_with_413(client, settings):
    r = client.post("/echo", json={"x": "a" * (settings.max_body_bytes + 10)})
    assert r.status_code == 413 and r.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"
