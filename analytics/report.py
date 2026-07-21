"""Assemble a full performance report and a frontend-ready dashboard payload.

This module is the analytics facade: given an equity series, a closed-trades
table and an optional benchmark, :func:`build_report` computes every metric
group defined in ``backtest.md`` and :func:`to_dashboard_dict` serialises the
report plus chart-ready time series into a single JSON-safe dict the static
dashboard consumes.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd

from . import ratios, returns, trade_stats
from ._common import (
    DEFAULT_RISK_FREE_RATE,
    clean_series,
    safe_divide,
)
from .drawdown import drawdown_series, drawdown_summary, drawdown_table, ulcer_index

_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
_WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
_ROLLING_WINDOW = 63  # ~one trading quarter, used for rolling risk metrics


@dataclass
class PerformanceReport:
    """Container for every computed metric group and the source series.

    Attributes:
        meta: Run metadata (name, dates, capital, data-source note).
        summary: Top-line KPI dashboard values.
        profitability: Profit/loss aggregates.
        risk: Drawdown / volatility / tail-risk metrics.
        risk_adjusted: Sharpe/Sortino/Calmar and benchmark-relative ratios.
        trade_stats: Trade-level statistics.
        scorecard: Qualitative 0-100 ratings and highlights.
        equity: Source equity series (strategy).
        benchmark: Optional benchmark equity series.
        trades: Source closed-trades table.
    """

    meta: dict[str, Any]
    summary: dict[str, float]
    profitability: dict[str, float]
    risk: dict[str, float]
    risk_adjusted: dict[str, float]
    trade_stats: dict[str, float]
    scorecard: dict[str, Any]
    equity: pd.Series
    benchmark: pd.Series | None
    trades: pd.DataFrame = field(repr=False)


def _time_in_market(equity: pd.Series, trades: pd.DataFrame) -> float:
    """Fraction of the backtest span with at least one open position."""
    if trades.empty or "entry_time" not in trades or "exit_time" not in trades:
        return 0.0
    days = pd.Series(0, index=pd.to_datetime(equity.index).normalize().unique())
    for _, tr in trades.iterrows():
        start = pd.Timestamp(tr["entry_time"]).normalize()
        end = pd.Timestamp(tr["exit_time"]).normalize()
        mask = (days.index >= start) & (days.index <= end)
        days.loc[mask] = 1
    return safe_divide(int(days.sum()), len(days))


def build_report(
    equity: pd.Series,
    trades: pd.DataFrame,
    *,
    benchmark: pd.Series | None = None,
    initial_capital: float,
    strategy_name: str = "Strategy",
    symbol: str = "—",
    risk_free_rate: float = DEFAULT_RISK_FREE_RATE,
    bars_processed: int | None = None,
    data_note: str = "",
) -> PerformanceReport:
    """Compute the full performance report from raw backtest outputs.

    Args:
        equity: Portfolio value indexed by a DatetimeIndex.
        trades: Closed-trades table (see :mod:`analytics.trade_stats`).
        benchmark: Optional benchmark value series (same units as equity).
        initial_capital: Starting capital in currency units.
        strategy_name: Human-readable strategy label.
        symbol: Traded instrument label.
        risk_free_rate: Annual risk-free rate as a fraction.
        bars_processed: Number of price bars the engine processed.
        data_note: Free-text provenance note (e.g. sample-data disclaimer).

    Returns:
        A fully populated :class:`PerformanceReport`.
    """
    equity = clean_series(equity)
    daily_ret = returns.daily_returns(equity)
    bench_ret = returns.daily_returns(benchmark) if benchmark is not None else None

    trading_days = int(len(equity))
    span_days = max((equity.index[-1] - equity.index[0]).days, 1)
    months = span_days / 30.44
    final_value = float(equity.iloc[-1])
    net_profit = final_value - initial_capital
    tim = _time_in_market(equity, trades)

    dd_summary = drawdown_summary(equity)

    summary = {
        "initial_capital": float(initial_capital),
        "final_value": final_value,
        "net_profit": net_profit,
        "net_profit_pct": safe_divide(net_profit, initial_capital),
        "total_return": returns.total_return(equity),
        "cagr": returns.cagr(equity),
        "annualized_return": returns.annualized_return(daily_ret),
        "trading_days": float(trading_days),
        "bars_processed": float(bars_processed or trading_days),
        "total_trades": float(len(trades)),
        "avg_trades_per_day": safe_divide(len(trades), trading_days),
        "avg_trades_per_month": safe_divide(len(trades), months),
        "exposure": tim,
        "time_in_market": tim,
        "max_drawdown": dd_summary["max_drawdown"],
        "win_rate": trade_stats.basic_counts(trades)["win_rate"],
    }

    prof = trade_stats.profitability(trades)
    prof["recovery_factor"] = safe_divide(
        prof["net_profit"], abs(dd_summary["max_drawdown"] * initial_capital)
    )
    prof["avg_return_per_trade"] = (
        float(trades["return_pct"].astype("float64").mean())
        if "return_pct" in trades and not trades.empty
        else 0.0
    )
    prof["median_return_per_trade"] = (
        float(trades["return_pct"].astype("float64").median())
        if "return_pct" in trades and not trades.empty
        else 0.0
    )
    prof["geometric_mean_return"] = returns.geometric_mean_return(daily_ret)
    prof["arithmetic_mean_return"] = returns.arithmetic_mean_return(daily_ret)

    risk = {
        "max_drawdown": dd_summary["max_drawdown"],
        "max_drawdown_value": dd_summary["max_drawdown"] * initial_capital,
        "average_drawdown": dd_summary["average_drawdown"],
        "longest_drawdown_days": dd_summary["longest_drawdown_days"],
        "longest_recovery_days": dd_summary["longest_recovery_days"],
        "average_recovery_days": dd_summary["average_recovery_days"],
        "ulcer_index": ulcer_index(equity),
        "volatility": ratios.volatility(daily_ret, annualize=False),
        "annualized_volatility": ratios.volatility(daily_ret),
        "downside_volatility": ratios.downside_volatility(daily_ret),
        "value_at_risk_95": ratios.value_at_risk(daily_ret, confidence=0.95),
        "cvar_95": ratios.conditional_value_at_risk(daily_ret, confidence=0.95),
        "tail_ratio": ratios.tail_ratio(daily_ret),
    }

    risk_adjusted = {
        "sharpe_ratio": ratios.sharpe_ratio(daily_ret, risk_free_rate=risk_free_rate),
        "sortino_ratio": ratios.sortino_ratio(daily_ret, risk_free_rate=risk_free_rate),
        "calmar_ratio": ratios.calmar_ratio(equity),
        "sterling_ratio": ratios.sterling_ratio(equity),
        "mar_ratio": ratios.mar_ratio(equity),
        "omega_ratio": ratios.omega_ratio(daily_ret),
        "kappa_ratio": ratios.kappa_ratio(daily_ret),
    }
    if benchmark is not None and bench_ret is not None:
        risk_adjusted.update(
            {
                "information_ratio": ratios.information_ratio(daily_ret, bench_ret),
                "treynor_ratio": ratios.treynor_ratio(
                    daily_ret, bench_ret, risk_free_rate=risk_free_rate
                ),
                "jensens_alpha": ratios.alpha(daily_ret, bench_ret, risk_free_rate=risk_free_rate),
                "beta": ratios.beta(daily_ret, bench_ret),
            }
        )
        summary["benchmark_return"] = returns.total_return(benchmark)
        summary["alpha"] = risk_adjusted["jensens_alpha"]
        summary["beta"] = risk_adjusted["beta"]

    tstats = trade_stats.compute_all(trades)

    meta = {
        "strategy_name": strategy_name,
        "symbol": symbol,
        "start_date": equity.index[0].strftime("%Y-%m-%d"),
        "end_date": equity.index[-1].strftime("%Y-%m-%d"),
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "risk_free_rate": risk_free_rate,
        "data_note": data_note,
    }

    report = PerformanceReport(
        meta=meta,
        summary=summary,
        profitability=prof,
        risk=risk,
        risk_adjusted=risk_adjusted,
        trade_stats=tstats,
        scorecard={},
        equity=equity,
        benchmark=clean_series(benchmark) if benchmark is not None else None,
        trades=trades,
    )
    report.scorecard = _build_scorecard(report)
    return report


def _rating(value: float, thresholds: tuple[float, float, float, float]) -> float:
    """Map a metric to a 0-100 score via four ascending thresholds."""
    t0, t1, t2, t3 = thresholds
    if value <= t0:
        return max(0.0, 20.0 * safe_divide(value, t0)) if t0 > 0 else 0.0
    if value >= t3:
        return 100.0
    # Piecewise-linear interpolation across the three upper bands.
    for lo, hi, base in ((t0, t1, 20.0), (t1, t2, 50.0), (t2, t3, 80.0)):
        if value < hi:
            return base + 30.0 * (value - lo) / (hi - lo)
    return 100.0


def _build_scorecard(report: PerformanceReport) -> dict[str, Any]:
    """Derive 0-100 category ratings and strength/weakness highlights."""
    ra = report.risk_adjusted
    profitability_score = _rating(report.summary["cagr"], (0.0, 0.10, 0.20, 0.40))
    risk_score = _rating(1.0 + report.risk["max_drawdown"], (0.5, 0.7, 0.85, 0.95))  # 1-|MDD|
    consistency_score = _rating(ra["sharpe_ratio"], (0.0, 0.75, 1.5, 2.5))
    capital_score = _rating(report.summary["exposure"], (0.1, 0.3, 0.5, 0.8))
    quality_score = _rating(report.trade_stats.get("profit_factor", 0.0), (0.8, 1.2, 1.8, 3.0))
    robustness_score = _rating(
        report.trade_stats.get("system_quality_number", 0.0), (1.0, 2.0, 3.0, 5.0)
    )

    ratings = {
        "profitability": round(profitability_score),
        "risk": round(risk_score),
        "consistency": round(consistency_score),
        "capital_efficiency": round(capital_score),
        "trade_quality": round(quality_score),
        "robustness": round(robustness_score),
    }
    overall = round(float(np.mean(list(ratings.values()))))
    ordered = sorted(ratings.items(), key=lambda kv: kv[1], reverse=True)
    return {
        "overall": overall,
        "ratings": ratings,
        "strengths": [k for k, _ in ordered[:2]],
        "weaknesses": [k for k, _ in ordered[-2:]],
    }


# --- Serialisation -----------------------------------------------------------


def _series_payload(series: pd.Series) -> dict[str, list[Any]]:
    """ISO timestamps + values for a time series (JSON-safe)."""
    series = series.dropna()
    return {
        "t": [ts.strftime("%Y-%m-%d") for ts in series.index],
        "v": [round(float(v), 6) for v in series.to_numpy()],
    }


def _rolling(series: pd.Series, window: int, func: Callable[[pd.Series], float]) -> pd.Series:
    return ratios.rolling_metric(series, window, func)


def to_dashboard_dict(report: PerformanceReport) -> dict[str, Any]:
    """Serialise the report plus chart-ready series into one JSON-safe dict."""
    equity = report.equity
    daily_ret = returns.daily_returns(equity)
    window = min(_ROLLING_WINDOW, max(len(daily_ret) // 4, 5))

    # Monthly return matrix (Year x Month).
    m_table = returns.monthly_returns_table(equity)
    monthly_matrix = []
    if not m_table.empty:
        for year, row in m_table.iterrows():
            monthly_matrix.append(
                {
                    "year": int(cast(int, year)),
                    "months": [
                        None if pd.isna(row[m]) else round(float(row[m]), 6) for m in _MONTHS
                    ],
                    "total": None if pd.isna(row["Total"]) else round(float(row["Total"]), 6),
                }
            )

    # Annual returns bar.
    annual = returns.yearly_returns(equity)

    # Weekday profit distribution (from trades).
    weekday_profit = _weekday_profit(report.trades)
    month_profit = _month_profit(report.trades)

    series: dict[str, Any] = {
        "equity": _series_payload(equity),
        "cumulative_returns": _series_payload(returns.cumulative_returns(equity)),
        "drawdown": _series_payload(drawdown_series(equity)),
        "daily_returns": _series_payload(daily_ret),
        "monthly_returns": _series_payload(returns.monthly_returns(equity)),
        "annual_returns": {
            "years": [ts.year for ts in annual.index],
            "values": [round(float(v), 6) for v in annual.to_numpy()],
        },
        "return_hist": returns.return_distribution(daily_ret, bins=40),
        "rolling_sharpe": _series_payload(_rolling(daily_ret, window, ratios.sharpe_ratio)),
        "rolling_sortino": _series_payload(_rolling(daily_ret, window, ratios.sortino_ratio)),
        "rolling_vol": _series_payload(_rolling(daily_ret, window, lambda r: ratios.volatility(r))),
        "monthly_matrix": monthly_matrix,
        "weekday_profit": weekday_profit,
        "month_profit": month_profit,
    }
    if report.benchmark is not None:
        series["benchmark"] = _series_payload(report.benchmark)
        series["benchmark_cumulative"] = _series_payload(
            returns.cumulative_returns(report.benchmark)
        )

    # Drawdown episodes table.
    dd_tbl = drawdown_table(equity)
    dd_records = []
    if not dd_tbl.empty:
        for _, r in dd_tbl.sort_values("depth").head(10).iterrows():
            dd_records.append(
                {
                    "start": pd.Timestamp(r["start"]).strftime("%Y-%m-%d"),
                    "valley": pd.Timestamp(r["valley"]).strftime("%Y-%m-%d"),
                    "end": pd.Timestamp(r["end"]).strftime("%Y-%m-%d"),
                    "depth": round(float(r["depth"]), 6),
                    "length_days": int(r["length_days"]),
                    "recovery_days": (
                        None if pd.isna(r["recovery_days"]) else int(r["recovery_days"])
                    ),
                    "recovered": bool(r["recovered"]),
                }
            )

    return {
        "meta": report.meta,
        "summary": {k: _round(v) for k, v in report.summary.items()},
        "profitability": {k: _round(v) for k, v in report.profitability.items()},
        "risk": {k: _round(v) for k, v in report.risk.items()},
        "risk_adjusted": {k: _round(v) for k, v in report.risk_adjusted.items()},
        "trade_stats": {k: _round(v) for k, v in report.trade_stats.items()},
        "scorecard": report.scorecard,
        "series": series,
        "drawdown_episodes": dd_records,
        "trades": _trades_payload(report.trades),
    }


def _round(v: Any) -> Any:
    """Round floats for compact JSON; pass through everything else."""
    if isinstance(v, (int, float, np.floating)) and np.isfinite(v):
        return round(float(v), 6)
    return v


def _weekday_profit(trades: pd.DataFrame) -> dict[str, list[Any]]:
    if trades.empty or "exit_time" not in trades or "net_pnl" not in trades:
        return {"labels": _WEEKDAYS[:5], "values": [0] * 5}
    df = trades.copy()
    df["wd"] = pd.to_datetime(df["exit_time"]).dt.weekday
    grouped = df.groupby("wd")["net_pnl"].sum()
    return {
        "labels": _WEEKDAYS,
        "values": [round(float(grouped.get(i, 0.0)), 2) for i in range(7)],
    }


def _month_profit(trades: pd.DataFrame) -> dict[str, list[Any]]:
    if trades.empty or "exit_time" not in trades or "net_pnl" not in trades:
        return {"labels": _MONTHS, "values": [0] * 12}
    df = trades.copy()
    df["m"] = pd.to_datetime(df["exit_time"]).dt.month
    grouped = df.groupby("m")["net_pnl"].sum()
    return {
        "labels": _MONTHS,
        "values": [round(float(grouped.get(i, 0.0)), 2) for i in range(1, 13)],
    }


def _trades_payload(trades: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert the trades table to a list of JSON-safe records."""
    if trades.empty:
        return []
    df = trades.copy()
    for col in ("entry_time", "exit_time"):
        if col in df.columns:
            df[col] = pd.to_datetime(df[col]).dt.strftime("%Y-%m-%d %H:%M")
    records = df.to_dict(orient="records")
    cleaned: list[dict[str, Any]] = []
    for rec in records:
        cleaned.append(
            {
                str(k): _round(v) if isinstance(v, (int, float, np.floating)) else v
                for k, v in rec.items()
            }
        )
    return cleaned


