# Owner: M2 (Data)
"""POST /complaints/{id}/decision and GET /complaints/{id}/audit."""
from fastapi import APIRouter, Depends

from app.api.deps import CurrentAgent, get_current_agent, get_services
from app.api.routes_complaints import _valid_id
from app.schemas.decisions import DecisionIn, DecisionOut

router = APIRouter(prefix="/complaints", tags=["decisions"])


@router.post("/{complaint_id}/decision", response_model=DecisionOut)
def decide(complaint_id: str, dto: DecisionIn, agent: CurrentAgent = Depends(get_current_agent),
           services=Depends(get_services)) -> DecisionOut:
    return services.cases.decide(_valid_id(complaint_id), agent.id, dto, guardrail=services.guardrail)


@router.get("/{complaint_id}/audit")
def audit(complaint_id: str, _: CurrentAgent = Depends(get_current_agent), services=Depends(get_services)) -> dict:
    events = services.cases.audit(_valid_id(complaint_id))
    return {"events": [{"event_type": e.event_type, "actor": e.actor, "payload": e.payload,
                        "created_at": e.created_at.isoformat()} for e in events]}
