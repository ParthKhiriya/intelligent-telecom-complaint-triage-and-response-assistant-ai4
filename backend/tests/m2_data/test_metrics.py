# Owner: M2 (Data)
from datetime import timedelta

import pytest

from app.cases.metrics import MetricsService
from app.cases.service import CaseService
from app.domain.enums import DecisionAction
from app.repositories.memory.store import make_memory_uow_factory
from app.schemas.decisions import DecisionIn
from tests.conftest import FROZEN_NOW
from tests.fakes import seed_case

START, END = FROZEN_NOW - timedelta(days=1), FROZEN_NOW + timedelta(hours=1)


@pytest.fixture
def factory():
    return make_memory_uow_factory()


def test_empty_range_gives_zeros_and_no_median(factory, settings):
    out = MetricsService(factory, settings).operational(START, END)
    assert out["cases"] == 0 and out["decided"] == 0 and out["median_triage_seconds"] is None
    assert out["acceptance"] == {"approved_unchanged": 0, "edited": 0, "rejected": 0}


def test_metrics_from_three_decisions(factory, settings):
    service = CaseService(factory, settings)
    plan = [(10, DecisionAction.APPROVE, "Hello draft"), (20, DecisionAction.EDIT_APPROVE, "Hello edited draft"),
            (60, DecisionAction.REJECT_DRAFT, None)]
    for seconds, action, final in plan:
        with factory() as uow:
            c, agent = seed_case(uow, received_at=FROZEN_NOW - timedelta(seconds=seconds), draft_text="Hello draft")
            uow.commit()
        service.decide(c.id, agent, DecisionIn(action=action, final_text=final, expected_version=1))

    out = MetricsService(factory, settings).operational(START, END)
    assert out["cases"] == 3 and out["decided"] == 3
    assert out["median_triage_seconds"] == 20
    assert out["manual_baseline_median_seconds"] == settings.manual_baseline_triage_seconds
    assert out["acceptance"]["approved_unchanged"] == pytest.approx(1 / 3)
    assert out["acceptance"]["edited"] == pytest.approx(1 / 3)
    assert out["acceptance"]["rejected"] == pytest.approx(1 / 3)
    assert out["by_category"] == {"Network": 3}
    assert out["fallback_rate"] == 0
