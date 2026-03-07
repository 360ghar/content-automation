"""Rich-based colorful hierarchical logging for Madnis Media.

Provides tree-structured logs with color-coded levels and module names
for easy scanning and understanding of pipeline flow.
Also supports one session log file per server run.
"""

import logging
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
_REQUEST_CONTEXT_KEYS = frozenset({"client_ip", "duration_ms", "method", "path", "request_id", "status_code"})

_session_file_initialized: bool = False


def _filtered_request_context(context_fields: dict[str, Any]) -> dict[str, Any]:
    if not settings.is_local_logging_simplified:
        return context_fields
    return {
        key: value
        for key, value in context_fields.items()
        if key not in _REQUEST_CONTEXT_KEYS
    }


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
    return {key: merged[key] for key in sorted(merged.keys())}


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
        kwargs["tracebacks_show_locals"] = True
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

            # Print exception info if present
            if record.exc_info:
                self.console.print_exception(
                    show_locals=self.tracebacks_show_locals,
                    suppress=self.tracebacks_suppress,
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

        # Print args as context entries if present
        if record.args and isinstance(record.args, (tuple, list)):
            for i, arg in enumerate(record.args):
                if isinstance(arg, dict):
                    # Dictionary args - show each key-value pair
                    for key, value in arg.items():
                        ctx_line = Text("               ├── ", style="dim white")
                        ctx_line.append(f"{key}: ", style="cyan")
                        ctx_line.append(str(value), style="white")
                        self.console.print(ctx_line)
                elif isinstance(arg, str) and len(record.args) <= 3:
                    # Simple string args - show as context
                    ctx_line = Text("               ├── ", style="dim white")
                    ctx_line.append(f"arg{i + 1}: ", style="dim cyan")
                    ctx_line.append(arg, style="dim white")
                    self.console.print(ctx_line)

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
            session_log_path = sessions_dir / build_session_log_filename(started_at)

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
