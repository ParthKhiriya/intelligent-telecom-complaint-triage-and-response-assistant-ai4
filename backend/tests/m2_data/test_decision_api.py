# Owner: M2 (Data)
"""End-to-end through HTTP: login, role checks, decision, 409 on a second decision, audit trail."""
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import hash_password
from app.domain.enums import Role
from app.domain.models import Agent
from app.main import create_app

PASSWORD = "correct-horse-battery"
BODY = {"text": "My internet is not working since morning, please help me fix it.", "service": "broadband", "channel": "web"}


@pytest.fixture(scope="module")
def client():
    settings = Settings(_env_file=None, storage="memory", embedder="tfidf", llm_provider="template",
                        auth_enabled=True, jwt_secret="x" * 40)
    with TestClient(create_app(settings)) as c:
        with c.app.state.services.uow_factory() as uow:
            uow.agents.add(Agent(id="11111111-1111-1111-1111-111111111111", email="a@demo.local",
                                 password_hash=hash_password(PASSWORD), role=Role.AGENT))
            uow.agents.add(Agent(id="22222222-2222-2222-2222-222222222222", email="s@demo.local",
                                 password_hash=hash_password(PASSWORD), role=Role.SUPERVISOR))
            uow.commit()
        yield c


def _login(client, email, password=PASSWORD):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def _headers(client, email):
    return {"Authorization": "Bearer " + _login(client, email).json()["access_token"]}


def test_login_wrong_password_and_unknown_email_look_the_same(client):
    a, b = _login(client, "a@demo.local", "wrong-password"), _login(client, "nobody@demo.local")
    assert a.status_code == b.status_code == 401 and a.json()["error"]["message"] == b.json()["error"]["message"]


def test_endpoints_need_a_token(client):
    assert client.get("/api/v1/complaints").status_code == 401


def test_agent_cannot_read_metrics_but_supervisor_can(client):
    assert client.get("/api/v1/metrics/operational", headers=_headers(client, "a@demo.local")).status_code == 403
    assert client.get("/api/v1/metrics/operational", headers=_headers(client, "s@demo.local")).status_code == 200


def test_decision_flow_with_conflict_and_audit(client):
    h = _headers(client, "a@demo.local")
    case = client.post("/api/v1/complaints", json=BODY, headers=h).json()
    cid = case["id"]
    dto = {"action": "approve", "final_text": case["draft"]["text"], "expected_version": 1}
    ok = client.post(f"/api/v1/complaints/{cid}/decision", json=dto, headers=h)
    assert ok.status_code == 200 and ok.json()["edited"] is False
    again = client.post(f"/api/v1/complaints/{cid}/decision", json=dto, headers=h)
    assert again.status_code == 409
    events = client.get(f"/api/v1/complaints/{cid}/audit", headers=h).json()["events"]
    assert "decision_recorded" in [e["event_type"] for e in events]


def test_approve_without_text_is_422(client):
    h = _headers(client, "a@demo.local")
    cid = client.post("/api/v1/complaints", json=BODY, headers=h).json()["id"]
    r = client.post(f"/api/v1/complaints/{cid}/decision", json={"action": "approve", "expected_version": 1}, headers=h)
    assert r.status_code == 422


def test_case_exposes_the_llm_trace_and_decision(client):
    h = _headers(client, "a@demo.local")
    case = client.post("/api/v1/complaints", json=BODY, headers=h).json()
    trace = case["llm_trace"]
    assert trace and trace[-1]["provider"] == "template" and trace[-1]["system_prompt"] and trace[-1]["guardrail_passed"] is True
    assert case["decision"] is None
    client.post(f"/api/v1/complaints/{case['id']}/decision", headers=h,
                json={"action": "approve", "final_text": case["draft"]["text"], "expected_version": 1})
    after = client.get(f"/api/v1/complaints/{case['id']}", headers=h).json()
    assert after["decision"]["action"] == "approve" and after["status"] == "decided"
    events = [e["event_type"] for e in client.get(f"/api/v1/complaints/{case['id']}/audit", headers=h).json()["events"]]
    assert "llm_trace" in events
