"""The strategy interface every trading strategy implements.

A strategy answers exactly one question: *given market data, what should be
done?* It returns intent, never outcomes. It does not price fills, apply costs,
size positions, track P&L, plot, or write files — those belong to the execution,
risk, analytics, and reporting layers respectively. Keeping that boundary sharp
is what lets one strategy be run through different execution models without
being rewritten.

Intent is expressed as a *signal frame*: one row per input bar, carrying an
action plus the price levels that define the setup. Levels rather than fills,
because a strategy cannot know at what price an order actually filled — only
the execution layer, with finer-grained data, can determine that.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Final

import pandas as pd

from core.enums import SignalAction
from market_data.schema import ensure_schema

# Signal-frame column names. Centralised for the same reason the OHLCV names
# are: downstream code should never hard-code these strings.
ACTION: Final[str] = "action"
TRIGGER_PRICE: Final[str] = "trigger_price"
STOP_LOSS: Final[str] = "stop_loss"
TARGET: Final[str] = "target"

# Columns every signal frame must carry, in canonical order.
SIGNAL_COLUMNS: Final[tuple[str, ...]] = (ACTION, TRIGGER_PRICE, STOP_LOSS, TARGET)

# Level columns, which are NaN on rows whose action is NONE.
SIGNAL_LEVEL_COLUMNS: Final[tuple[str, ...]] = (TRIGGER_PRICE, STOP_LOSS, TARGET)


class StrategyError(Exception):
    """Raised when a strategy is misconfigured or given unusable input."""


def empty_signal_frame(index: pd.Index) -> pd.DataFrame:
    """Build a signal frame of all-``NONE`` rows.

    The conventional starting point for :meth:`BaseStrategy.generate_signals`:
    create the frame, then fill in the bars that actually carry intent.

    Args:
        index: Index to align the frame to, normally the input data's index.

    Returns:
        A DataFrame indexed by ``index`` with the canonical signal columns,
        every row set to :attr:`~core.enums.SignalAction.NONE` and every level
        set to ``NaN``.
    """
    frame = pd.DataFrame(index=index, columns=list(SIGNAL_COLUMNS), dtype=float)
    frame[ACTION] = SignalAction.NONE.value
    return frame


def ensure_signal_schema(frame: pd.DataFrame) -> None:
    """Validate that ``frame`` is a well-formed signal frame.

    Checks the required columns are present and that every action is a member of
    :class:`~core.enums.SignalAction`. Extra columns are allowed and encouraged:
    strategies should attach their own diagnostic fields (the indicator values a
    signal was derived from, for instance) so a trade can be explained later.

    Args:
        frame: The candidate signal frame.

    Raises:
        StrategyError: If a required column is missing or an action value is not
            a recognised :class:`~core.enums.SignalAction`.
    """
    missing = [column for column in SIGNAL_COLUMNS if column not in frame.columns]
    if missing:
        raise StrategyError(f"Signal frame is missing column(s): {', '.join(missing)}.")

    valid_actions = {member.value for member in SignalAction}
    unknown = set(frame[ACTION].dropna().astype(str)) - valid_actions
    if unknown:
        raise StrategyError(
            f"Signal frame contains unknown action(s): {', '.join(sorted(unknown))}."
        )


class BaseStrategy(ABC):
    """Base class for all trading strategies.

    Responsibilities:
        Translate market data into trading intent, and nothing else.

    Subclasses implement the four lifecycle hooks below.
    :meth:`run` chains them in the correct order and validates the result, so
    callers (the engine, tests, notebooks) have a single entry point and cannot
    accidentally skip validation or run the steps out of order.

    Attributes:
        name: Human-readable strategy name, set by each subclass.
        warmup_bars: Leading bars whose signals are unreliable because
            indicators have not stabilised. The engine should ignore signals in
            this prefix. Defaults to 0; override when the strategy uses
            recursive indicators.
    """

    name: str = "base"

    def __init__(self) -> None:
        """Initialise shared strategy state."""
        self._is_initialized: bool = False

    @property
    def warmup_bars(self) -> int:
        """Return the number of leading bars to treat as unreliable.

        Returns:
            Bar count; 0 when the strategy needs no warmup.
        """
        return 0

    @abstractmethod
    def initialize(self) -> None:
        """Prepare strategy state before any data is processed.

        Called once by :meth:`run` before the first bar. Use it to derive
        internal constants from parameters and to reject invalid parameter
        combinations early.

        Raises:
            StrategyError: If the strategy's parameters are inconsistent.
        """

    @abstractmethod
    def validate(self, data: pd.DataFrame) -> None:
        """Check that ``data`` is usable by this strategy.

        Args:
            data: Canonical OHLCV DataFrame (see :mod:`market_data.schema`).

        Raises:
            StrategyError: If the data cannot support the strategy (too short
                for the indicator lookbacks, missing a needed column, wrong
                timeframe, and so on).
        """

    @abstractmethod
    def calculate_indicators(self, data: pd.DataFrame) -> pd.DataFrame:
        """Attach the indicator columns this strategy needs.

        Args:
            data: Canonical OHLCV DataFrame.

        Returns:
            A new DataFrame — ``data`` must not be mutated in place — with the
            indicator columns added. Every value at bar ``t`` must derive only
            from bars at or before ``t``.
        """

    @abstractmethod
    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        """Convert an indicator-enriched frame into trading intent.

        Args:
            data: The DataFrame returned by :meth:`calculate_indicators`.

        Returns:
            A signal frame aligned to ``data.index``; see
            :func:`ensure_signal_schema` for the contract.
        """

    def run(self, data: pd.DataFrame) -> pd.DataFrame:
        """Execute the full strategy lifecycle over ``data``.

        Validates the input, initialises once, computes indicators, generates
        signals, and validates the output contract.

        Args:
            data: Canonical OHLCV DataFrame.

        Returns:
            A validated signal frame aligned to ``data.index``.

        Raises:
            StrategyError: If the data or the produced signals are invalid.
            SchemaError: If ``data`` does not conform to the canonical schema.
        """
        ensure_schema(data)
        self.validate(data)
        if not self._is_initialized:
            self.initialize()
            self._is_initialized = True

        enriched = self.calculate_indicators(data)
        signals = self.generate_signals(enriched)
        ensure_signal_schema(signals)
        return signals
