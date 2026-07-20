"""Typed application settings with layered loading and validation.

Settings are resolved from multiple sources with the following precedence
(highest first):

    1. Explicit keyword arguments passed to ``AppSettings(...)``.
    2. Environment variables (prefixed ``BT_``; nested via ``__``).
    3. Variables from a local ``.env`` file.
    4. Values in ``config/default.yaml``.
    5. Hard-coded defaults on the model fields.

Example:
    >>> from config.settings import get_settings
    >>> settings = get_settings()
    >>> settings.backtest.initial_capital
    1000000.0

    Override via environment (PowerShell):
        $env:BT_LOGGING__LEVEL = "DEBUG"
        $env:BT_BACKTEST__INITIAL_CAPITAL = "500000"
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import BaseModel, Field, field_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    YamlConfigSettingsSource,
)

from config.paths import DEFAULT_CONFIG_FILE

# Valid loguru severity levels, used to validate the logging configuration.
_VALID_LOG_LEVELS: frozenset[str] = frozenset(
    {"TRACE", "DEBUG", "INFO", "SUCCESS", "WARNING", "ERROR", "CRITICAL"}
)


class LoggingSettings(BaseModel):
    """Configuration for the logging subsystem.

    Attributes:
        level: Minimum severity level to emit (loguru level name).
        console_enabled: Whether to log to the console (via rich).
        file_enabled: Whether to log to a rotating file in the logs directory.
        rotation: Loguru rotation policy (e.g. ``"10 MB"`` or ``"00:00"``).
        retention: How long to keep rotated log files (e.g. ``"14 days"``).
        backtrace: Include extended tracebacks for exceptions.
        diagnose: Include variable values in tracebacks (disable in prod).
    """

    level: str = "INFO"
    console_enabled: bool = True
    file_enabled: bool = True
    rotation: str = "10 MB"
    retention: str = "14 days"
    backtrace: bool = True
    diagnose: bool = False

    @field_validator("level")
    @classmethod
    def _normalize_and_validate_level(cls, value: str) -> str:
        """Uppercase the level and ensure it is a recognized loguru level."""
        normalized = value.strip().upper()
        if normalized not in _VALID_LOG_LEVELS:
            valid = ", ".join(sorted(_VALID_LOG_LEVELS))
            raise ValueError(f"Invalid log level '{value}'. Expected one of: {valid}.")
        return normalized


class DataSettings(BaseModel):
    """Configuration for market-data handling.

    Attributes:
        timezone: IANA timezone used to localize timestamps.
        default_timeframe: Default candle timeframe (e.g. ``"1d"``, ``"5m"``).
        datetime_format: strftime pattern for parsing/formatting timestamps.
    """

    timezone: str = "Asia/Kolkata"
    default_timeframe: str = "1d"
    datetime_format: str = "%Y-%m-%d %H:%M:%S"


class BacktestSettings(BaseModel):
    """Configuration for backtest execution.

    Attributes:
        initial_capital: Starting capital for the simulated account.
        base_currency: Currency in which results are denominated.
        random_seed: Seed applied when determinism is enabled.
        deterministic: Enforce reproducible runs by seeding RNGs.
    """

    initial_capital: float = Field(default=1_000_000.0, gt=0)
    base_currency: str = "INR"
    random_seed: int = Field(default=42, ge=0)
    deterministic: bool = True


class AppSettings(BaseSettings):
    """Root application settings composed of validated sub-sections.

    Attributes:
        environment: Deployment context (e.g. ``development``, ``production``).
        logging: Logging subsystem configuration.
        data: Market-data configuration.
        backtest: Backtest execution configuration.
    """

    model_config = SettingsConfigDict(
        env_prefix="BT_",
        env_nested_delimiter="__",
        env_file=".env",
        env_file_encoding="utf-8",
        yaml_file=DEFAULT_CONFIG_FILE,
        yaml_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    environment: str = "development"
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    data: DataSettings = Field(default_factory=DataSettings)
    backtest: BacktestSettings = Field(default_factory=BacktestSettings)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Define source precedence: init > env > .env > YAML > secrets.

        Sources listed earlier take priority over later ones.
        """
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            YamlConfigSettingsSource(settings_cls),
            file_secret_settings,
        )


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Return the process-wide application settings (loaded once, cached).

    Returns:
        The fully resolved and validated :class:`AppSettings` instance.
    """
    return AppSettings()
