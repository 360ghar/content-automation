import base64
import hashlib
import json
import logging
import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import api_routers
from app.core.config import settings
from app.core.exceptions import (
    AuthenticationError,
    EmailNotConfirmedError,
    MadnisMediaException,
    RateLimitError,
    ValidationError,
)
from app.core.http_errors import build_error_response, normalize_http_exception
from app.core.rate_limit import categorize_path, rate_limiter
from app.core.startup_restore import restore_pipelines_from_bundle_store
from app.pipeline.bundle_store import ProductionBundleStore
from app.pipeline.orchestrator import get_pipeline_orchestrator
from app.utils.logger import (
    get_logger,
    setup_console_logging,
    setup_file_logging,
    shorten_id,
    summarize_validation_errors,
)
from app.utils.request_context import (
    clear_request_context,
    get_request_context,
    set_request_context,
    update_request_context,
)

# Set up console logging immediately (file handlers added in lifespan)
setup_console_logging(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    log_file_level=settings.LOG_FILE_LEVEL,
)
logger = get_logger(__name__)


def should_log_request(method: str, path: str, status_code: int, duration_ms: float) -> bool:
    _ = (method, path)
    if method.upper() == "OPTIONS":
        return False
    if status_code >= 500:
        return True
    if duration_ms >= settings.LOG_REQUEST_SLOW_MS:
        return True
    return False


def _ensure_request_context(request: Request) -> str:
    existing = get_request_context()
    request_id = existing.get("request_id")
    if not isinstance(request_id, str) or not request_id:
        request_id = request.headers.get("X-Request-ID") or str(uuid4())

    request.state.request_id = request_id
    client_host = request.client.host if request.client else "unknown"
    set_request_context(
        {
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "client_ip": client_host,
            **existing,
        }
    )
    return request_id


def _decode_bearer_subject(token: str) -> str | None:
    if token.count(".") != 2:
        return None

    try:
        payload = token.split(".", 2)[1]
        padded = payload + "=" * (-len(payload) % 4)
        decoded = base64.urlsafe_b64decode(padded.encode("utf-8"))
        claims = json.loads(decoded.decode("utf-8"))
    except Exception:
        return None

    for key in ("sub", "user_id", "id"):
        value = claims.get(key)
        if isinstance(value, (str, int)):
            return str(value)
    return None


def _rate_limit_identity(request: Request) -> str:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        if token:
            subject = _decode_bearer_subject(token)
            if subject:
                return f"user:{subject}"
            return f"token:{hashlib.sha256(token.encode('utf-8')).hexdigest()}"

    client_host = request.client.host if request.client else "anonymous"
    return f"ip:{client_host}"


def _build_request_log_message(
    *,
    method: str,
    path: str,
    status_code: int,
    duration_ms: float,
    project_id: str | None = None,
) -> str:
    message = f"{method} {path} -> {status_code} ({duration_ms:.2f} ms)"
    if project_id:
        message = f"{message} project={shorten_id(project_id)}"
    return message


