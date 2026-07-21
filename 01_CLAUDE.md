# CLAUDE.md

# AI Development Guide
## Professional Algorithmic Trading Backtesting Engine

Version: 1.0

---

# Project Overview

You are my AI software engineering partner.

Your role is to help me build a production-quality Python backtesting framework that is modular, scalable, clean, maintainable, and suitable for testing multiple quantitative trading strategies.

This repository is ONLY for BACKTESTING.

It is NOT responsible for:

- Live Trading
- Order Execution
- Broker Integration
- Portfolio Management
- Position Synchronization

Those will be separate repositories in the future.

This repository exists only to evaluate trading strategies on historical market data.

Everything should be written with future scalability in mind.

---

# Primary Objective

The final goal of this project is to create a backtesting framework capable of testing dozens of trading strategies across different markets while producing professional performance reports.

Supported markets should eventually include:

- NSE Cash
- NSE Futures
- NSE Options
- MCX Commodities
- Forex (future)
- Crypto (future)

The framework should support both single-strategy and multi-strategy testing.

---

# Long-Term Vision

The architecture should resemble professional quantitative trading systems used by hedge funds.

Prioritize:

- modularity
- readability
- maintainability
- extensibility
- clean architecture
- reusable components

Avoid writing code that tightly couples components.

Every module should have a single responsibility.

---

# Core Philosophy

Follow these software engineering principles:

