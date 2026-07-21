"""Tests for the deterministic OHLCV cleaner."""

from __future__ import annotations

import numpy as np
import pandas as pd

from core.enums import CandleInterval
from market_data.cleaner import DataCleaner
from market_data.schema import CLOSE, HIGH, LOW, OPEN, TIMESTAMP, VOLUME


def _raw_frame() -> pd.DataFrame:
    # Deliberately unsorted, with a duplicate, a missing row, and a bad-OHLC row.
    rows = [
        ("2024-01-01 09:17:00", 102, 106, 101, 104, 1200),  # out of order
        ("2024-01-01 09:15:00", 100, 105, 99, 102, 1000),  # earliest
        ("2024-01-01 09:15:00", 100, 105, 99, 102, 1000),  # duplicate timestamp
        ("2024-01-01 09:16:00", 101, 98, 100, 103, 900),  # high < low -> invalid
        ("2024-01-01 09:18:00", 104, 108, 103, np.nan, 1500),  # missing close
    ]
    index = pd.DatetimeIndex([pd.Timestamp(r[0]) for r in rows], name=TIMESTAMP)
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


def test_clean_sorts_dedupes_and_drops_invalid() -> None:
    cleaned, report = DataCleaner(timezone="Asia/Kolkata").clean(
        _raw_frame(), interval=CandleInterval.MIN_1
    )

    # Only the two valid, unique, complete rows survive.
    assert report.input_rows == 5
    assert report.output_rows == 2
    assert report.was_unsorted is True
    assert report.duplicates_removed == 1
    assert report.rows_with_missing_dropped == 1
    assert report.ohlc_violations_removed == 1

    assert cleaned.index.is_monotonic_increasing
    assert cleaned[CLOSE].tolist() == [102.0, 104.0]


def test_clean_localizes_timezone() -> None:
    cleaned, _ = DataCleaner(timezone="Asia/Kolkata").clean(_raw_frame())

    index = cleaned.index
    assert isinstance(index, pd.DatetimeIndex)
    assert index.tz is not None
    assert str(index.tz) == "Asia/Kolkata"


def test_clean_is_deterministic() -> None:
    cleaner = DataCleaner()
    first, _ = cleaner.clean(_raw_frame())
    second, _ = cleaner.clean(_raw_frame())

    pd.testing.assert_frame_equal(first, second)


def test_clean_reports_intraday_gaps() -> None:
    rows = [
        ("2024-01-01 09:15:00", 100, 105, 99, 102, 1000),
        ("2024-01-01 09:16:00", 102, 106, 101, 104, 1200),
        ("2024-01-01 09:20:00", 104, 108, 103, 107, 1500),  # gap
    ]
    index = pd.DatetimeIndex([pd.Timestamp(r[0]) for r in rows], name=TIMESTAMP)
    frame = pd.DataFrame(
        {
            OPEN: [r[1] for r in rows],
            HIGH: [r[2] for r in rows],
            LOW: [r[3] for r in rows],
            CLOSE: [r[4] for r in rows],
            VOLUME: [r[5] for r in rows],
        },
        index=index,
    )

    _, report = DataCleaner().clean(frame, interval=CandleInterval.MIN_1)

    assert report.intraday_gaps == 1
