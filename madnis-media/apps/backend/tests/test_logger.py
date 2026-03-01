from __future__ import annotations

import logging

from app.utils.logger import FileLogFormatter


def test_file_log_formatter_handles_float_milliseconds() -> None:
    formatter = FileLogFormatter()
    record = logging.LogRecord(
        name="test.logger",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="hello",
        args=(),
        exc_info=None,
    )
    record.created = 1_700_000_000.0
    record.msecs = 12.75

    timestamp = formatter.formatTime(record, "%Y-%m-%d %H:%M:%S")

    assert timestamp.endswith(",012")
