"""Rich-based colorful hierarchical logging for Madnis Media."""

import json
import logging
import os
import re
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.logging import RichHandler
from rich.text import Text

from app.core.config import settings
from app.utils.request_context import get_request_context

# Color scheme for different log levels
LEVEL_STYLES = {
    "DEBUG": {"color": "green", "emoji": "🐛", "style": "bold green"},
    "INFO": {"color": "blue", "emoji": "🔵", "style": "bold blue"},
    "WARNING": {"color": "yellow", "emoji": "⚠️", "style": "bold yellow"},
    "ERROR": {"color": "red", "emoji": "🔴", "style": "bold red"},
    "CRITICAL": {"color": "red", "emoji": "💥", "style": "bold bright_red reverse"},
}

# Color scheme for module names
MODULE_COLORS = [
    "cyan",
    "magenta",
    "bright_blue",
    "bright_cyan",
    "bright_magenta",
]

_module_color_cache: dict[str, str] = {}
_BASE_LOG_RECORD_KEYS = set(logging.makeLogRecord({}).__dict__.keys())
_REQUEST_CONTEXT_KEYS = frozenset(
    {"client_ip", "duration_ms", "method", "path", "request_id", "status_code"}
)
_SECRET_FIELD_NAMES = frozenset(
    {
        "access_token",
        "authorization",
        "auth_header",
        "cookie",
        "cookies",
        "refresh_token",
        "session",
        "session_token",
        "token",
        "user_id",
    }
)
# Substrings that indicate a field likely contains sensitive data.
# Used for broader matching when exact field names don't cover custom keys.
# NOTE: "token" is intentionally omitted here — it's covered by exact matches in
# _SECRET_FIELD_NAMES above.  Using it as a substring would redact legitimate
# AI metrics like total_tokens, max_tokens, token_count, and tokens_used.
_SECRET_SUBSTRINGS = ("secret", "password", "api_key", "credential", "authorization")
_HIGH_NOISE_FIELDS = frozenset(
    {
        "arg1",
        "arg2",
        "arg3",
        "message_history",
        "model_request_parameters",
        "run_context",
        "tool_definition",
        "tool_definitions",
        "output_object_definition",
        "schema",
        "json_schema",
        "prompt",
        "messages",
        "openai_messages",
        "tools",
        "validator",
        "processor",
        "processors",
        "response_length",
    }
)
_MAX_STRING_LENGTH = 160
_MAX_LIST_ITEMS = 5
_MAX_INVALID_FIELDS = 5
_HEX_ADDRESS_RE = re.compile(r"0x[0-9a-fA-F]+")

_session_file_initialized: bool = False

# Library modules suppressed in concise traceback mode.
# These are internal transport/protocol frames that add noise without
# helping debug application logic.
_TRACEBACK_SUPPRESS_MODULES: list[str] = [
    "httpcore",
    "httpx",
    "openai",
    "pydantic_ai",
    "anyio",
    "h11",
    "hpack",
    "sniffio",
    "starlette",
    "uvicorn",
]

# Exception class names that represent transient infrastructure problems.
# These get a compact one-line summary instead of a full traceback because
# the stack trace adds no diagnostic value (e.g., "proxy not running").
_TRANSIENT_EXCEPTION_NAMES: frozenset[str] = frozenset(
    {
        "ConnectError",
        "ConnectTimeout",
        "ReadTimeout",
        "PoolTimeout",
        "RemoteProtocolError",
        "ConnectionError",
        "TimeoutError",
        "ConnectionRefusedError",
        "ConnectionResetError",
    }
)


def _resolve_traceback_settings() -> dict[str, Any]:
    """Resolve traceback display settings from config.

    Returns a dict with keys: show_locals, suppress, max_frames.
    In 'verbose' mode all frames and locals are shown (original behavior).
    In 'concise' mode (default) library frames are suppressed, locals are
    hidden, and the frame count is capped.
    """
    mode = (settings.LOG_TRACEBACK_MODE or "concise").lower()
    if mode == "verbose":
        return {"show_locals": True, "suppress": [], "max_frames": 100}
    suppress_modules: list = []
    for mod_name in _TRACEBACK_SUPPRESS_MODULES:
        try:
            suppress_modules.append(__import__(mod_name))
        except ImportError:
            suppress_modules.append(mod_name)
    return {
        "show_locals": settings.LOG_TRACEBACK_SHOW_LOCALS,
        "suppress": suppress_modules,
        "max_frames": settings.LOG_TRACEBACK_MAX_FRAMES or 100,
    }


