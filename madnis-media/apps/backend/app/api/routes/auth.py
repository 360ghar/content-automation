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
    ResetTokenExpiredError,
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


def _resolve_session_expiry(session_data: dict[str, Any]) -> tuple[int, int]:
    expires_in_raw = session_data.get("expires_in")
    try:
        expires_in = int(expires_in_raw) if expires_in_raw is not None else 1800
    except (TypeError, ValueError):
        expires_in = 1800

    expires_at_raw = session_data.get("expires_at")
    try:
        expires_at = int(expires_at_raw) if expires_at_raw is not None else 0
    except (TypeError, ValueError):
        expires_at = 0

    if expires_at <= 0:
        expires_at = int(datetime.now(UTC).timestamp()) + expires_in

    return expires_in, expires_at


def _build_session_payload(
    session_data: dict[str, Any],
    user_payload: dict[str, Any] | None,
) -> tuple[int, dict[str, Any]]:
    expires_in, expires_at = _resolve_session_expiry(session_data)
    session_payload: dict[str, Any] = {
        "access_token": session_data["access_token"],
        "refresh_token": session_data["refresh_token"],
        "expires_at": expires_at,
    }
    if user_payload is not None:
        session_payload["user"] = user_payload
    return expires_in, session_payload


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
    allowed = {o.rstrip("/") for o in (settings.CORS_ORIGINS or [])}

    origin = request.headers.get("origin", "").rstrip("/")
    if origin and origin in allowed:
        return f"{origin}/reset-password"

    referer = request.headers.get("referer")
    if referer:
        parsed = urlsplit(referer)
        if parsed.scheme and parsed.netloc:
            referer_origin = f"{parsed.scheme}://{parsed.netloc}".rstrip("/")
            if referer_origin in allowed:
                return f"{referer_origin}/reset-password"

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
    logger.info("Signup requested", extra={"email_domain": request.email.lower().split("@")[-1]})
    # Sign up the user
    signup_result = await supabase.sign_up(request.email.lower(), request.password)

    # Check if email confirmation is required (no session created)
    if not signup_result.get("session_created", False):
        # Email confirmation required - return 202 Accepted
        response.status_code = status.HTTP_202_ACCEPTED
        logger.info(
            "Signup completed with email confirmation required",
            extra={"email_domain": request.email.lower().split("@")[-1]},
        )
        return SignupResponse(
            message="Account created. Please check your email to verify your account.",
            requires_email_confirmation=True,
            email=request.email.lower(),
        )

    # Email confirmation not required - auto-login
    session_data = signup_result
    if not session_data.get("access_token") or not session_data.get("refresh_token"):
        logger.error(
            "Signup succeeded but session tokens are missing",
            extra={"email_domain": request.email.lower().split("@")[-1]},
        )
        raise AuthenticationError(
            message="Account created but session could not be established. Please log in.",
            error_code="AUTH_SIGNUP_SESSION_MISSING",
        )

    user_payload = session_data.get("user") or signup_result.get("user") or {}
    user_id = user_payload.get("id")
    if not user_id:
        logger.error(
            "Signup session missing user id",
            extra={"email_domain": request.email.lower().split("@")[-1]},
        )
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
    expires_in, session_payload = _build_session_payload(
        session_data,
        profile_response.model_dump(mode="json"),
    )

    logger.info("Signup completed successfully", extra={"user_id": str(user_id)})
    return SignupResponse(
        message="Account created successfully",
        requires_email_confirmation=False,
        email=request.email.lower(),
        access_token=session_data["access_token"],
        refresh_token=session_data["refresh_token"],
        expires_in=expires_in,
        session=session_payload,
        user=profile_response.model_dump(mode="json"),
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    request: LoginRequest,
    supabase: SupabaseClient = Depends(get_supabase),
    user_repo: UserRepository = Depends(get_user_repository),
) -> TokenResponse:
    logger.info("Login requested", extra={"email_domain": request.email.lower().split("@")[-1]})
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
    expires_in, session_payload = _build_session_payload(
        session_data,
        profile_response.model_dump(mode="json"),
    )

    logger.info("Login successful", extra={"user_id": str(user_id)})
    return TokenResponse(
        access_token=session_data["access_token"],
        refresh_token=session_data["refresh_token"],
        expires_in=expires_in,
        session=session_payload,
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
    user_repo: UserRepository = Depends(get_user_repository),
) -> TokenResponse:
    logger.info("Refresh token requested")
    refreshed = await supabase.refresh_token(request.refresh_token)
    user_payload = refreshed.get("user") or {}
    profile_payload: dict[str, Any] | None = None
    user_id = user_payload.get("id")
    if user_id:
        try:
            profile = await _ensure_profile(
                user_repo=user_repo,
                user_id=UUID(str(user_id)),
                email=user_payload.get("email", ""),
                access_token=refreshed.get("access_token"),
                full_name=user_payload.get("user_metadata", {}).get("full_name"),
            )
        except Exception as exc:
            if _is_permission_error(exc):
                logger.warning(
                    "Profile access denied during refresh", extra={"user_id": str(user_id)}
                )
                raise PermissionDeniedError(
                    message="Profile access denied",
                    error_code="AUTH_PROFILE_ACCESS_DENIED",
                ) from exc
            raise
        profile_payload = _to_user_response(profile).model_dump(mode="json")
    expires_in, session_payload = _build_session_payload(refreshed, profile_payload)
    logger.info("Refresh token succeeded")
    return TokenResponse(
        access_token=refreshed["access_token"],
        refresh_token=refreshed["refresh_token"],
        expires_in=expires_in,
        session=session_payload,
        user=profile_payload,
    )


