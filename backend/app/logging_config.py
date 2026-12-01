"""Logging setup: JSON lines to both the console and rotating files.

Two loggers are configured:
- "extraction": one record per extraction attempt (see services/extraction_logging.py)
- "app": general application events, such as rejected requests
"""

import json
import logging
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

MAX_LOG_FILE_BYTES = 10 * 1024 * 1024
LOG_FILE_BACKUP_COUNT = 5

APP_LOGGER_NAME = "app"
EXTRACTION_LOGGER_NAME = "extraction"

# Maps each logger to its own file so extraction records are easy to find.
LOG_FILE_NAMES = {
    APP_LOGGER_NAME: "app.log",
    EXTRACTION_LOGGER_NAME: "extractions.log",
}


class JsonFormatter(logging.Formatter):
    """Format each record as one JSON object per line.

    Structured fields are passed with `extra={"data": {...}}`. Non-ASCII text is
    kept as is, so notes in any language stay readable in the log file.
    """

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        data = getattr(record, "data", None)
        if data is not None:
            payload["data"] = data
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def _remove_handlers(logger: logging.Logger) -> None:
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()


def setup_logging(log_dir: str | Path, level: int = logging.INFO) -> None:
    """Configure console and file logging. Safe to call more than once."""
    directory = Path(log_dir)
    directory.mkdir(parents=True, exist_ok=True)
    formatter = JsonFormatter()

    for logger_name, file_name in LOG_FILE_NAMES.items():
        logger = logging.getLogger(logger_name)
        logger.setLevel(level)

        # Remove old handlers first, otherwise repeated setup duplicates every record.
        _remove_handlers(logger)

        console_handler = logging.StreamHandler()
        file_handler = RotatingFileHandler(
            directory / file_name,
            maxBytes=MAX_LOG_FILE_BYTES,
            backupCount=LOG_FILE_BACKUP_COUNT,
            encoding="utf-8",
        )
        for handler in (console_handler, file_handler):
            handler.setFormatter(formatter)
            logger.addHandler(handler)
