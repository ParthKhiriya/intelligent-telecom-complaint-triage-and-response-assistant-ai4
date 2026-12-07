# Owner: M2 (Data)
"""Password hashing (bcrypt) and JWT access tokens (PyJWT, HS256). See ADR-009 and study/02-concepts-primer.md sections 14-15."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.core.config import Settings
from app.core.errors import Unauthenticated
from app.domain.enums import Role

ALGORITHM = "HS256"


@dataclass
class TokenClaims:
    sub: str  # agent id
    role: Role
    exp: int  # unix seconds


def hash_password(plain: str) -> str:
    """bcrypt hash with a random salt (the salt is stored inside the returned string). Never log or return the plain text."""
    # bcrypt only reads the first 72 bytes; cutting explicitly avoids a ValueError in newer bcrypt versions.
    return bcrypt.hashpw(plain.encode("utf-8")[:72], bcrypt.gensalt()).decode("ascii")


def verify_password(plain: str, hashed: str) -> bool:
    """True only for the matching password. Wrong password or a malformed hash -> False (never raise)."""
    try:
        return bcrypt.checkpw(plain.encode("utf-8")[:72], hashed.encode("ascii"))
    except (ValueError, TypeError, UnicodeError):
        return False


def create_access_token(agent_id: str, role: Role, settings: Settings, expires_minutes: int | None = None) -> str:
    """HS256 JWT with claims sub, role, exp, signed with settings.require_jwt_secret().
    A NEGATIVE expires_minutes makes an already-expired token (for tests). Uses the REAL clock, not app.core.clock."""
    minutes = settings.jwt_expiry_minutes if expires_minutes is None else expires_minutes
    exp = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    payload = {"sub": agent_id, "role": str(role), "exp": int(exp.timestamp())}
    return jwt.encode(payload, settings.require_jwt_secret(), algorithm=ALGORITHM)


def decode_token(token: str, settings: Settings) -> TokenClaims:
    """Verify signature and expiry. ANY problem raises Unauthenticated (one generic message: never tell an attacker why)."""
    try:
        data = jwt.decode(token, settings.require_jwt_secret(), algorithms=[ALGORITHM],
                          options={"require": ["sub", "role", "exp"]})
        return TokenClaims(sub=str(data["sub"]), role=Role(data["role"]), exp=int(data["exp"]))
    except (jwt.PyJWTError, ValueError, KeyError):
        raise Unauthenticated("Invalid or expired token.") from None