class ResendConfirmationRequest(BaseModel):
    email: EmailStr


@router.post("/resend-confirmation", response_model=MessageResponse)
async def resend_confirmation(
    request: ResendConfirmationRequest,
    supabase: SupabaseClient = Depends(get_supabase),
) -> MessageResponse:
    """Resend email confirmation to user."""
    logger.info(
        "Resend confirmation requested",
        extra={"email_domain": request.email.lower().split("@")[-1]},
    )
    await supabase.resend_confirmation_email(request.email.lower())
    logger.info(
        "Resend confirmation handled", extra={"email_domain": request.email.lower().split("@")[-1]}
    )
    return MessageResponse(
        message="If an account exists with this email, a confirmation email has been sent"
    )


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(
    request: ForgotPasswordRequest,
    http_request: Request,
    supabase: SupabaseClient = Depends(get_supabase),
) -> MessageResponse:
    logger.info(
        "Forgot password requested", extra={"email_domain": request.email.lower().split("@")[-1]}
    )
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
    try:
        await supabase.reset_password(request.token, request.new_password)
    except ResetTokenExpiredError:
        logger.warning("Reset password failed: expired or invalid token")
        raise
    except AuthenticationError:
        logger.warning("Reset password failed: authentication error")
        raise
    return MessageResponse(message="Password successfully reset")


@router.get("/me", response_model=UserProfileResponse)
async def get_current_user_profile(
    current_user: CurrentUser,
    current_user_id: CurrentUserId,
    user_repo: UserRepository = Depends(get_user_repository),
) -> UserProfileResponse:
    logger.info("Fetching current user profile", extra={"user_id": str(current_user_id)})
    user_data = await user_repo.get_profile(current_user_id)
    if user_data is None:
        logger.info(
            "Profile not found, auto-creating from auth data",
            extra={"user_id": str(current_user_id)},
        )
        user_data = await _ensure_profile(
            user_repo=user_repo,
            user_id=current_user_id,
            email=current_user.get("email", ""),
            full_name=current_user.get("user_metadata", {}).get("full_name"),
        )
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
