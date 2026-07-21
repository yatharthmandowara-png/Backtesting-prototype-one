"""Structured logging setup built on loguru.

The framework logs through a single, process-wide loguru logger. Call
:func:`configure_logging` once at startup (it is idempotent); everywhere else
obtain the logger via :func:`get_logger` (which lazily configures on first use).

Example:
    >>> from utils.logging import get_logger
    >>> log = get_logger()
    >>> log.info("backtest started")
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from loguru import logger

from config.paths import LOGS_DIR

if TYPE_CHECKING:
    from loguru import Logger

    from config.settings import LoggingSettings

# Name of the rotating log file written into the logs directory.
_LOG_FILE_NAME: str = "backtest.log"

# Console sink: human-readable, colorized, timestamp + level + source.
_CONSOLE_FORMAT: str = (
    "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
    "<level>{message}</level>"
)

# File sink: same information without color codes, for durable logs.
_FILE_FORMAT: str = (
    "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | " "{name}:{function}:{line} - {message}"
)

# Module-level guard so repeated calls do not stack duplicate sinks.
_configured: bool = False


def configure_logging(
    settings: LoggingSettings | None = None,
    *,
    force: bool = False,
) -> None:
    """Configure the global loguru logger from :class:`LoggingSettings`.

    Removes any pre-existing sinks and installs a console sink and/or a rotating
    file sink according to ``settings``. Safe to call multiple times: subsequent
    calls are no-ops unless ``force`` is set.

    Args:
        settings: Logging configuration to apply. When ``None``, the values are
            read from the application settings (``get_settings().logging``).
        force: Reconfigure even if logging was already configured.
    """
    global _configured
    if _configured and not force:
        return

    if settings is None:
        # Imported lazily to avoid a circular import at module load time.
        from config.settings import get_settings

        settings = get_settings().logging

    logger.remove()

    if settings.console_enabled:
        logger.add(
            sys.stderr,
            level=settings.level,
            format=_CONSOLE_FORMAT,
            backtrace=settings.backtrace,
            diagnose=settings.diagnose,
            colorize=True,
            enqueue=False,
        )

    if settings.file_enabled:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        logger.add(
            LOGS_DIR / _LOG_FILE_NAME,
            level=settings.level,
            format=_FILE_FORMAT,
            rotation=settings.rotation,
            retention=settings.retention,
            backtrace=settings.backtrace,
            diagnose=settings.diagnose,
            encoding="utf-8",
            enqueue=True,
        )

    _configured = True


def get_logger() -> Logger:
    """Return the configured process-wide logger.

    Configures logging with default settings on first use if it has not already
    been configured explicitly.

    Returns:
        The shared loguru logger instance.
    """
    if not _configured:
        configure_logging()
    return logger
