# Owner: M1 (Platform)
"""GET /api/v1/health: liveness plus the choices currently wired (useful in the demo and for debugging)."""
from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/health")
def health(request: Request) -> dict:
    settings = request.app.state.settings
    return {"status": "ok", "storage": settings.storage, "embedder": settings.embedder,
            "classifier": settings.classifier, "llm_provider": settings.llm_provider}
