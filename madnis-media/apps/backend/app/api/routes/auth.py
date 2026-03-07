import logging
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, EmailStr, Field

from app.api.deps import CurrentAccessToken, CurrentUser, CurrentUserId
from app.core.config import settings
from app.core.exceptions import (
    AuthenticationError,
    InvalidCredentialsError,
    PermissionDeniedError,
)
from app.db import SupabaseClient, UserRepository, get_supabase, get_user_repository
from app.models import UserPreferences

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: str | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = 1800
    session: dict[str, Any] | None = None
    user: dict[str, Any] | None = None


class SignupResponse(BaseModel):
    message: str = "Account created successfully"
    requires_email_confirmation: bool = False
    email: str | None = None
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str = "bearer"
    expires_in: int = 1800
    session: dict[str, Any] | None = None
    user: dict[str, Any] | None = None


class RefreshRequest(BaseModel):
    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8)


class UserProfileResponse(BaseModel):
    id: UUID
    email: str
    full_name: str | None
    avatar_url: str | None
    preferences: UserPreferences
    created_at: datetime
    updated_at: datetime


class UpdateProfileRequest(BaseModel):
    full_name: str | None = None
    avatar_url: str | None = None
    preferences: UserPreferences | None = None


class MessageResponse(BaseModel):
    message: str


def _to_user_response(user_data: dict[str, Any]) -> UserProfileResponse:
    logger.debug("Serializing user profile response", extra={"user_id": str(user_data.get("id"))})
    preferences = user_data.get("preferences") or {}
    if not isinstance(preferences, UserPreferences):
        preferences = UserPreferences(**preferences)

    created_at = user_data.get("created_at") or datetime.now(UTC)
    updated_at = user_data.get("updated_at") or datetime.now(UTC)

    return UserProfileResponse(
        id=UUID(str(user_data["id"])),
        email=user_data["email"],
        full_name=user_data.get("full_name"),
        avatar_url=user_data.get("avatar_url"),
        preferences=preferences,
        created_at=created_at,
        updated_at=updated_at,
    )


def _is_permission_error(exc: Exception) -> bool:
    message = ""
    if isinstance(exc, PermissionDeniedError):
        return True
    if isinstance(exc, AuthenticationError):
        return exc.error_code == "AUTH_PROFILE_ACCESS_DENIED"
    detail = getattr(exc, "detail", None)
    if detail is not None:
        message = str(detail).lower()
    else:
        message = str(exc).lower()
    return "42501" in message or "permission denied" in message or "forbidden" in message


def _password_reset_redirect_url(request: Request) -> str | None:
    origin = request.headers.get("origin")
    if origin:
        return f"{origin.rstrip('/')}/reset-password"

    referer = request.headers.get("referer")
    if referer:
        parsed = urlsplit(referer)
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}/reset-password"

    if settings.CORS_ORIGINS:
        return f"{settings.CORS_ORIGINS[0].rstrip('/')}/reset-password"

    return None


async def _ensure_profile(
    user_repo: UserRepository,
    user_id: UUID,
    email: str,
    access_token: str | None = None,
    full_name: str | None = None,
) -> dict[str, Any]:
    logger.debug("Ensuring user profile exists", extra={"user_id": str(user_id)})
    existing = await user_repo.get_profile(user_id, user_token=access_token)
    if existing is not None:
        logger.debug("Existing user profile found", extra={"user_id": str(user_id)})
        return existing

    logger.info("Creating missing user profile", extra={"user_id": str(user_id)})
    return await user_repo.upsert_profile(
        user_id,
        {
            "email": email,
            "full_name": full_name,
            "avatar_url": None,
            "preferences": UserPreferences().model_dump(),
        },
        user_token=access_token,
    )


