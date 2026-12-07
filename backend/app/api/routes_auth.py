# Owner: M2 (Data)
"""POST /api/v1/auth/login. Same error for wrong email and wrong password (no account enumeration)."""
from fastapi import APIRouter, Depends

from app.api.deps import get_services
from app.core.errors import Unauthenticated
from app.core.security import create_access_token, verify_password
from app.schemas.auth import LoginIn, TokenOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut)
def login(dto: LoginIn, services=Depends(get_services)) -> TokenOut:
    with services.uow_factory() as uow:
        agent = uow.agents.get_by_email(dto.email)
    # verify against a dummy hash when the email is unknown so both failures take similar time
    ok = verify_password(dto.password, agent.password_hash if agent else _DUMMY_HASH)
    if agent is None or not ok:
        raise Unauthenticated("Invalid email or password.")
    token = create_access_token(agent.id, agent.role, services.settings)
    return TokenOut(access_token=token, expires_in=services.settings.jwt_expiry_minutes * 60, role=agent.role)


_DUMMY_HASH = "$2b$12$C6UzMDM.H6dfI/f/IKcEeO5Zq7r8mVQ1cJm7q1X1X1X1X1X1X1X1u"
