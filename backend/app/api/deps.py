# Owner: M1 (Platform)
"""FastAPI dependencies. Routes ask for what they need here, so tests can override one function."""
from dataclasses import dataclass

from fastapi import Depends, Request

from app.core.config import Settings
from app.core.errors import DependencyUnavailable, Forbidden, Unauthenticated
from app.core.security import decode_token
from app.domain.enums import Role

# Used only when AUTH_ENABLED=false (local demo / tests). scripts/seed and the container make sure this agent row exists.
DEMO_AGENT_ID = "00000000-0000-0000-0000-000000000001"


@dataclass(frozen=True)
class CurrentAgent:
    id: str
    role: Role


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_services(request: Request):
    """The object built by core/container.build_services. None means startup has not finished (or failed): 503."""
    services = request.app.state.services
    if services is None:
        raise DependencyUnavailable("The service is still starting up.")
    return services


def get_current_agent(request: Request, settings: Settings = Depends(get_settings_dep)) -> CurrentAgent:
    """Who is calling? Reads `Authorization: Bearer <jwt>`. With auth disabled, a fixed supervisor-level demo agent."""
    if not settings.auth_enabled:
        return CurrentAgent(DEMO_AGENT_ID, Role.SUPERVISOR)
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise Unauthenticated("Missing bearer token.")
    claims = decode_token(token, settings)
    return CurrentAgent(claims.sub, claims.role)


def require_supervisor(agent: CurrentAgent = Depends(get_current_agent)) -> CurrentAgent:
    if agent.role != Role.SUPERVISOR:
        raise Forbidden("Supervisor role required.")
    return agent