@router.post("/signup", response_model=SignupResponse, status_code=status.HTTP_201_CREATED)
async def signup(
    request: SignupRequest,
    response: Response,
    supabase: SupabaseClient = Depends(get_supabase),
    user_repo: UserRepository = Depends(get_user_repository),
) -> SignupResponse:
    logger.info("Signup requested", extra={"email": request.email.lower()})
    # Sign up the user
    signup_result = await supabase.sign_up(request.email.lower(), request.password)

    # Check if email confirmation is required (no session created)
    if not signup_result.get("session_created", False):
        # Email confirmation required - return 202 Accepted
        response.status_code = status.HTTP_202_ACCEPTED
        logger.info(
            "Signup completed with email confirmation required",
            extra={"email": request.email.lower()},
        )
        return SignupResponse(
            message="Account created. Please check your email to verify your account.",
            requires_email_confirmation=True,
            email=request.email.lower(),
        )

    # Email confirmation not required - auto-login
    session_data = await supabase.sign_in(request.email.lower(), request.password)

    user_payload = session_data.get("user") or {}
    user_id = user_payload.get("id")
    if not user_id:
        logger.error("Signup session missing user id", extra={"email": request.email.lower()})
        raise AuthenticationError(
            message="Failed to create user",
            error_code="AUTH_SIGNUP_FAILED",
        )

    try:
        profile = await _ensure_profile(
            user_repo=user_repo,
            user_id=UUID(str(user_id)),
            email=user_payload.get("email", request.email.lower()),
            access_token=session_data.get("access_token"),
            full_name=request.full_name,
        )
    except Exception as exc:
        if _is_permission_error(exc):
            logger.warning("Profile access denied after signup", extra={"user_id": str(user_id)})
            raise PermissionDeniedError(
                message="Profile access denied",
                error_code="AUTH_PROFILE_ACCESS_DENIED",
            ) from exc
        raise

    profile_response = _to_user_response(profile)
    expires_at = int(datetime.now(UTC).timestamp()) + 1800

    logger.info("Signup completed successfully", extra={"user_id": str(user_id)})
    return SignupResponse(
        message="Account created successfully",
        requires_email_confirmation=False,
        email=request.email.lower(),
        access_token=session_data["access_token"],
        refresh_token=session_data["refresh_token"],
        session={
            "access_token": session_data["access_token"],
            "refresh_token": session_data["refresh_token"],
            "expires_at": expires_at,
            "user": profile_response.model_dump(mode="json"),
        },
        user=profile_response.model_dump(mode="json"),
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    request: LoginRequest,
    supabase: SupabaseClient = Depends(get_supabase),
    user_repo: UserRepository = Depends(get_user_repository),
) -> TokenResponse:
    logger.info("Login requested", extra={"email": request.email.lower()})
    session_data = await supabase.sign_in(request.email.lower(), request.password)
    user_payload = session_data.get("user") or {}

    user_id = user_payload.get("id")
    if not user_id:
        logger.warning("Login failed due to missing user id in session")
        raise InvalidCredentialsError()

    try:
        profile = await _ensure_profile(
            user_repo=user_repo,
            user_id=UUID(str(user_id)),
            email=user_payload.get("email", request.email.lower()),
            access_token=session_data.get("access_token"),
            full_name=user_payload.get("user_metadata", {}).get("full_name"),
        )
    except Exception as exc:
        if _is_permission_error(exc):
            logger.warning("Profile access denied during login", extra={"user_id": str(user_id)})
            raise PermissionDeniedError(
                message="Profile access denied",
                error_code="AUTH_PROFILE_ACCESS_DENIED",
            ) from exc
        raise

    profile_response = _to_user_response(profile)
    expires_at = int(datetime.now(UTC).timestamp()) + 1800

    logger.info("Login successful", extra={"user_id": str(user_id)})
    return TokenResponse(
        access_token=session_data["access_token"],
        refresh_token=session_data["refresh_token"],
        session={
            "access_token": session_data["access_token"],
            "refresh_token": session_data["refresh_token"],
            "expires_at": expires_at,
            "user": profile_response.model_dump(mode="json"),
        },
        user=profile_response.model_dump(mode="json"),
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    current_user: CurrentUser,
    access_token: CurrentAccessToken,
    supabase: SupabaseClient = Depends(get_supabase),
) -> MessageResponse:
    logger.info("Logout requested", extra={"user_id": str(current_user.get("id"))})
    await supabase.sign_out(access_token)
    return MessageResponse(message="Successfully logged out")


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    request: RefreshRequest,
    supabase: SupabaseClient = Depends(get_supabase),
) -> TokenResponse:
    logger.info("Refresh token requested")
    refreshed = await supabase.refresh_token(request.refresh_token)
    logger.info("Refresh token succeeded")
    return TokenResponse(
        access_token=refreshed["access_token"],
        refresh_token=refreshed["refresh_token"],
    )


class ResendConfirmationRequest(BaseModel):
    email: EmailStr


@router.post("/resend-confirmation", response_model=MessageResponse)
async def resend_confirmation(
    request: ResendConfirmationRequest,
    supabase: SupabaseClient = Depends(get_supabase),
) -> MessageResponse:
    """Resend email confirmation to user."""
    logger.info("Resend confirmation requested", extra={"email": request.email.lower()})
    await supabase.resend_confirmation_email(request.email.lower())
    logger.info("Resend confirmation handled", extra={"email": request.email.lower()})
    return MessageResponse(
        message="If an account exists with this email, a confirmation email has been sent"
    )


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(
    request: ForgotPasswordRequest,
    http_request: Request,
    supabase: SupabaseClient = Depends(get_supabase),
) -> MessageResponse:
    logger.info("Forgot password requested", extra={"email": request.email.lower()})
    await supabase.send_password_reset_email(
        request.email.lower(),
        redirect_to=_password_reset_redirect_url(http_request),
    )
    return MessageResponse(message="Password reset email sent if account exists")


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(
    request: ResetPasswordRequest,
    supabase: SupabaseClient = Depends(get_supabase),
) -> MessageResponse:
    logger.info("Reset password requested")
    await supabase.reset_password(request.token, request.new_password)
    return MessageResponse(message="Password successfully reset")


@router.get("/me", response_model=UserProfileResponse)
async def get_current_user_profile(
    current_user_id: CurrentUserId,
    user_repo: UserRepository = Depends(get_user_repository),
) -> UserProfileResponse:
    logger.info("Fetching current user profile", extra={"user_id": str(current_user_id)})
    user_data = await user_repo.get_profile(current_user_id)
    if user_data is None:
        logger.warning("Current user profile not found", extra={"user_id": str(current_user_id)})
        raise AuthenticationError(message="User not found", error_code="AUTH_USER_NOT_FOUND")
    logger.debug("Current user profile fetched", extra={"user_id": str(current_user_id)})
    return _to_user_response(user_data)


@router.patch("/me", response_model=UserProfileResponse)
async def update_profile(
    request: UpdateProfileRequest,
    current_user_id: CurrentUserId,
    user_repo: UserRepository = Depends(get_user_repository),
) -> UserProfileResponse:
    logger.info("Updating current user profile", extra={"user_id": str(current_user_id)})
    updates: dict[str, Any] = {}
    if request.full_name is not None:
        updates["full_name"] = request.full_name
    if request.avatar_url is not None:
        updates["avatar_url"] = request.avatar_url
    if request.preferences is not None:
        updates["preferences"] = request.preferences.model_dump()

    user_data = await user_repo.update_profile(current_user_id, updates)
    logger.info("Current user profile updated", extra={"user_id": str(current_user_id)})
    return _to_user_response(user_data)
