"""Fractal swing pivots, with confirmation lag enforced structurally.

A swing high is a bar whose high strictly exceeds the highs of the ``left`` bars
before it and the ``right`` bars after it (mirrored for a swing low). The
definition is symmetric, which means a pivot at bar ``i`` cannot be *known*
until bar ``i + right`` has closed.

That lag is the entire reason this module exists as more than a one-liner.
Marking a pivot on bar ``i`` and then using it in a decision taken at bar ``i``
is look-ahead bias: at the time, the bars that confirm the pivot had not
happened yet. :func:`swing_high_pivots` reports pivots at their own bar and is
therefore only safe for charting and post-hoc analysis;
:func:`last_confirmed_swing_high` and :func:`last_confirmed_swing_low` apply the
lag and are the functions trading logic should use.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# A 5-bar fractal (two bars either side) is the common default.
DEFAULT_PIVOT_LOOKBACK: int = 2

# How far back trading logic will accept a pivot before treating it as stale.
DEFAULT_SEARCH_BARS: int = 20

_MIN_LOOKBACK: int = 1


def _validate(left: int, right: int) -> None:
    """Validate pivot lookback arguments.

    Args:
        left: Bars required to the left of the pivot.
        right: Bars required to the right of the pivot.

    Raises:
        ValueError: If either side is less than 1.
    """
    if left < _MIN_LOOKBACK or right < _MIN_LOOKBACK:
        raise ValueError(
            f"Pivot lookbacks must be >= {_MIN_LOOKBACK}, got left={left}, right={right}."
        )


def swing_high_pivots(
    high: pd.Series,
    left: int = DEFAULT_PIVOT_LOOKBACK,
    right: int = DEFAULT_PIVOT_LOOKBACK,
) -> pd.Series:
    """Mark bars that are fractal swing highs.

    A bar qualifies when its high is strictly greater than the highs of the
    ``left`` preceding and ``right`` following bars. Comparisons are strict, so
    a flat top (two equal highs) produces no pivot.

    Args:
        high: Series of bar highs, ordered oldest-to-newest.
        left: Bars required to the left; must be >= 1.
        right: Bars required to the right; must be >= 1.

    Returns:
        A boolean series, same index as ``high``, ``True`` on pivot bars.

    Warning:
        The flag sits on the pivot bar itself, which is ``right`` bars before
        the pivot could actually be known. Do not use this directly in signal
        logic — use :func:`last_confirmed_swing_high` instead.

    Raises:
        ValueError: If ``left`` or ``right`` is less than 1.
    """
    _validate(left, right)
    is_pivot = pd.Series(True, index=high.index)
    for offset in range(1, left + 1):
        is_pivot &= high > high.shift(offset)
    for offset in range(1, right + 1):
        is_pivot &= high > high.shift(-offset)
    return is_pivot.fillna(False).astype(bool)


def swing_low_pivots(
    low: pd.Series,
    left: int = DEFAULT_PIVOT_LOOKBACK,
    right: int = DEFAULT_PIVOT_LOOKBACK,
) -> pd.Series:
    """Mark bars that are fractal swing lows.

    Mirror of :func:`swing_high_pivots`: the bar's low must be strictly less
    than the lows of the surrounding bars.

    Args:
        low: Series of bar lows, ordered oldest-to-newest.
        left: Bars required to the left; must be >= 1.
        right: Bars required to the right; must be >= 1.

    Returns:
        A boolean series, same index as ``low``, ``True`` on pivot bars.

    Warning:
        Carries the same confirmation lag as :func:`swing_high_pivots`; use
        :func:`last_confirmed_swing_low` in signal logic.

    Raises:
        ValueError: If ``left`` or ``right`` is less than 1.
    """
    _validate(left, right)
    is_pivot = pd.Series(True, index=low.index)
    for offset in range(1, left + 1):
        is_pivot &= low < low.shift(offset)
    for offset in range(1, right + 1):
        is_pivot &= low < low.shift(-offset)
    return is_pivot.fillna(False).astype(bool)


def _last_confirmed_level(
    price: pd.Series,
    is_pivot: pd.Series,
    right: int,
    search_bars: int,
) -> pd.Series:
    """Resolve, for each bar, the most recent usable pivot level.

    Applies the confirmation lag (a pivot at bar ``i`` becomes visible only at
    bar ``i + right``) and the staleness window (the pivot bar must lie within
    ``search_bars`` bars of the current bar).

    Args:
        price: The extreme series the pivots were detected on (highs or lows).
        is_pivot: Boolean pivot mask aligned to ``price``.
        right: Confirmation lag in bars.
        search_bars: Maximum age, in bars, of an acceptable pivot.

    Returns:
        A float series, same index as ``price``, holding the pivot level usable
        at that bar, or ``NaN`` where no confirmed pivot falls in the window.
    """
    # Shift the level forward so it first appears on its confirmation bar.
    visible_level = price.where(is_pivot).shift(right)

    positions = pd.Series(np.arange(len(price), dtype=float), index=price.index)
    confirmation_position = positions.where(visible_level.notna()).ffill()

    latest_level = visible_level.ffill()
    pivot_age = positions - (confirmation_position - right)
    return latest_level.where(pivot_age <= search_bars)


def last_confirmed_swing_high(
    high: pd.Series,
    left: int = DEFAULT_PIVOT_LOOKBACK,
    right: int = DEFAULT_PIVOT_LOOKBACK,
    search_bars: int = DEFAULT_SEARCH_BARS,
) -> pd.Series:
    """Return the nearest confirmed swing-high level available at each bar.

    Safe for use in signal logic: the value at bar ``t`` is derived only from
    bars at or before ``t``, because a pivot is not surfaced until its
    confirmation bar has closed.

    Args:
        high: Series of bar highs, ordered oldest-to-newest.
        left: Bars required to the left of a pivot; must be >= 1.
        right: Bars required to the right of a pivot; must be >= 1.
        search_bars: Maximum age, in bars, of an acceptable pivot. Older pivots
            are treated as stale and reported as ``NaN``.

    Returns:
        A float series, same index as ``high``, holding the most recent
        confirmed swing-high level, or ``NaN`` when none is in range. Callers
        must decide the fallback for ``NaN``.

    Raises:
        ValueError: If ``left`` or ``right`` is less than 1.

    Example:
        >>> import pandas as pd
        >>> highs = pd.Series([1.0, 2.0, 5.0, 3.0, 2.5, 2.0])
        >>> last_confirmed_swing_high(highs, left=2, right=2).tolist()
        [nan, nan, nan, nan, 5.0, 5.0]
    """
    pivots = swing_high_pivots(high, left=left, right=right)
    return _last_confirmed_level(high, pivots, right=right, search_bars=search_bars)


def last_confirmed_swing_low(
    low: pd.Series,
    left: int = DEFAULT_PIVOT_LOOKBACK,
    right: int = DEFAULT_PIVOT_LOOKBACK,
    search_bars: int = DEFAULT_SEARCH_BARS,
) -> pd.Series:
    """Return the nearest confirmed swing-low level available at each bar.

    Mirror of :func:`last_confirmed_swing_high`, and equally free of look-ahead.

    Args:
        low: Series of bar lows, ordered oldest-to-newest.
        left: Bars required to the left of a pivot; must be >= 1.
        right: Bars required to the right of a pivot; must be >= 1.
        search_bars: Maximum age, in bars, of an acceptable pivot.

    Returns:
        A float series, same index as ``low``, holding the most recent confirmed
        swing-low level, or ``NaN`` when none is in range.

    Raises:
        ValueError: If ``left`` or ``right`` is less than 1.
    """
    pivots = swing_low_pivots(low, left=left, right=right)
    return _last_confirmed_level(low, pivots, right=right, search_bars=search_bars)
