# Owner: M2 (Data)
"""Day-one green tests: the sample inputs you will use are valid."""
from app.domain.enums import Role


def test_sample_users_have_valid_roles(sample_users):
    assert {u["role"] for u in sample_users} == {Role.AGENT.value, Role.SUPERVISOR.value}
    assert all(len(u["password"]) >= 8 for u in sample_users)  # LoginIn requires 8+ characters


def test_make_complaint_builds_a_valid_record():
    from tests.fakes import make_complaint
    c = make_complaint()
    assert c.received_at.tzinfo is not None and c.version == 1
