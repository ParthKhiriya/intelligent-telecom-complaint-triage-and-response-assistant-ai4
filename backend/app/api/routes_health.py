# Owner: M1 (Platform)
"""GET /api/v1/health: liveness plus the choices currently wired (useful in the demo and for debugging)."""
from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/health")
def health(request: Request) -> dict:
    settings = request.app.state.settings
    services = request.app.state.services
    # Report the embedder actually in use (EMBEDDER=auto may have fallen back to tfidf), not just the setting.
    embedder = services.embedder.name if services is not None else f"{settings.embedder} (not started)"
    return {"status": "ok", "storage": settings.storage, "embedder": embedder,
            "classifier": settings.classifier, "llm_provider": settings.llm_provider}
