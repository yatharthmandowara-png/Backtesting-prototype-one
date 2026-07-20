"""Centralized filesystem paths for the project.

This module is the single source of truth for where things live on disk. Every
other module should import its paths from here rather than hard-coding strings,
so that relocating a directory is a one-line change.

Attributes:
    PROJECT_ROOT: Absolute path to the repository root.
    CONFIG_DIR: Directory holding configuration files.
    DATA_DIR: Root data directory.
    RAW_DATA_DIR: Unmodified input market data.
    PROCESSED_DATA_DIR: Cleaned/derived data ready for backtesting.
    LOGS_DIR: Runtime log output.
    RESULTS_DIR: Backtest outputs and generated reports.
    NOTEBOOKS_DIR: Research notebooks.
    DEFAULT_CONFIG_FILE: The YAML file shipped with default settings.
"""

from __future__ import annotations

from pathlib import Path

# Project root = the parent of this `config` package directory.
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent

CONFIG_DIR: Path = PROJECT_ROOT / "config"
DATA_DIR: Path = PROJECT_ROOT / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw"
PROCESSED_DATA_DIR: Path = DATA_DIR / "processed"
LOGS_DIR: Path = PROJECT_ROOT / "logs"
RESULTS_DIR: Path = PROJECT_ROOT / "results"
NOTEBOOKS_DIR: Path = PROJECT_ROOT / "notebooks"

# Default configuration file shipped with the project.
DEFAULT_CONFIG_FILE: Path = CONFIG_DIR / "default.yaml"

# Directories the framework writes into at runtime; created on demand.
_RUNTIME_DIRS: tuple[Path, ...] = (
    RAW_DATA_DIR,
    PROCESSED_DATA_DIR,
    LOGS_DIR,
    RESULTS_DIR,
)


def ensure_runtime_directories() -> None:
    """Create the runtime output directories if they do not already exist.

    Idempotent and safe to call at application startup. Only output
    directories are created; input directories are assumed to be provided.
    """
    for directory in _RUNTIME_DIRS:
        directory.mkdir(parents=True, exist_ok=True)
