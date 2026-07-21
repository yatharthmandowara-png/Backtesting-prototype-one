"""Drawdown and underwater analysis.

Given an equity series these functions produce the underwater curve, the
maximum/average drawdown, and a table of discrete drawdown episodes with their
depth, duration and recovery time.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ._common import clean_series, safe_divide


def drawdown_series(equity: pd.Series) -> pd.Series:
    """Fractional drawdown from the running peak at each timestamp (<= 0)."""
    equity = clean_series(equity)
    if equity.empty:
        return pd.Series(dtype="float64")
    running_peak = equity.cummax()
    return equity / running_peak - 1.0


def max_drawdown(equity: pd.Series) -> float:
    """Maximum peak-to-trough drawdown as a negative fraction."""
    dd = drawdown_series(equity)
    return float(dd.min()) if not dd.empty else 0.0


def max_drawdown_value(equity: pd.Series) -> float:
    """Maximum peak-to-trough drawdown in absolute currency terms (<= 0)."""
    equity = clean_series(equity)
    if equity.empty:
        return 0.0
    running_peak = equity.cummax()
    return float((equity - running_peak).min())


def average_drawdown(equity: pd.Series) -> float:
    """Mean depth of all drawdown episodes (negative fraction)."""
    table = drawdown_table(equity)
    if table.empty:
        return 0.0
    return float(table["depth"].mean())


def ulcer_index(equity: pd.Series) -> float:
    """Ulcer Index: RMS of the drawdown percentage series.

    A downside-only volatility measure; lower is better.
    """
    dd = drawdown_series(equity) * 100.0
    if dd.empty:
        return 0.0
    return float(np.sqrt(np.mean(np.square(dd.to_numpy()))))


def drawdown_table(equity: pd.Series) -> pd.DataFrame:
    """Enumerate discrete drawdown episodes.

    An episode starts when equity falls below its prior peak and ends when a
    new peak is reached (or at the series end, if still underwater).

    Returns:
        DataFrame with columns: ``start``, ``valley``, ``end``, ``depth``
        (negative fraction), ``length_days``, ``recovery_days`` and
        ``recovered`` (bool).
    """
    equity = clean_series(equity)
    if len(equity) < 2:
        return pd.DataFrame(
            columns=["start", "valley", "end", "depth", "length_days", "recovery_days", "recovered"]
        )

    running_peak = equity.cummax()
    underwater = equity < running_peak

    episodes: list[dict[str, object]] = []
    in_dd = False
    start_idx = valley_idx = 0
    valley_val = np.inf
    peak_val = equity.iloc[0]

    values = equity.to_numpy()
    peaks = running_peak.to_numpy()
    index = pd.DatetimeIndex(equity.index)

    for i in range(len(equity)):
        if underwater.iloc[i] and not in_dd:
            in_dd = True
            start_idx = i - 1 if i > 0 else i
            peak_val = peaks[i]
            valley_val = values[i]
            valley_idx = i
        elif in_dd:
            if values[i] < valley_val:
                valley_val = values[i]
                valley_idx = i
            if values[i] >= peak_val:  # recovered to prior peak
                episodes.append(
                    _make_episode(
                        index, start_idx, valley_idx, i, peak_val, valley_val, recovered=True
                    )
                )
                in_dd = False

    if in_dd:  # still underwater at the end of the series
        end_idx = len(equity) - 1
        episodes.append(
            _make_episode(
                index, start_idx, valley_idx, end_idx, peak_val, valley_val, recovered=False
            )
        )

    return pd.DataFrame(episodes)


def _make_episode(
    index: pd.DatetimeIndex,
    start_idx: int,
    valley_idx: int,
    end_idx: int,
    peak_val: float,
    valley_val: float,
    *,
    recovered: bool,
) -> dict[str, object]:
    """Build one drawdown-episode record (internal helper)."""
    start, valley, end = index[start_idx], index[valley_idx], index[end_idx]
    return {
        "start": start,
        "valley": valley,
        "end": end,
        "depth": safe_divide(valley_val - peak_val, peak_val),
        "length_days": (end - start).days,
        "recovery_days": (end - valley).days if recovered else np.nan,
        "recovered": recovered,
    }


def drawdown_summary(equity: pd.Series) -> dict[str, float]:
    """Aggregate drawdown statistics used by the risk dashboard.

    Returns:
        Dict with max/average drawdown, current drawdown, longest drawdown and
        recovery durations (days) and average recovery time.
    """
    table = drawdown_table(equity)
    dd = drawdown_series(equity)
    current = float(dd.iloc[-1]) if not dd.empty else 0.0

    if table.empty:
        return {
            "max_drawdown": float(dd.min()) if not dd.empty else 0.0,
            "average_drawdown": 0.0,
            "current_drawdown": current,
            "longest_drawdown_days": 0.0,
            "longest_recovery_days": 0.0,
            "average_recovery_days": 0.0,
            "drawdown_count": 0.0,
        }

    recovered = table[table["recovered"]]
    return {
        "max_drawdown": float(table["depth"].min()),
        "average_drawdown": float(table["depth"].mean()),
        "current_drawdown": current,
        "longest_drawdown_days": float(table["length_days"].max()),
        "longest_recovery_days": (
            float(recovered["recovery_days"].max()) if not recovered.empty else 0.0
        ),
        "average_recovery_days": (
            float(recovered["recovery_days"].mean()) if not recovered.empty else 0.0
        ),
        "drawdown_count": float(len(table)),
    }
