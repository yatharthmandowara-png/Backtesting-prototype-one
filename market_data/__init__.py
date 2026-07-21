"""Market-data package: loading, cleaning, validation, and source adapters.

This package owns the first stages of the backtesting pipeline — turning raw
market data (files or provider APIs) into a clean, canonical OHLCV dataset. It
performs no indicator math or trading logic.

Public API:
    MarketDataLoader: Read OHLCV data from CSV/Parquet into the canonical schema.
    DataCleaner, CleaningReport: Deterministically clean and audit raw data.
    GrowwHistoricalDataSource: Fetch historical candles from the Groww SDK.
    schema: Canonical column names and schema helpers.
"""

from __future__ import annotations

from market_data import schema
from market_data.cleaner import CleaningReport, DataCleaner
from market_data.exceptions import (
    DataSourceError,
    DataValidationError,
    MarketDataError,
    SchemaError,
)
from market_data.loader import MarketDataLoader
from market_data.sources import GrowwHistoricalDataSource, build_groww_symbol

__all__ = [
    "CleaningReport",
    "DataCleaner",
    "DataSourceError",
    "DataValidationError",
    "GrowwHistoricalDataSource",
    "MarketDataError",
    "MarketDataLoader",
    "SchemaError",
    "build_groww_symbol",
    "schema",
]
