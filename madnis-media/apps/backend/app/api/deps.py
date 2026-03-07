import logging
from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.exceptions import InvalidTokenError
from app.db.supabase import SupabaseClient, get_supabase
from app.utils.request_context import update_request_context

security = HTTPBearer(auto_error=False)
logger = logging.getLogger(__name__)


def _auth_failure_log_level(error_code: str) -> int:
    if error_code == "AUTH_INVALID_TOKEN":
        return logging.DEBUG
    return logging.WARNING


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    supabase: SupabaseClient = Depends(get_supabase),
) -> dict[str, Any]:
    logger.debug("Resolving current user from bearer token")
    if credentials is None:
        logger.log(_auth_failure_log_level("AUTH_INVALID_TOKEN"), "Missing bearer credentials")
        raise InvalidTokenError(message="Not authenticated")
    token = credentials.credentials
    try:
        user = await supabase.get_user(token)
        logger.debug("Current user resolved", extra={"user_id": user.get("id")})
    except Exception:
        logger.log(_auth_failure_log_level("AUTH_INVALID_TOKEN"), "Invalid bearer token")
        raise InvalidTokenError()
    return user


async def get_current_user_id(
    current_user: Annotated[dict[str, Any], Depends(get_current_user)],
) -> UUID:
    user_id = current_user.get("id")
    if user_id is None:
        logger.log(_auth_failure_log_level("AUTH_INVALID_TOKEN"), "Token payload missing user id")
        raise InvalidTokenError(message="Invalid token payload")
    try:
        parsed_user_id = UUID(str(user_id))
    except (TypeError, ValueError) as exc:
        logger.log(
            _auth_failure_log_level("AUTH_INVALID_TOKEN"),
            "Token payload contains invalid user id",
            extra={"user_id": user_id},
        )
        raise InvalidTokenError(message="Invalid token payload") from exc
    update_request_context(user_id=str(parsed_user_id))
    logger.debug("Resolved current user id", extra={"user_id": str(parsed_user_id)})
    return parsed_user_id


async def get_current_access_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
) -> str:
    if credentials is None:
        logger.log(
            _auth_failure_log_level("AUTH_INVALID_TOKEN"),
            "Missing bearer credentials for token dependency",
        )
        raise InvalidTokenError(message="Not authenticated")
    return credentials.credentials


async def get_optional_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    supabase: SupabaseClient = Depends(get_supabase),
) -> dict[str, Any] | None:
    if credentials is None:
        logger.debug("Optional user lookup skipped: no credentials")
        return None
    token = credentials.credentials
    try:
        user = await supabase.get_user(token)
        if user.get("id"):
            update_request_context(user_id=str(user.get("id")))
        logger.debug("Optional user resolved", extra={"user_id": user.get("id")})
        return user
    except Exception:
        logger.debug("Optional user lookup failed due to invalid token")
        return None


class PaginationParams:
    def __init__(
        self,
        page: Annotated[int, Query(ge=1, description="Page number")] = 1,
        page_size: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
    ) -> None:
        self.page = page
        self.page_size = page_size
        self.offset = (page - 1) * page_size
        self.limit = page_size


async def pagination_params(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PaginationParams:
    return PaginationParams(page=page, page_size=page_size)


CurrentUser = Annotated[dict[str, Any], Depends(get_current_user)]
CurrentUserId = Annotated[UUID, Depends(get_current_user_id)]
CurrentAccessToken = Annotated[str, Depends(get_current_access_token)]
OptionalUser = Annotated[dict[str, Any] | None, Depends(get_optional_user)]
Pagination = Annotated[PaginationParams, Depends(pagination_params)]
