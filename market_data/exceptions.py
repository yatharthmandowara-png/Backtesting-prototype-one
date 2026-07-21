"""Exception hierarchy for the market-data subsystem.

All errors raised by loaders, cleaners, validators, and data sources derive from
:class:`MarketDataError`, so callers can catch the whole subsystem with a single
``except`` while still being able to distinguish specific failure modes.
"""

from __future__ import annotations


class MarketDataError(Exception):
    """Base class for every market-data error."""


class SchemaError(MarketDataError):
    """Raised when a dataset does not conform to the canonical OHLCV schema."""


class DataValidationError(MarketDataError):
    """Raised when data fails an integrity check that cannot be auto-corrected."""


class DataSourceError(MarketDataError):
    """Raised when an external data source fails to return usable data."""