def export_files(report: PerformanceReport, out_dir: Path) -> dict[str, Path]:
    """Write the standard result artifacts to ``out_dir``.

    Produces: ``metrics.json``, ``summary.json``, ``trades.csv``,
    ``equity_curve.csv``, ``monthly_returns.csv`` and ``report.md``.

    Returns:
        Mapping of artifact name to the path written.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = to_dashboard_dict(report)
    written: dict[str, Path] = {}

    metrics_path = out_dir / "metrics.json"
    metrics_path.write_text(
        json.dumps(
            {
                "meta": payload["meta"],
                "summary": payload["summary"],
                "profitability": payload["profitability"],
                "risk": payload["risk"],
                "risk_adjusted": payload["risk_adjusted"],
                "trade_stats": payload["trade_stats"],
                "scorecard": payload["scorecard"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    written["metrics"] = metrics_path

    summary_path = out_dir / "summary.json"
    summary_path.write_text(json.dumps(payload["summary"], indent=2), encoding="utf-8")
    written["summary"] = summary_path

    report.trades.to_csv(out_dir / "trades.csv", index=False)
    written["trades"] = out_dir / "trades.csv"

    equity_df = report.equity.rename("equity").to_frame()
    if report.benchmark is not None:
        equity_df["benchmark"] = report.benchmark
    equity_df.to_csv(out_dir / "equity_curve.csv")
    written["equity_curve"] = out_dir / "equity_curve.csv"

    m_table = returns.monthly_returns_table(report.equity)
    m_table.to_csv(out_dir / "monthly_returns.csv")
    written["monthly_returns"] = out_dir / "monthly_returns.csv"

    (out_dir / "report.md").write_text(_markdown_report(report), encoding="utf-8")
    written["report_md"] = out_dir / "report.md"
    return written


def _markdown_report(report: PerformanceReport) -> str:
    """Render a concise Markdown summary of the report."""
    s = report.summary
    lines = [
        f"# Backtest Report — {report.meta['strategy_name']}",
        "",
        f"*{report.meta['data_note']}*" if report.meta.get("data_note") else "",
        "",
        f"- Period: {report.meta['start_date']} → {report.meta['end_date']}",
        f"- Net Profit: ₹{s['net_profit']:,.0f} ({s['net_profit_pct']*100:.2f}%)",
        f"- CAGR: {s['cagr']*100:.2f}%",
        f"- Sharpe: {report.risk_adjusted['sharpe_ratio']:.2f}",
        f"- Max Drawdown: {s['max_drawdown']*100:.2f}%",
        f"- Win Rate: {s['win_rate']*100:.1f}%",
        f"- Total Trades: {int(s['total_trades'])}",
        f"- Overall Score: {report.scorecard['overall']}/100",
    ]
    return "\n".join(line for line in lines if line is not None)
