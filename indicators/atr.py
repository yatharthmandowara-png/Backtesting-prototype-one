"""True range and Average True Range (ATR).

ATR measures absolute volatility in price units, which makes it the natural
basis for volatility-normalised stop distances (a fixed point stop that is
sensible on one instrument is not on another, or on the same instrument in a
different regime).

Wilder's smoothing is the default because it is what J. Welles Wilder specified
when he introduced ATR and what charting platforms report as "ATR".
"""

from __future__ import annotations

from enum import StrEnum

import pandas as pd

from market_data.schema import CLOSE, HIGH, LOW, ensure_schema

# Wilder's original lookback, and the value quoted by most platforms.
DEFAULT_ATR_PERIOD: int = 14

_MIN_PERIOD: int = 1


class AtrSmoothing(StrEnum):
    """Smoothing method applied to the true-range series.

    Attributes:
        WILDER: Wilder's running average (``alpha = 1 / period``). The standard.
        EMA: Exponential moving average (``alpha = 2 / (period + 1)``).
        SMA: Simple rolling mean.
    """

    WILDER = "WILDER"
    EMA = "EMA"
    SMA = "SMA"


def true_range(frame: pd.DataFrame) -> pd.Series:
    """Compute the true range of each bar.

    True range is the greatest of: the current bar's range, the gap from the
    previous close up to the current high, and the gap from the previous close
    down to the current low. Including the previous close is what makes the
    measure account for overnight gaps.

    Args:
        frame: Canonical OHLCV DataFrame (see :mod:`market_data.schema`).

    Returns:
        A series of true-range values in price units, same index as ``frame``.
        The first bar has no previous close, so its true range is simply
        ``high - low``.

    Raises:
        SchemaError: If ``frame`` does not conform to the canonical schema.
    """
    ensure_schema(frame)
    previous_close = frame[CLOSE].shift(1)
    high_low = frame[HIGH] - frame[LOW]
    high_close = (frame[HIGH] - previous_close).abs()
    low_close = (frame[LOW] - previous_close).abs()
    combined = pd.concat([high_low, high_close, low_close], axis=1)
    return combined.max(axis=1, skipna=True)


def atr(
    frame: pd.DataFrame,
    period: int = DEFAULT_ATR_PERIOD,
    smoothing: AtrSmoothing = AtrSmoothing.WILDER,
) -> pd.Series:
    """Compute the Average True Range.

    Args:
        frame: Canonical OHLCV DataFrame (see :mod:`market_data.schema`).
        period: Averaging window; must be >= 1.
        smoothing: Averaging method applied to the true-range series.

    Returns:
        A series of ATR values in price units with the same index as ``frame``.
        Under :attr:`AtrSmoothing.SMA` the first ``period - 1`` values are
        ``NaN``; the recursive methods produce a value from the first bar but
        are seed-dependent until roughly ``3 * period`` bars have elapsed.

    Raises:
        ValueError: If ``period`` is less than 1.
        SchemaError: If ``frame`` does not conform to the canonical schema.
    """
    if period < _MIN_PERIOD:
        raise ValueError(f"ATR period must be >= {_MIN_PERIOD}, got {period}.")
    ranges = true_range(frame)
    if smoothing is AtrSmoothing.SMA:
        return ranges.rolling(window=period).mean()
    if smoothing is AtrSmoothing.EMA:
        return ranges.ewm(span=period, adjust=False).mean()
    return ranges.ewm(alpha=1.0 / period, adjust=False).mean()
