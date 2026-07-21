"""Trade-level statistics computed from a closed-trades table.

The expected trade schema (one row per closed trade) mirrors the trade log in
``backtest.md``:

``trade_id, symbol, strategy, direction, entry_time, exit_time, entry_price,
exit_price, quantity, position_size, gross_pnl, net_pnl, fees, slippage,
holding_days, return_pct, r_multiple, mae, mfe, exit_reason``

Only ``net_pnl`` is strictly required; the richer statistics degrade
gracefully when optional columns are absent.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ._common import safe_divide


def _pnl(trades: pd.DataFrame) -> pd.Series:
    """Net PnL column as float64 (empty series if the table is empty)."""
    if trades.empty or "net_pnl" not in trades.columns:
        return pd.Series(dtype="float64")
    return trades["net_pnl"].astype("float64")


def basic_counts(trades: pd.DataFrame) -> dict[str, float]:
    """Win/loss/breakeven counts, win-rate and loss-rate."""
    pnl = _pnl(trades)
    total = int(len(pnl))
    wins = int((pnl > 0).sum())
    losses = int((pnl < 0).sum())
    breakeven = int((pnl == 0).sum())
    return {
        "total_trades": float(total),
        "winning_trades": float(wins),
        "losing_trades": float(losses),
        "breakeven_trades": float(breakeven),
        "win_rate": safe_divide(wins, total),
        "loss_rate": safe_divide(losses, total),
    }


def profitability(trades: pd.DataFrame) -> dict[str, float]:
    """Gross/net profit, averages, extremes, profit factor and expectancy."""
    pnl = _pnl(trades)
    if pnl.empty:
        return {
            k: 0.0
            for k in (
                "gross_profit",
                "gross_loss",
                "net_profit",
                "avg_profit_per_trade",
                "avg_win",
                "avg_loss",
                "largest_win",
                "largest_loss",
                "profit_factor",
                "payoff_ratio",
                "expectancy",
                "expectancy_ratio",
            )
        }

    wins = pnl[pnl > 0]
    losses = pnl[pnl < 0]
    gross_profit = float(wins.sum())
    gross_loss = float(losses.sum())  # negative
    avg_win = float(wins.mean()) if not wins.empty else 0.0
    avg_loss = float(losses.mean()) if not losses.empty else 0.0
    win_rate = safe_divide(len(wins), len(pnl))
    loss_rate = safe_divide(len(losses), len(pnl))
    expectancy = win_rate * avg_win + loss_rate * avg_loss
    return {
        "gross_profit": gross_profit,
        "gross_loss": gross_loss,
        "net_profit": float(pnl.sum()),
        "avg_profit_per_trade": float(pnl.mean()),
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "largest_win": float(pnl.max()),
        "largest_loss": float(pnl.min()),
        "profit_factor": safe_divide(gross_profit, abs(gross_loss)),
        "payoff_ratio": safe_divide(avg_win, abs(avg_loss)),
        "expectancy": expectancy,
        "expectancy_ratio": safe_divide(expectancy, abs(avg_loss)),
    }


def streaks(trades: pd.DataFrame) -> dict[str, float]:
    """Longest and average consecutive winning/losing streaks."""
    pnl = _pnl(trades)
    if pnl.empty:
        return {
            k: 0.0
            for k in (
                "longest_win_streak",
                "longest_loss_streak",
                "avg_win_streak",
                "avg_loss_streak",
            )
        }

    signs = np.sign(pnl.to_numpy())
    win_runs: list[int] = []
    loss_runs: list[int] = []
    run_len = 0
    run_sign = 0
    for s in signs:
        if s == run_sign and s != 0:
            run_len += 1
        else:
            _record_run(run_sign, run_len, win_runs, loss_runs)
            run_sign = s
            run_len = 1 if s != 0 else 0
    _record_run(run_sign, run_len, win_runs, loss_runs)

    return {
        "longest_win_streak": float(max(win_runs)) if win_runs else 0.0,
        "longest_loss_streak": float(max(loss_runs)) if loss_runs else 0.0,
        "avg_win_streak": float(np.mean(win_runs)) if win_runs else 0.0,
        "avg_loss_streak": float(np.mean(loss_runs)) if loss_runs else 0.0,
    }


def _record_run(sign: float, length: int, win_runs: list[int], loss_runs: list[int]) -> None:
    """Append a completed streak to the appropriate list (internal helper)."""
    if length <= 0:
        return
    if sign > 0:
        win_runs.append(length)
    elif sign < 0:
        loss_runs.append(length)


def system_quality_number(trades: pd.DataFrame) -> float:
    """Van Tharp's System Quality Number: sqrt(N) * mean(R) / std(R).

    Uses ``r_multiple`` when present, otherwise standardises net PnL.
    """
    if trades.empty:
        return 0.0
    if "r_multiple" in trades.columns and trades["r_multiple"].notna().any():
        r = trades["r_multiple"].astype("float64").dropna().to_numpy()
    else:
        r = _pnl(trades).to_numpy()
    if len(r) < 2:
        return 0.0
    std = float(np.std(r, ddof=1))
    return float(safe_divide(float(np.mean(r)), std) * np.sqrt(len(r)))


def holding_stats(trades: pd.DataFrame) -> dict[str, float]:
    """Average/median/longest/shortest holding period, split by outcome."""
    if trades.empty or "holding_days" not in trades.columns:
        return {
            k: 0.0
            for k in (
                "avg_holding_days",
                "median_holding_days",
                "longest_holding_days",
                "shortest_holding_days",
                "avg_holding_win",
                "avg_holding_loss",
            )
        }
    hold = trades["holding_days"].astype("float64")
    pnl = _pnl(trades)
    win_hold = hold[pnl > 0]
    loss_hold = hold[pnl < 0]
    return {
        "avg_holding_days": float(hold.mean()),
        "median_holding_days": float(hold.median()),
        "longest_holding_days": float(hold.max()),
        "shortest_holding_days": float(hold.min()),
        "avg_holding_win": float(win_hold.mean()) if not win_hold.empty else 0.0,
        "avg_holding_loss": float(loss_hold.mean()) if not loss_hold.empty else 0.0,
    }


def quality_stats(trades: pd.DataFrame) -> dict[str, float]:
    """R-multiple, MAE/MFE and edge-ratio trade-quality metrics."""
    out: dict[str, float] = {}
    if "r_multiple" in trades.columns and trades["r_multiple"].notna().any():
        r = trades["r_multiple"].astype("float64").dropna()
        out.update(
            {
                "avg_r_multiple": float(r.mean()),
                "max_r_multiple": float(r.max()),
                "min_r_multiple": float(r.min()),
            }
        )
    else:
        out.update({"avg_r_multiple": 0.0, "max_r_multiple": 0.0, "min_r_multiple": 0.0})

    for col, prefix in (("mae", "mae"), ("mfe", "mfe")):
        if col in trades.columns and trades[col].notna().any():
            vals = trades[col].astype("float64").dropna()
            out[f"avg_{prefix}"] = float(vals.mean())
            out[f"max_{prefix}"] = float(vals.max())
        else:
            out[f"avg_{prefix}"] = 0.0
            out[f"max_{prefix}"] = 0.0

    # Edge ratio ~ mean favourable excursion / mean adverse excursion.
    out["edge_ratio"] = safe_divide(out.get("avg_mfe", 0.0), abs(out.get("avg_mae", 0.0)))
    out["system_quality_number"] = system_quality_number(trades)
    return out


def position_stats(trades: pd.DataFrame) -> dict[str, float]:
    """Position-size / capital-utilisation aggregates."""
    if trades.empty or "position_size" not in trades.columns:
        return {
            k: 0.0
            for k in (
                "avg_position_size",
                "largest_position",
                "smallest_position",
            )
        }
    size = trades["position_size"].astype("float64").abs()
    return {
        "avg_position_size": float(size.mean()),
        "largest_position": float(size.max()),
        "smallest_position": float(size.min()),
    }


def compute_all(trades: pd.DataFrame) -> dict[str, float]:
    """Convenience: merge every trade-statistics group into one flat dict."""
    result: dict[str, float] = {}
    result.update(basic_counts(trades))
    result.update(profitability(trades))
    result.update(streaks(trades))
    result.update(holding_stats(trades))
    result.update(quality_stats(trades))
    result.update(position_stats(trades))
    return result