def should_log_handled_exception(status_code: int, error_code: str | None = None) -> bool:
    if status_code >= 500:
        return True
    if error_code in {
        "AUTH_INVALID_TOKEN",
        "AUTH_USER_ALREADY_EXISTS",
        "VALIDATION_ERROR",
        "NOT_FOUND",
    }:
        return False
    if status_code in {401, 404, 409, 422}:
        return False
    return True


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    # Add file handlers now that we're in the actual worker process
    setup_file_logging(
        log_file_enabled=settings.LOG_FILE_ENABLED,
        log_file_path=settings.LOG_FILE_PATH,
        log_session_file_enabled=settings.LOG_SESSION_FILE_ENABLED,
        log_sessions_dir=settings.LOG_SESSIONS_DIR,
        log_file_max_bytes=settings.LOG_FILE_MAX_BYTES,
        log_file_backup_count=settings.LOG_FILE_BACKUP_COUNT,
        log_file_level=settings.LOG_FILE_LEVEL,
    )

    logger.info(f"Starting {settings.APP_NAME} in {settings.APP_ENV} mode")
    logger.info("Initializing application...")

    # Initialize distributed pipeline lock when Supabase is available
    if settings.SUPABASE_SERVICE_KEY:
        try:
            from app.db.supabase import get_supabase
            from app.pipeline.distributed_lock import PipelineLock

            supabase_client = get_supabase()
            if supabase_client and supabase_client.admin_client is not None:
                get_pipeline_orchestrator().set_pipeline_lock(
                    PipelineLock(supabase_client)
                )
                logger.info("Distributed pipeline lock initialized")
        except Exception as e:
            logger.warning(
                "Failed to initialize distributed pipeline lock",
                extra={"error": str(e)},
            )

    # Start periodic background eviction of stale pipeline contexts (Issue 16)
    _eviction_task = get_pipeline_orchestrator().start_background_eviction()

    # Resume paused/running pipelines from bundle store
    if settings.PIPELINE_AUTO_RESUME_ON_STARTUP:
        try:
            restored_count = await restore_pipelines_from_bundle_store(
                bundle_store=ProductionBundleStore(),
                orchestrator=get_pipeline_orchestrator(),
                logger=logger,
            )

            if restored_count > 0:
                logger.info(f"Restored {restored_count} pipeline(s) from bundle store")
        except Exception as e:
            logger.warning(
                "Failed to restore pipelines from bundle store",
                extra={"error": str(e)},
            )

    yield

    import asyncio
    from contextlib import suppress

    # Cancel the background eviction task (Issue 16)
    _eviction_task.cancel()
    with suppress(asyncio.CancelledError):
        await _eviction_task

    # Cancel running pipeline tasks before shutting down WebSocket connections

    try:
        orchestrator = get_pipeline_orchestrator()
        running = dict(getattr(orchestrator, "_running_pipelines", {}))
        for project_id, task in running.items():
            task.cancel()
        for project_id, task in running.items():
            with suppress(asyncio.CancelledError, Exception):
                await task
        logger.info(f"Cancelled {len(running)} running pipeline tasks")
    except Exception as e:
        logger.warning(f"Pipeline shutdown cleanup error: {e}")

    from app.utils.websocket import manager as ws_manager

    await ws_manager.shutdown()
    logger.info("Shutting down application...")


