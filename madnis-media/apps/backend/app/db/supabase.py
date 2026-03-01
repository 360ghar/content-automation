from __future__ import annotations

import logging
from typing import Any

from fastapi import Depends, HTTPException, Request, status
from gotrue.errors import AuthApiError
from supabase import Client, create_client

from app.core.config import settings
from app.core.exceptions import EmailNotConfirmedError

logger = logging.getLogger(__name__)


class SupabaseClient:
    _instance: SupabaseClient | None = None
    _client: Client | None = None
    _admin_client: Client | None = None

    def __new__(cls) -> SupabaseClient:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def initialize(self) -> None:
        if self._client is not None:
            return

        if not settings.SUPABASE_URL or not settings.SUPABASE_KEY:
            raise ValueError("Supabase URL and Key must be configured")

        self._client = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)
        logger.info("Supabase client initialized")

        if settings.SUPABASE_SERVICE_KEY:
            self._admin_client = create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_KEY)
            logger.info("Supabase admin client initialized")

    @property
    def client(self) -> Client:
        if self._client is None:
            self.initialize()
        if self._client is None:
            raise RuntimeError("Supabase client not initialized")
        return self._client

    @property
    def admin_client(self) -> Client:
        if self._admin_client is None:
            self.initialize()
        if self._admin_client is None:
            raise RuntimeError("Supabase admin client not initialized")
        return self._admin_client

    def create_user_scoped_client(self, access_token: str) -> Client:
        scoped_client = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)
        scoped_client.postgrest.auth(access_token)
        return scoped_client

    async def get_user(self, token: str) -> dict[str, Any]:
        try:
            logger.debug("Fetching user from Supabase token")
            response = self.client.auth.get_user(token)
            if response is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token payload",
                )
            if response.user is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token payload",
                )
            return response.user.model_dump()
        except Exception as e:
            logger.warning("Supabase token validation failed", extra={"error": str(e)})
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Invalid token: {str(e)}",
            )

    async def sign_in(self, email: str, password: str) -> dict[str, Any]:
        try:
            logger.debug("Supabase sign in", extra={"email": email.lower()})
            response = self.client.auth.sign_in_with_password(
                {"email": email, "password": password}
            )
            if response.session is None or response.user is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Authentication failed: missing session",
                )
            return {
                "access_token": response.session.access_token,
                "refresh_token": response.session.refresh_token,
                "user": response.user.model_dump(),
            }
        except AuthApiError as e:
            # Check for email not confirmed error
            if "email_not_confirmed" in str(e).lower():
                logger.warning(
                    "Supabase sign in blocked: email not confirmed", extra={"email": email.lower()}
                )
                raise EmailNotConfirmedError(email=email) from e
            logger.warning(
                "Supabase sign in failed: invalid credentials", extra={"email": email.lower()}
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
            ) from e
        except Exception as e:
            logger.exception("Supabase sign in failed", extra={"email": email.lower()})
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Authentication failed: {str(e)}",
            ) from e

    async def sign_up(self, email: str, password: str) -> dict[str, Any]:
        try:
            logger.debug("Supabase sign up", extra={"email": email.lower()})
            response = self.client.auth.sign_up({"email": email, "password": password})
            # Check if session was created (email confirmation disabled)
            # or if user needs to confirm email (no session)
            session_created = response.session is not None
            return {
                "user": response.user.model_dump() if response.user else None,
                "session_created": session_created,
            }
        except AuthApiError as e:
            detail = str(e).lower()
            if "already" in detail and "registered" in detail:
                logger.warning(
                    "Supabase sign up conflict: user exists", extra={"email": email.lower()}
                )
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="User already exists",
                ) from e
            logger.warning(
                "Supabase sign up failed with auth API error",
                extra={"email": email.lower(), "error": str(e)},
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Registration failed: {str(e)}",
            ) from e
        except Exception as e:
            logger.exception("Supabase sign up failed", extra={"email": email.lower()})
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Registration failed: {str(e)}",
            ) from e

    async def resend_confirmation_email(self, email: str) -> dict[str, Any]:
        """Resend email confirmation to user."""
        try:
            logger.debug("Resending confirmation email", extra={"email": email.lower()})
            auth_client: Any = self.client.auth
            auth_client.resend_email({"email": email, "type": "signup"})
            return {"message": "Confirmation email sent"}
        except Exception:
            logger.warning(
                "Resend confirmation email returned generic success", extra={"email": email.lower()}
            )
            # Don't expose whether email exists for security
            # Always return success even if email doesn't exist
            return {
                "message": (
                    "If an account exists with this email, a confirmation email has been sent"
                )
            }

    async def sign_out(self, token: str) -> None:
        try:
            self.client.auth.admin.sign_out(token)
        except Exception:
            logger.debug("Supabase sign out ignored exception")
            pass

    async def refresh_token(self, refresh_token: str) -> dict[str, Any]:
        try:
            logger.debug("Refreshing Supabase token")
            response = self.client.auth.refresh_session(refresh_token)
            if response.session is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token refresh failed: missing session",
                )
            return {
                "access_token": response.session.access_token,
                "refresh_token": response.session.refresh_token,
            }
        except Exception as e:
            logger.warning("Supabase token refresh failed", extra={"error": str(e)})
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Token refresh failed: {str(e)}",
            )

    def storage(self, bucket: str | None = None) -> Any:
        """Get storage client with anon key (subject to RLS)."""
        if bucket:
            return self.client.storage.from_(bucket)
        return self.client.storage

    def admin_storage(self, bucket: str | None = None) -> Any:
        """Get storage client with admin privileges (bypasses RLS).

        Use this for backend operations that run without user context,
        such as pipeline asset generation.
        """
        if bucket:
            return self.admin_client.storage.from_(bucket)
        return self.admin_client.storage

    async def upload_file(self, bucket: str, path: str, file_data: bytes, content_type: str) -> str:
        try:
            logger.info(
                "Uploading file to Supabase storage",
                extra={"bucket": bucket, "path": path, "bytes": len(file_data)},
            )
            self.admin_client.storage.from_(bucket).upload(
                path, file_data, {"content-type": content_type}
            )
            return self.admin_client.storage.from_(bucket).get_public_url(path)
        except Exception as e:
            logger.exception(
                "Supabase storage upload failed", extra={"bucket": bucket, "path": path}
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"File upload failed: {str(e)}",
            )

    async def delete_file(self, bucket: str, path: str) -> None:
        try:
            logger.info(
                "Deleting file from Supabase storage", extra={"bucket": bucket, "path": path}
            )
            self.admin_client.storage.from_(bucket).remove([path])
        except Exception as e:
            logger.exception(
                "Supabase storage deletion failed", extra={"bucket": bucket, "path": path}
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"File deletion failed: {str(e)}",
            )


supabase_client = SupabaseClient()


def get_supabase() -> SupabaseClient:
    return supabase_client


get_supabase_client = get_supabase


def get_supabase_admin() -> SupabaseClient:
    if supabase_client._admin_client is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Admin client not configured",
        )
    return supabase_client


async def get_current_user_id(
    request: Request,
    supabase: SupabaseClient = Depends(get_supabase),
) -> str:
    user = await get_current_user(request, supabase)
    user_id = user.get("id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )
    return str(user_id)


async def get_user_from_token(
    token: str,
    supabase: SupabaseClient | None = None,
) -> dict[str, Any]:
    client = supabase or get_supabase()
    return await client.get_user(token)


async def get_current_user(
    request: Request,
    supabase: SupabaseClient = Depends(get_supabase),
) -> dict[str, Any]:
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
        )
    token = auth_header.split(" ")[1]
    return await supabase.get_user(token)
