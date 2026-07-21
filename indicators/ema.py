"""Exponential moving average.

The recursive form implemented here is the one used by TradingView and the
common Indian charting platforms, so an EMA computed on this framework matches
what a discretionary trader reading the same chart would see::

    alpha  = 2 / (period + 1)
    ema[0] = source[0]
    ema[i] = alpha * source[i] + (1 - alpha) * ema[i - 1]

This is deliberately *not* Wilder's smoothing (``alpha = 1 / period``), which
some libraries also call an EMA; see :mod:`indicators.atr` where Wilder's method
is the correct default instead.
"""

from __future__ import annotations

import pandas as pd

# Smallest meaningful averaging window; a 1-period EMA is just the source.
_MIN_PERIOD: int = 1


def ema(source: pd.Series, period: int) -> pd.Series:
    """Compute the exponential moving average of a series.

    The first value seeds the recursion with the raw source value. Callers that
    need seed-independent results should discard a warmup prefix of the returned
    series rather than changing the seed.

    Args:
        source: Numeric series to smooth, ordered oldest-to-newest (typically
            the ``close`` column).
        period: Averaging window; must be >= 1.

    Returns:
        A series of EMA values with the same index and length as ``source``.
        The value at position ``i`` depends only on ``source`` positions ``<= i``,
        so the result is free of look-ahead bias.

    Raises:
        ValueError: If ``period`` is less than 1.

    Example:
        >>> import pandas as pd
        >>> ema(pd.Series([10.0, 11.0, 12.0]), period=5).round(4).tolist()
        [10.0, 10.3333, 10.8889]
    """
    if period < _MIN_PERIOD:
        raise ValueError(f"EMA period must be >= {_MIN_PERIOD}, got {period}.")
    return source.ewm(span=period, adjust=False).mean()
