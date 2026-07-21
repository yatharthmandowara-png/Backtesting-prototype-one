"""Pure data-integrity checks for OHLCV datasets.

These functions are side-effect free: they *report* problems (as masks, counts,
or lists) but never mutate the data. The :mod:`market_data.cleaner` module uses
them to decide what to correct; they can also be used standalone for auditing.
"""

from __future__ import annotations

import pandas as pd

from core.enums import CandleInterval
from market_data.schema import CLOSE, HIGH, LOW, OPEN, VOLUME


def count_duplicate_timestamps(index: pd.DatetimeIndex) -> int:
    """Count timestamps that appear more than once.

    Args:
        index: The timestamp index to inspect.

    Returns:
        The number of duplicate entries (i.e. rows that would be dropped if
        de-duplicated keeping the first occurrence).
    """
    return int(index.duplicated(keep="first").sum())


def is_sorted_ascending(index: pd.DatetimeIndex) -> bool:
    """Return whether ``index`` is monotonically non-decreasing.

    Args:
        index: The timestamp index to inspect.

    Returns:
        ``True`` if timestamps are in ascending order, else ``False``.
    """
    return bool(index.is_monotonic_increasing)


def find_ohlc_violations(frame: pd.DataFrame) -> pd.Series:
    """Flag rows whose OHLCV values are internally inconsistent.

    A row is a violation when any of the following hold:

    * ``high < low``
    * ``high`` is below either the open or the close
    * ``low`` is above either the open or the close
    * any price is negative
    * volume is negative

    Rows with missing (NaN) values are not flagged here; missing data is handled
    separately by the cleaner.

    Args:
        frame: An OHLCV DataFrame using the canonical schema.

    Returns:
        A boolean Series aligned to ``frame.index``; ``True`` marks a violating
        row.
    """
    open_ = frame[OPEN]
    high = frame[HIGH]
    low = frame[LOW]
    close = frame[CLOSE]

    body = pd.concat([open_, close], axis=1)
    body_high = body.max(axis=1)
    body_low = body.min(axis=1)

    violation = (
        (high < low)
        | (high < body_high)
        | (low > body_low)
        | (open_ < 0)
        | (high < 0)
        | (low < 0)
        | (close < 0)
    )
    if VOLUME in frame.columns:
        violation = violation | (frame[VOLUME] < 0)

    return violation.fillna(False).astype(bool)


def find_intraday_gaps(
    index: pd.DatetimeIndex,
    interval: CandleInterval,
) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Locate missing-bar gaps within a trading day for an intraday interval.

    Consecutive timestamps on the *same calendar day* that are further apart
    than one bar are reported as gaps. Overnight/weekend/holiday jumps are
    deliberately ignored (they are expected, not missing data), and non-intraday
    intervals return no gaps because their spacing is not minute-uniform.

    Args:
        index: The (ideally sorted) timestamp index to inspect.
        interval: The candle interval the data is sampled at.

    Returns:
        A list of ``(previous, current)`` timestamp pairs bracketing each gap.
    """
    minutes = interval.minutes
    if not interval.is_intraday or minutes is None or len(index) < 2:
        return []

    step = pd.Timedelta(minutes=minutes)
    previous = index[:-1]
    current = index[1:]
    same_day = previous.normalize() == current.normalize()
    gap_mask = same_day & ((current - previous) > step)

    return list(zip(previous[gap_mask], current[gap_mask], strict=True))
