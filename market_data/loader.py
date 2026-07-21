"""File-based market-data loader.

The loader's single responsibility is to *read* market data from disk (CSV or
Parquet) and shape it into the canonical OHLCV schema. It performs no cleaning,
sorting, timezone conversion, or indicator math — those belong to the cleaner
and downstream stages. Malformed numeric cells are coerced to ``NaN`` and left
for the cleaner to handle, rather than being silently dropped here.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from market_data.exceptions import MarketDataError, SchemaError
from market_data.schema import (
    OHLCV_COLUMNS,
    OPEN_INTEREST,
    REQUIRED_COLUMNS,
    TIMESTAMP,
    missing_required_columns,
)


class MarketDataLoader:
    """Load raw OHLCV data from disk into a canonical DataFrame.

    Responsibilities:
        * Read CSV / Parquet files.
        * Parse the timestamp column into a ``DatetimeIndex`` named
          :data:`~market_data.schema.TIMESTAMP`.
        * Validate that required OHLCV columns are present.
        * Coerce price/volume columns to numeric dtype.

    It intentionally does **not** sort, de-duplicate, localize timezones, or fill
    missing values; feed its output through :class:`~market_data.cleaner.DataCleaner`.
    """

    def __init__(self, timestamp_column: str = TIMESTAMP) -> None:
        """Initialize the loader.

        Args:
            timestamp_column: Name of the column holding candle timestamps in
                source files. Defaults to ``"timestamp"``.
        """
        self._timestamp_column = timestamp_column

    def load_csv(self, path: str | Path) -> pd.DataFrame:
        """Load an OHLCV dataset from a CSV file.

        Args:
            path: Path to the CSV file.

        Returns:
            A canonical OHLCV DataFrame indexed by timestamp.

        Raises:
            MarketDataError: If the file does not exist.
            SchemaError: If the timestamp or a required column is missing.
        """
        path = Path(path)
        self._ensure_exists(path)
        frame = pd.read_csv(path)
        return self._normalize(frame, source=path)

    def load_parquet(self, path: str | Path) -> pd.DataFrame:
        """Load an OHLCV dataset from a Parquet file.

        Args:
            path: Path to the Parquet file.

        Returns:
            A canonical OHLCV DataFrame indexed by timestamp.

        Raises:
            MarketDataError: If the file does not exist or no Parquet engine
                (``pyarrow``/``fastparquet``) is installed.
            SchemaError: If the timestamp or a required column is missing.
        """
        path = Path(path)
        self._ensure_exists(path)
        try:
            frame = pd.read_parquet(path)
        except ImportError as exc:  # pragma: no cover - environment dependent
            raise MarketDataError(
                "Reading Parquet requires 'pyarrow' or 'fastparquet' to be " "installed."
            ) from exc
        return self._normalize(frame, source=path)

    @staticmethod
    def _ensure_exists(path: Path) -> None:
        """Raise if ``path`` does not point to an existing file."""
        if not path.is_file():
            raise MarketDataError(f"Data file not found: {path}")

    def _normalize(self, frame: pd.DataFrame, *, source: Path) -> pd.DataFrame:
        """Shape a raw DataFrame into the canonical OHLCV schema.

        Args:
            frame: The DataFrame as read from disk.
            source: The originating path, used only for error messages.

        Returns:
            A canonical OHLCV DataFrame indexed by parsed timestamp.

        Raises:
            SchemaError: If the timestamp or a required column is missing.
        """
        if self._timestamp_column not in frame.columns:
            raise SchemaError(
                f"Timestamp column '{self._timestamp_column}' not found in "
                f"{source} (columns: {list(frame.columns)})."
            )

        frame = frame.copy()
        index = pd.DatetimeIndex(pd.to_datetime(frame[self._timestamp_column], errors="coerce"))
        index.name = TIMESTAMP
        frame = frame.drop(columns=[self._timestamp_column])
        frame.index = index

        missing = missing_required_columns(frame)
        if missing:
            raise SchemaError(f"Missing required column(s) in {source}: {', '.join(missing)}.")

        # Keep only known OHLCV columns, in canonical order, coerced to numeric.
        present = [column for column in OHLCV_COLUMNS if column in frame.columns]
        frame = frame[present]
        for column in present:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")

        # Open interest is conceptually an integer-like count but may be absent
        # or fractional in source data; leave dtype inference to the cleaner.
        if OPEN_INTEREST in frame.columns and frame[OPEN_INTEREST].isna().all():
            frame = frame.drop(columns=[OPEN_INTEREST])

        return frame

    @property
    def required_columns(self) -> tuple[str, ...]:
        """The required OHLCV columns the loader enforces."""
        return REQUIRED_COLUMNS
