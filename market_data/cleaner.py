"""Deterministic cleaning of raw OHLCV data.

The cleaner takes the loader's output and produces a trustworthy dataset for the
rest of the pipeline. Cleaning is a pure, ordered, deterministic transform:

    1. Validate the canonical schema.
    2. Sort by timestamp (ascending, stable).
    3. Drop duplicate timestamps (keep the first occurrence).
    4. Localize/convert the index to the configured timezone.
    5. Drop rows with missing required values.
    6. Drop rows whose OHLC relationships are invalid.

Every run over the same input yields byte-identical output. A
:class:`CleaningReport` summarizes what was changed.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from core.enums import CandleInterval
from market_data import validation
from market_data.schema import REQUIRED_COLUMNS, TIMESTAMP, ensure_schema
from utils.logging import get_logger

_DEFAULT_TIMEZONE = "Asia/Kolkata"

_log = get_logger()


@dataclass(frozen=True, slots=True)
class CleaningReport:
    """Summary of the changes a cleaning run applied.

    Attributes:
        input_rows: Row count before cleaning.
        output_rows: Row count after cleaning.
        was_unsorted: Whether the input was not already sorted ascending.
        duplicates_removed: Duplicate-timestamp rows dropped.
        rows_with_missing_dropped: Rows dropped for missing required values.
        ohlc_violations_removed: Rows dropped for invalid OHLC relationships.
        intraday_gaps: Count of within-day missing-bar gaps detected (reported
            only; gaps are never back-filled).
    """

    input_rows: int
    output_rows: int
    was_unsorted: bool
    duplicates_removed: int
    rows_with_missing_dropped: int
    ohlc_violations_removed: int
    intraday_gaps: int


class DataCleaner:
    """Clean raw OHLCV data into a deterministic, validated dataset."""

    def __init__(self, timezone: str = _DEFAULT_TIMEZONE) -> None:
        """Initialize the cleaner.

        Args:
            timezone: IANA timezone used to localize naive timestamps (and to
                convert already-aware ones). Defaults to ``"Asia/Kolkata"``.
        """
        self._timezone = timezone

    def clean(
        self,
        frame: pd.DataFrame,
        *,
        interval: CandleInterval | None = None,
    ) -> tuple[pd.DataFrame, CleaningReport]:
        """Clean an OHLCV dataset and report what changed.

        Args:
            frame: A canonical OHLCV DataFrame (typically from the loader).
            interval: Optional candle interval; when given and intraday, enables
                within-day gap reporting.

        Returns:
            A ``(cleaned_frame, report)`` tuple. ``cleaned_frame`` is sorted,
            de-duplicated, timezone-aware, and free of missing/invalid rows.

        Raises:
            SchemaError: If ``frame`` does not conform to the canonical schema.
        """
        ensure_schema(frame)
        input_rows = len(frame)

        index = pd.DatetimeIndex(frame.index)
        was_unsorted = not validation.is_sorted_ascending(index)
        duplicates = validation.count_duplicate_timestamps(index)

        result = frame.sort_index(kind="stable")
        result = result[~result.index.duplicated(keep="first")]
        result = self._apply_timezone(result)

        before_missing = len(result)
        result = result.dropna(subset=list(REQUIRED_COLUMNS))
        missing_dropped = before_missing - len(result)

        violations = validation.find_ohlc_violations(result)
        ohlc_removed = int(violations.sum())
        result = result[~violations]

        gaps = 0
        if interval is not None:
            gaps = len(validation.find_intraday_gaps(pd.DatetimeIndex(result.index), interval))

        report = CleaningReport(
            input_rows=input_rows,
            output_rows=len(result),
            was_unsorted=was_unsorted,
            duplicates_removed=duplicates,
            rows_with_missing_dropped=missing_dropped,
            ohlc_violations_removed=ohlc_removed,
            intraday_gaps=gaps,
        )
        self._log_report(report)
        return result, report

    def _apply_timezone(self, frame: pd.DataFrame) -> pd.DataFrame:
        """Localize or convert the index to the configured timezone."""
        index = pd.DatetimeIndex(frame.index)
        if index.tz is None:
            index = index.tz_localize(self._timezone)
        else:
            index = index.tz_convert(self._timezone)
        index.name = TIMESTAMP
        frame = frame.copy()
        frame.index = index
        return frame

    @staticmethod
    def _log_report(report: CleaningReport) -> None:
        """Emit a concise, structured summary of a cleaning run."""
        _log.info(
            "Cleaned OHLCV data: {inp} -> {out} rows "
            "(sorted={sorted}, dups={dups}, missing={missing}, "
            "ohlc_violations={ohlc}, intraday_gaps={gaps})",
            inp=report.input_rows,
            out=report.output_rows,
            sorted=not report.was_unsorted,
            dups=report.duplicates_removed,
            missing=report.rows_with_missing_dropped,
            ohlc=report.ohlc_violations_removed,
            gaps=report.intraday_gaps,
        )
