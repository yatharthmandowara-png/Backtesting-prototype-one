"""Tests for the Groww historical-data source adapter.

These tests use an in-memory fake client — no network access and no ``growwapi``
dependency is required.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

import pandas as pd
import pytest

from core.enums import CandleInterval, Exchange, InstrumentType, Segment
from market_data.exceptions import DataSourceError
from market_data.schema import CLOSE, OPEN_INTEREST, VOLUME
from market_data.sources.groww import (
    GrowwHistoricalDataSource,
    build_groww_symbol,
    chunk_time_ranges,
    parse_candles,
)


class _FakeClient:
    """Records calls and returns canned candles keyed by request window."""

    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self._responses = responses
        self.calls: list[dict[str, Any]] = []

    def get_historical_candles(
        self,
        exchange: str,
        segment: str,
        groww_symbol: str,
        start_time: str,
        end_time: str,
        candle_interval: str,
    ) -> dict[str, Any]:
        self.calls.append(
            {
                "exchange": exchange,
                "segment": segment,
                "groww_symbol": groww_symbol,
                "start_time": start_time,
                "end_time": end_time,
                "candle_interval": candle_interval,
            }
        )
        return self._responses[len(self.calls) - 1]


# --------------------------------------------------------------------------- #
# build_groww_symbol
# --------------------------------------------------------------------------- #
def test_build_symbol_equity() -> None:
    assert build_groww_symbol(Exchange.NSE, "wipro") == "NSE-WIPRO"


def test_build_symbol_index() -> None:
    symbol = build_groww_symbol(Exchange.NSE, "NIFTY", instrument_type=InstrumentType.INDEX)
    assert symbol == "NSE-NIFTY"


def test_build_symbol_future() -> None:
    symbol = build_groww_symbol(
        Exchange.NSE,
        "NIFTY",
        instrument_type=InstrumentType.FUTURE,
        expiry=date(2025, 9, 30),
    )
    assert symbol == "NSE-NIFTY-30Sep25-FUT"


def test_build_symbol_option() -> None:
    symbol = build_groww_symbol(
        Exchange.NSE,
        "NIFTY",
        instrument_type=InstrumentType.CALL_OPTION,
        expiry=date(2025, 9, 30),
        strike=24650,
    )
    assert symbol == "NSE-NIFTY-30Sep25-24650-CE"


def test_build_symbol_future_without_expiry_raises() -> None:
    with pytest.raises(DataSourceError, match="expiry"):
        build_groww_symbol(Exchange.NSE, "NIFTY", instrument_type=InstrumentType.FUTURE)


def test_build_symbol_option_without_strike_raises() -> None:
    with pytest.raises(DataSourceError, match="strike"):
        build_groww_symbol(
            Exchange.NSE,
            "NIFTY",
            instrument_type=InstrumentType.PUT_OPTION,
            expiry=date(2025, 9, 30),
        )


# --------------------------------------------------------------------------- #
# chunk_time_ranges
# --------------------------------------------------------------------------- #
def test_chunk_single_window_when_within_limit() -> None:
    windows = chunk_time_ranges(datetime(2024, 1, 1), datetime(2024, 1, 10), CandleInterval.MIN_5)
    assert windows == [(pd.Timestamp("2024-01-01"), pd.Timestamp("2024-01-10"))]


def test_chunk_splits_long_range() -> None:
    # 5-minute limit is 30 days; 70 days -> three windows.
    windows = chunk_time_ranges(datetime(2024, 1, 1), datetime(2024, 3, 11), CandleInterval.MIN_5)
    assert len(windows) == 3
    # Windows are contiguous and cover the full range.
    assert windows[0][0] == pd.Timestamp("2024-01-01")
    assert windows[-1][1] == pd.Timestamp("2024-03-11")
    for earlier, later in zip(windows, windows[1:], strict=False):
        assert earlier[1] == later[0]


def test_chunk_rejects_reversed_range() -> None:
    with pytest.raises(DataSourceError, match="after end"):
        chunk_time_ranges(datetime(2024, 2, 1), datetime(2024, 1, 1), CandleInterval.DAY_1)


# --------------------------------------------------------------------------- #
# parse_candles
# --------------------------------------------------------------------------- #
def test_parse_candles_seven_field_rows_with_open_interest() -> None:
    payload = {
        "candles": [
            ["2024-01-01T09:15:00", 100, 105, 99, 102, 1000, 5000],
            ["2024-01-01T09:16:00", 102, 106, 101, 104, 1200, 5100],
        ]
    }
    frame = parse_candles(payload)

    assert list(frame.columns) == ["open", "high", "low", "close", "volume", "open_interest"]
    assert frame[OPEN_INTEREST].tolist() == [5000, 5100]
    assert isinstance(frame.index, pd.DatetimeIndex)


def test_parse_candles_six_field_rows_without_open_interest() -> None:
    payload = {"candles": [["2024-01-01T09:15:00", 100, 105, 99, 102, 1000]]}
    frame = parse_candles(payload)

    assert OPEN_INTEREST not in frame.columns
    assert frame[CLOSE].iloc[0] == 102


def test_parse_candles_epoch_seconds() -> None:
    # Epoch seconds are absolute (UTC): 1704099300 -> 2024-01-01 08:55:00 UTC.
    # parse_candles returns a timezone-naive UTC wall-clock timestamp; the
    # cleaner is responsible for any timezone localization.
    payload = {"candles": [[1704099300, 100, 105, 99, 102, 1000]]}
    frame = parse_candles(payload)

    assert frame.index[0] == pd.Timestamp("2024-01-01 08:55:00")


def test_parse_candles_empty_payload() -> None:
    frame = parse_candles({"candles": []})
    assert frame.empty
    assert list(frame.columns) == ["open", "high", "low", "close", "volume"]


def test_parse_candles_sorts_and_dedupes() -> None:
    payload = {
        "candles": [
            ["2024-01-01T09:16:00", 102, 106, 101, 104, 1200],
            ["2024-01-01T09:15:00", 100, 105, 99, 102, 1000],
            ["2024-01-01T09:15:00", 100, 105, 99, 102, 1000],
        ]
    }
    frame = parse_candles(payload)

    assert len(frame) == 2
    assert frame.index.is_monotonic_increasing


# --------------------------------------------------------------------------- #
# GrowwHistoricalDataSource.fetch
# --------------------------------------------------------------------------- #
def test_fetch_stitches_chunks_and_dedupes_boundary() -> None:
    # Two windows whose boundary candle (09:16) is duplicated across responses.
    responses = [
        {"candles": [["2024-01-05T09:15:00", 100, 105, 99, 102, 1000]]},
        {
            "candles": [
                ["2024-01-05T09:15:00", 100, 105, 99, 102, 1000],
                ["2024-02-10T09:16:00", 102, 106, 101, 104, 1200],
            ]
        },
    ]
    client = _FakeClient(responses)
    source = GrowwHistoricalDataSource(client)

    frame = source.fetch(
        groww_symbol="NSE-WIPRO",
        exchange=Exchange.NSE,
        segment=Segment.CASH,
        start=datetime(2024, 1, 5),
        end=datetime(2024, 3, 1),  # 56 days -> two 30-day windows
        interval=CandleInterval.MIN_5,
    )

    assert len(client.calls) == 2
    assert client.calls[0]["candle_interval"] == "5minute"
    assert client.calls[0]["exchange"] == "NSE"
    assert client.calls[0]["segment"] == "CASH"
    # Boundary duplicate removed; two unique candles remain, sorted.
    assert len(frame) == 2
    assert frame.index.is_monotonic_increasing


def test_fetch_persists_to_raw_when_requested(tmp_path: Any, monkeypatch: Any) -> None:
    import market_data.sources.groww as groww_module

    monkeypatch.setattr(groww_module, "RAW_DATA_DIR", tmp_path)
    responses = [{"candles": [["2024-01-05T09:15:00", 100, 105, 99, 102, 1000]]}]
    source = GrowwHistoricalDataSource(_FakeClient(responses))

    source.fetch(
        groww_symbol="NSE-WIPRO",
        exchange=Exchange.NSE,
        segment=Segment.CASH,
        start=datetime(2024, 1, 5),
        end=datetime(2024, 1, 20),
        interval=CandleInterval.MIN_5,
        persist=True,
    )

    written = tmp_path / "NSE_WIPRO_5m.csv"
    assert written.is_file()
    reloaded = pd.read_csv(written)
    assert "timestamp" in reloaded.columns
    assert reloaded[VOLUME].iloc[0] == 1000


def test_fetch_wraps_client_errors() -> None:
    class _BoomClient:
        def get_historical_candles(
            self,
            exchange: str,
            segment: str,
            groww_symbol: str,
            start_time: str,
            end_time: str,
            candle_interval: str,
        ) -> dict[str, Any]:
            raise RuntimeError("network down")

    source = GrowwHistoricalDataSource(_BoomClient())

    with pytest.raises(DataSourceError, match="network down"):
        source.fetch(
            groww_symbol="NSE-WIPRO",
            exchange=Exchange.NSE,
            segment=Segment.CASH,
            start=datetime(2024, 1, 5),
            end=datetime(2024, 1, 6),
            interval=CandleInterval.DAY_1,
        )