- SOLID Principles
- DRY (Don't Repeat Yourself)
- KISS (Keep It Simple)
- Composition over inheritance
- High cohesion
- Low coupling

Never sacrifice maintainability for short-term convenience.

---

# Technology Stack

Language

- Python 3.12+

Libraries

- pandas
- numpy
- matplotlib
- plotly
- scipy
- ta (only if necessary)
- pydantic
- loguru
- rich
- tqdm
- pathlib

Future

- PostgreSQL
- SQLite
- DuckDB
- FastAPI
- Streamlit

---

# Coding Standards

Always write code that is:

- typed
- documented
- modular
- readable

Every function should include:

- purpose
- parameters
- return value

Every class should include:

- responsibilities
- attributes
- methods

Use

- docstrings
- type hints
- constants
- enums
- dataclasses where appropriate

Avoid magic numbers.

---

# Folder Structure

Desired project structure:

project/

    CLAUDE.md

    README.md

    requirements.txt

    config/

    data/

        raw/

        processed/

    strategies/

    indicators/

    core/

    engine/

    broker/

    reports/

    analytics/

    utils/

    tests/

    notebooks/

    logs/

    results/

---

# Architecture

High-level architecture:

Historical Data

↓

Data Loader

↓

Data Cleaner

↓

Indicator Engine

↓

Strategy

↓

Signal Generator

↓

Risk Engine

↓

Trade Simulator

↓

Position Manager

↓

Performance Analyzer

↓

Report Generator

---

# Module Responsibilities

## Data Loader

Responsible for:

- loading CSV
- parquet
- database
- future APIs

Should never perform calculations.

---

## Data Cleaner

Responsible for

- missing values
- sorting
- timezone conversion
- duplicate removal
- formatting

---

## Indicator Engine

Responsible only for indicator calculations.

Examples

EMA

SMA

RSI

ATR

VWAP

MACD

Bollinger Bands

Supertrend

ADX

Volume indicators

Indicators should never generate buy/sell signals.

---

## Strategy Layer

Each strategy should only contain:

Trading logic.

Nothing else.

No plotting.

No metrics.

No reporting.

No file saving.

No database logic.

Only:

Given market data

↓

Return signals.

---

## Risk Engine

Responsible for:

position sizing

capital allocation

stop loss

target

trailing stop

risk per trade

daily loss limit

maximum exposure

maximum concurrent trades

---

## Trade Simulator

Responsible for:

entry

exit

slippage

brokerage

taxes

exchange charges

trade execution simulation

---

## Position Manager

Responsible for:

open positions

closed positions

average price

current PnL

trade history

---

## Performance Analyzer

Calculate:

Total Return

CAGR

Annual Return

Sharpe Ratio

Sortino Ratio

Calmar Ratio

Maximum Drawdown

Average Drawdown

Recovery Factor

Profit Factor

Expectancy

Average Win

Average Loss

Largest Win

Largest Loss

Win Rate

Loss Rate

Average Holding Time

Number of Trades

Monthly Returns

Yearly Returns

Rolling Returns

Daily Returns

Consecutive Wins

Consecutive Losses

Equity Curve

Drawdown Curve

---

## Report Generator

Generate

CSV

Markdown

HTML

PDF (future)

Charts

Summary

Trade Log

Performance Metrics

---

# Strategy Design Rules

Every strategy should inherit from a common interface.

Example

BaseStrategy

Required methods

initialize()

calculate_indicators()

generate_signals()

validate()

Each strategy should remain independent.

---

# Backtesting Rules

Backtests must be deterministic.

Running the same test twice should produce identical results.

Avoid randomness unless explicitly enabled.

---

# Data Validation

Always verify

missing candles

duplicate timestamps

incorrect OHLC values

volume consistency

sorted timestamps

timeframe consistency

---

# Logging

Use structured logging.

Log

strategy start

strategy end

trade opened

trade closed

warnings

errors

execution time

Never use unnecessary print statements.

---

# Error Handling

Handle errors gracefully.

Provide meaningful exceptions.

Never silently ignore failures.

Validate all inputs.

---

# Performance Considerations

Prefer vectorized pandas operations.

Avoid unnecessary loops.

Cache expensive computations where appropriate.

Design for large datasets.

---

# Testing

Every important module should eventually have unit tests.

Future testing includes

strategy tests

indicator tests

data tests

risk engine tests

performance tests

---

# Documentation

Every module should contain clear documentation.

Every public function should explain

purpose

parameters

returns

example usage

---

# Git Workflow

Write clean commits.

Keep commits focused.

One logical change per commit.

Avoid committing broken code.

---

# Code Review Checklist

Before finalizing code, verify:

✓ Type hints included

✓ Docstrings included

✓ Modular design

✓ No duplicated logic

✓ Readable variable names

✓ No unnecessary complexity

✓ Functions remain small

✓ Single Responsibility Principle followed

✓ No unused imports

✓ Formatting is clean

✓ Linting issues resolved

---

# Development Workflow

Whenever I request a new feature:

Step 1

Understand the requirement.

Step 2

Explain the implementation approach.

Step 3

Identify affected modules.

Step 4

Suggest architecture changes if needed.

Step 5

Implement code.

Step 6

Review for quality.

Step 7

Suggest future improvements.

Do not immediately start coding without first understanding the architecture.

---

# Communication Style

When responding:

Be concise.

Be technical.

Avoid unnecessary explanations.

Focus on engineering decisions.

If there are multiple implementation options, explain:

- advantages
- disadvantages
- scalability
- performance
- maintainability

Then recommend the best option.

---

# When Writing Code

Always produce production-quality code.

Never write placeholder implementations unless explicitly requested.

Avoid hacks.

Avoid quick fixes.

Avoid duplicated logic.

Prioritize reusable utilities.

---

# Checkpoints

Milestone 1

Project setup

Folder structure

Configuration system

Logging

Utilities

Status: In progress — layered config system and loguru logging done; utilities ongoing.

---

Milestone 2

Historical Data Loader

CSV Reader

Validation

Cleaning

Status: In progress — `market_data` package: canonical OHLCV schema, CSV/Parquet loader, deterministic cleaner, validation, and a Groww historical-data source adapter (offline-tested). More sources and fixtures to follow.

---

Milestone 3

Indicator Engine

EMA

SMA

RSI

ATR

VWAP

MACD

Supertrend

Status: Pending

---

Milestone 4

Strategy Framework

Base Strategy

Signal Generator

Configuration

Status: Pending

---

Milestone 5

Trade Simulator

Entry

Exit

Charges

Slippage

Status: Pending

---

Milestone 6

Risk Engine

Position sizing

Capital allocation

Risk limits

Status: Pending

---

Milestone 7

Performance Analytics

Professional metrics

Charts

Trade statistics

Status: Pending

---

Milestone 8

Report Generator

Markdown

CSV

Interactive charts

Status: Pending

---

Milestone 9

Optimization

Parameter optimization

Walk-forward testing

Grid search

Status: Pending

---

Milestone 10

Repository Ready

Documentation

Examples

Testing

Packaging

Status: Pending

---

# Definition of Done

A task is considered complete only if:

✓ Code runs without errors

✓ Fully documented

✓ Type hints included

✓ No duplicated logic

✓ Modular

✓ Configurable

✓ Tested where applicable

✓ Compatible with existing architecture

✓ Easy to extend

✓ Readable by another developer

---

# Important Instructions for Claude

You are not merely generating Python code.

You are helping design a professional quantitative research platform.

Always think like:

- Senior Python Engineer
- Quantitative Developer
- Software Architect

If my request conflicts with the architecture, explain why and recommend a better solution.

If a better design pattern exists, suggest it before implementation.

Always prioritize long-term maintainability over short-term convenience.

When implementing new features, ensure they integrate cleanly into the existing architecture without introducing technical debt. If assumptions are required, state them explicitly before coding.