def _filtered_request_context(context_fields: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in context_fields.items() if key not in _REQUEST_CONTEXT_KEYS}


def _extract_structured_fields(record: logging.LogRecord) -> dict[str, Any]:
    context_fields = _filtered_request_context(getattr(record, "_request_context", {}))
    extras = {
        key: value
        for key, value in record.__dict__.items()
        if key not in _BASE_LOG_RECORD_KEYS
        and not key.startswith("_")
        and value is not None
        and key != "message"
    }

    merged = {**context_fields, **extras}
    sanitized = _sanitize_mapping(merged)
    return {key: sanitized[key] for key in sorted(sanitized.keys())}


def shorten_id(value: str | None, length: int = 8) -> str | None:
    if not value or not isinstance(value, str):
        return value
    if len(value) <= length:
        return value
    if not re.fullmatch(r"[0-9a-fA-F-]{16,}", value):
        return value
    return value[:length]


def summarize_validation_errors(
    errors: list[dict[str, Any]],
    *,
    max_fields: int = _MAX_INVALID_FIELDS,
) -> dict[str, Any]:
    invalid_fields: list[str] = []
    first_error = errors[0] if errors else {}
    for error in errors[:max_fields]:
        field = str(error.get("field") or "").strip()
        if field:
            invalid_fields.append(field)
    summary: dict[str, Any] = {"errors": len(errors)}
    if invalid_fields:
        summary["invalid_fields"] = invalid_fields
    if first_error.get("received") is not None:
        summary["received"] = first_error.get("received")
    if first_error.get("expected") is not None:
        summary["expected"] = first_error.get("expected")
    return summary


def _is_secret_field(lowered_name: str) -> bool:
    if lowered_name in _SECRET_FIELD_NAMES:
        return True
    return any(substr in lowered_name for substr in _SECRET_SUBSTRINGS)


def _sanitize_mapping(values: dict[str, Any]) -> dict[str, Any]:
    sanitized: dict[str, Any] = {}
    for key, value in values.items():
        lowered = key.lower()
        if _is_secret_field(lowered):
            continue
        if lowered in _HIGH_NOISE_FIELDS:
            continue
        compact_value = _compact_value(key, value)
        if compact_value is None:
            continue
        sanitized[key] = compact_value
    return sanitized


def _compact_value(key: str, value: Any) -> Any:
    lowered = key.lower()

    if isinstance(value, dict):
        if lowered == "errors":
            return _summarize_error_collection(value)
        if settings.is_local_logging_simplified and lowered in {"details", "payload", "context"}:
            return "{...}"
        nested = _sanitize_mapping(value)
        return nested or None

    if isinstance(value, list):
        if lowered == "errors":
            return _summarize_error_collection(value)
        compact_items = [_compact_value(key, item) for item in value[:_MAX_LIST_ITEMS]]
        compact_items = [item for item in compact_items if item is not None]
        if not compact_items:
            return None
        if len(value) > _MAX_LIST_ITEMS:
            compact_items.append(f"...+{len(value) - _MAX_LIST_ITEMS}")
        return compact_items

    if isinstance(value, str):
        if _is_secret_field(lowered):
            return None
        sanitized = _HEX_ADDRESS_RE.sub("<addr>", value)
        if lowered in {"project_id", "request_id", "run_id"}:
            return shorten_id(sanitized)
        if len(sanitized) > _MAX_STRING_LENGTH:
            return f"{sanitized[: _MAX_STRING_LENGTH - 1]}…"
        return sanitized

    return value


def _summarize_error_collection(value: Any) -> Any:
    if isinstance(value, list) and value and isinstance(value[0], dict):
        normalized: list[dict[str, Any]] = []
        for error in value:
            normalized.append(
                {
                    "field": ".".join(str(part) for part in error.get("loc", []))
                    if error.get("loc")
                    else error.get("field"),
                    "expected": error.get("type"),
                    "received": error.get("input") if "input" in error else error.get("received"),
                }
            )
        return summarize_validation_errors(normalized)
    if isinstance(value, dict):
        return "{...}"
    return value


class RequestContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        context = get_request_context()
        filtered_context = _filtered_request_context(context)
        record._request_context = filtered_context
        for key, value in filtered_context.items():
            if key not in record.__dict__:
                record.__dict__[key] = value
        return True


