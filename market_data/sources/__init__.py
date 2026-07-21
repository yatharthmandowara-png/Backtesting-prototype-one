"""Market-data source adapters (external providers -> canonical OHLCV).

Public API:
    GrowwHistoricalDataSource: Fetch historical candles from the Groww SDK.
    SupportsHistoricalCandles: Structural type for an injected Groww client.
    build_groww_symbol: Construct a Groww ``groww_symbol`` from framework enums.
"""

from __future__ import annotations

from market_data.sources.groww import (
    GrowwHistoricalDataSource,
    SupportsHistoricalCandles,
    build_groww_symbol,
)

__all__ = [
    "GrowwHistoricalDataSource",
    "SupportsHistoricalCandles",
    "build_groww_symbol",
]
