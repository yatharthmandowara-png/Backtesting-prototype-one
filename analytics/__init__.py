"""Analytics package: performance metrics and statistics.

Public API:

- :func:`analytics.report.build_report` — compute a full
  :class:`~analytics.report.PerformanceReport` from an equity series, a
  closed-trades table and an optional benchmark.
- :func:`analytics.report.to_dashboard_dict` — serialise a report plus
  chart-ready time series into a JSON-safe dict for the frontend.
- :func:`analytics.report.export_files` — write the standard result artifacts
  (metrics.json, trades.csv, equity_curve.csv, monthly_returns.csv, report.md).

The submodules (:mod:`~analytics.returns`, :mod:`~analytics.drawdown`,
:mod:`~analytics.ratios`, :mod:`~analytics.trade_stats`) expose the individual
metric functions and are safe to use standalone.
"""

from __future__ import annotations

from . import drawdown, ratios, returns, trade_stats
from .report import (
    PerformanceReport,
    build_report,
    export_files,
    to_dashboard_dict,
)

__all__ = [
    "PerformanceReport",
    "build_report",
    "export_files",
    "to_dashboard_dict",
    "returns",
    "drawdown",
    "ratios",
    "trade_stats",
]
