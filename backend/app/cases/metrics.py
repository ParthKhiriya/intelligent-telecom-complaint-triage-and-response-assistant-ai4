# Owner: M2 (Data)
"""FR-09: operational metrics computed from decisions and audit events."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
from statistics import median

from app.core.config import Settings
from app.domain.enums import DecisionAction
from app.repositories.base import UnitOfWorkFactory


class MetricsService:
    """operational(start, end) -> dict with keys (see docs/01-design/API.md):
      cases (complaints received in range), decided (decisions in range), median_triage_seconds (median of triage_seconds; None if no decisions),
      manual_baseline_median_seconds (= settings.manual_baseline_triage_seconds),
      acceptance: {approved_unchanged, edited, rejected} as fractions of decided (0 each when none decided; "rejected" = reject_draft),
      fallback_rate (share of triaged cases with needs_human), by_category: {category: count}.
    Contract: tests/m2_data/test_metrics.py"""

    def __init__(self, uow_factory: UnitOfWorkFactory, settings: Settings):
        self.uow_factory, self.settings = uow_factory, settings

    def operational(self, start: datetime, end: datetime) -> dict:
        with self.uow_factory() as uow:
            rows = self._cases_in_range(uow, start, end)
            decisions = uow.decisions.list_between(start, end)
        n = len(decisions)
        seconds = [d.triage_seconds for d in decisions]
        unchanged = sum(1 for d in decisions if d.action in (DecisionAction.APPROVE,) and not d.edited)
        edited = sum(1 for d in decisions if d.edited)
        rejected = sum(1 for d in decisions if d.action == DecisionAction.REJECT_DRAFT)
        triaged = [t for _, t in rows if t is not None]
        by_category = Counter(str(t.category) for t in triaged)
        return {
            "cases": len(rows), "decided": n,
            "median_triage_seconds": median(seconds) if seconds else None,
            "manual_baseline_median_seconds": self.settings.manual_baseline_triage_seconds,
            "acceptance": {"approved_unchanged": unchanged / n if n else 0, "edited": edited / n if n else 0,
                           "rejected": rejected / n if n else 0},
            "fallback_rate": sum(1 for t in triaged if t.needs_human) / len(triaged) if triaged else 0,
            "by_category": dict(by_category),
        }

    @staticmethod
    def _cases_in_range(uow, start: datetime, end: datetime) -> list:
        """Walk the inbox pages and keep complaints received in [start, end]. Fine for demo volumes; a production
        system would add a date filter to the repository query."""
        found, page = [], 1
        while True:
            rows, total = uow.complaints.list_page(status=None, category=None, urgency=None, needs_human=None,
                                                   incident_id=None, page=page, page_size=100)
            found += [(c, t) for c, t in rows if start <= c.received_at <= end]
            if page * 100 >= total or not rows:
                return found
            page += 1
