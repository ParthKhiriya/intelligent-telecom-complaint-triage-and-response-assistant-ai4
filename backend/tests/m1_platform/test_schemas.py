# Owner: M1 (Platform)
"""Boundary validation (FR-01). Uses the shared sample complaints."""
import pytest
from pydantic import ValidationError

from app.domain.enums import Channel, DecisionAction, Service
from app.schemas.auth import LoginIn
from app.schemas.complaints import ComplaintIn
from app.schemas.decisions import DecisionIn

VALID = dict(text="No internet since morning in my area", channel="app", service="mobile_data",
             location="Sardarpura, Jodhpur", reported_at="2026-12-07T08:15:00+05:30", customer_ref="CUST-10231")


def _fields(sample: dict) -> dict:
    return {k: sample[k] for k in ("text", "channel", "service", "location", "reported_at", "customer_ref")}


def test_every_sample_complaint_is_valid(sample_complaints):
    for cid, sample in sample_complaints.items():
        ComplaintIn(**_fields(sample))  # raises if the sample data and the validation rules disagree


def test_defaults_when_optional_fields_are_missing():
    c = ComplaintIn(text="Mobile data is not working at all")
    assert c.channel == Channel.WEB and c.service == Service.OTHER and c.location is None and c.reported_at is None


@pytest.mark.parametrize("bad_text", ["short", "          ", "!!!!!!!!!!!!", "x" * 2001])
def test_bad_text_is_rejected(bad_text):
    with pytest.raises(ValidationError):
        ComplaintIn(**{**VALID, "text": bad_text})


def test_control_and_zero_width_characters_are_stripped():
    c = ComplaintIn(**{**VALID, "text": "No​ internet\x00 since morning"})
    assert "​" not in c.text and "\x00" not in c.text


@pytest.mark.parametrize("field,value", [
    ("service", "5g_home"), ("channel", "fax"), ("customer_ref", "10231"), ("customer_ref", "CUST-12"),
    ("location", "<script>alert(1)</script>"), ("location", "x"),
    ("reported_at", "2026-12-07T08:15:00"),   # no timezone
    ("reported_at", "2026-12-08T12:00:00+05:30"),  # future (clock frozen at 2026-12-07 12:00 IST)
    ("reported_at", "2026-10-01T08:15:00+05:30"),  # older than 30 days
])
def test_bad_field_is_rejected(field, value):
    with pytest.raises(ValidationError):
        ComplaintIn(**{**VALID, field: value})


def test_unknown_field_is_rejected():
    with pytest.raises(ValidationError):
        ComplaintIn(**{**VALID, "servce": "typo"})


def test_decision_needs_text_for_approval_only():
    with pytest.raises(ValidationError):
        DecisionIn(action=DecisionAction.APPROVE, expected_version=1)
    assert DecisionIn(action=DecisionAction.ESCALATE, expected_version=1).final_text is None
    assert DecisionIn(action="edit_approve", final_text="Hello", expected_version=2).expected_version == 2
    with pytest.raises(ValidationError):
        DecisionIn(action="escalate", expected_version=0)


def test_login_normalises_email_and_checks_password_length():
    assert LoginIn(email="  Agent@Demo.Local ", password="12345678").email == "agent@demo.local"
    with pytest.raises(ValidationError):
        LoginIn(email="agent@demo.local", password="short")
    with pytest.raises(ValidationError):
        LoginIn(email="not-an-email", password="12345678")
