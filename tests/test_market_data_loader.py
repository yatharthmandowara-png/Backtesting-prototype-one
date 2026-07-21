"""Tests for the file-based market-data loader."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from market_data.exceptions import MarketDataError, SchemaError
from market_data.loader import MarketDataLoader
from market_data.schema import CLOSE, OPEN, TIMESTAMP, VOLUME

_CSV_CONTENT = (
    "timestamp,open,high,low,close,volume\n"
    "2024-01-01 09:15:00,100,105,99,102,1000\n"
    "2024-01-01 09:16:00,102,106,101,104,1200\n"
)


def _write_csv(directory: Path, content: str = _CSV_CONTENT) -> Path:
    path = directory / "sample.csv"
    path.write_text(content, encoding="utf-8")
    return path


def test_load_csv_returns_canonical_frame(tmp_path: Path) -> None:
    path = _write_csv(tmp_path)

    frame = MarketDataLoader().load_csv(path)

    assert isinstance(frame.index, pd.DatetimeIndex)
    assert frame.index.name == TIMESTAMP
    assert list(frame.columns) == ["open", "high", "low", "close", "volume"]
    assert len(frame) == 2
    assert frame[CLOSE].iloc[0] == 102.0


def test_load_csv_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(MarketDataError, match="not found"):
        MarketDataLoader().load_csv(tmp_path / "does_not_exist.csv")


def test_load_csv_missing_required_column_raises(tmp_path: Path) -> None:
    content = "timestamp,open,high,low,volume\n2024-01-01 09:15:00,100,105,99,1000\n"
    path = _write_csv(tmp_path, content)

    with pytest.raises(SchemaError, match="close"):
        MarketDataLoader().load_csv(path)


def test_load_csv_missing_timestamp_column_raises(tmp_path: Path) -> None:
    content = "open,high,low,close,volume\n100,105,99,102,1000\n"
    path = _write_csv(tmp_path, content)

    with pytest.raises(SchemaError, match="Timestamp column"):
        MarketDataLoader().load_csv(path)


def test_loader_does_not_sort_or_deduplicate(tmp_path: Path) -> None:
    content = (
        "timestamp,open,high,low,close,volume\n"
        "2024-01-01 09:16:00,102,106,101,104,1200\n"
        "2024-01-01 09:15:00,100,105,99,102,1000\n"
    )
    path = _write_csv(tmp_path, content)

    frame = MarketDataLoader().load_csv(path)

    # Order is preserved exactly as in the file (loader never sorts).
    assert frame[OPEN].tolist() == [102.0, 100.0]
    assert frame[VOLUME].tolist() == [1200.0, 1000.0]
