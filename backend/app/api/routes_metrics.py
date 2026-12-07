# Owner: M2 (Data)
"""GET /metrics/operational (supervisor only) and /metrics/evaluation."""
import json
from pathlib import Path
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends

from app.api.deps import CurrentAgent, get_current_agent, get_services, require_supervisor
from app.core import clock
from app.core.errors import NotFound, ValidationFailed

router = APIRouter(prefix="/metrics", tags=["metrics"])
MAX_RANGE_DAYS = 90


@router.get("/operational")
def operational(start: datetime | None = None, end: datetime | None = None, _: CurrentAgent = Depends(require_supervisor),
                services=Depends(get_services)) -> dict:
    end = end or clock.now()
    start = start or end - timedelta(days=30)
    if start > end or end - start > timedelta(days=MAX_RANGE_DAYS):
        raise ValidationFailed("Invalid date range (start must precede end; at most 90 days).")
    return services.metrics.operational(start, end)


@router.get("/evaluation")
def evaluation(_: CurrentAgent = Depends(get_current_agent), services=Depends(get_services)) -> dict:
    path = Path(__file__).resolve().parents[2] / "reports" / "eval_latest.json"
    if not path.exists():
        raise NotFound("No evaluation report yet. Run: python -m app.evaluation.run")
    return json.loads(path.read_text(encoding="utf-8"))