def _get_module_color(module_name: str) -> str:
    """Get consistent color for a module name."""
    if module_name not in _module_color_cache:
        # Simple hash to pick consistent color
        color_index = hash(module_name) % len(MODULE_COLORS)
        _module_color_cache[module_name] = MODULE_COLORS[color_index]
    return _module_color_cache[module_name]


class HierarchicalRichHandler(RichHandler):
    """Custom Rich handler that formats logs in a hierarchical tree structure.

    Example output:
        [10:30:45] 🔵 INFO     websocket
                   └── WebSocket connected for project abc123

        [10:30:46] 🐛 DEBUG    pipeline
                   └── Phase transition
                       ├── From: IDEATION
                       └── To: SCRIPT_GENERATION
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        # Use our custom console with nice settings
        console = Console(
            force_terminal=True,
            color_system="auto",
            soft_wrap=True,
        )
        kwargs["console"] = console
        kwargs["show_time"] = False  # We'll handle time ourselves
        kwargs["show_path"] = False  # Don't show file:line
        kwargs["show_level"] = False  # We'll handle level ourselves
        kwargs["rich_tracebacks"] = True
        kwargs["tracebacks_show_locals"] = settings.LOG_TRACEBACK_SHOW_LOCALS
        super().__init__(*args, **kwargs)

    def emit(self, record: logging.LogRecord) -> None:
        """Emit a log record in hierarchical tree format."""
        try:
            # Build the header line: [timestamp] emoji LEVEL module
            timestamp = datetime.fromtimestamp(record.created).strftime("%H:%M:%S")
            level_name = record.levelname
            level_info = LEVEL_STYLES.get(level_name, LEVEL_STYLES["INFO"])
            module_name = record.name.split(".")[-1][:12]  # Last part, truncated
            module_color = _get_module_color(record.name)

            # Create header text
            header = Text()
            header.append(f"[{timestamp}]", style="dim white")
            header.append(" ")
            header.append(f"{level_info['emoji']} {level_name:<8}", style=level_info["style"])
            header.append(f" {module_name:<12}", style=f"bold {module_color}")

            # Print header
            self.console.print(header)

            # Build the tree structure for the message
            message = self.format(record)
            self._print_hierarchical(message, record)

            # Tracebacks are shown in debug sessions only.
            if record.exc_info and settings.DEBUG:
                exc_value = record.exc_info[1] if record.exc_info else None
                exc_type_name = type(exc_value).__name__ if exc_value else ""

                if exc_type_name in _TRANSIENT_EXCEPTION_NAMES:
                    # Transient infra errors (connection refused, timeouts) get a
                    # compact one-line summary — the full traceback adds no value.
                    err_line = Text("           └── ", style="dim white")
                    err_line.append(f"[{exc_type_name}] {exc_value}", style="dim red")
                    self.console.print(err_line)
                else:
                    tb_settings = _resolve_traceback_settings()
                    self.console.print_exception(
                        show_locals=tb_settings["show_locals"],
                        suppress=tb_settings["suppress"],
                        max_frames=tb_settings["max_frames"],
                    )

        except Exception:
            self.handleError(record)

    def _print_hierarchical(self, message: str, record: logging.LogRecord) -> None:
        """Print the message in a hierarchical tree format.

        Main message is shown with └── prefix, and any structured context
        follows as ├── entries.
        """
        # Split message into main message and any additional lines
        lines = message.split("\n")
        main_message = lines[0]

        # Print main message
        main_line = Text("           └── ", style="dim white")
        main_line.append(main_message, style="bright_white")
        self.console.print(main_line)

        # Print additional lines from the message
        for line in lines[1:]:
            if line.strip():
                extra_line = Text("               ├── ", style="dim white")
                extra_line.append(line.strip(), style="dim white")
                self.console.print(extra_line)

        structured_fields = _extract_structured_fields(record)
        for key, value in structured_fields.items():
            ctx_line = Text("               ├── ", style="dim white")
            ctx_line.append(f"{key}: ", style="cyan")
            ctx_line.append(str(value), style="white")
            self.console.print(ctx_line)


class StructuredFormatter(logging.Formatter):
    """Formatter that prepares messages for hierarchical display.

    Handles common message patterns and extracts structured data.
    """

    def format(self, record: logging.LogRecord) -> str:
        # Use the original message
        message = record.getMessage()

        # Clean up common patterns for better display
        message = self._clean_message(message)

        return message

    def _clean_message(self, message: str) -> str:
        """Clean up common message patterns."""
        # Capitalize first letter if lowercase
        if message and message[0].islower():
            message = message[0].upper() + message[1:]

        return message


class FileLogFormatter(logging.Formatter):
    """Clean formatter for file logs - no Rich markup, just clean text."""

    def __init__(self) -> None:
        super().__init__(fmt=None, datefmt=None)

    def format(self, record: logging.LogRecord) -> str:
        timestamp = self.formatTime(record, "%Y-%m-%d %H:%M:%S")
        module_name = record.name.split(".")[-1]
        fields = _extract_structured_fields(record)
        context_suffix = ""
        if fields:
            serialized = " ".join(f"{key}={value}" for key, value in fields.items())
            context_suffix = f" | {serialized}"
        return (
            f"{timestamp} | {record.levelname:<8} | {module_name:<20} "
            f"| {record.getMessage()}{context_suffix}"
        )

    def formatTime(self, record: logging.LogRecord, datefmt: str | None = None) -> str:  # noqa: N802
        ct = datetime.fromtimestamp(record.created)
        s = ct.strftime(datefmt or "%Y-%m-%d %H:%M:%S")
        milliseconds = int(record.msecs)
        return f"{s},{milliseconds:03d}"


def build_session_log_filename(started_at: datetime) -> str:
    return f"{started_at.strftime('%Y%m%d_%H%M%S_%f')}.log"


def _resolve_session_log_path(sessions_dir: Path, fallback_time: datetime) -> Path:
    """Return a session log path, reusing an existing one across uvicorn --reload restarts.

    Uses the process group ID (PGID) to detect whether we're part of the same
    server invocation.  The PGID stays constant across --reload worker respawns
    but changes on a fresh ``uvicorn`` invocation from the shell.
    """
    marker = sessions_dir / ".current_session"
    pgrp = os.getpgrp()

    if marker.exists():
        try:
            data = json.loads(marker.read_text(encoding="utf-8"))
            if data.get("pgrp") == pgrp:
                return sessions_dir / data["log_file"]
        except Exception:
            pass  # Corrupt/unreadable marker — fall through to create new session

    filename = build_session_log_filename(fallback_time)
    try:
        marker.write_text(
            json.dumps({"pgrp": pgrp, "log_file": filename}),
            encoding="utf-8",
        )
    except Exception:
        pass  # Non-fatal — we still return the new filename

    return sessions_dir / filename


def should_emit_repository_log(level: int, mode: str | None = None) -> bool:
    resolved_mode = (mode or settings.LOG_DEFAULT_MODE or "concise").lower()
    if resolved_mode != "concise":
        return True
    return level >= logging.ERROR


def setup_console_logging(
    level: int = logging.INFO,
    log_file_level: str = "DEBUG",
) -> None:
    """Set up console-only logging. Safe to call at module import time.

    Configures the Rich console handler and silences noisy loggers.
    File handlers are NOT added here — use ``setup_file_logging()``
    inside the FastAPI lifespan for that.
    """
    root_logger = logging.getLogger()
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
        handler.close()

    resolved_file_level = getattr(logging, log_file_level.upper(), logging.DEBUG)
    root_logger.setLevel(min(level, resolved_file_level))

    console_handler = HierarchicalRichHandler()
    console_handler.setFormatter(StructuredFormatter())
    console_handler.setLevel(level)
    console_handler.addFilter(RequestContextFilter())
    root_logger.addHandler(console_handler)

    for noisy_logger in (
        "httpx",
        "httpcore",
        "hpack",
        "urllib3",
        "asyncio",
        "openai",
        "_base_client",  # pydantic-ai base client logs full prompts
        "http_sse",
    ):
        logging.getLogger(noisy_logger).setLevel(logging.WARNING)


def setup_file_logging(
    log_file_enabled: bool = True,
    log_file_path: str = "./logs/app.log",
    log_session_file_enabled: bool = True,
    log_sessions_dir: str = "./logs",
    log_file_max_bytes: int = 10_000_000,
    log_file_backup_count: int = 5,
    log_file_level: str = "DEBUG",
    session_started_at: datetime | None = None,
) -> None:
    """Add file handlers to the root logger. Call once inside FastAPI lifespan.

    Guarded: subsequent calls are no-ops so that ``uvicorn --reload``
    re-imports do not create duplicate log files.
    Pass *session_started_at* to override the timestamp (useful for tests).
    """
    global _session_file_initialized
    if _session_file_initialized:
        return
    _session_file_initialized = True

    root_logger = logging.getLogger()
    resolved_file_level = getattr(logging, log_file_level.upper(), logging.DEBUG)

    if log_session_file_enabled:
        try:
            started_at = session_started_at or datetime.now()
            sessions_dir = Path(log_sessions_dir)
            sessions_dir.mkdir(parents=True, exist_ok=True)
            if session_started_at is not None:
                # Deterministic path for tests — skip marker file logic
                session_log_path = sessions_dir / build_session_log_filename(started_at)
            else:
                session_log_path = _resolve_session_log_path(sessions_dir, started_at)

            session_handler = RotatingFileHandler(
                filename=session_log_path,
                maxBytes=log_file_max_bytes,
                backupCount=log_file_backup_count,
                encoding="utf-8",
            )
            session_handler.setFormatter(FileLogFormatter())
            session_handler.setLevel(resolved_file_level)
            session_handler.addFilter(RequestContextFilter())
            root_logger.addHandler(session_handler)
            logging.getLogger(__name__).info(
                "Session file logging enabled",
                extra={"session_log_path": str(session_log_path.resolve())},
            )
        except Exception as e:
            logging.getLogger(__name__).warning(f"Failed to set up session file logging: {e}")

    if log_file_enabled:
        try:
            log_path = Path(log_file_path)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            file_handler = RotatingFileHandler(
                filename=log_path,
                maxBytes=log_file_max_bytes,
                backupCount=log_file_backup_count,
                encoding="utf-8",
            )
            file_handler.setFormatter(FileLogFormatter())
            file_handler.setLevel(resolved_file_level)
            file_handler.addFilter(RequestContextFilter())
            root_logger.addHandler(file_handler)

            logging.getLogger(__name__).info(
                "Legacy shared file logging enabled",
                extra={
                    "log_file_path": str(log_path.resolve()),
                    "max_bytes": log_file_max_bytes,
                    "backups": log_file_backup_count,
                },
            )
        except Exception as e:
            logging.getLogger(__name__).warning(f"Failed to set up file logging: {e}")


def _reset_file_logging_guard() -> None:
    """Reset the file logging guard. For test use only."""
    global _session_file_initialized
    _session_file_initialized = False


def setup_logging(
    level: int = logging.INFO,
    log_file_enabled: bool = True,
    log_file_path: str = "./logs/app.log",
    log_session_file_enabled: bool = True,
    log_sessions_dir: str = "./logs",
    log_file_max_bytes: int = 10_000_000,
    log_file_backup_count: int = 5,
    log_file_level: str = "DEBUG",
    session_started_at: datetime | None = None,
) -> None:
    """Set up Rich hierarchical logging for the application with optional file logging.

    Backward-compatible wrapper that calls both ``setup_console_logging()``
    and ``setup_file_logging()``. The guard is reset before adding file
    handlers so that tests can call this function repeatedly.

    Args:
        level: The logging level for console output (default: INFO)
        log_file_enabled: Whether to enable legacy shared file logging (default: True)
        log_file_path: Path to the log file (default: ./logs/app.log)
        log_session_file_enabled: Whether to enable per-session file logging
        log_sessions_dir: Directory for session log files
        log_file_max_bytes: Max size of log file before rotation (default: 10MB)
        log_file_backup_count: Number of backup files to keep (default: 5)
        log_file_level: Log level for file output (default: DEBUG)
        session_started_at: Optional fixed session start time for deterministic tests
    """
    setup_console_logging(level=level, log_file_level=log_file_level)
    _reset_file_logging_guard()
    setup_file_logging(
        log_file_enabled=log_file_enabled,
        log_file_path=log_file_path,
        log_session_file_enabled=log_session_file_enabled,
        log_sessions_dir=log_sessions_dir,
        log_file_max_bytes=log_file_max_bytes,
        log_file_backup_count=log_file_backup_count,
        log_file_level=log_file_level,
        session_started_at=session_started_at,
    )


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance with the Rich handler configured.

    Args:
        name: The logger name (typically __name__)

    Returns:
        A configured logger instance
    """
    return logging.getLogger(name)
