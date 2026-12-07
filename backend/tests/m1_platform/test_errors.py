# Owner: M1 (Platform)
import pytest

from app.core import errors


@pytest.mark.parametrize("cls,status,code", [
    (errors.BadRequest, 400, "BAD_REQUEST"), (errors.Unauthenticated, 401, "UNAUTHENTICATED"),
    (errors.Forbidden, 403, "FORBIDDEN"), (errors.NotFound, 404, "NOT_FOUND"), (errors.Conflict, 409, "CONFLICT"),
    (errors.PayloadTooLarge, 413, "PAYLOAD_TOO_LARGE"), (errors.ValidationFailed, 422, "VALIDATION_FAILED"),
    (errors.DependencyUnavailable, 503, "DEPENDENCY_UNAVAILABLE"),
])
def test_status_and_code(cls, status, code):
    err = cls("something went wrong")
    assert (err.status_code, err.code) == (status, code)


def test_body_has_the_standard_shape():
    body = errors.Conflict("already decided", [{"field": "expected_version", "issue": "stale"}]).to_body()
    assert body == {"error": {"code": "CONFLICT", "message": "already decided",
                              "details": [{"field": "expected_version", "issue": "stale"}]}}


def test_default_message_is_the_code():
    assert errors.NotFound().message == "NOT_FOUND"
