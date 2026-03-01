import logging
import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import api_routers
from app.core.config import settings
from app.core.exceptions import EmailNotConfirmedError, MadnisMediaException
from app.pipeline.bundle_store import ProductionBundleStore
from app.pipeline.orchestrator import get_pipeline_orchestrator
from app.utils.logger import get_logger, setup_logging
from app.utils.request_context import (
    clear_request_context,
    set_request_context,
    update_request_context,
)

# Set up colorful hierarchical logging with file output
setup_logging(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    log_file_enabled=settings.LOG_FILE_ENABLED,
    log_file_path=settings.LOG_FILE_PATH,
    log_file_max_bytes=settings.LOG_FILE_MAX_BYTES,
    log_file_backup_count=settings.LOG_FILE_BACKUP_COUNT,
    log_file_level=settings.LOG_FILE_LEVEL,
)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info(f"Starting {settings.APP_NAME} in {settings.APP_ENV} mode")
    logger.info("Initializing application...")

    # Resume paused/running pipelines from bundle store
    if settings.PIPELINE_AUTO_RESUME_ON_STARTUP:
        try:
            bundle_store = ProductionBundleStore()
            orchestrator = get_pipeline_orchestrator()
            restored_count = 0

            for bundle in bundle_store.list_all():
                status = bundle.get("status", {})
                pipeline_status = status.get("status", "")

                if pipeline_status in {"running", "paused", "checkpoint"}:
                    project_id_str = bundle.get("project_id")
                    if not project_id_str:
                        continue

                    try:
                        from uuid import UUID
                        project_id = UUID(project_id_str)
                        current_phase = status.get("current_phase")
                        phase_name = current_phase if isinstance(current_phase, str) else "ideation"

                        logger.info(
                            "Restoring pipeline from bundle store",
                            extra={
                                "project_id": str(project_id),
                                "status": pipeline_status,
                                "phase": phase_name,
                            },
                        )

                        if pipeline_status in {"running", "checkpoint"}:
                            await orchestrator.resume_pipeline(project_id)
                            restored_count += 1
                        elif pipeline_status == "paused":
                            orchestrator._paused.add(project_id)
                            restored_count += 1

                    except Exception as e:
                        logger.debug(
                            "Failed to restore pipeline",
                            extra={"project_id": project_id_str, "error": str(e)},
                        )

            if restored_count > 0:
                logger.info(f"Restored {restored_count} pipeline(s) from bundle store")
        except Exception as e:
            logger.warning(
                "Failed to restore pipelines from bundle store",
                extra={"error": str(e)},
            )

    yield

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
    request_id = request.headers.get("X-Request-ID") or str(uuid4())
    started_at = time.perf_counter()
    client_host = request.client.host if request.client else "unknown"
    query_keys = sorted(request.query_params.keys())

    set_request_context(
        {
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "client_ip": client_host,
        }
    )

    try:
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
        update_request_context(status_code=response.status_code, duration_ms=duration_ms)

        # Only log slow or failed requests to reduce noise
        if duration_ms > 500 or response.status_code >= 400:
            logger.info(
                "Request completed",
                extra={
                    "query_keys": query_keys,
                    "user_agent": request.headers.get("user-agent", "unknown"),
                },
            )

        response.headers["X-Request-ID"] = request_id
        return response
    except Exception:
        duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
        update_request_context(status_code=500, duration_ms=duration_ms)
        logger.exception("Request failed")
        raise
    finally:
        clear_request_context()


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "Unhandled exception in global handler",
        exc_info=True,
        extra={
            "exception_type": exc.__class__.__name__,
            "path": request.url.path,
            "method": request.method,
        },
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
    logger.warning(
        "Validation error handled",
        extra={"error": str(exc), "path": request.url.path, "method": request.method},
    )
    return JSONResponse(
        status_code=400,
        content={"detail": str(exc)},
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    log_message = "HTTP exception handled"
    extra = {
        "status_code": exc.status_code,
        "detail": str(exc.detail),
        "path": request.url.path,
        "method": request.method,
    }
    if exc.status_code >= 500:
        logger.error(log_message, extra=extra)
    else:
        logger.warning(log_message, extra=extra)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(MadnisMediaException)
async def madnis_exception_handler(request: Request, exc: MadnisMediaException) -> JSONResponse:
    """Handle all custom MadnisMedia exceptions."""
    logger.warning(
        "MadnisMediaException handled",
        extra={
            "error_code": exc.error_code,
            "error": exc.message,
            "status_code": exc.status_code,
            "path": request.url.path,
            "method": request.method,
        },
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=exc.to_dict(),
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
        content=exc.to_dict(),
    )


for router in api_routers:
    app.include_router(router)


@app.get("/health")
async def health_check() -> dict[str, str]:
    logger.debug("Health check requested")
    return {"status": "healthy", "version": "0.1.0", "env": settings.APP_ENV}


@app.get("/")
async def root() -> dict[str, str]:
    logger.debug("Root endpoint requested")
    return {"message": "Welcome to Madnis Media API", "docs": "/docs"}
