from __future__ import annotations

import asyncio
import logging
from contextlib import suppress
from typing import Any

from supabase import Client, create_client
from supabase_auth.errors import AuthApiError

from app.core.config import settings
from app.core.exceptions import (
    AuthenticationError,
    EmailNotConfirmedError,
    InvalidCredentialsError,
    InvalidTokenError,
    ResetTokenExpiredError,
    StorageConfigurationError,
    StorageError,
    UserAlreadyExistsError,
)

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

        self._client = self._create_anon_client()
        logger.info("Supabase client initialized")

        if settings.SUPABASE_SERVICE_KEY:
            self._admin_client = create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_KEY)
            logger.info("Supabase admin client initialized")

    def _create_anon_client(self) -> Client:
        if not settings.SUPABASE_URL or not settings.SUPABASE_KEY:
            raise ValueError("Supabase URL and Key must be configured")
        return create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)

    @staticmethod
    def _session_payload(session: Any, user: Any) -> dict[str, Any]:
        return {
            "access_token": getattr(session, "access_token", None),
            "refresh_token": getattr(session, "refresh_token", None),
            "expires_in": getattr(session, "expires_in", None),
            "expires_at": getattr(session, "expires_at", None),
            "user": user.model_dump() if user is not None else None,
        }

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
        scoped_client = self._create_anon_client()
        scoped_client.postgrest.auth(access_token)
        return scoped_client

    async def get_user(self, token: str) -> dict[str, Any]:
        try:
            auth_client = self._create_anon_client().auth
            response = await asyncio.to_thread(auth_client.get_user, token)
            if response is None:
                raise InvalidTokenError(message="Invalid token payload")
            if response.user is None:
                raise InvalidTokenError(message="Invalid token payload")
            return response.user.model_dump()
        except InvalidTokenError:
            raise
        except Exception as e:
            logger.warning("Supabase token validation failed", extra={"error": str(e)})
            raise InvalidTokenError()

    async def sign_in(self, email: str, password: str) -> dict[str, Any]:
        try:
            logger.debug("Supabase sign in", extra={"email": email.lower()})
            auth_client = self._create_anon_client().auth
            response = await asyncio.to_thread(
                auth_client.sign_in_with_password,
                {"email": email, "password": password},
            )
            if response.session is None or response.user is None:
                raise InvalidCredentialsError()
            return self._session_payload(response.session, response.user)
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
            raise InvalidCredentialsError() from e
        except InvalidCredentialsError:
            raise
        except Exception as e:
            logger.exception("Supabase sign in failed", extra={"email": email.lower()})
            raise AuthenticationError(message="Authentication failed") from e

    async def sign_up(self, email: str, password: str) -> dict[str, Any]:
        try:
            logger.debug("Supabase sign up", extra={"email": email.lower()})
            auth_client = self._create_anon_client().auth
            response = await asyncio.to_thread(
                auth_client.sign_up,
                {"email": email, "password": password},
            )
            # Check if session was created (email confirmation disabled)
            # or if user needs to confirm email (no session)
            session_created = response.session is not None
            payload = {
                "user": response.user.model_dump() if response.user else None,
                "session_created": session_created,
            }
            if response.session is not None:
                payload.update(self._session_payload(response.session, response.user))
            return payload
        except AuthApiError as e:
            detail = str(e).lower()
            if "already" in detail and "registered" in detail:
                logger.warning(
                    "Supabase sign up conflict: user exists", extra={"email": email.lower()}
                )
                raise UserAlreadyExistsError() from e
            logger.warning(
                "Supabase sign up failed with auth API error",
                extra={"email": email.lower(), "error": str(e)},
            )
            raise AuthenticationError(
                message="Registration failed",
                error_code="AUTH_SIGNUP_FAILED",
            ) from e
        except UserAlreadyExistsError:
            raise
        except Exception as e:
            logger.exception("Supabase sign up failed", extra={"email": email.lower()})
            raise AuthenticationError(
                message="Registration failed",
                error_code="AUTH_SIGNUP_FAILED",
            ) from e

    async def resend_confirmation_email(self, email: str) -> dict[str, Any]:
        """Resend email confirmation to user."""
        try:
            logger.debug("Resending confirmation email", extra={"email": email.lower()})
            auth_client: Any = self._create_anon_client().auth
            await asyncio.to_thread(auth_client.resend_email, {"email": email, "type": "signup"})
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
            logger.debug("Signing out Supabase session")
            if self._admin_client is not None:
                auth_client = self._admin_client.auth
                await asyncio.to_thread(auth_client.admin.sign_out, token, "session")
            else:
                logger.info(
                    "Supabase admin client unavailable; logout acknowledged without revocation"
                )
        except AuthApiError as e:
            # Auth API errors (e.g. expired/invalid token) are safe to swallow
            logger.warning(
                "Supabase sign out failed (session may already be expired)",
                extra={"error": str(e)},
            )
        except (ConnectionError, OSError, TimeoutError) as e:
            # Transient network errors should not block logout
            logger.warning(
                "Supabase sign out failed due to network error",
                extra={"error": str(e)},
            )
        except Exception as e:
            # Unexpected errors should propagate so callers can react
            logger.error(
                "Supabase sign out failed unexpectedly",
                extra={"error": str(e)},
                exc_info=True,
            )
            raise

    async def send_password_reset_email(
        self,
        email: str,
        redirect_to: str | None = None,
    ) -> dict[str, Any]:
        try:
            logger.debug(
                "Requesting Supabase password reset email",
                extra={"email": email.lower(), "redirect_to": redirect_to},
            )
            options: dict[str, str] = {}
            if redirect_to:
                options["redirect_to"] = redirect_to
            auth_client = self._create_anon_client().auth
            await asyncio.to_thread(auth_client.reset_password_for_email, email, options)
        except AuthApiError as e:
            logger.warning(
                "Supabase password reset request returned generic success",
                extra={"email": email.lower(), "error": str(e)},
            )
        except Exception as e:
            logger.warning(
                "Supabase password reset request failed softly",
                extra={"email": email.lower(), "error": str(e)},
            )
        return {"message": "Password reset email sent if account exists"}

    async def reset_password(self, token: str, new_password: str) -> dict[str, Any]:
        recovery_client = await asyncio.to_thread(
            create_client,
            settings.SUPABASE_URL,
            settings.SUPABASE_KEY,
        )
        try:
            auth_response = await asyncio.to_thread(
                recovery_client.auth.verify_otp,
                {
                    "token_hash": token,
                    "type": "recovery",
                },
            )
        except AuthApiError as e:
            logger.warning("Supabase password reset token rejected", extra={"error": str(e)})
            raise ResetTokenExpiredError(
                message="Reset link has expired. Please request a new one."
            ) from e
        except Exception as e:
            logger.exception("Supabase password reset verification failed")
            raise AuthenticationError(
                message="Password reset failed",
                error_code="AUTH_PASSWORD_RESET_FAILED",
            ) from e

        if auth_response.session is None or auth_response.user is None:
            raise ResetTokenExpiredError()

        try:
            user_response = await asyncio.to_thread(
                recovery_client.auth.update_user,
                {"password": new_password},
            )
        except AuthApiError as e:
            logger.warning("Supabase password update rejected", extra={"error": str(e)})
            raise AuthenticationError(
                message="Password reset failed",
                error_code="AUTH_PASSWORD_RESET_FAILED",
            ) from e
        except Exception as e:
            logger.exception("Supabase password update failed")
            raise AuthenticationError(
                message="Password reset failed",
                error_code="AUTH_PASSWORD_RESET_FAILED",
            ) from e
        finally:
            with suppress(Exception):
                await asyncio.to_thread(recovery_client.auth.sign_out)

        return user_response.user.model_dump()

    async def refresh_token(self, refresh_token: str) -> dict[str, Any]:
        try:
            logger.debug("Refreshing Supabase token")
            auth_client = self._create_anon_client().auth
            response = await asyncio.to_thread(auth_client.refresh_session, refresh_token)
            if response.session is None:
                raise InvalidTokenError(message="Token refresh failed")
            payload = self._session_payload(response.session, getattr(response, "user", None))
            if payload["user"] is None and payload["access_token"]:
                with suppress(Exception):
                    payload["user"] = await self.get_user(str(payload["access_token"]))
            return payload
        except Exception as e:
            logger.warning("Supabase token refresh failed", extra={"error": str(e)})
            raise InvalidTokenError(message="Token refresh failed") from e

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
            storage_bucket = self.admin_client.storage.from_(bucket)
            await asyncio.to_thread(
                storage_bucket.upload,
                path,
                file_data,
                {"content-type": content_type},
            )
            signed_payload = await asyncio.to_thread(
                storage_bucket.create_signed_url,
                path,
                60 * 60 * 24 * 365,
            )
            if isinstance(signed_payload, dict):
                signed_url = signed_payload.get("signedURL") or signed_payload.get("signed_url")
                if isinstance(signed_url, str) and signed_url:
                    return signed_url
            return await asyncio.to_thread(storage_bucket.get_public_url, path)
        except Exception as e:
            logger.exception(
                "Supabase storage upload failed", extra={"bucket": bucket, "path": path}
            )
            raise StorageError(
                message="File upload failed",
                operation="upload",
                bucket=bucket,
                path=path,
            ) from e

    async def delete_file(self, bucket: str, path: str) -> None:
        try:
            logger.info(
                "Deleting file from Supabase storage", extra={"bucket": bucket, "path": path}
            )
            await asyncio.to_thread(self.admin_client.storage.from_(bucket).remove, [path])
        except Exception as e:
            logger.exception(
                "Supabase storage deletion failed", extra={"bucket": bucket, "path": path}
            )
            raise StorageError(
                message="File deletion failed",
                operation="delete",
                bucket=bucket,
                path=path,
            ) from e


supabase_client = SupabaseClient()

# Module-level override registry (shared with app.db.repository).
_SUPABASE_OVERRIDES: dict = {}


def register_supabase_override(factory, override):
    """Register an override for a Supabase factory function."""
    _SUPABASE_OVERRIDES[factory] = override


def clear_supabase_overrides():
    """Remove all registered overrides (useful between test runs)."""
    _SUPABASE_OVERRIDES.clear()


def get_supabase() -> SupabaseClient:
    override = _SUPABASE_OVERRIDES.get(get_supabase)
    if override is not None:
        return override()
    return supabase_client


get_supabase_client = get_supabase


def get_supabase_admin() -> SupabaseClient:
    override = _SUPABASE_OVERRIDES.get(get_supabase_admin)
    if override is not None:
        return override()
    if supabase_client._admin_client is None:
        raise StorageConfigurationError(message="Admin client not configured")
    return supabase_client
