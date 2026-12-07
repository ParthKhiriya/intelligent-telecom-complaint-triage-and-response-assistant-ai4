# Owner: M2 (Data)
"""FR-09: operational metrics computed from decisions and audit events."""
from __future__ import annotations

from datetime import datetime

from app.core.config import Settings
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
        raise NotImplementedError("M2: implement MetricsService.operational")
