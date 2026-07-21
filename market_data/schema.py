"""Canonical OHLCV schema shared by every market-data producer and consumer.

Every DataFrame that flows through the pipeline uses these exact column names
and a :class:`pandas.DatetimeIndex` named :data:`TIMESTAMP`. Centralizing the
names here means a rename is a one-line change and downstream code never
hard-codes column strings.
"""

from __future__ import annotations

from typing import Final

import pandas as pd

from market_data.exceptions import SchemaError

# Index / column names.
TIMESTAMP: Final[str] = "timestamp"
OPEN: Final[str] = "open"
HIGH: Final[str] = "high"
LOW: Final[str] = "low"
CLOSE: Final[str] = "close"
VOLUME: Final[str] = "volume"
OPEN_INTEREST: Final[str] = "open_interest"

# The four price columns, in OHLC order.
PRICE_COLUMNS: Final[tuple[str, ...]] = (OPEN, HIGH, LOW, CLOSE)

# Columns that must be present for a dataset to be usable.
REQUIRED_COLUMNS: Final[tuple[str, ...]] = (OPEN, HIGH, LOW, CLOSE, VOLUME)

# Columns that may be present (e.g. open interest for derivatives).
OPTIONAL_COLUMNS: Final[tuple[str, ...]] = (OPEN_INTEREST,)

# Full canonical column order (required first, then optional).
OHLCV_COLUMNS: Final[tuple[str, ...]] = REQUIRED_COLUMNS + OPTIONAL_COLUMNS


def missing_required_columns(frame: pd.DataFrame) -> list[str]:
    """Return the required columns absent from ``frame``.

    Args:
        frame: The DataFrame to inspect.

    Returns:
        The required column names not present in ``frame``, in canonical order
        (empty if all required columns are present).
    """
    return [column for column in REQUIRED_COLUMNS if column not in frame.columns]


def ensure_schema(frame: pd.DataFrame) -> None:
    """Validate that ``frame`` conforms to the canonical OHLCV schema.

    Checks that the index is a named :class:`~pandas.DatetimeIndex` and that all
    required price/volume columns are present.

    Args:
        frame: The DataFrame to validate.

    Raises:
        SchemaError: If the index is not a ``DatetimeIndex`` or a required
            column is missing.
    """
    if not isinstance(frame.index, pd.DatetimeIndex):
        raise SchemaError(f"Expected a DatetimeIndex, got {type(frame.index).__name__}.")
    missing = missing_required_columns(frame)
    if missing:
        raise SchemaError(f"Missing required column(s): {', '.join(missing)}.")
