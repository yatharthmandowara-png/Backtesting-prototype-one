"""Shared constants and small numeric helpers for the analytics package.

This module centralises the annualisation constants and a handful of
defensive numeric helpers so that every metric module computes on the same
assumptions. Keeping them here avoids magic numbers scattered across the
package (see the coding standards in ``01_CLAUDE.md``).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# --- Annualisation constants -------------------------------------------------

TRADING_DAYS_PER_YEAR: int = 252
"""Conventional number of trading days in a calendar year (NSE/most equities)."""

MONTHS_PER_YEAR: int = 12
WEEKS_PER_YEAR: int = 52
QUARTERS_PER_YEAR: int = 4

DEFAULT_RISK_FREE_RATE: float = 0.06
"""Default annual risk-free rate (India ~6%). Override per backtest as needed."""

# Pandas resample rule aliases (pandas 3.x uses the ``E`` end-anchored aliases).
RESAMPLE_DAILY: str = "D"
RESAMPLE_WEEKLY: str = "W"
RESAMPLE_MONTHLY: str = "ME"
RESAMPLE_QUARTERLY: str = "QE"
RESAMPLE_YEARLY: str = "YE"


def safe_divide(numerator: float, denominator: float, *, default: float = 0.0) -> float:
    """Divide two scalars, returning ``default`` when the denominator is ~0.

    Args:
        numerator: The dividend.
        denominator: The divisor.
        default: Value returned when ``denominator`` is zero / non-finite.

    Returns:
        ``numerator / denominator`` or ``default`` when undefined.
    """
    if denominator is None or not np.isfinite(denominator) or denominator == 0:
        return default
    result = numerator / denominator
    if not np.isfinite(result):
        return default
    return float(result)


def periods_per_year(index: pd.Index) -> float:
    """Infer how many observations of ``index`` occur per calendar year.

    Uses the median spacing between timestamps, so it works for daily,
    weekly, hourly or minute data without an explicit frequency.

    Args:
        index: A sorted datetime-like index (``Series.index`` is accepted).

    Returns:
        Estimated periods per year (e.g. ~252 for daily equity data). Falls
        back to :data:`TRADING_DAYS_PER_YEAR` when it cannot be inferred.
    """
    if len(index) < 3:
        return float(TRADING_DAYS_PER_YEAR)
    # Unit-agnostic spacing: pandas may store datetimes at s/ms/us/ns resolution
    # (pandas 3.x defaults to microseconds), so convert deltas to seconds
    # explicitly rather than assuming the underlying integer unit.
    deltas = np.diff(index.values).astype("timedelta64[s]").astype("float64")
    median_seconds = float(np.median(deltas))
    if median_seconds <= 0:
        return float(TRADING_DAYS_PER_YEAR)
    seconds_per_year = 365.25 * 24 * 3600
    # For daily-or-coarser data we snap to the trading-day convention that
    # quants expect (252/yr); for intraday data we annualise by calendar time.
    if median_seconds >= 23 * 3600:
        days = median_seconds / (24 * 3600)
        return float(TRADING_DAYS_PER_YEAR) / max(days, 1.0)
    return seconds_per_year / median_seconds


def to_returns(equity: pd.Series) -> pd.Series:
    """Convert an equity/value series into simple period returns.

    Args:
        equity: Portfolio value indexed by timestamp.

    Returns:
        Simple returns with the first (undefined) observation dropped.
    """
    return equity.astype("float64").pct_change().dropna()


def clean_series(series: pd.Series) -> pd.Series:
    """Drop NaN/inf and return a float64 series (never mutates the input)."""
    out = series.astype("float64").replace([np.inf, -np.inf], np.nan).dropna()
    return out
