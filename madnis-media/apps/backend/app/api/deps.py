import logging
from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db.supabase import SupabaseClient, get_supabase
from app.utils.request_context import update_request_context

security = HTTPBearer(auto_error=False)
logger = logging.getLogger(__name__)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    supabase: SupabaseClient = Depends(get_supabase),
) -> dict[str, Any]:
    logger.debug("Resolving current user from bearer token")
    if credentials is None:
        logger.warning("Missing bearer credentials")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = credentials.credentials
    try:
        user = await supabase.get_user(token)
        logger.debug("Current user resolved", extra={"user_id": user.get("id")})
    except HTTPException:
        logger.warning("Invalid bearer token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def get_current_user_id(
    current_user: Annotated[dict[str, Any], Depends(get_current_user)],
) -> UUID:
    user_id = current_user.get("id")
    if user_id is None:
        logger.warning("Token payload missing user id")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )
    parsed_user_id = UUID(user_id)
    update_request_context(user_id=str(parsed_user_id))
    logger.debug("Resolved current user id", extra={"user_id": str(parsed_user_id)})
    return parsed_user_id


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
    except HTTPException:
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
OptionalUser = Annotated[dict[str, Any] | None, Depends(get_optional_user)]
Pagination = Annotated[PaginationParams, Depends(pagination_params)]
