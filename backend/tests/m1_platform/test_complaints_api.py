# Owner: M1 (Platform)
"""Step 2: the HTTP surface of the pipeline. Uses the TF-IDF embedder so it runs anywhere without a model download;
the triage QUALITY tests (needing MiniLM) are in test_triage_service.py."""
import pytest
from fastapi.testclient import TestClient

from app.core import clock
from app.core.config import Settings
from app.core.container import build_services
from app.main import create_app
from tests.conftest import FROZEN_NOW

pytestmark = pytest.mark.m1

BODY = {"text": "No internet since morning in Sardarpura, call me on 98290 12345", "channel": "app",
        "service": "mobile_data", "location": "Sardarpura, Jodhpur", "customer_ref": "CUST-10231"}


@pytest.fixture(scope="module")
def client():
    clock.set_fixed(FROZEN_NOW)
    settings = Settings(_env_file=None, storage="memory", embedder="tfidf", llm_provider="template", auth_enabled=False)
    return TestClient(create_app(settings, services=build_services(settings)))


def test_post_returns_201_with_the_whole_case_and_a_location_header(client):
    r = client.post("/api/v1/complaints", json=BODY)
    assert r.status_code == 201
    case = r.json()
    assert r.headers["Location"] == f"/api/v1/complaints/{case['id']}"
    assert case["classification"]["category"] == "Network" and case["classification"]["intent"] == "no_service"
    assert case["suggested_action"]["code"] and case["draft"]["guardrail_passed"] is True
    assert case["version"] == 1 and case["status"] in {"triaged", "needs_human"} and case["processing_ms"] >= 0
    assert case["missing_fields"] == []


def test_personal_data_never_comes_back_out(client):
    case = client.post("/api/v1/complaints", json=BODY).json()
    assert "[PHONE]" in case["text_masked"] and "98290" not in str(case)


def test_missing_optional_fields_are_reported_not_rejected(client):
    r = client.post("/api/v1/complaints", json={"text": "internet is very slow since yesterday"})
    assert r.status_code == 201 and set(r.json()["missing_fields"]) == {"customer_ref", "location"}


def test_get_by_id_returns_the_same_case_that_post_returned(client):
    posted = client.post("/api/v1/complaints", json=BODY).json()
    fetched = client.get(f"/api/v1/complaints/{posted['id']}")
    assert fetched.status_code == 200 and fetched.json() == posted


def test_unknown_and_malformed_ids_are_404(client):
    assert client.get("/api/v1/complaints/6f1c0000-0000-4000-8000-000000000000").status_code == 404
    r = client.get("/api/v1/complaints/not-a-uuid")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.parametrize("patch,field", [
    ({"text": "short"}, "text"), ({"text": "!!!!!!!!!!!!"}, "text"), ({"customer_ref": "12345"}, "customer_ref"),
    ({"channel": "fax"}, "channel"), ({"reported_at": "2026-12-07T08:00:00"}, "reported_at"),
    ({"reported_at": "2030-01-01T08:00:00+05:30"}, "reported_at"), ({"servce": "x"}, "servce")])
def test_invalid_input_is_422_with_field_details(client, patch, field):
    r = client.post("/api/v1/complaints", json={**BODY, **patch})
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_FAILED"
    assert any(field in d["field"] for d in r.json()["error"]["details"])


def test_oversized_body_is_413(client):
    assert client.post("/api/v1/complaints", json={**BODY, "text": "a " * 9000}).status_code == 413


def test_inbox_lists_cases_urgent_first_and_paginates(client):
    for _ in range(3):
        client.post("/api/v1/complaints", json=BODY)
    page = client.get("/api/v1/complaints", params={"page_size": 2}).json()
    assert len(page["items"]) == 2 and page["total"] >= 3 and page["page_size"] == 2
    order = {"high": 0, "medium": 1, "low": 2}
    ranks = [order[i["urgency"]] for i in page["items"]]
    assert ranks == sorted(ranks)


def test_inbox_rejects_bad_query_values(client):
    assert client.get("/api/v1/complaints", params={"page": 0}).status_code == 422
    assert client.get("/api/v1/complaints", params={"category": "Nonsense"}).status_code == 422


def test_filter_by_needs_human(client):
    client.post("/api/v1/complaints", json=BODY)
    items = client.get("/api/v1/complaints", params={"needs_human": "true"}).json()["items"]
    assert items and all(i["needs_human"] for i in items)


def test_routes_answer_503_until_services_exist(settings):
    bare = TestClient(create_app(settings))  # no startup, so no services yet
    assert bare.post("/api/v1/complaints", json=BODY).status_code == 503


def test_pipeline_runs_end_to_end_on_postgres():
    """Same request, real database: proves the foreign-key order and the read-back view work outside memory."""
    import os
    from tests.conftest import _dotenv_value
    url = os.environ.get("TEST_DATABASE_URL") or _dotenv_value("TEST_DATABASE_URL")
    if not url:
        pytest.skip("set TEST_DATABASE_URL (env var or backend/.env) to run the Postgres end-to-end test")
    from scripts.init_db import apply_schema
    apply_schema(url)
    settings = Settings(_env_file=None, storage="postgres", database_url=url, embedder="tfidf", auth_enabled=False)
    pg_client = TestClient(create_app(settings, services=build_services(settings)))
    posted = pg_client.post("/api/v1/complaints", json=BODY)
    assert posted.status_code == 201
    assert pg_client.get(f"/api/v1/complaints/{posted.json()['id']}").json() == posted.json()
    assert pg_client.get("/api/v1/complaints").json()["total"] >= 1


def test_health_reports_the_embedder_actually_in_use(client):
    assert client.get("/api/v1/health").json()["embedder"] == "tfidf"


def test_unknown_route_uses_the_standard_error_shape(client):
    r = client.get("/api/v1/does-not-exist")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"
    assert client.delete("/api/v1/complaints").status_code == 405


def test_database_outage_is_503_not_500(settings):
    import psycopg
    from app.main import create_app

    class Broken:
        def triage(self, dto):
            raise psycopg.OperationalError("connection refused")
    open_settings = settings.model_copy(update={"auth_enabled": False})
    app = create_app(open_settings, services=type("S", (), {"triage": Broken(), "settings": open_settings})())
    from fastapi.testclient import TestClient
    r = TestClient(app, raise_server_exceptions=False).post("/api/v1/complaints", json={"text": "my internet is not working at all", "service": "broadband"})
    assert r.status_code == 503 and r.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"
