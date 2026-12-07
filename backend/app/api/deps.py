# Owner: M1 (Platform)
"""FastAPI dependencies. Routes ask for what they need here, so tests can override one function.
get_current_agent / require_role are added in Step 3c when the login flow exists."""
from fastapi import Request

from app.core.config import Settings
from app.core.errors import DependencyUnavailable


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_services(request: Request):
    """The object built by core/container.build_services. None means startup has not finished (or failed): 503."""
    services = request.app.state.services
    if services is None:
        raise DependencyUnavailable("The service is still starting up.")
    return services
