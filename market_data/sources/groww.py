"""Groww historical-data source adapter.

Bridges the framework's canonical OHLCV schema and the Groww Python SDK's
``get_historical_candles`` endpoint. The adapter:

* builds Groww's ``groww_symbol`` from framework enums,
* splits a requested date range into API-compliant chunks,
* parses candle payloads into a canonical DataFrame,
* optionally persists the result to ``data/raw/``.

The SDK is **not** a dependency of this package. The client is injected and only
required to satisfy :class:`SupportsHistoricalCandles`, so this module imports
and unit-tests without ``growwapi`` installed and without network access.
Authentication, subscriptions, and credentials are the caller's concern.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any, Protocol

import pandas as pd

from config.paths import RAW_DATA_DIR
from core.enums import CandleInterval, Exchange, InstrumentType, Segment
from market_data.exceptions import DataSourceError
from market_data.schema import (
    CLOSE,
    HIGH,
    LOW,
    OPEN,
    OPEN_INTEREST,
    TIMESTAMP,
    VOLUME,
)

# Format Groww expects for start_time / end_time string arguments.
_GROWW_TIME_FORMAT: str = "%Y-%m-%d %H:%M:%S"

# Framework interval -> Groww SDK candle-interval token (Annexure 4.7).
_GROWW_INTERVAL_TOKENS: dict[CandleInterval, str] = {
    CandleInterval.MIN_1: "1minute",
    CandleInterval.MIN_2: "2minute",
    CandleInterval.MIN_3: "3minute",
    CandleInterval.MIN_5: "5minute",
    CandleInterval.MIN_10: "10minute",
    CandleInterval.MIN_15: "15minute",
    CandleInterval.MIN_30: "30minute",
    CandleInterval.HOUR_1: "1hour",
    CandleInterval.HOUR_4: "4hour",
    CandleInterval.DAY_1: "1day",
    CandleInterval.WEEK_1: "1week",
    CandleInterval.MONTH_1: "1month",
}

# Maximum span (in days) Groww allows per historical request, by interval
# (Backtesting section 12.4). Used to chunk long ranges.
_MAX_CHUNK_DAYS: dict[CandleInterval, int] = {
    CandleInterval.MIN_1: 30,
    CandleInterval.MIN_2: 30,
    CandleInterval.MIN_3: 30,
    CandleInterval.MIN_5: 30,
    CandleInterval.MIN_10: 90,
    CandleInterval.MIN_15: 90,
    CandleInterval.MIN_30: 90,
    CandleInterval.HOUR_1: 180,
    CandleInterval.HOUR_4: 180,
    CandleInterval.DAY_1: 180,
    CandleInterval.WEEK_1: 180,
    CandleInterval.MONTH_1: 180,
}


class SupportsHistoricalCandles(Protocol):
    """Structural type for the subset of the Groww SDK this adapter needs.

    Any object exposing a compatible ``get_historical_candles`` method (notably
    an authenticated ``growwapi.GrowwAPI`` instance) satisfies this protocol.
    """

    def get_historical_candles(
        self,
        exchange: str,
        segment: str,
        groww_symbol: str,
        start_time: str,
        end_time: str,
        candle_interval: str,
    ) -> dict[str, Any]:
        """Return raw historical candles for one instrument and range."""
        ...


def build_groww_symbol(
    exchange: Exchange,
    trading_symbol: str,
    *,
    instrument_type: InstrumentType = InstrumentType.EQUITY,
    expiry: date | None = None,
    strike: float | None = None,
) -> str:
    """Construct a Groww ``groww_symbol`` from framework values.

    Formats (Groww Backtesting section 12.1)::

        Equity/Index  EXCHANGE-SYMBOL                         NSE-WIPRO
        Future        EXCHANGE-SYMBOL-DDMmmYY-FUT             NSE-NIFTY-30Sep25-FUT
        Option        EXCHANGE-SYMBOL-DDMmmYY-STRIKE-CE|PE    NSE-NIFTY-30Sep25-24650-CE

    Args:
        exchange: Trading venue.
        trading_symbol: Underlying/trading symbol (e.g. ``"WIPRO"``, ``"NIFTY"``).
        instrument_type: Instrument classification; selects the format.
        expiry: Contract expiry date (required for futures and options).
        strike: Strike price (required for options).

    Returns:
        The Groww symbol string.

    Raises:
        DataSourceError: If required fields for the instrument type are missing.
    """
    base = f"{exchange.value}-{trading_symbol.upper()}"

    if instrument_type in (InstrumentType.EQUITY, InstrumentType.INDEX):
        return base

    if instrument_type is InstrumentType.FUTURE:
        if expiry is None:
            raise DataSourceError("Futures require an 'expiry' date.")
        return f"{base}-{_format_expiry(expiry)}-FUT"

    # Options (CE / PE).
    if expiry is None or strike is None:
        raise DataSourceError("Options require both 'expiry' and 'strike'.")
    right = instrument_type.value  # "CE" or "PE"
    return f"{base}-{_format_expiry(expiry)}-{_format_strike(strike)}-{right}"


def chunk_time_ranges(
    start: datetime,
    end: datetime,
    interval: CandleInterval,
) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Split ``[start, end]`` into API-compliant sub-ranges for ``interval``.

    Each sub-range spans at most the interval's per-request limit. Adjacent
    windows share a boundary timestamp; the duplicate candle this can produce is
    removed when the chunks are stitched together.

    Args:
        start: Inclusive range start.
        end: Inclusive range end.
        interval: Candle interval determining the maximum window size.

    Returns:
        A list of ``(window_start, window_end)`` timestamp pairs covering the
        range.

    Raises:
        DataSourceError: If ``start`` is after ``end``.
    """
    start_ts = pd.Timestamp(start)
    end_ts = pd.Timestamp(end)
    if start_ts > end_ts:
        raise DataSourceError(f"start ({start_ts}) is after end ({end_ts}).")

    span = pd.Timedelta(days=_MAX_CHUNK_DAYS[interval])
    windows: list[tuple[pd.Timestamp, pd.Timestamp]] = []
    cursor = start_ts
    while cursor < end_ts:
        window_end = min(cursor + span, end_ts)
        windows.append((cursor, window_end))
        cursor = window_end
    if not windows:
        # start == end: a single degenerate window.
        windows.append((start_ts, end_ts))
    return windows


