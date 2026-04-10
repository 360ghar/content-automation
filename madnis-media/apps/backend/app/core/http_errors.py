from __future__ import annotations

from typing import Any

from fastapi import HTTPException

from app.utils.request_context import get_request_context


def build_error_response(
    *,
    status_code: int,
    code: str,
    message: str,
    details: Any = None,
) -> dict[str, Any]:
    request_id = get_request_context().get("request_id")
    payload: dict[str, Any] = {
        "code": code,
        "message": message,
        "statusCode": status_code,
    }
    if details not in (None, {}, []):
        payload["details"] = details
    if request_id:
        payload["requestId"] = request_id
    return payload


def normalize_http_exception(exc: HTTPException) -> dict[str, Any]:
    detail = exc.detail
    if isinstance(detail, dict):
        return build_error_response(
            status_code=exc.status_code,
            code=str(detail.get("code") or "HTTP_ERROR"),
            message=str(detail.get("message") or detail.get("detail") or "Request failed"),
            details=detail.get("details"),
        )

    if isinstance(detail, list):
        return build_error_response(
            status_code=exc.status_code,
            code="VALIDATION_ERROR",
            message="Invalid request data",
            details=detail,
        )

    message = str(detail or "Request failed")
    lowered_message = message.lower()
    default_code = "HTTP_ERROR"
    if exc.status_code == 401:
        if "credential" in lowered_message or "incorrect email or password" in lowered_message:
            default_code = "AUTH_INVALID_CREDENTIALS"
            message = "Incorrect email or password"
        elif "email not verified" in lowered_message or "email_not_confirmed" in lowered_message:
            default_code = "AUTH_EMAIL_NOT_CONFIRMED"
        else:
            default_code = "AUTH_INVALID_TOKEN"
    elif exc.status_code == 403:
        if "profile access denied" in lowered_message:
            default_code = "AUTH_PROFILE_ACCESS_DENIED"
        else:
            default_code = "FORBIDDEN"
    elif exc.status_code == 404:
        default_code = "NOT_FOUND"
    elif exc.status_code == 409 and "user already exists" in lowered_message:
        default_code = "AUTH_USER_ALREADY_EXISTS"
    elif exc.status_code == 422:
        default_code = "VALIDATION_ERROR"
        message = "Invalid request data"
    elif exc.status_code >= 500:
        default_code = "INTERNAL_ERROR"

    if "invalid or expired reset token" in lowered_message:
        default_code = "AUTH_RESET_TOKEN_EXPIRED"
    elif "invalid token payload" in lowered_message or message == "Invalid token":
        default_code = "AUTH_INVALID_TOKEN"

    return build_error_response(
        status_code=exc.status_code,
        code=default_code,
        message=message,
    )
