# Owner: M1 (Platform)
"""FastAPI dependencies. Routes ask for what they need here, so tests can override one function.
get_current_agent / require_role are added in Step 3c when core/security.py exists."""
from fastapi import Request

from app.core.config import Settings


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_services(request: Request):
    """The object built by core/container.build_services (None until Step 2 wires the pipeline)."""
    return request.app.state.services