def parse_candles(payload: dict[str, Any]) -> pd.DataFrame:
    """Parse a Groww historical-candles payload into a canonical DataFrame.

    Accepts both the current 7-field rows
    ``[timestamp, open, high, low, close, volume, open_interest]`` and legacy
    6-field rows without open interest. Timestamps may be ISO-8601 strings or
    epoch seconds.

    Args:
        payload: The dict returned by ``get_historical_candles``.

    Returns:
        A canonical OHLCV DataFrame indexed by timestamp (sorted, de-duplicated,
        timezone-naive). Empty if the payload contains no candles.
    """
    rows = payload.get("candles") or []
    if not rows:
        return _empty_frame()

    timestamps = [row[0] for row in rows]
    records: dict[str, list[Any]] = {
        OPEN: [row[1] for row in rows],
        HIGH: [row[2] for row in rows],
        LOW: [row[3] for row in rows],
        CLOSE: [row[4] for row in rows],
        VOLUME: [row[5] if len(row) > 5 else None for row in rows],
    }
    has_open_interest = any(len(row) > 6 and row[6] is not None for row in rows)
    if has_open_interest:
        records[OPEN_INTEREST] = [row[6] if len(row) > 6 else None for row in rows]

    index = _parse_timestamps(timestamps)
    frame = pd.DataFrame(records, index=index)
    frame = frame.sort_index(kind="stable")
    frame = frame[~frame.index.duplicated(keep="first")]
    return frame


