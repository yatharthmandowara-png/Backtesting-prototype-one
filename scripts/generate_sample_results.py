"""Generate a deterministic SAMPLE backtest result set for the dashboard.

There is no live backtest engine yet (see the roadmap in ``01_CLAUDE.md``), so
this script synthesises a realistic-but-fake dataset:

1. A small portfolio of synthetic daily OHLC price paths (geometric Brownian
   motion, fixed seed per symbol).
2. A long/short EMA(10/30) crossover strategy that is always in the market on
   each symbol, with slippage, fees and per-trade MAE/MFE/R-multiple.
3. An equal-weight buy-and-hold benchmark over the same instruments.

The aggregated equity curve and trade log are passed through the real
``analytics`` package, and the outputs are written to
``results/demo-ema-crossover/`` and ``frontend/data/dashboard.json``.

**Every number produced here is synthetic sample data â€” not a real backtest.**
The dashboard labels it as such.

Run:
    python scripts/generate_sample_results.py
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

# Make the project importable when run as a script.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from analytics import build_report, export_files, to_dashboard_dict  # noqa: E402

# --- Simulation parameters ---------------------------------------------------

SEED = 20260720
INITIAL_CAPITAL = 1_000_000.0
START_DATE = "2021-01-01"
N_DAYS = 1024  # ~4 years of trading days
FAST_EMA = 10
SLOW_EMA = 30
ATR_PERIOD = 14
STOP_ATR_MULT = 2.5  # notional risk unit used for R-multiple only
SLIPPAGE_PCT = 0.0002  # 2 bps per fill
FEE_PCT = 0.0003  # 3 bps per side (brokerage + charges, simplified)
STRATEGY = "EMA 10/30 Long/Short"
SLUG = "demo-ema-crossover"
DATA_NOTE = (
    "SAMPLE DATA â€” synthetic price paths and simulated trades. "
    "No live backtest engine is connected yet."
)

# Synthetic instrument universe: (label, base price, annual drift, annual vol).
UNIVERSE = [
    ("NIFTY-IDX", 18000.0, 0.13, 0.18),
    ("BANKNIFTY", 42000.0, 0.14, 0.24),
    ("RELIANCE", 2400.0, 0.11, 0.26),
    ("TCS", 3500.0, 0.09, 0.22),
    ("HDFCBANK", 1600.0, 0.08, 0.25),
    ("INFY", 1500.0, 0.10, 0.28),
    ("ICICIBANK", 950.0, 0.15, 0.27),
    ("SBIN", 550.0, 0.16, 0.32),
]
DISPLAY_SYMBOL = "NIFTY-IDX"  # instrument shown on the candlestick chart


@dataclass
class OpenPosition:
    """Mutable state for a single open position during simulation."""

    entry_idx: int
    entry_price: float
    qty: int
    direction: int  # +1 long, -1 short
    risk_per_share: float
    max_price: float
    min_price: float = field(default=np.inf)


MOMENTUM_PERSISTENCE = 0.90  # AR(1) coefficient of the latent trend component


def _price_path(rng: np.random.Generator, base: float, mu: float, sigma: float) -> pd.DataFrame:
    """Synthesize a daily OHLCV frame with persistent (trending) returns.

    Returns are drift + an AR(1) "momentum" component + iid noise, so the
    series forms exploitable trends (giving a trend-following strategy a
    realistic edge) rather than a pure random walk. Total daily volatility is
    kept close to ``sigma`` annualised.
    """
    dt = 1.0 / 252.0
    target_daily = sigma * np.sqrt(dt)
    # AR(1) momentum: stationary std ~= innovation / sqrt(1 - phi^2).
    # Kept deliberately small (~8% of return variance) so the trend edge is
    # realistic rather than explosive.
    innovation_sd = target_daily * 0.115
    resid_sd = target_daily * 0.92
    momentum = np.empty(N_DAYS)
    momentum[0] = 0.0
    innovations = rng.normal(0, innovation_sd, size=N_DAYS)
    for t in range(1, N_DAYS):
        momentum[t] = MOMENTUM_PERSISTENCE * momentum[t - 1] + innovations[t]
    resid = rng.normal(0, resid_sd, size=N_DAYS)
    drift = (mu - 0.5 * sigma**2) * dt
    log_returns = drift + momentum + resid
    close = base * np.exp(np.cumsum(log_returns))
    intraday = np.abs(rng.normal(0, sigma * np.sqrt(dt) * 0.9, size=N_DAYS))
    open_ = close * (1 + rng.normal(0, 0.001, size=N_DAYS))
    high = np.maximum(open_, close) * (1 + intraday)
    low = np.minimum(open_, close) * (1 - intraday)
    volume = rng.integers(80_000, 400_000, size=N_DAYS)
    index = pd.bdate_range(start=START_DATE, periods=N_DAYS, name="date")
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=index,
    )


def _indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Attach EMA fast/slow and a Wilder-style ATR to the price frame."""
    out = df.copy()
    out["ema_fast"] = out["close"].ewm(span=FAST_EMA, adjust=False).mean()
    out["ema_slow"] = out["close"].ewm(span=SLOW_EMA, adjust=False).mean()
    prev_close = out["close"].shift(1)
    tr = pd.concat(
        [
            out["high"] - out["low"],
            (out["high"] - prev_close).abs(),
            (out["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    out["atr"] = tr.ewm(alpha=1.0 / ATR_PERIOD, adjust=False).mean()
    return out


def _simulate_symbol(
    df: pd.DataFrame,
    symbol: str,
    sub_capital: float,
    start_id: int,
) -> tuple[pd.Series, list[dict[str, Any]], list[dict[str, Any]]]:
    """Run an always-in-market long/short EMA crossover on one instrument.

    Args:
        df: Price frame with EMA/ATR columns already attached.
        symbol: Instrument label recorded on each trade.
        sub_capital: Capital allocated to this instrument.
        start_id: First trade id to assign (ids are globally unique).

    Returns:
        (equity_series, trades, signal_markers) for this instrument.
    """
    cash = sub_capital
    position: OpenPosition | None = None
    equity_values: list[float] = []
    trades: list[dict[str, Any]] = []
    signals: list[dict[str, Any]] = []
    trade_id = start_id

    close = df["close"].to_numpy()
    high = df["high"].to_numpy()
    low = df["low"].to_numpy()
    ema_f = df["ema_fast"].to_numpy()
    ema_s = df["ema_slow"].to_numpy()
    atr = df["atr"].to_numpy()
    dates = pd.DatetimeIndex(df.index)
    warmup = SLOW_EMA + 1

    for i in range(len(df)):
        if position is not None:
            position.max_price = max(position.max_price, high[i])
            position.min_price = min(position.min_price, low[i])

        desired = 0
        if i >= warmup:
            desired = 1 if ema_f[i] > ema_s[i] else -1

        current = position.direction if position is not None else 0
        flip = desired != 0 and desired != current and i < len(df) - 1
        final_bar = i == len(df) - 1

        if position is not None and (flip or final_bar):
            trade_id += 1
            cash += _position_pnl(position, close[i])
            trades.append(_trade_record(trade_id, symbol, position, close[i], i, dates))
            signals.append(
                {
                    "i": i,
                    "date": dates[i].strftime("%Y-%m-%d"),
                    "type": "exit",
                    "price": round(float(close[i]), 2),
                }
            )
            position = None

        if position is None and desired != 0 and not final_bar:
            entry_price = close[i] * (1 + SLIPPAGE_PCT * desired)
            qty = int(cash // entry_price)
            if qty > 0:
                position = OpenPosition(
                    entry_idx=i,
                    entry_price=entry_price,
                    qty=qty,
                    direction=desired,
                    risk_per_share=max(STOP_ATR_MULT * atr[i], entry_price * 0.01),
                    max_price=high[i],
                    min_price=low[i],
                )
                signals.append(
                    {
                        "i": i,
                        "date": dates[i].strftime("%Y-%m-%d"),
                        "type": "entry_long" if desired > 0 else "entry_short",
                        "price": round(float(entry_price), 2),
                    }
                )

        unrealised = (
            position.qty * (close[i] - position.entry_price) * position.direction
            if position is not None
            else 0.0
        )
        equity_values.append(cash + unrealised)

    equity = pd.Series(equity_values, index=dates, name=symbol)
    return equity, trades, signals


def _position_pnl(pos: OpenPosition, exit_price_raw: float) -> float:
    """Realised cash PnL of closing ``pos`` at ``exit_price_raw`` (net of costs)."""
    exit_price = exit_price_raw * (1 - SLIPPAGE_PCT * pos.direction)
    gross = pos.qty * (exit_price - pos.entry_price) * pos.direction
    fees = (pos.qty * pos.entry_price + pos.qty * exit_price) * FEE_PCT
    return gross - fees


def _trade_record(
    trade_id: int,
    symbol: str,
    pos: OpenPosition,
    exit_price_raw: float,
    exit_idx: int,
    dates: pd.DatetimeIndex,
) -> dict[str, Any]:
    """Build a fully-populated closed-trade record."""
    exit_price = exit_price_raw * (1 - SLIPPAGE_PCT * pos.direction)
    turnover_in = pos.qty * pos.entry_price
    turnover_out = pos.qty * exit_price
    fees = (turnover_in + turnover_out) * FEE_PCT
    slippage_cost = (turnover_in + turnover_out) * SLIPPAGE_PCT
    gross_pnl = pos.qty * (exit_price - pos.entry_price) * pos.direction
    net_pnl = gross_pnl - fees

    entry_dt = dates[pos.entry_idx]
    exit_dt = dates[exit_idx]
    holding_days = max((exit_dt - entry_dt).days, 1)
    risk_amount = pos.qty * pos.risk_per_share
    # Favourable / adverse excursion relative to entry, signed by direction.
    best = pos.max_price if pos.direction > 0 else pos.min_price
    worst = pos.min_price if pos.direction > 0 else pos.max_price
    mfe = pos.qty * (best - pos.entry_price) * pos.direction
    mae = pos.qty * (worst - pos.entry_price) * pos.direction

    return {
        "trade_id": trade_id,
        "symbol": symbol,
        "strategy": STRATEGY,
        "direction": "LONG" if pos.direction > 0 else "SHORT",
        "entry_time": entry_dt,
        "exit_time": exit_dt,
        "entry_price": round(pos.entry_price, 2),
        "exit_price": round(exit_price, 2),
        "quantity": pos.qty,
        "position_size": round(turnover_in, 2),
        "gross_pnl": round(gross_pnl, 2),
        "net_pnl": round(net_pnl, 2),
        "fees": round(fees, 2),
        "slippage": round(slippage_cost, 2),
        "holding_days": holding_days,
        "return_pct": round(net_pnl / turnover_in if turnover_in else 0.0, 6),
        "r_multiple": round(net_pnl / risk_amount if risk_amount else 0.0, 4),
        "mae": round(mae, 2),
        "mfe": round(mfe, 2),
        "exit_reason": "Signal Flip",
    }


def _candles_payload(df: pd.DataFrame, signals: list[dict[str, Any]]) -> dict[str, Any]:
    """Chart-ready OHLC + indicator overlays + entry/exit markers."""
    return {
        "symbol": DISPLAY_SYMBOL,
        "t": [d.strftime("%Y-%m-%d") for d in df.index],
        "o": [round(float(v), 2) for v in df["open"]],
        "h": [round(float(v), 2) for v in df["high"]],
        "l": [round(float(v), 2) for v in df["low"]],
        "c": [round(float(v), 2) for v in df["close"]],
        "ema_fast": [round(float(v), 2) for v in df["ema_fast"]],
        "ema_slow": [round(float(v), 2) for v in df["ema_slow"]],
        "signals": signals,
    }


def main() -> None:
    """Generate the sample dataset and write all artifacts."""
    rng = np.random.default_rng(SEED)
    sub_capital = INITIAL_CAPITAL / len(UNIVERSE)

    per_symbol_equity: list[pd.Series] = []
    per_symbol_bh: list[pd.Series] = []
    all_trades: list[dict[str, Any]] = []
    display_df: pd.DataFrame | None = None
    display_signals: list[dict[str, Any]] = []
    next_id = 0

    for label, base, mu, sigma in UNIVERSE:
        prices = _indicators(_price_path(rng, base, mu, sigma))
        equity, trades, signals = _simulate_symbol(prices, label, sub_capital, next_id)
        next_id += len(trades)
        per_symbol_equity.append(equity)
        per_symbol_bh.append(sub_capital * prices["close"] / prices["close"].iloc[0])
        all_trades.extend(trades)
        if label == DISPLAY_SYMBOL:
            display_df = prices
            display_signals = signals

    portfolio_equity = pd.concat(per_symbol_equity, axis=1).sum(axis=1)
    portfolio_equity.name = "equity"
    benchmark = pd.concat(per_symbol_bh, axis=1).sum(axis=1)
    benchmark.name = "benchmark"

    trades_df = pd.DataFrame(all_trades).sort_values("exit_time").reset_index(drop=True)
    trades_df["trade_id"] = range(1, len(trades_df) + 1)

    report = build_report(
        portfolio_equity,
        trades_df,
        benchmark=benchmark,
        initial_capital=INITIAL_CAPITAL,
        strategy_name=STRATEGY,
        symbol=f"{len(UNIVERSE)}-instrument synthetic portfolio",
        bars_processed=N_DAYS * len(UNIVERSE),
        data_note=DATA_NOTE,
    )

    results_dir = ROOT / "results" / SLUG
    written = export_files(report, results_dir)

    payload = to_dashboard_dict(report)
    if display_df is not None:
        payload["candles"] = _candles_payload(display_df, display_signals)
    payload["is_sample"] = True
    payload["series"]["portfolio_value"] = payload["series"]["equity"]

    frontend_data = ROOT / "frontend" / "data"
    frontend_data.mkdir(parents=True, exist_ok=True)
    (frontend_data / "dashboard.json").write_text(
        json.dumps(payload, separators=(",", ":")), encoding="utf-8"
    )

    s = payload["summary"]
    print("Sample results generated:")
    print(f"  Strategy      : {STRATEGY}")
    print(f"  Universe      : {len(UNIVERSE)} synthetic instruments")
    print(f"  Period        : {report.meta['start_date']} -> {report.meta['end_date']}")
    print(f"  Trades        : {int(s['total_trades'])}")
    print(f"  Net profit    : Rs {s['net_profit']:,.0f} ({s['net_profit_pct']*100:.2f}%)")
    print(f"  CAGR          : {s['cagr']*100:.2f}%")
    print(f"  Sharpe        : {payload['risk_adjusted']['sharpe_ratio']:.2f}")
    print(f"  Max drawdown  : {s['max_drawdown']*100:.2f}%")
    print(f"  Win rate      : {s['win_rate']*100:.1f}%")
    print(f"  Overall score : {payload['scorecard']['overall']}/100")
    print("\nArtifacts:")
    for name, path in written.items():
        print(f"  {name:14s}: {path.relative_to(ROOT)}")
    print(f"  {'dashboard':14s}: {(frontend_data / 'dashboard.json').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
