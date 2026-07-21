"""Return-based performance calculations.

Pure functions operating on an equity (portfolio value) series or a returns
series. No file I/O, no plotting — consistent with the single-responsibility
rule for the analytics layer.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ._common import (
    RESAMPLE_MONTHLY,
    RESAMPLE_QUARTERLY,
    RESAMPLE_WEEKLY,
    RESAMPLE_YEARLY,
    clean_series,
    periods_per_year,
    safe_divide,
    to_returns,
)


def _compound(returns: pd.Series) -> float:
    """Compound a series of simple returns into a single growth factor."""
    return float(np.prod(1.0 + returns.to_numpy(dtype="float64")))


def total_return(equity: pd.Series) -> float:
    """Total return over the whole period as a fraction (0.25 == +25%)."""
    equity = clean_series(equity)
    if len(equity) < 2:
        return 0.0
    return safe_divide(equity.iloc[-1] - equity.iloc[0], equity.iloc[0])


def cagr(equity: pd.Series) -> float:
    """Compound Annual Growth Rate as a fraction.

    Uses the actual calendar span between the first and last observation.
    """
    equity = clean_series(equity)
    if len(equity) < 2 or equity.iloc[0] <= 0:
        return 0.0
    start, end = pd.Timestamp(equity.index[0]), pd.Timestamp(equity.index[-1])
    years = (end - start).total_seconds() / (365.25 * 24 * 3600)
    if years <= 0:
        return 0.0
    growth = equity.iloc[-1] / equity.iloc[0]
    if growth <= 0:
        return -1.0
    return float(growth ** (1.0 / years) - 1.0)


def annualized_return(returns: pd.Series) -> float:
    """Geometrically annualised mean of a periodic returns series."""
    returns = clean_series(returns)
    if returns.empty:
        return 0.0
    ppy = periods_per_year(returns.index)
    growth = _compound(returns)
    if growth <= 0:
        return -1.0
    return float(growth ** (ppy / len(returns))) - 1.0


def arithmetic_mean_return(returns: pd.Series) -> float:
    """Simple (arithmetic) mean of the returns series."""
    returns = clean_series(returns)
    return float(returns.mean()) if not returns.empty else 0.0


def geometric_mean_return(returns: pd.Series) -> float:
    """Per-period geometric mean return."""
    returns = clean_series(returns)
    if returns.empty:
        return 0.0
    growth = _compound(returns)
    if growth <= 0:
        return -1.0
    return float(growth ** (1.0 / len(returns))) - 1.0


def periodic_returns(equity: pd.Series, rule: str) -> pd.Series:
    """Resample an equity series into period returns (last value per bucket).

    Args:
        equity: Portfolio value indexed by timestamp.
        rule: A pandas resample alias (e.g. ``"ME"`` for month-end).

    Returns:
        Series of simple returns, one value per period.
    """
    equity = clean_series(equity)
    if equity.empty:
        return pd.Series(dtype="float64")
    resampled = equity.resample(rule).last().dropna()
    return resampled.pct_change().dropna()


def daily_returns(equity: pd.Series) -> pd.Series:
    """Simple day-over-day returns of the equity series."""
    return to_returns(equity)


def weekly_returns(equity: pd.Series) -> pd.Series:
    """Week-over-week returns (period end = Sunday)."""
    return periodic_returns(equity, RESAMPLE_WEEKLY)


def monthly_returns(equity: pd.Series) -> pd.Series:
    """Month-over-month returns (period end = last day of month)."""
    return periodic_returns(equity, RESAMPLE_MONTHLY)


def quarterly_returns(equity: pd.Series) -> pd.Series:
    """Quarter-over-quarter returns (period end = last day of quarter)."""
    return periodic_returns(equity, RESAMPLE_QUARTERLY)


def yearly_returns(equity: pd.Series) -> pd.Series:
    """Year-over-year returns (period end = last day of year)."""
    return periodic_returns(equity, RESAMPLE_YEARLY)


def rolling_returns(equity: pd.Series, window: int) -> pd.Series:
    """Rolling total return over a trailing ``window`` of observations."""
    equity = clean_series(equity)
    if len(equity) <= window:
        return pd.Series(dtype="float64")
    return (equity / equity.shift(window) - 1.0).dropna()


def rolling_cagr(equity: pd.Series, window: int) -> pd.Series:
    """Rolling annualised return over a trailing ``window`` of observations."""
    equity = clean_series(equity)
    if len(equity) <= window:
        return pd.Series(dtype="float64")
    ppy = periods_per_year(equity.index)
    ratio = equity / equity.shift(window)
    out = ratio ** (ppy / window) - 1.0
    return out.dropna()


def monthly_returns_table(equity: pd.Series) -> pd.DataFrame:
    """Pivot monthly returns into a Year x Month matrix with a Total column.

    Returns:
        DataFrame indexed by year, columns ``Jan``..``Dec`` and ``Total``
        (fractional returns; NaN where a month has no data).
    """
    monthly = monthly_returns(equity)
    if monthly.empty:
        return pd.DataFrame()
    frame = monthly.to_frame("ret")
    index = pd.DatetimeIndex(frame.index)
    frame["year"] = index.year
    frame["month"] = index.month
    pivot = frame.pivot_table(index="year", columns="month", values="ret")
    month_names = [
        "Jan",
        "Feb",
        "Mar",
        "Apr",
        "May",
        "Jun",
        "Jul",
        "Aug",
        "Sep",
        "Oct",
        "Nov",
        "Dec",
    ]
    pivot = pivot.reindex(columns=range(1, 13))
    pivot.columns = month_names
    # Compound each year's monthly returns into an annual total.
    annual = frame.groupby("year")["ret"].apply(lambda r: _compound(r) - 1.0)
    pivot["Total"] = annual
    return pivot


def value_at_period_ends(equity: pd.Series, rule: str) -> pd.Series:
    """Portfolio value sampled at the end of each period (for equity views)."""
    equity = clean_series(equity)
    if equity.empty:
        return pd.Series(dtype="float64")
    return equity.resample(rule).last().dropna()


def cumulative_returns(equity: pd.Series) -> pd.Series:
    """Cumulative return curve (fraction) rebased to 0 at the first point."""
    equity = clean_series(equity)
    if equity.empty:
        return pd.Series(dtype="float64")
    return equity / float(equity.iloc[0]) - 1.0


def return_distribution(returns: pd.Series, bins: int = 40) -> dict[str, list[float]]:
    """Histogram of returns for the frontend return-distribution chart.

    Returns:
        Dict with ``counts`` and bin ``edges`` (length ``bins`` and
        ``bins + 1`` respectively).
    """
    returns = clean_series(returns)
    if returns.empty:
        return {"counts": [], "edges": []}
    counts, edges = np.histogram(returns.to_numpy(), bins=bins)
    return {"counts": counts.astype(int).tolist(), "edges": edges.tolist()}
