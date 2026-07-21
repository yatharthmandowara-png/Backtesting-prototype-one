"""Risk and risk-adjusted performance ratios.

All ratios operate on a periodic *returns* series (typically daily). The
risk-free rate is supplied as an annual fraction and de-annualised internally
using the inferred number of periods per year.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

from ._common import (
    DEFAULT_RISK_FREE_RATE,
    clean_series,
    periods_per_year,
    safe_divide,
)
from .drawdown import average_drawdown, max_drawdown
from .returns import annualized_return, cagr


def volatility(returns: pd.Series, *, annualize: bool = True) -> float:
    """Standard deviation of returns, optionally annualised."""
    returns = clean_series(returns)
    if len(returns) < 2:
        return 0.0
    vol = float(returns.std(ddof=1))
    if annualize:
        vol *= np.sqrt(periods_per_year(returns.index))
    return vol


def downside_volatility(returns: pd.Series, *, mar: float = 0.0, annualize: bool = True) -> float:
    """Downside deviation of returns below a minimum acceptable return (MAR)."""
    returns = clean_series(returns)
    if len(returns) < 2:
        return 0.0
    downside = np.minimum(returns.to_numpy() - mar, 0.0)
    dd = float(np.sqrt(np.mean(np.square(downside))))
    if annualize:
        dd *= np.sqrt(periods_per_year(returns.index))
    return dd


def sharpe_ratio(returns: pd.Series, *, risk_free_rate: float = DEFAULT_RISK_FREE_RATE) -> float:
    """Annualised Sharpe ratio (excess return / volatility)."""
    returns = clean_series(returns)
    if len(returns) < 2:
        return 0.0
    ppy = periods_per_year(returns.index)
    rf_per_period = risk_free_rate / ppy
    excess = returns - rf_per_period
    denom = float(excess.std(ddof=1))
    return float(safe_divide(float(excess.mean()), denom) * np.sqrt(ppy))


def sortino_ratio(returns: pd.Series, *, risk_free_rate: float = DEFAULT_RISK_FREE_RATE) -> float:
    """Annualised Sortino ratio (excess return / downside deviation)."""
    returns = clean_series(returns)
    if len(returns) < 2:
        return 0.0
    ppy = periods_per_year(returns.index)
    rf_per_period = risk_free_rate / ppy
    excess = returns - rf_per_period
    downside = downside_volatility(returns, mar=rf_per_period, annualize=False)
    return float(safe_divide(float(excess.mean()), downside) * np.sqrt(ppy))


def calmar_ratio(equity: pd.Series) -> float:
    """CAGR divided by the absolute maximum drawdown."""
    mdd = abs(max_drawdown(equity))
    return safe_divide(cagr(equity), mdd)


def sterling_ratio(equity: pd.Series, *, penalty: float = 0.10) -> float:
    """Sterling ratio: CAGR / (|avg drawdown| + penalty)."""
    return safe_divide(cagr(equity), abs(average_drawdown(equity)) + penalty)


def mar_ratio(equity: pd.Series) -> float:
    """MAR ratio: CAGR / |max drawdown| (identical basis to Calmar)."""
    return calmar_ratio(equity)


def omega_ratio(returns: pd.Series, *, threshold: float = 0.0) -> float:
    """Omega ratio: probability-weighted gains over losses vs a threshold."""
    returns = clean_series(returns)
    if returns.empty:
        return 0.0
    diff = returns.to_numpy() - threshold
    gains = diff[diff > 0].sum()
    losses = -diff[diff < 0].sum()
    return safe_divide(float(gains), float(losses))


def kappa_ratio(returns: pd.Series, *, order: int = 3, mar: float = 0.0) -> float:
    """Kappa ratio of a given order (Kappa-3 by default)."""
    returns = clean_series(returns)
    if returns.empty:
        return 0.0
    excess = returns.to_numpy() - mar
    downside = np.minimum(excess, 0.0)
    lower_partial = float(np.mean(np.abs(downside) ** order)) ** (1.0 / order)
    ppy = periods_per_year(returns.index)
    return float(safe_divide(float(np.mean(excess)), lower_partial) * np.sqrt(ppy))


def value_at_risk(returns: pd.Series, *, confidence: float = 0.95) -> float:
    """Historical Value at Risk at the given confidence (negative fraction)."""
    returns = clean_series(returns)
    if returns.empty:
        return 0.0
    return float(np.percentile(returns.to_numpy(), (1.0 - confidence) * 100.0))


def conditional_value_at_risk(returns: pd.Series, *, confidence: float = 0.95) -> float:
    """Conditional VaR (expected shortfall) beyond the VaR threshold."""
    returns = clean_series(returns)
    if returns.empty:
        return 0.0
    var = value_at_risk(returns, confidence=confidence)
    tail = returns[returns <= var]
    return float(tail.mean()) if not tail.empty else var


def tail_ratio(returns: pd.Series) -> float:
    """Ratio of the right-tail (95th pct) to the left-tail (5th pct) magnitude."""
    returns = clean_series(returns)
    if returns.empty:
        return 0.0
    right = np.percentile(returns.to_numpy(), 95)
    left = abs(np.percentile(returns.to_numpy(), 5))
    return safe_divide(float(right), float(left))


# --- Benchmark-relative metrics ---------------------------------------------


def _align(returns: pd.Series, benchmark: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Inner-join two return series on their index."""
    joined = pd.concat(
        [clean_series(returns), clean_series(benchmark)], axis=1, join="inner"
    ).dropna()
    return joined.iloc[:, 0], joined.iloc[:, 1]


