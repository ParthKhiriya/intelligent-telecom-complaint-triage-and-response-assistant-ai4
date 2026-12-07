# Owner: M2 (Data)
import pytest

from app.core.config import Settings
from app.core.errors import Unauthenticated
from app.core.security import create_access_token, decode_token, hash_password, verify_password
from app.domain.enums import Role

AGENT_ID = "11111111-1111-4111-8111-111111111111"


def test_password_roundtrip():
    hashed = hash_password("agent-pass-123")
    assert hashed != "agent-pass-123"
    assert verify_password("agent-pass-123", hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_same_password_gives_different_hashes_because_of_salt():
    assert hash_password("same-password") != hash_password("same-password")


def test_malformed_hash_is_just_false():
    assert verify_password("anything", "not-a-bcrypt-hash") is False


def test_token_roundtrip(settings):
    claims = decode_token(create_access_token(AGENT_ID, Role.SUPERVISOR, settings), settings)
    assert claims.sub == AGENT_ID and claims.role == Role.SUPERVISOR and claims.exp > 0


def test_tampered_token_is_rejected(settings):
    header, payload, signature = create_access_token(AGENT_ID, Role.AGENT, settings).split(".")
    forged_payload = payload[:6] + ("A" if payload[6] != "A" else "B") + payload[7:]
    with pytest.raises(Unauthenticated):
        decode_token(f"{header}.{forged_payload}.{signature}", settings)


def test_expired_token_is_rejected(settings):
    with pytest.raises(Unauthenticated):
        decode_token(create_access_token(AGENT_ID, Role.AGENT, settings, expires_minutes=-1), settings)


def test_token_signed_with_another_secret_is_rejected(settings):
    token = create_access_token(AGENT_ID, Role.AGENT, settings)
    other = Settings(_env_file=None, auth_enabled=True, jwt_secret="a-different-secret")
    with pytest.raises(Unauthenticated):
        decode_token(token, other)


@pytest.mark.parametrize("garbage", ["", "abc", "a.b.c", "Bearer xyz"])
def test_garbage_is_rejected(settings, garbage):
    with pytest.raises(Unauthenticated):
        decode_token(garbage, settings)
