"""Tests for pure OHLCV validation helpers."""

from __future__ import annotations

import pandas as pd

from core.enums import CandleInterval
from market_data import validation
from market_data.schema import CLOSE, HIGH, LOW, OPEN, VOLUME


def _frame(rows: list[tuple[str, float, float, float, float, float]]) -> pd.DataFrame:
    index = pd.DatetimeIndex([pd.Timestamp(r[0]) for r in rows], name="timestamp")
    return pd.DataFrame(
        {
            OPEN: [r[1] for r in rows],
            HIGH: [r[2] for r in rows],
            LOW: [r[3] for r in rows],
            CLOSE: [r[4] for r in rows],
            VOLUME: [r[5] for r in rows],
        },
        index=index,
    )


def test_count_duplicate_timestamps() -> None:
    index = pd.DatetimeIndex(["2024-01-01", "2024-01-01", "2024-01-02"], name="timestamp")
    assert validation.count_duplicate_timestamps(index) == 1


def test_is_sorted_ascending() -> None:
    ascending = pd.DatetimeIndex(["2024-01-01", "2024-01-02"])
    descending = pd.DatetimeIndex(["2024-01-02", "2024-01-01"])
    assert validation.is_sorted_ascending(ascending) is True
    assert validation.is_sorted_ascending(descending) is False


def test_find_ohlc_violations_flags_bad_rows() -> None:
    frame = _frame(
        [
            ("2024-01-01 09:15:00", 100, 105, 99, 102, 1000),  # valid
            ("2024-01-01 09:16:00", 100, 98, 99, 102, 1000),  # high < low & body
            ("2024-01-01 09:17:00", 100, 105, 99, 102, -5),  # negative volume
            ("2024-01-01 09:18:00", 100, 101, 99, 102, 1000),  # high < close
        ]
    )

    violations = validation.find_ohlc_violations(frame)

    assert violations.tolist() == [False, True, True, True]


def test_find_intraday_gaps_detects_same_day_holes() -> None:
    index = pd.DatetimeIndex(
        [
            "2024-01-01 09:15:00",
            "2024-01-01 09:16:00",
            "2024-01-01 09:20:00",  # 4-minute gap within the day
        ],
        name="timestamp",
    )

    gaps = validation.find_intraday_gaps(index, CandleInterval.MIN_1)

    assert len(gaps) == 1
    assert gaps[0][0] == pd.Timestamp("2024-01-01 09:16:00")
    assert gaps[0][1] == pd.Timestamp("2024-01-01 09:20:00")


def test_find_intraday_gaps_ignores_overnight_jumps() -> None:
    index = pd.DatetimeIndex(["2024-01-01 15:29:00", "2024-01-02 09:15:00"], name="timestamp")

    assert validation.find_intraday_gaps(index, CandleInterval.MIN_1) == []


def test_find_intraday_gaps_returns_empty_for_daily() -> None:
    index = pd.DatetimeIndex(["2024-01-01", "2024-01-05"], name="timestamp")

    assert validation.find_intraday_gaps(index, CandleInterval.DAY_1) == []