class GrowwHistoricalDataSource:
    """Fetch historical candles from Groww into canonical OHLCV DataFrames.

    Responsibilities:
        * Chunk long date ranges into API-compliant requests.
        * Call the injected client per chunk and stitch the results.
        * Optionally persist the stitched dataset to ``data/raw/``.

    It does not clean the data (sorting/de-duplication across chunk boundaries
    aside); route its output through :class:`~market_data.cleaner.DataCleaner`.
    """

    def __init__(self, client: SupportsHistoricalCandles) -> None:
        """Initialize the source.

        Args:
            client: An authenticated Groww client (or any object satisfying
                :class:`SupportsHistoricalCandles`).
        """
        self._client = client

    def fetch(
        self,
        *,
        groww_symbol: str,
        exchange: Exchange,
        segment: Segment,
        start: datetime,
        end: datetime,
        interval: CandleInterval,
        persist: bool = False,
    ) -> pd.DataFrame:
        """Fetch candles for one instrument over a date range.

        Args:
            groww_symbol: Groww instrument symbol (see :func:`build_groww_symbol`).
            exchange: Trading venue.
            segment: Market segment (Groww backtesting supports CASH and FNO).
            start: Inclusive range start.
            end: Inclusive range end.
            interval: Candle interval.
            persist: If ``True``, also write the result to ``data/raw/``.

        Returns:
            A canonical OHLCV DataFrame for the full range, sorted and
            de-duplicated across chunk boundaries.

        Raises:
            DataSourceError: If the range is invalid or a request fails.
        """
        windows = chunk_time_ranges(start, end, interval)
        token = _GROWW_INTERVAL_TOKENS[interval]

        frames: list[pd.DataFrame] = []
        for window_start, window_end in windows:
            try:
                payload = self._client.get_historical_candles(
                    exchange=exchange.value,
                    segment=segment.value,
                    groww_symbol=groww_symbol,
                    start_time=window_start.strftime(_GROWW_TIME_FORMAT),
                    end_time=window_end.strftime(_GROWW_TIME_FORMAT),
                    candle_interval=token,
                )
            except Exception as exc:  # noqa: BLE001 - re-raised as domain error
                raise DataSourceError(
                    f"Groww request failed for {groww_symbol} "
                    f"[{window_start} -> {window_end}]: {exc}"
                ) from exc
            frames.append(parse_candles(payload))

        combined = pd.concat(frames) if frames else _empty_frame()
        combined = combined.sort_index(kind="stable")
        combined = combined[~combined.index.duplicated(keep="first")]

        if persist:
            self.write_raw_csv(combined, groww_symbol=groww_symbol, interval=interval)
        return combined

    def write_raw_csv(
        self,
        frame: pd.DataFrame,
        *,
        groww_symbol: str,
        interval: CandleInterval,
    ) -> Path:
        """Persist a candle DataFrame to ``data/raw/`` as CSV.

        Args:
            frame: The canonical OHLCV DataFrame to write.
            groww_symbol: Symbol used to build the filename.
            interval: Interval used to build the filename.

        Returns:
            The path of the written CSV file.
        """
        RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
        safe_symbol = groww_symbol.replace("-", "_").replace("/", "_")
        path = RAW_DATA_DIR / f"{safe_symbol}_{interval.value}.csv"
        frame.reset_index(names=TIMESTAMP).to_csv(path, index=False)
        return path


def _format_expiry(expiry: date) -> str:
    """Format an expiry date as Groww's ``DDMmmYY`` token (e.g. ``30Sep25``)."""
    return f"{expiry.day:02d}{expiry.strftime('%b')}{expiry.strftime('%y')}"


def _format_strike(strike: float) -> str:
    """Format a strike price, dropping a trailing ``.0`` for whole numbers."""
    if float(strike).is_integer():
        return str(int(strike))
    return str(strike)


def _parse_timestamps(values: list[Any]) -> pd.DatetimeIndex:
    """Parse a list of ISO strings or epoch-second numbers to a DatetimeIndex."""
    numeric = bool(values) and all(
        isinstance(value, (int, float)) and not isinstance(value, bool) for value in values
    )
    if numeric:
        index = pd.DatetimeIndex(pd.to_datetime(values, unit="s"))
    else:
        index = pd.DatetimeIndex(pd.to_datetime(values))
    index.name = TIMESTAMP
    return index


def _empty_frame() -> pd.DataFrame:
    """Return an empty canonical OHLCV DataFrame with a named DatetimeIndex."""
    index = pd.DatetimeIndex([], name=TIMESTAMP)
    return pd.DataFrame(
        {OPEN: [], HIGH: [], LOW: [], CLOSE: [], VOLUME: []},
        index=index,
    )
