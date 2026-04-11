"""
Custom exception classes for Madnis Media.

Provides standardized error handling with error codes, HTTP status codes,
and user-friendly messages for consistent API error responses.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import status


class MadnisMediaException(Exception):  # noqa: N818
    """Base exception for all Madnis Media errors.

    All custom exceptions should inherit from this class.
    """

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code: str = "INTERNAL_ERROR"

    def __init__(
        self,
        message: str = "An unexpected error occurred",
        details: Optional[Dict[str, Any]] = None,
        error_code: Optional[str] = None,
    ):
        self.message = message
        self.details = details or {}
        if error_code:
            self.error_code = error_code
        super().__init__(self.message)

    def to_response(self, request_id: str | None = None) -> Dict[str, Any]:
        """Convert exception to standardized API response format."""
        # Strip internal infrastructure details from client-facing response
        internal_detail_keys = {"path", "bucket", "operation", "table"}
        safe_details = (
            {k: v for k, v in (self.details or {}).items() if k not in internal_detail_keys}
            if self.details
            else None
        )
        response: Dict[str, Any] = {
            "code": self.error_code,
            "message": self.message,
            "details": safe_details or None,
            "statusCode": self.status_code,
        }
        if request_id:
            response["requestId"] = request_id
        return response

    def to_dict(self) -> Dict[str, Any]:
        """Backward-compatible alias for response serialization."""
        return self.to_response()


# ============================================================================
# AUTHENTICATION ERRORS
# ============================================================================


class AuthenticationError(MadnisMediaException):
    """Raised when authentication fails."""

    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "AUTH_UNAUTHORIZED"

    def __init__(
        self,
        message: str = "Authentication required",
        details: Optional[Dict[str, Any]] = None,
        error_code: Optional[str] = None,
    ):
        super().__init__(message, details, error_code)


class EmailNotConfirmedError(MadnisMediaException):
    """Raised when user tries to login but email is not verified."""

    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "AUTH_EMAIL_NOT_CONFIRMED"

    def __init__(
        self,
        message: str = (
            "Email not verified. Please check your inbox and verify your email before logging in."
        ),
        email: Optional[str] = None,
    ):
        details = {}
        if email:
            details["email"] = email
        super().__init__(message, details)


class PermissionDeniedError(MadnisMediaException):
    """Raised when user lacks permission for an action."""

    status_code = status.HTTP_403_FORBIDDEN
    error_code = "PERMISSION_DENIED"

    def __init__(
        self,
        message: str = "You don't have permission to perform this action",
        resource_type: Optional[str] = None,
        error_code: Optional[str] = None,
    ):
        details = {}
        if resource_type:
            details["resource_type"] = resource_type
        super().__init__(message, details, error_code)


class InvalidCredentialsError(AuthenticationError):
    """Raised when the provided credentials are invalid."""

    error_code = "AUTH_INVALID_CREDENTIALS"

    def __init__(self, message: str = "Incorrect email or password"):
        super().__init__(message=message, error_code=self.error_code)


class InvalidTokenError(AuthenticationError):
    """Raised when an access or refresh token is invalid."""

    error_code = "AUTH_INVALID_TOKEN"

    def __init__(
        self,
        message: str = "Invalid token",
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message=message, details=details, error_code=self.error_code)


class UserAlreadyExistsError(MadnisMediaException):
    """Raised when creating an account that already exists."""

    status_code = status.HTTP_409_CONFLICT
    error_code = "AUTH_USER_ALREADY_EXISTS"

    def __init__(self, message: str = "User already exists"):
        super().__init__(message)


class ResetTokenExpiredError(MadnisMediaException):
    """Raised when a password reset token is invalid or expired."""

    status_code = status.HTTP_400_BAD_REQUEST
    error_code = "AUTH_RESET_TOKEN_EXPIRED"

    def __init__(self, message: str = "Invalid or expired reset token"):
        super().__init__(message)


# ============================================================================
# VALIDATION ERRORS
# ============================================================================


class ValidationError(MadnisMediaException):
    """Raised when request validation fails."""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    error_code = "VALIDATION_ERROR"

    def __init__(
        self,
        message: str = "Invalid request data",
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message, details)


class FileTooLargeError(ValidationError):
    """Raised when uploaded file exceeds size limit."""

    error_code = "FILE_TOO_LARGE"

    def __init__(self, max_size_mb: int = 10):
        super().__init__(
            f"File size exceeds {max_size_mb}MB limit", details={"max_size_mb": max_size_mb}
        )


class UnsupportedMediaTypeError(MadnisMediaException):
    """Raised when file type is not supported."""

    status_code = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
    error_code = "UNSUPPORTED_MEDIA_TYPE"

    def __init__(
        self, allowed_types: Optional[list] = None, message: str = "Unsupported file type"
    ):
        super().__init__(
            message,
            details={"allowed_types": allowed_types or ["image/jpeg", "image/png", "image/webp"]},
        )


# ============================================================================
# NOT FOUND ERRORS
# ============================================================================


class NotFoundError(MadnisMediaException):
    """Base class for resource not found errors."""

    status_code = status.HTTP_404_NOT_FOUND
    error_code = "NOT_FOUND"

    def __init__(
        self,
        message: str = "Resource not found",
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
    ):
        details = {}
        if resource_type:
            details["resource_type"] = resource_type
        if resource_id:
            details["resource_id"] = resource_id
        super().__init__(message, details)


class ProjectNotFoundError(NotFoundError):
    """Raised when a project is not found."""

    error_code = "PROJECT_NOT_FOUND"

    def __init__(self, project_id: Optional[str] = None):
        super().__init__("Project not found", "project", project_id)


class AssetNotFoundError(NotFoundError):
    """Raised when an asset is not found."""

    error_code = "ASSET_NOT_FOUND"

    def __init__(self, asset_id: Optional[str] = None):
        super().__init__("Asset not found", "asset", asset_id)


class ShotNotFoundError(NotFoundError):
    """Raised when a shot is not found."""

    error_code = "SHOT_NOT_FOUND"

    def __init__(self, shot_id: Optional[str] = None):
        super().__init__("Shot not found", "shot", shot_id)


# ============================================================================
# SERVICE ERRORS
# ============================================================================


class ServiceError(MadnisMediaException):
    """Raised when an external service fails."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "SERVICE_UNAVAILABLE"

    def __init__(
        self,
        message: str = "Service temporarily unavailable",
        service_name: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        _details = details or {}
        if service_name:
            _details["service"] = service_name
        super().__init__(message, _details)


class AIServiceError(ServiceError):
    """Raised when AI service fails."""

    error_code = "AI_SERVICE_ERROR"

    def __init__(self, message: str = "AI service unavailable"):
        super().__init__(message, "ai")


class StorageServiceError(ServiceError):
    """Raised when storage service fails."""

    error_code = "STORAGE_SERVICE_ERROR"

    def __init__(self, message: str = "Storage service unavailable"):
        super().__init__(message, "storage")


class DatabaseError(MadnisMediaException):
    """Raised when a database operation fails."""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code = "DATABASE_ERROR"

    def __init__(
        self,
        message: str = "Database operation failed",
        operation: Optional[str] = None,
    ):
        details = {}
        if operation:
            details["operation"] = operation
        super().__init__(message, details)


class RepositoryError(DatabaseError):
    """Raised when a repository operation fails."""

    error_code = "REPOSITORY_ERROR"

    def __init__(
        self,
        message: str = "Persistent storage operation failed",
        *,
        operation: Optional[str] = None,
        table: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        merged_details = dict(details or {})
        if operation:
            merged_details["operation"] = operation
        if table:
            merged_details["table"] = table
        super().__init__(message=message, operation=operation)
        self.details = merged_details


class StorageError(MadnisMediaException):
    """Raised when file storage operations fail."""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code = "STORAGE_ERROR"

    def __init__(
        self,
        message: str = "Storage operation failed",
        *,
        operation: Optional[str] = None,
        bucket: Optional[str] = None,
        path: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        merged_details = dict(details or {})
        if operation:
            merged_details["operation"] = operation
        if bucket:
            merged_details["bucket"] = bucket
        if path:
            merged_details["path"] = path
        super().__init__(message=message, details=merged_details)


class StorageConfigurationError(StorageError):
    """Raised when a required storage client or bucket is unavailable."""

    error_code = "STORAGE_CONFIG_ERROR"

    def __init__(self, message: str = "Storage backend is not configured correctly"):
        super().__init__(message=message, operation="configure")


# ============================================================================
# RATE LIMIT ERRORS
# ============================================================================


class RateLimitError(MadnisMediaException):
    """Raised when rate limit is exceeded."""

    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    error_code = "RATE_LIMIT_EXCEEDED"

    def __init__(
        self,
        message: str = "Too many requests. Please try again later.",
        retry_after: Optional[int] = None,
    ):
        details = {}
        if retry_after:
            details["retry_after_seconds"] = retry_after
        super().__init__(message, details)


# ============================================================================
# PIPELINE PHASE ERRORS
# ============================================================================


class PipelinePhaseError(MadnisMediaException):
    """Base exception for pipeline phase failures with structured classification."""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code = "PIPELINE_PHASE_ERROR"

    def __init__(
        self,
        message: str = "Pipeline phase failed",
        *,
        phase: Optional[str] = None,
        retriable: bool = False,
        error_code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        self.phase = phase
        self.retriable = retriable
        merged_details = dict(details or {})
        if phase:
            merged_details["phase"] = phase
        merged_details["retriable"] = retriable
        super().__init__(message, merged_details, error_code)


class IdeationError(PipelinePhaseError):
    """Raised when the ideation phase fails."""

    error_code = "IDEATION_ERROR"

    def __init__(self, message: str = "Ideation failed", *, retriable: bool = True):
        super().__init__(message, phase="ideation", retriable=retriable, error_code=self.error_code)


class ScriptGenerationError(PipelinePhaseError):
    """Raised when script generation fails."""

    error_code = "SCRIPT_GENERATION_ERROR"

    def __init__(self, message: str = "Script generation failed", *, retriable: bool = True):
        super().__init__(
            message, phase="script_generation", retriable=retriable, error_code=self.error_code
        )


class QCError(PipelinePhaseError):
    """Raised when quality control fails."""

    error_code = "QC_ERROR"

    def __init__(self, message: str = "Quality check failed", *, retriable: bool = False):
        super().__init__(message, phase="qc", retriable=retriable, error_code=self.error_code)


class MediaGenerationError(PipelinePhaseError):
    """Raised when media generation (frames, video, audio) fails."""

    error_code = "MEDIA_GENERATION_ERROR"

    def __init__(
        self,
        message: str = "Media generation failed",
        *,
        phase: Optional[str] = None,
        retriable: bool = True,
    ):
        super().__init__(message, phase=phase, retriable=retriable, error_code=self.error_code)


class PipelineLockLost(PipelinePhaseError):  # noqa: N818
    """Raised when a pipeline instance has lost its distributed lock mid-run.

    Typically happens when the instance stalled long enough for its lock to be
    reclaimed by another instance.  The running pipeline must abort cleanly to
    prevent concurrent execution on the same project.
    """

    status_code = status.HTTP_409_CONFLICT
    error_code = "PIPELINE_LOCK_LOST"

    def __init__(
        self,
        message: str = "Pipeline lock was reclaimed by another instance",
        *,
        project_id: Optional[str] = None,
    ):
        details: Dict[str, Any] = {}
        if project_id:
            details["project_id"] = project_id
        super().__init__(
            message,
            phase="lock_heartbeat",
            retriable=False,
            error_code=self.error_code,
            details=details,
        )
