"""Core domain enumerations shared across the backtesting framework.

These enums are the framework's own vocabulary for venues, segments, candle
intervals, and instrument types. They are intentionally decoupled from any
broker SDK: adapters (e.g. the Groww data source) translate between these
members and vendor-specific strings, so the rest of the codebase never depends
on a third-party naming scheme.
"""

from __future__ import annotations

from enum import StrEnum

# One trading day expressed in minutes; used to classify intraday intervals.
_MINUTES_PER_DAY: int = 24 * 60


class Exchange(StrEnum):
    """Supported trading venues.

    Attributes:
        NSE: National Stock Exchange of India.
        BSE: Bombay Stock Exchange.
        MCX: Multi Commodity Exchange.
    """

    NSE = "NSE"
    BSE = "BSE"
    MCX = "MCX"


class Segment(StrEnum):
    """Market segment an instrument trades in.

    Attributes:
        CASH: Regular equity (delivery-capable) market.
        FNO: Futures & Options derivatives.
        COMMODITY: Commodity futures & options.
    """

    CASH = "CASH"
    FNO = "FNO"
    COMMODITY = "COMMODITY"


class InstrumentType(StrEnum):
    """Classification of a tradable instrument.

    Attributes:
        EQUITY: Cash-market equity.
        INDEX: Market index (non-tradable underlying).
        FUTURE: Futures contract.
        CALL_OPTION: Call option contract.
        PUT_OPTION: Put option contract.
    """

    EQUITY = "EQ"
    INDEX = "IDX"
    FUTURE = "FUT"
    CALL_OPTION = "CE"
    PUT_OPTION = "PE"


class TradeDirection(StrEnum):
    """Side of a directional position.

    Attributes:
        LONG: Position profits when the underlying rises.
        SHORT: Position profits when the underlying falls.
    """

    LONG = "LONG"
    SHORT = "SHORT"


class SignalAction(StrEnum):
    """Instruction a strategy emits for a single bar.

    A strategy describes *intent* only; the execution layer decides whether and
    at what price the intent is filled. ``ENTER_*`` rows therefore carry a
    trigger/stop/target level rather than an assumed fill price.

    Attributes:
        NONE: No action on this bar.
        ENTER_LONG: Open a long-biased position when the trigger level breaks.
        ENTER_SHORT: Open a short-biased position when the trigger level breaks.
        EXIT_LONG: Close an open long position.
        EXIT_SHORT: Close an open short position.
    """

    NONE = "NONE"
    ENTER_LONG = "ENTER_LONG"
    ENTER_SHORT = "ENTER_SHORT"
    EXIT_LONG = "EXIT_LONG"
    EXIT_SHORT = "EXIT_SHORT"


class CandleInterval(StrEnum):
    """Candle (bar) timeframe.

    The member value is a compact canonical token (e.g. ``"5m"``, ``"1d"``).
    Use :pyattr:`minutes` for uniform intraday gap checks and
    :pyattr:`is_intraday` to decide whether fixed-interval reasoning applies.
    """

    MIN_1 = "1m"
    MIN_2 = "2m"
    MIN_3 = "3m"
    MIN_5 = "5m"
    MIN_10 = "10m"
    MIN_15 = "15m"
    MIN_30 = "30m"
    HOUR_1 = "1h"
    HOUR_4 = "4h"
    DAY_1 = "1d"
    WEEK_1 = "1w"
    MONTH_1 = "1mo"

    @property
    def minutes(self) -> int | None:
        """Return the number of minutes in one bar.

        Returns:
            The bar length in minutes, or ``None`` for weekly/monthly bars whose
            duration is not a fixed number of minutes and therefore cannot be
            used for uniform gap detection.
        """
        return _INTERVAL_MINUTES[self]

    @property
    def is_intraday(self) -> bool:
        """Return whether the interval is strictly smaller than one day.

        Returns:
            ``True`` for minute/hour bars; ``False`` for daily and larger bars.
        """
        minutes = self.minutes
        return minutes is not None and minutes < _MINUTES_PER_DAY


# Fixed bar length in minutes per interval; ``None`` for calendar intervals
# (weekly/monthly) whose duration varies and is not minute-uniform.
_INTERVAL_MINUTES: dict[CandleInterval, int | None] = {
    CandleInterval.MIN_1: 1,
    CandleInterval.MIN_2: 2,
    CandleInterval.MIN_3: 3,
    CandleInterval.MIN_5: 5,
    CandleInterval.MIN_10: 10,
    CandleInterval.MIN_15: 15,
    CandleInterval.MIN_30: 30,
    CandleInterval.HOUR_1: 60,
    CandleInterval.HOUR_4: 240,
    CandleInterval.DAY_1: _MINUTES_PER_DAY,
    CandleInterval.WEEK_1: None,
    CandleInterval.MONTH_1: None,
}
