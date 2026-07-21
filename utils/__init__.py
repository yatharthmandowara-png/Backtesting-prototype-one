"""Utilities package: logging, paths, timing, and reusable helpers.

Public API:
    configure_logging: Install console/file logging sinks from settings.
    get_logger: Return the configured process-wide loguru logger.
    logger: The shared loguru logger instance.
"""

from __future__ import annotations

from loguru import logger

from utils.logging import configure_logging, get_logger

__all__ = [
    "configure_logging",
    "get_logger",
    "logger",
]
