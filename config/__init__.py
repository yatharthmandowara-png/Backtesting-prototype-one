"""Configuration package: settings loading, validation, and paths.

Public API:
    get_settings: Return the cached, validated application settings.
    AppSettings, LoggingSettings, DataSettings, BacktestSettings: settings models.
    paths: module exposing canonical filesystem locations.
"""

from __future__ import annotations

from config import paths
from config.settings import (
    AppSettings,
    BacktestSettings,
    DataSettings,
    LoggingSettings,
    get_settings,
)

__all__ = [
    "AppSettings",
    "BacktestSettings",
    "DataSettings",
    "LoggingSettings",
    "get_settings",
    "paths",
]