app = FastAPI(
    title=settings.APP_NAME,
    description="Madnis Media - Agentic Video Generation Platform",
    version="0.1.0",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    _ensure_request_context(request)
    started_at = time.perf_counter()

    try:
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
        project_id = request.path_params.get("project_id")
        update_request_context(
            status_code=response.status_code,
            duration_ms=duration_ms,
            project_id=str(project_id) if project_id else None,
        )

        logger.info(
            _build_request_log_message(
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                duration_ms=duration_ms,
                project_id=str(project_id) if project_id else None,
            )
        )
        return response
    except Exception as exc:
        duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
        project_id = request.path_params.get("project_id")
        update_request_context(status_code=500, duration_ms=duration_ms)
        logger.error(
            "request.failed",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": 500,
                "duration_ms": duration_ms,
                "project_id": str(project_id) if project_id else None,
                "error_type": type(exc).__name__,
            },
            exc_info=settings.DEBUG,
        )
        raise


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    request_id = _ensure_request_context(request)
    # Skip rate limiting for health checks and WebSocket
    if request.url.path in ("/health", "/ws") or request.url.path.startswith("/ws/"):
        return await call_next(request)

    identity = _rate_limit_identity(request)
    request.state.rate_limit_identity = identity
    update_request_context(rate_limit_identity=identity)
    category = categorize_path(request.url.path)
    allowed, retry_after = await rate_limiter.check(identity, category)

    if not allowed:
        error = RateLimitError(
            message=f"Rate limit exceeded for {category} requests",
            retry_after=int(retry_after) + 1,
        )
        headers = {
            "Retry-After": str(error.details["retry_after_seconds"]),
            "X-Request-ID": request_id,
        }
        return JSONResponse(
            status_code=error.status_code,
            content=error.to_response(request_id),
            headers=headers,
        )

    response = await call_next(request)
    return response


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    request_id = _ensure_request_context(request)
    try:
        response = await call_next(request)
    except Exception:
        clear_request_context()
        raise

    response.headers.setdefault("X-Request-ID", request_id)
    clear_request_context()
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "request.unhandled_exception",
        extra={
            "exception_type": exc.__class__.__name__,
            "path": request.url.path,
            "method": request.method,
        },
        exc_info=settings.DEBUG,
    )
    return JSONResponse(
        status_code=500,
        content=build_error_response(
            status_code=500,
            code="INTERNAL_ERROR",
            message="Internal server error",
        ),
    )


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
    logger.warning(
        "request.value_error",
        extra={"path": request.url.path, "method": request.method, "error": str(exc)},
    )
    return JSONResponse(
        status_code=400,
        content=build_error_response(
            status_code=400,
            code="VALIDATION_ERROR",
            message="Invalid request data",
        ),
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    log_message = "request.http_error"
    normalized = normalize_http_exception(exc)
    error_code = str(normalized.get("code") or "")
    extra = {
        "status_code": exc.status_code,
        "path": request.url.path,
        "method": request.method,
        "error_code": error_code,
    }
    if should_log_handled_exception(exc.status_code, error_code):
        if exc.status_code >= 500:
            logger.error(log_message, extra=extra)
        else:
            logger.warning(log_message, extra=extra)
    else:
        logger.debug(log_message, extra=extra)
    return JSONResponse(status_code=exc.status_code, content=normalized)


@app.exception_handler(RequestValidationError)
async def request_validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    logger.warning(
        "request.validation_failed",
        extra={
            "path": request.url.path,
            "method": request.method,
            **summarize_validation_errors(exc.errors()),
        },
    )
    validation_error = ValidationError(details={"errors": exc.errors()})
    return JSONResponse(
        status_code=validation_error.status_code,
        content=validation_error.to_response(get_request_context().get("request_id")),
    )


@app.exception_handler(MadnisMediaException)
async def madnis_exception_handler(request: Request, exc: MadnisMediaException) -> JSONResponse:
    """Handle all custom MadnisMedia exceptions."""
    extra = {
        "error_code": exc.error_code,
        "error": exc.message,
        "status_code": exc.status_code,
        "path": request.url.path,
        "method": request.method,
    }
    if should_log_handled_exception(exc.status_code, exc.error_code):
        if exc.status_code >= 500:
            logger.error("request.app_error", extra=extra)
        else:
            logger.warning("request.app_warning", extra=extra)
    else:
        logger.debug("request.app_handled", extra=extra)
    headers: dict[str, str] = {}
    if isinstance(exc, RateLimitError) and exc.details.get("retry_after_seconds"):
        headers["Retry-After"] = str(exc.details["retry_after_seconds"])
    if isinstance(exc, AuthenticationError):
        headers["WWW-Authenticate"] = 'Bearer realm="madnis-media"'
    return JSONResponse(
        status_code=exc.status_code,
        content=exc.to_response(get_request_context().get("request_id")),
        headers=headers or None,
    )


@app.exception_handler(EmailNotConfirmedError)
async def email_not_confirmed_handler(
    request: Request,
    exc: EmailNotConfirmedError,
) -> JSONResponse:
    """Handle email not confirmed error specifically."""
    logger.warning(
        "Email confirmation required",
        extra={
            "status_code": exc.status_code,
            "path": request.url.path,
            "method": request.method,
        },
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=exc.to_response(get_request_context().get("request_id")),
    )


for router in api_routers:
    app.include_router(router)


# ---------------------------------------------------------------------------
# Sync FastAPI dependency_overrides into the module-level registry so that
# repository factory functions (which run outside of the DI container, e.g.
# in background tasks) can resolve overrides without reaching into
# sys.modules["app.main"].
# ---------------------------------------------------------------------------

def _sync_dependency_overrides() -> None:
    from app.db.repository import register_repository_override
    from app.db.supabase import register_supabase_override

    for factory, override in app.dependency_overrides.items():
        register_repository_override(factory, override)
        register_supabase_override(factory, override)


_sync_dependency_overrides()


@app.get("/health")
async def health_check() -> dict[str, str]:
    logger.debug("Health check requested")
    return {"status": "healthy", "version": "0.1.0", "env": settings.APP_ENV}


@app.get("/")
async def root() -> dict[str, str]:
    logger.debug("Root endpoint requested")
    return {"message": "Welcome to Madnis Media API", "docs": "/docs"}
