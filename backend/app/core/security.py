# Owner: M2 (Data)
"""Password hashing (bcrypt) and JWT access tokens (PyJWT, HS256). See ADR-009 and study/02-concepts-primer.md sections 14-15."""
from __future__ import annotations

from dataclasses import dataclass

from app.core.config import Settings
from app.domain.enums import Role


@dataclass
class TokenClaims:
    sub: str  # agent id
    role: Role
    exp: int  # unix seconds


def hash_password(plain: str) -> str:
    """bcrypt hash with a random salt (the salt is stored inside the returned string). Never log or return the plain text."""
    raise NotImplementedError("M2: implement hash_password")


def verify_password(plain: str, hashed: str) -> bool:
    """True only for the matching password. Wrong password or a malformed hash -> False (never raise)."""
    raise NotImplementedError("M2: implement verify_password")


def create_access_token(agent_id: str, role: Role, settings: Settings, expires_minutes: int | None = None) -> str:
    """HS256 JWT with claims sub, role, exp, signed with settings.require_jwt_secret().
    expires_minutes defaults to settings.jwt_expiry_minutes; a NEGATIVE value makes an already-expired token (for tests).
    Uses the REAL clock (datetime.now(timezone.utc)), not app.core.clock."""
    raise NotImplementedError("M2: implement create_access_token")


def decode_token(token: str, settings: Settings) -> TokenClaims:
    """Verify signature and expiry. ANY problem (tampered, expired, malformed, wrong secret) raises core.errors.Unauthenticated."""
    raise NotImplementedError("M2: implement decode_token")
