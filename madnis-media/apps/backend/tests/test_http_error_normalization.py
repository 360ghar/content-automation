from __future__ import annotations

from fastapi import HTTPException

from app.core.http_errors import build_error_response, normalize_http_exception
from app.utils.request_context import clear_request_context, set_request_context


def test_build_error_response_includes_request_id_when_available() -> None:
    set_request_context({"request_id": "req-123"})
    try:
        payload = build_error_response(
            status_code=400,
            code="VALIDATION_ERROR",
            message="Invalid request data",
        )
    finally:
        clear_request_context()

    assert payload["requestId"] == "req-123"
    assert payload["statusCode"] == 400
    assert payload["code"] == "VALIDATION_ERROR"


def test_normalize_http_exception_maps_invalid_credentials() -> None:
    payload = normalize_http_exception(
        HTTPException(status_code=401, detail="incorrect email or password")
    )

    assert payload["code"] == "AUTH_INVALID_CREDENTIALS"
    assert payload["message"] == "Incorrect email or password"
    assert payload["statusCode"] == 401


def test_normalize_http_exception_preserves_structured_detail_payload() -> None:
    payload = normalize_http_exception(
        HTTPException(
            status_code=409,
            detail={
                "code": "AUTH_USER_ALREADY_EXISTS",
                "message": "A user already exists",
                "details": {"email": "existing@example.com"},
            },
        )
    )

    assert payload["code"] == "AUTH_USER_ALREADY_EXISTS"
    assert payload["message"] == "A user already exists"
    assert payload["details"] == {"email": "existing@example.com"}
    assert payload["statusCode"] == 409
