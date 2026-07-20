# Trading Backtest Prototype 01

A professional, modular Python framework for **backtesting** quantitative trading
strategies on historical market data.

> **Scope:** This repository is for **backtesting only**. It does not handle live
> trading, order execution, broker integration, or portfolio management — those
> will live in separate repositories.

---

## Status

**Milestone 1 — Project Setup:** in progress (Step 1.1 — scaffold complete).

See [`CLAUDE.md`](CLAUDE.md) for the full architecture, standards, and milestone plan.

---

## Target Markets

NSE Cash · NSE Futures · NSE Options · MCX Commodities · Forex (future) · Crypto (future)

---

## Architecture

A linear, single-responsibility pipeline:

```
Historical Data
      -> Data Loader
      -> Data Cleaner
      -> Indicator Engine
      -> Strategy / Signal Generator
      -> Risk Engine
      -> Trade Simulator
      -> Position Manager
      -> Performance Analyzer
      -> Report Generator
```

---

## Project Layout

```
Trading_Backtest_Prototype_01/
├── config/       # Settings loading, validation, paths
├── core/         # Shared constants, enums, domain primitives
├── utils/        # Logging, paths, timing, reusable helpers
├── indicators/   # Pure indicator calculations (no signal logic)
├── strategies/   # Self-contained trading logic (signals only)
├── engine/       # Risk engine, trade simulator, position manager
├── broker/       # Cost models: brokerage, taxes, charges, slippage
├── analytics/    # Performance metrics and statistics
├── reports/      # Report generation (CSV, Markdown, HTML, charts)
├── data/
│   ├── raw/      # Input market data (git-ignored)
│   └── processed/# Cleaned data (git-ignored)
├── tests/        # Unit and integration tests
├── notebooks/    # Research notebooks
├── logs/         # Runtime logs (git-ignored)
└── results/      # Backtest outputs & reports (git-ignored)
```

---

## Requirements

- Python 3.12+ recommended (project currently pins `>=3.11`).

## Setup

```bash
# Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux

# Install runtime dependencies
pip install -r requirements.txt

# For development (tests, linting, type checking)
pip install -r requirements-dev.txt
```

---

## Development

```bash
black .          # format
ruff check .     # lint
mypy .           # type-check
pytest           # test
```

---

## Design Principles

SOLID · DRY · KISS · composition over inheritance · high cohesion · low coupling.
Backtests are **deterministic** — the same inputs always produce the same results.
