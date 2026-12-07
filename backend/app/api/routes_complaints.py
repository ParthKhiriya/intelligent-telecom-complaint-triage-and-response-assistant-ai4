# Owner: M1 (Platform)
"""POST /complaints (intake + triage), GET /complaints (inbox), GET /complaints/{id}. Routes only translate HTTP to
service calls: no business logic here (layering rule)."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import CurrentAgent, get_current_agent, get_services
from app.core.errors import NotFound
from app.domain.enums import CaseStatus, Category, Urgency
from app.schemas.complaints import CaseView, ComplaintIn, Page

router = APIRouter(prefix="/complaints", tags=["complaints"])


def _valid_id(complaint_id: str) -> str:
    try:
        return str(uuid.UUID(complaint_id))
    except ValueError:  # API.md: a malformed id is a 404, not a 422
        raise NotFound("Complaint not found.") from None


@router.post("", status_code=201, response_model=CaseView)
def create_complaint(dto: ComplaintIn, response: Response, services=Depends(get_services), _: CurrentAgent = Depends(get_current_agent)) -> CaseView:
    case = services.triage.triage(dto)
    response.headers["Location"] = f"/api/v1/complaints/{case.id}"
    return case


@router.get("", response_model=Page)
def list_complaints(status: CaseStatus | None = None, category: Category | None = None, urgency: Urgency | None = None,
                    needs_human: bool | None = None, incident_id: str | None = None, page: int = Query(1, ge=1),
                    page_size: int | None = Query(None, ge=1), services=Depends(get_services), _: CurrentAgent = Depends(get_current_agent)) -> Page:
    return services.triage.list_cases(status=status, category=category, urgency=urgency, needs_human=needs_human,
                                      incident_id=incident_id, page=page, page_size=page_size)


@router.get("/{complaint_id}", response_model=CaseView)
def get_complaint(complaint_id: str, services=Depends(get_services), _: CurrentAgent = Depends(get_current_agent)) -> CaseView:
    return services.triage.get_case(_valid_id(complaint_id))