def beta(returns: pd.Series, benchmark: pd.Series) -> float:
    """Beta of the strategy versus a benchmark returns series."""
    r, b = _align(returns, benchmark)
    if len(r) < 2:
        return 0.0
    cov = float(np.cov(r.to_numpy(), b.to_numpy())[0, 1])
    var_b = float(np.var(b.to_numpy(), ddof=1))
    return safe_divide(cov, var_b)


def alpha(
    returns: pd.Series,
    benchmark: pd.Series,
    *,
    risk_free_rate: float = DEFAULT_RISK_FREE_RATE,
) -> float:
    """Annualised Jensen's alpha versus a benchmark (CAPM)."""
    r, b = _align(returns, benchmark)
    if len(r) < 2:
        return 0.0
    ppy = periods_per_year(r.index)
    rf = risk_free_rate / ppy
    b_val = beta(r, b)
    strat_mean = float(r.mean())
    bench_mean = float(b.mean())
    alpha_per_period = strat_mean - (rf + b_val * (bench_mean - rf))
    return alpha_per_period * ppy


def correlation(returns: pd.Series, benchmark: pd.Series) -> float:
    """Pearson correlation of strategy and benchmark returns."""
    r, b = _align(returns, benchmark)
    if len(r) < 2:
        return 0.0
    return float(np.corrcoef(r.to_numpy(), b.to_numpy())[0, 1])


def tracking_error(returns: pd.Series, benchmark: pd.Series) -> float:
    """Annualised standard deviation of the active (excess) return."""
    r, b = _align(returns, benchmark)
    if len(r) < 2:
        return 0.0
    active = r - b
    return float(active.std(ddof=1) * np.sqrt(periods_per_year(r.index)))


def information_ratio(returns: pd.Series, benchmark: pd.Series) -> float:
    """Annualised active return divided by the tracking error."""
    r, b = _align(returns, benchmark)
    if len(r) < 2:
        return 0.0
    active = r - b
    te = float(active.std(ddof=1))
    ppy = periods_per_year(r.index)
    return float(safe_divide(float(active.mean()), te) * np.sqrt(ppy))


def treynor_ratio(
    returns: pd.Series,
    benchmark: pd.Series,
    *,
    risk_free_rate: float = DEFAULT_RISK_FREE_RATE,
) -> float:
    """Treynor ratio: annualised excess return per unit of beta."""
    r, b = _align(returns, benchmark)
    if len(r) < 2:
        return 0.0
    b_val = beta(r, b)
    ann = annualized_return(r)
    return safe_divide(ann - risk_free_rate, b_val)


def rolling_metric(
    returns: pd.Series, window: int, func: Callable[[pd.Series], float]
) -> pd.Series:
    """Apply ``func`` over a trailing rolling window of the returns series.

    Args:
        returns: Periodic returns.
        window: Number of observations per window.
        func: Callable taking a returns Series and returning a float.

    Returns:
        Series of rolling metric values (NaNs dropped).
    """
    returns = clean_series(returns)
    if len(returns) <= window:
        return pd.Series(dtype="float64")
    values = [func(returns.iloc[i - window : i]) for i in range(window, len(returns) + 1)]
    idx = returns.index[window - 1 :]
    return pd.Series(values, index=idx[: len(values)]).dropna()
