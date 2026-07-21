"""5 EMA mean-reversion strategy for the NIFTY 50 spot index (signals only).

The 5-period EMA tracks price tightly. When a candle forms entirely on one side
of it -- its *nearest* extreme failing even to touch the line -- price is in a
measurable state of stretch, and this strategy asserts that stretch reverts.
Such a candle becomes an **alert candle**; a later candle breaking the alert
candle's near extreme is the entry trigger; the stop sits at structural risk
floored by volatility, and the target is a fixed multiple of that final risk.

The claimed 50-70% accuracy and guaranteed 1:3 profitability of the source
material are unverified marketing claims. Nothing here presupposes the strategy
works: the module's only job is to emit intent honestly and to carry enough
diagnostics that a later analytics layer can falsify the thesis.

One direction per instance
--------------------------
The sell setup runs on 5-minute bars and the buy setup on 15-minute bars, so a
single instance owns exactly one direction on exactly one timeframe::

    Nifty5EmaStrategy(Nifty5EmaParams.sell_defaults())   # SHORT, 5m
    Nifty5EmaStrategy(Nifty5EmaParams.buy_defaults())    # LONG, 15m

Each instance is handed one OHLCV frame already resampled to its own timeframe;
the strategy never resamples and has no code path that could. Combining the two
signal streams (concurrency limits, the daily stop-loss counter) is a Risk
Engine concern and deliberately lives outside this module.

Combiner hand-off note
----------------------
A signal row is indexed by its bar's *open* time; its intent becomes knowable
only at that bar's *close*, i.e. at ``index + timeframe.minutes``. The read-only
:attr:`Nifty5EmaStrategy.timeframe` property exists so the engine can compute
that instant instead of hard-coding it.

Meaning of an ``ENTER_*`` row
-----------------------------
A row at bar ``c`` means: a stop order resting at ``trigger_price`` -- whose
level was fixed at the close of an earlier bar -- was hit at some instant inside
bar ``c``. The execution layer must locate the fill **inside** bar ``c`` via a
one-minute drill-down. This is not look-ahead -- the trigger level pre-dates bar
``c`` entirely -- and filling at bar ``c``'s close, or deferring to bar ``c+1``,
are both material bugs.

Freedom from look-ahead
-----------------------
Every column at bar ``t`` is a function of bars ``<= t``: ``ewm`` is causal,
``atr`` is causal, ``last_confirmed_swing_high`` applies the pivot confirmation
lag internally, and the state machine makes one forward pass reading only index
``t`` and its own prior state. No forward-looking (negative-offset) series
shifts appear anywhere in this module.

The state machine is the one accepted exception to the project's "prefer
vectorised operations" rule: the alert-replacement chain is path-dependent and
cannot be expressed as a vector operation. Everything a bar can be judged on in
isolation is precomputed vectorised in :meth:`calculate_indicators`; the loop
only sequences those precomputed facts.
"""

from __future__ import annotations

import datetime as dt
import math
from collections import Counter
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Final

import numpy as np
import numpy.typing as npt
import pandas as pd

from core.enums import CandleInterval, SignalAction, TradeDirection
from indicators.atr import AtrSmoothing, atr
from indicators.ema import ema
from indicators.swings import last_confirmed_swing_high
from market_data.schema import CLOSE, HIGH, LOW, OPEN, PRICE_COLUMNS
from strategies.base import (
    ACTION,
    STOP_LOSS,
    TARGET,
    TRIGGER_PRICE,
    BaseStrategy,
    StrategyError,
    empty_signal_frame,
)
from utils.logging import get_logger

_log = get_logger()

# ---------------------------------------------------------------------------
# Module constants
# ---------------------------------------------------------------------------

# Prices and the EMA are compared at 2-decimal precision, always. This is
# deliberately NOT a parameter: unrounded float comparison manufactures
# "0.0000001 point non-touches" that never existed on the chart, and making the
# precision tunable would let a caller re-enable that phantom-setup bug.
PRICE_DECIMALS: Final[int] = 2

# Indicator columns added by :meth:`Nifty5EmaStrategy.calculate_indicators`.
EMA_COLUMN: Final[str] = "ema"
ATR_COLUMN: Final[str] = "atr"
SWING_HIGH_COLUMN: Final[str] = "swing_high"

# Rounded companion columns. Every comparison the state machine makes reads one
# of these, never the raw price or EMA.
EMA_ROUNDED: Final[str] = "ema_rounded"
OPEN_ROUNDED: Final[str] = "open_rounded"
HIGH_ROUNDED: Final[str] = "high_rounded"
LOW_ROUNDED: Final[str] = "low_rounded"
CLOSE_ROUNDED: Final[str] = "close_rounded"

# Per-bar predicates, all vectorised out of the state machine's way.
IS_ALERT: Final[str] = "is_alert"
STRETCH_POINTS: Final[str] = "stretch_points"
TOUCHES_EMA: Final[str] = "touches_ema"
IS_SESSION_START: Final[str] = "is_session_start"
IS_BEFORE_CUTOFF: Final[str] = "is_before_cutoff"
IS_AFTER_CUTOFF: Final[str] = "is_after_cutoff"

# Diagnostic column carried on every bar of the signal frame.
ARMED_TRIGGER_PRICE: Final[str] = "armed_trigger_price"

# Diagnostic columns written only on emitting and skipped-emission bars.
ALERT_TIME: Final[str] = "alert_time"
ALERT_OPEN: Final[str] = "alert_open"
ALERT_HIGH: Final[str] = "alert_high"
ALERT_LOW: Final[str] = "alert_low"
ALERT_CLOSE: Final[str] = "alert_close"
EMA_AT_ALERT: Final[str] = "ema_at_alert"
ARMED_BARS_COUNT: Final[str] = "armed_bars_count"
ALERT_REPLACEMENTS_COUNT: Final[str] = "alert_replacements_count"
STRUCTURAL_SL_LEVEL: Final[str] = "structural_sl_level"
RAW_RISK_POINTS: Final[str] = "raw_risk_points"
MIN_SL_POINTS: Final[str] = "min_sl_points"
RISK_POINTS: Final[str] = "risk_points"
SL_SOURCE: Final[str] = "sl_source"
SL_FLOOR_APPLIED: Final[str] = "sl_floor_applied"
ATR_AT_SIGNAL: Final[str] = "atr_at_signal"
RR_PLANNED: Final[str] = "rr_planned"
SKIP_REASON: Final[str] = "skip_reason"

# Sentinel for "no alert candle is armed".
_NO_ALERT: Final[int] = -1

_SECONDS_PER_MINUTE: Final[float] = 60.0

# Human-readable side labels used to build a per-instance strategy name.
_SIDE_LABELS: Final[dict[TradeDirection, str]] = {
    TradeDirection.SHORT: "sell",
    TradeDirection.LONG: "buy",
}
_NAME_PREFIX: Final[str] = "nifty_5ema"


class SlSource(StrEnum):
    """Origin of the stop-loss level carried on an entry row.

    Attributes:
        ALERT_EXTREME: The alert candle's far extreme (sell: high, buy: low).
        SWING: The nearest confirmed swing high, which was tighter than the
            alert candle's high. Sell setups only.
        TRIGGER_CANDLE: The trigger candle's low, which was lower than the alert
            candle's low. Buy setups only.
        FLOOR: The volatility floor was binding, so neither structural level
            survived into the final risk.
    """

    ALERT_EXTREME = "ALERT_EXTREME"
    SWING = "SWING"
    TRIGGER_CANDLE = "TRIGGER_CANDLE"
    FLOOR = "FLOOR"


class Nifty5EmaSkipReason(StrEnum):
    """Why a broken trigger did not produce an entry.

    Only reasons the strategy can determine on its own are declared here. The
    remaining skip reasons in the trade-log vocabulary (missing option data,
    gap-fill risk, portfolio conflicts, the daily stop-loss limit, zero lots,
    illiquidity) depend on layers the strategy cannot see and belong to those
    layers.

    Attributes:
        BEFORE_CUTOFF: The trigger bar opened before ``no_new_entries_before``.
        AFTER_CUTOFF: The trigger bar opened at or after ``no_new_entries_after``.
        RISK_TOO_WIDE: Final risk exceeded ``max_sl_points``.
    """

    BEFORE_CUTOFF = "BEFORE_CUTOFF"
    AFTER_CUTOFF = "AFTER_CUTOFF"
    RISK_TOO_WIDE = "RISK_TOO_WIDE"


class _SetupState(StrEnum):
    """The two setup states a signals-only strategy can own.

    ``IN_POSITION``, ``PARTIAL_TRAILING`` and ``FLAT_FOR_DAY`` are *position*
    states owned by the execution and risk layers: a strategy that returns
    intent cannot know whether a fill occurred, so it cannot host them. They are
    deliberately not declared here rather than declared and left unreachable.

    Attributes:
        IDLE: No valid alert candle exists.
        ARMED: A valid alert candle exists; waiting for its trigger to break.
    """

    IDLE = "IDLE"
    ARMED = "ARMED"


@dataclass(frozen=True, slots=True)
class Nifty5EmaParams:
    """Every tunable of the 5 EMA strategy, in one immutable bundle.

    Responsibilities:
        Hold the complete parameter set for a single direction on a single
        timeframe. The dataclass defaults are the single source of truth for
        this deliverable; the strategy never reads global settings, so parameter
        sweeps stay independent of process state.

    Attributes:
        direction: ``SHORT`` selects the sell setup, ``LONG`` the buy setup.
            Required, because the asymmetry between them is the whole point.
        timeframe: Bar interval this instance expects. Asserted against the data
            in :meth:`Nifty5EmaStrategy.validate`, so mis-wiring 15-minute bars
            into a 5-minute instance is a hard error, not a silent wrong answer.
        ema_period: EMA lookback.
        ema_source: Price column the EMA is computed on.
        warmup_bars: Leading bars excluded from signal eligibility so the EMA
            seed choice cannot affect results.
        reset_ema_daily: ``False`` carries the EMA across sessions, which is what
            makes gap-open setups form by themselves. ``True`` exists only so the
            alternative can be measured.
        touch_buffer_points: Extra index points the near extreme must clear the
            EMA by for a candle to qualify as an alert. Sensitivity analysis only.
        invalidate_on_ema_touch: ``True`` discards an armed alert when price
            reverts to the EMA. ``False`` keeps it armed until it triggers or
            times out.
        max_armed_bars: Invalidate an alert armed for *more* than this many bars.
        swing_lookback_bars: Fractal half-width; 2 gives a 5-bar fractal.
        swing_search_bars: Maximum age, in bars, of an acceptable confirmed pivot.
        atr_period: ATR lookback feeding the volatility floor.
        atr_smoothing: ATR smoothing method.
        min_sl_floor_points: Hard Nifty-point floor under the stop distance.
        min_sl_atr_multiple: Volatility component of that floor.
        max_sl_points: Final risk above which no entry is emitted.
        rr_multiple: Target distance as a multiple of the *final* risk.
        no_new_entries_before: Bars opening before this may arm but may not emit.
        no_new_entries_after: Bars opening at or after this may not emit.
        allow_entry_on_alert_candle: When ``False`` the alert candle cannot
            trigger itself; the trigger must be broken by a later bar.
    """

    direction: TradeDirection
    timeframe: CandleInterval
    ema_period: int = 5
    ema_source: str = CLOSE
    warmup_bars: int = 50
    reset_ema_daily: bool = False
    touch_buffer_points: float = 0.0
    invalidate_on_ema_touch: bool = True
    max_armed_bars: int = 20
    swing_lookback_bars: int = 2
    swing_search_bars: int = 20
    atr_period: int = 14
    atr_smoothing: AtrSmoothing = AtrSmoothing.WILDER
    min_sl_floor_points: float = 10.0
    min_sl_atr_multiple: float = 0.30
    max_sl_points: float = 40.0
    rr_multiple: float = 3.0
    no_new_entries_before: dt.time = dt.time(9, 20)
    no_new_entries_after: dt.time = dt.time(15, 0)
    allow_entry_on_alert_candle: bool = False

    @classmethod
    def sell_defaults(cls) -> Nifty5EmaParams:
        """Build the sell setup's defaults: short bias on 5-minute bars.

        Returns:
            Parameters for the bearish setup, which trades a reversion down from
            a candle stretched above the EMA.
        """
        return cls(direction=TradeDirection.SHORT, timeframe=CandleInterval.MIN_5)

    @classmethod
    def buy_defaults(cls) -> Nifty5EmaParams:
        """Build the buy setup's defaults: long bias on 15-minute bars.

        The timeframe asymmetry against :meth:`sell_defaults` is intentional and
        is itself a hypothesis to be tested, not an established fact.

        Returns:
            Parameters for the bullish setup.
        """
        return cls(direction=TradeDirection.LONG, timeframe=CandleInterval.MIN_15)


@dataclass(frozen=True, slots=True)
class _EntryPlan:
    """The full entry geometry derived at an emitting bar.

    Attributes:
        trigger: The level whose break produced the emission.
        structural_sl: Stop implied by structure alone, before the floor.
        raw_risk_points: Distance from trigger to ``structural_sl``.
        min_sl_points: The volatility floor applicable at this bar.
        risk_points: Final risk actually carried, the larger of the two above.
        sl_source: Which rule produced the level finally used.
        sl_floor_applied: Whether the floor was binding.
        atr_at_signal: ATR at the emitting bar, with ``NaN`` read as ``0.0``.
        stop_loss: Emitted stop, re-derived from ``risk_points``.
        target: Emitted target, derived from the same ``risk_points``.
    """

    trigger: float
    structural_sl: float
    raw_risk_points: float
    min_sl_points: float
    risk_points: float
    sl_source: SlSource
    sl_floor_applied: bool
    atr_at_signal: float
    stop_loss: float
    target: float


@dataclass(frozen=True, slots=True)
class _Emission:
    """A bar at which an armed trigger broke, whether or not an entry followed.

    Attributes:
        bar_index: Positional index of the emitting bar.
        alert_index: Positional index of the alert candle that armed the setup.
        armed_bars_count: Bars between the alert candle and the emitting bar.
        alert_replacements_count: Replacements in this armed chain.
        plan: The entry geometry computed for this bar.
        skip_reason: ``None`` when the entry was emitted, else why it was not.
    """

    bar_index: int
    alert_index: int
    armed_bars_count: int
    alert_replacements_count: int
    plan: _EntryPlan
    skip_reason: Nifty5EmaSkipReason | None


@dataclass(slots=True)
class _RunStats:
    """Counters summarising one pass of the state machine.

    Attributes:
        alerts_armed: Times the machine armed from ``IDLE``.
        replacements: Times a newer alert candle replaced the active one.
        ema_touch_invalidations: Alerts discarded because price met the EMA.
        stale_invalidations: Alerts discarded for exceeding ``max_armed_bars``.
        session_end_invalidations: Alerts discarded at a session boundary.
        entries_emitted: Rows carrying an ``ENTER_*`` action.
        entries_skipped: Suppressed entries, counted by skip reason.
    """

    alerts_armed: int = 0
    replacements: int = 0
    ema_touch_invalidations: int = 0
    stale_invalidations: int = 0
    session_end_invalidations: int = 0
    entries_emitted: int = 0
    entries_skipped: Counter[str] = field(default_factory=Counter)


@dataclass(frozen=True, slots=True)
class _BarColumns:
    """Precomputed per-bar facts, as arrays, for the state machine to sequence.

    Extracting them once keeps the loop free of DataFrame lookups and makes it
    obvious that the loop reads nothing but index ``t``.

    Attributes:
        bar_open: Rounded opens.
        bar_high: Rounded highs.
        bar_low: Rounded lows.
        bar_close: Rounded closes.
        ema: Rounded EMA.
        near_extreme: The extreme this direction cares about -- lows for a sell
            setup, highs for a buy setup. Serves as both the trigger level when a
            candle arms and the level tested for a trigger break.
        is_alert: Whether the bar is a valid alert candle.
        touches_ema: Whether the near extreme reached the EMA.
        is_session_start: Whether the bar opens a new trading session.
        is_before_cutoff: Whether the bar opens before ``no_new_entries_before``.
        is_after_cutoff: Whether the bar opens at or after ``no_new_entries_after``.
        atr: ATR in index points.
        swing_high: Nearest confirmed swing-high level, or ``None`` for a buy
            setup, which does not use swings at all.
    """

    bar_open: npt.NDArray[np.float64]
    bar_high: npt.NDArray[np.float64]
    bar_low: npt.NDArray[np.float64]
    bar_close: npt.NDArray[np.float64]
    ema: npt.NDArray[np.float64]
    near_extreme: npt.NDArray[np.float64]
    is_alert: npt.NDArray[np.bool_]
    touches_ema: npt.NDArray[np.bool_]
    is_session_start: npt.NDArray[np.bool_]
    is_before_cutoff: npt.NDArray[np.bool_]
    is_after_cutoff: npt.NDArray[np.bool_]
    atr: npt.NDArray[np.float64]
    swing_high: npt.NDArray[np.float64] | None

    @classmethod
    def from_frame(cls, data: pd.DataFrame, *, is_short: bool) -> _BarColumns:
        """Extract the state machine's inputs from an indicator-enriched frame.

        Args:
            data: The frame returned by
                :meth:`Nifty5EmaStrategy.calculate_indicators`.
            is_short: Whether this is the sell setup.

        Returns:
            The per-bar arrays, with ``near_extreme`` bound to lows for a sell
            setup and highs for a buy setup.
        """
        highs = data[HIGH_ROUNDED].to_numpy(dtype=float)
        lows = data[LOW_ROUNDED].to_numpy(dtype=float)
        swing_high = (
            data[SWING_HIGH_COLUMN].to_numpy(dtype=float)
            if SWING_HIGH_COLUMN in data.columns
            else None
        )
        return cls(
            bar_open=data[OPEN_ROUNDED].to_numpy(dtype=float),
            bar_high=highs,
            bar_low=lows,
            bar_close=data[CLOSE_ROUNDED].to_numpy(dtype=float),
            ema=data[EMA_ROUNDED].to_numpy(dtype=float),
            near_extreme=lows if is_short else highs,
            is_alert=data[IS_ALERT].to_numpy(dtype=bool),
            touches_ema=data[TOUCHES_EMA].to_numpy(dtype=bool),
            is_session_start=data[IS_SESSION_START].to_numpy(dtype=bool),
            is_before_cutoff=data[IS_BEFORE_CUTOFF].to_numpy(dtype=bool),
            is_after_cutoff=data[IS_AFTER_CUTOFF].to_numpy(dtype=bool),
            atr=data[ATR_COLUMN].to_numpy(dtype=float),
            swing_high=swing_high,
        )


@dataclass(frozen=True, slots=True)
class _RunResult:
    """Everything one pass of the state machine produced.

    Attributes:
        armed_trigger: Per bar, the trigger level resting from that bar's close
            into the next bar, or ``NaN`` when nothing is armed.
        emissions: One record per bar at which an armed trigger broke.
        stats: Counters for the run summary.
    """

    armed_trigger: npt.NDArray[np.float64]
    emissions: list[_Emission]
    stats: _RunStats


def _nan_array(size: int) -> npt.NDArray[np.float64]:
    """Allocate a float array of ``NaN``.

    Args:
        size: Number of elements.

    Returns:
        A float64 array filled with ``NaN``.
    """
    return np.full(size, np.nan, dtype=float)


def _none_array(size: int) -> npt.NDArray[np.object_]:
    """Allocate an object array of ``None``.

    Args:
        size: Number of elements.

    Returns:
        An object array filled with ``None``.
    """
    return np.full(size, None, dtype=object)


def _as_datetime_index(index: pd.Index) -> pd.DatetimeIndex:
    """Narrow a frame's index to a :class:`~pandas.DatetimeIndex`.

    Args:
        index: The index to check.

    Returns:
        The same index, typed as a ``DatetimeIndex``.

    Raises:
        StrategyError: If the index is not a ``DatetimeIndex``.
    """
    if not isinstance(index, pd.DatetimeIndex):
        raise StrategyError(f"Expected a DatetimeIndex, got {type(index).__name__}.")
    return index


class Nifty5EmaStrategy(BaseStrategy):
    """5 EMA mean-reversion signals for one direction on one timeframe.

    Responsibilities:
        Turn NIFTY 50 spot candles into entry intent: an action, a trigger
        level, a stop level, a target level, and the diagnostics needed to
        explain or falsify each of them. It emits only ``NONE`` and the single
        direction-appropriate ``ENTER_*`` action -- never an ``EXIT_*``, because
        exits act on positions and this layer does not know whether a position
        exists.

    Attributes:
        params: The immutable parameter bundle this instance runs with.
        name: Instance name derived from direction and timeframe, so two live
            instances are distinguishable in logs.
    """

    def __init__(self, params: Nifty5EmaParams) -> None:
        """Store parameters and derive the instance name.

        Args:
            params: The parameter bundle; see :class:`Nifty5EmaParams`.
        """
        super().__init__()
        self.params = params
        self._is_short = params.direction is TradeDirection.SHORT
        side = _SIDE_LABELS.get(params.direction, str(params.direction))
        self.name = f"{_NAME_PREFIX}_{side}_{params.timeframe.value}"

    @property
    def timeframe(self) -> CandleInterval:
        """Return the bar interval this instance expects.

        Lets the engine compute when a row's intent becomes actionable
        (``index + timeframe.minutes``) without hard-coding the interval.

        Returns:
            The configured candle interval.
        """
        return self.params.timeframe

    @property
    def warmup_bars(self) -> int:
        """Return the leading bars excluded from signal eligibility.

        The ``max`` guards against a sweep that lowers the configured warmup
        below what the ATR or the swing search actually need.

        Returns:
            Bar count; the state machine is not run over this prefix at all, so
            no alert can arm inside it.
        """
        params = self.params
        return max(
            params.warmup_bars,
            params.atr_period,
            params.swing_search_bars + params.swing_lookback_bars,
        )

    # -- lifecycle ----------------------------------------------------------

    def initialize(self) -> None:
        """Reject inconsistent parameter combinations before any data is read.

        Raises:
            StrategyError: If any parameter, or any relationship between two
                parameters, is unusable.
        """
        for is_valid, message in self._parameter_checks():
            if not is_valid:
                raise StrategyError(f"{self.name}: {message}")

    def validate(self, data: pd.DataFrame) -> None:
        """Check that ``data`` can support this strategy.

        Args:
            data: Canonical OHLCV DataFrame at this instance's timeframe.

        Raises:
            StrategyError: If the frame is too short, unsorted, duplicated,
                timezone-naive, holds a ``NaN`` price, or is spaced at an
                interval other than the declared timeframe.
        """
        index = _as_datetime_index(data.index)
        required = self.warmup_bars
        if len(data) <= required:
            raise StrategyError(
                f"{self.name} needs more than {required} bars of warmup history, "
                f"got {len(data)}."
            )
        if not index.is_unique:
            raise StrategyError(f"{self.name}: the index contains duplicate timestamps.")
        if not index.is_monotonic_increasing:
            raise StrategyError(f"{self.name}: the index is not strictly increasing.")
        if index.tz is None:
            # Both the session-boundary reset and the entry-time cutoffs are
            # defined in local time, so a naive index cannot be interpreted.
            raise StrategyError(f"{self.name}: the index must be timezone-aware.")
        nan_columns = [column for column in PRICE_COLUMNS if bool(data[column].isna().any())]
        if nan_columns:
            # A NaN close silently poisons the EMA recursion from that bar on.
            raise StrategyError(
                f"{self.name}: NaN values in price column(s): {', '.join(nan_columns)}."
            )
        self._validate_bar_spacing(index)

    def calculate_indicators(self, data: pd.DataFrame) -> pd.DataFrame:
        """Attach the EMA, ATR, swing and per-bar predicate columns.

        Rounding happens here, exactly once, into companion columns; every
        comparison made downstream reads only those. The alert test, the EMA
        touch test, the session boundary and the entry-time cutoffs are all
        vectorised here so the state machine has nothing left to decide except
        the path-dependent part.

        Args:
            data: Canonical OHLCV DataFrame.

        Returns:
            A copy of ``data`` with the indicator, rounded-price and predicate
            columns added. The input frame is not modified.
        """
        params = self.params
        index = _as_datetime_index(data.index)
        enriched = data.copy()

        raw_ema = self._ema_series(data)
        enriched[EMA_COLUMN] = raw_ema
        enriched[EMA_ROUNDED] = raw_ema.round(PRICE_DECIMALS)
        enriched[OPEN_ROUNDED] = data[OPEN].round(PRICE_DECIMALS)
        enriched[HIGH_ROUNDED] = data[HIGH].round(PRICE_DECIMALS)
        enriched[LOW_ROUNDED] = data[LOW].round(PRICE_DECIMALS)
        enriched[CLOSE_ROUNDED] = data[CLOSE].round(PRICE_DECIMALS)
        enriched[ATR_COLUMN] = atr(data, period=params.atr_period, smoothing=params.atr_smoothing)

        ema_level = enriched[EMA_ROUNDED]
        highs = enriched[HIGH_ROUNDED]
        lows = enriched[LOW_ROUNDED]
        closes = enriched[CLOSE_ROUNDED]
        if self._is_short:
            # The buffered threshold is itself rounded, so the comparison stays
            # exact even when the buffer is not a whole number of points. The
            # test is strict: equality is a touch, and a touch is no setup.
            threshold = (ema_level + params.touch_buffer_points).round(PRICE_DECIMALS)
            is_alert = (closes > ema_level) & (lows > threshold)
            stretch = lows - ema_level
            touches = lows <= ema_level
            # Swings are computed on the rounded highs so the level they yield is
            # directly comparable with the other rounded columns. Buy setups take
            # their stop from the trigger candle and never consult this series,
            # so the column is not created for them at all.
            enriched[SWING_HIGH_COLUMN] = last_confirmed_swing_high(
                highs,
                left=params.swing_lookback_bars,
                right=params.swing_lookback_bars,
                search_bars=params.swing_search_bars,
            )
        else:
            threshold = (ema_level - params.touch_buffer_points).round(PRICE_DECIMALS)
            is_alert = (closes < ema_level) & (highs < threshold)
            stretch = ema_level - highs
            touches = highs >= ema_level

        enriched[IS_ALERT] = is_alert
        # Stretch is recorded for every alert candle, triggered or not: it is the
        # input to the stretch-quintile cohort that tests the strategy's stated
        # mechanism, and measuring it only on winners would beg the question.
        enriched[STRETCH_POINTS] = stretch.where(is_alert)
        enriched[TOUCHES_EMA] = touches

        session = pd.Series(index.normalize(), index=index)
        enriched[IS_SESSION_START] = session.ne(session.shift(1))
        bar_times = index.time
        enriched[IS_BEFORE_CUTOFF] = bar_times < params.no_new_entries_before
        enriched[IS_AFTER_CUTOFF] = bar_times >= params.no_new_entries_after
        return enriched

    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        """Run the state machine over the enriched frame and emit intent.

        Args:
            data: The DataFrame returned by :meth:`calculate_indicators`.

        Returns:
            A signal frame aligned to ``data.index``, carrying the four
            canonical columns plus the diagnostics needed to explain each row.

        Raises:
            StrategyError: If an armed bar is geometrically impossible, which
                means the input OHLC is corrupt.
        """
        index = _as_datetime_index(data.index)
        columns = _BarColumns.from_frame(data, is_short=self._is_short)
        result = self._run_state_machine(columns, index)
        signals = self._assemble_signals(data, columns, result)
        self._log_run(len(index), result.stats)
        return signals

    # -- parameter and data validation --------------------------------------

    def _parameter_checks(self) -> list[tuple[bool, str]]:
        """Enumerate every parameter constraint with the message for its breach.

        Returns:
            Pairs of (holds, message); a false first element is a violation.
        """
        params = self.params
        return [
            (params.ema_period >= 1, f"ema_period must be >= 1, got {params.ema_period}."),
            (params.atr_period >= 1, f"atr_period must be >= 1, got {params.atr_period}."),
            (params.warmup_bars >= 1, f"warmup_bars must be >= 1, got {params.warmup_bars}."),
            (
                params.ema_source in PRICE_COLUMNS,
                f"ema_source must be one of {PRICE_COLUMNS}, got {params.ema_source!r}.",
            ),
            (
                params.touch_buffer_points >= 0,
                f"touch_buffer_points must be >= 0, got {params.touch_buffer_points}.",
            ),
            (
                params.max_armed_bars >= 1,
                f"max_armed_bars must be >= 1, got {params.max_armed_bars}.",
            ),
            (
                params.swing_lookback_bars >= 1,
                f"swing_lookback_bars must be >= 1, got {params.swing_lookback_bars}.",
            ),
            (
                params.swing_search_bars >= params.swing_lookback_bars,
                f"swing_search_bars ({params.swing_search_bars}) must be >= "
                f"swing_lookback_bars ({params.swing_lookback_bars}).",
            ),
            (
                params.min_sl_floor_points > 0,
                f"min_sl_floor_points must be > 0, got {params.min_sl_floor_points}.",
            ),
            (
                params.min_sl_atr_multiple >= 0,
                f"min_sl_atr_multiple must be >= 0, got {params.min_sl_atr_multiple}.",
            ),
            (
                params.max_sl_points > params.min_sl_floor_points,
                f"max_sl_points ({params.max_sl_points}) must exceed min_sl_floor_points "
                f"({params.min_sl_floor_points}), otherwise every entry is skipped.",
            ),
            (params.rr_multiple > 0, f"rr_multiple must be > 0, got {params.rr_multiple}."),
            (
                params.no_new_entries_before < params.no_new_entries_after,
                f"no_new_entries_before ({params.no_new_entries_before}) must be earlier "
                f"than no_new_entries_after ({params.no_new_entries_after}).",
            ),
            (
                params.timeframe.is_intraday and params.timeframe.minutes is not None,
                f"timeframe must be intraday with a fixed minute length, got "
                f"{params.timeframe.value}.",
            ),
            (
                params.direction in (TradeDirection.LONG, TradeDirection.SHORT),
                f"direction must be LONG or SHORT, got {params.direction!r}.",
            ),
        ]

    def _validate_bar_spacing(self, index: pd.DatetimeIndex) -> None:
        """Assert the data's bar spacing matches the declared timeframe.

        Only same-session gaps are considered, and the *modal* gap is compared
        rather than every gap, because empty bins are legitimately dropped
        upstream and leave wider holes inside a session.

        Args:
            index: The frame's timezone-aware index.

        Raises:
            StrategyError: If the modal intraday gap is not the timeframe's
                minute length.
        """
        expected = self.params.timeframe.minutes
        if expected is None:
            raise StrategyError(
                f"{self.name}: timeframe {self.params.timeframe.value} has no fixed "
                f"minute length."
            )
        stamps = pd.Series(index, index=index)
        gaps = stamps.diff().dt.total_seconds() / _SECONDS_PER_MINUTE
        same_session = stamps.dt.normalize().diff() == pd.Timedelta(0)
        intraday_gaps = gaps[same_session]
        if intraday_gaps.empty:
            # Every session holds a single bar; there is no spacing to check.
            return
        modal = intraday_gaps.mode()
        if modal.empty or float(modal.iloc[0]) != float(expected):
            observed = "none" if modal.empty else f"{float(modal.iloc[0]):g}"
            raise StrategyError(
                f"{self.name}: expected {expected}-minute bars, but the modal intraday "
                f"gap is {observed} minutes."
            )

    # -- indicators ---------------------------------------------------------

    def _ema_series(self, data: pd.DataFrame) -> pd.Series:
        """Compute the EMA, continuously or reset per session.

        Continuity across sessions is the default and is load-bearing: a gap
        places price far from the carried-over EMA, which is what makes gap-open
        alert candles form by themselves with no gap-specific code. Session-end
        *alert* invalidation is a separate mechanism and does not touch the EMA.

        Args:
            data: Canonical OHLCV DataFrame.

        Returns:
            The EMA series aligned to ``data.index``.
        """
        params = self.params
        source = data[params.ema_source]
        if not params.reset_ema_daily:
            return ema(source, params.ema_period)
        index = _as_datetime_index(data.index)
        per_session = [
            ema(chunk, params.ema_period)
            for _, chunk in source.groupby(index.normalize(), sort=False)
        ]
        combined: pd.Series = pd.concat(per_session)
        return combined.reindex(source.index)

    # -- state machine ------------------------------------------------------

    def _run_state_machine(self, columns: _BarColumns, index: pd.DatetimeIndex) -> _RunResult:
        """Walk the bars once, forward, maintaining the IDLE/ARMED machine.

        All machine state is local to this call, so running the same instance
        twice over the same data produces identical output.

        Args:
            columns: The precomputed per-bar arrays.
            index: The frame's index, used only for error messages.

        Returns:
            The armed-trigger track, the emissions, and the run counters.

        Raises:
            StrategyError: If an armed bar neither triggers, nor qualifies as an
                alert, nor touches the EMA while no touch buffer is configured --
                a geometric impossibility that can only mean corrupt input.
        """
        params = self.params
        bar_count = len(index)
        armed_trigger = _nan_array(bar_count)
        emissions: list[_Emission] = []
        stats = _RunStats()

        state = _SetupState.IDLE
        alert_index = _NO_ALERT
        replacements = 0
        trigger = math.nan

        for bar in range(self.warmup_bars, bar_count):
            # Step 0: no alert survives overnight. Clearing at the first bar of
            # the next session is equivalent to clearing at the last bar of the
            # previous one, and needs no holiday calendar.
            if columns.is_session_start[bar] and state is _SetupState.ARMED:
                state = _SetupState.IDLE
                stats.session_end_invalidations += 1

            if state is _SetupState.IDLE and columns.is_alert[bar]:
                state = _SetupState.ARMED
                alert_index = bar
                trigger = float(columns.near_extreme[bar])
                replacements = 0
                stats.alerts_armed += 1

            if state is _SetupState.ARMED:
                # The alert candle cannot trigger itself, so a bar that has just
                # armed is not evaluated further. This same guard is what stops a
                # freshly armed bar from immediately "replacing" itself below.
                may_evaluate = bar > alert_index or params.allow_entry_on_alert_candle
                if may_evaluate:
                    level = float(columns.near_extreme[bar])
                    if self._breaks_trigger(level, trigger):
                        # 1. Entry wins over everything else.
                        emissions.append(
                            self._build_emission(
                                columns, alert_index, bar, trigger, replacements, stats
                            )
                        )
                        state = _SetupState.IDLE
                    elif columns.is_alert[bar]:
                        # 2. The most recent alert candle is always the active one.
                        alert_index = bar
                        trigger = level
                        replacements += 1
                        stats.replacements += 1
                    elif columns.touches_ema[bar]:
                        # 3. The stretch resolved without a trigger.
                        if params.invalidate_on_ema_touch:
                            state = _SetupState.IDLE
                            stats.ema_touch_invalidations += 1
                    elif params.touch_buffer_points == 0.0:
                        # 4a. Unreachable for clean OHLC: the near extreme stayed
                        # clear of the EMA, so the close did too, so the bar was
                        # an alert. Reaching here means the bar itself is corrupt.
                        raise StrategyError(self._corrupt_bar_message(columns, index, bar))
                    # 4b. With a buffer configured, the band between the EMA and
                    # the buffered threshold is a real state: no touch, but not
                    # enough stretch to qualify. The alert is held unchanged,
                    # because the buffer governs alert formation only and must not
                    # silently change invalidation semantics.

            # 5. Staleness, evaluated only if the alert survived steps 1-4.
            if state is _SetupState.ARMED and (bar - alert_index) > params.max_armed_bars:
                state = _SetupState.IDLE
                stats.stale_invalidations += 1

            if state is _SetupState.ARMED:
                armed_trigger[bar] = trigger

        return _RunResult(armed_trigger=armed_trigger, emissions=emissions, stats=stats)

    def _breaks_trigger(self, level: float, trigger: float) -> bool:
        """Test whether a bar's near extreme broke the resting trigger.

        The comparison is inclusive rather than strict, deliberately: the fill
        layer tests the same level inclusively, and a strategy stricter than the
        fill layer would signal trades that never fill and skip trades that do.

        Args:
            level: The bar's near extreme (sell: low, buy: high).
            trigger: The resting trigger level.

        Returns:
            ``True`` when a stop order resting at ``trigger`` would have been hit.
        """
        return level <= trigger if self._is_short else level >= trigger

    def _corrupt_bar_message(self, columns: _BarColumns, index: pd.DatetimeIndex, bar: int) -> str:
        """Describe an armed bar whose geometry cannot occur in clean data.

        Args:
            columns: The precomputed per-bar arrays.
            index: The frame's index.
            bar: Positional index of the offending bar.

        Returns:
            A message naming the timestamp and the values that contradict.
        """
        return (
            f"{self.name}: bar at {index[bar]} is neither a valid alert candle, nor a "
            f"trigger break, nor an EMA touch while ARMED. That is geometrically "
            f"impossible for consistent OHLC data, so the bar is corrupt "
            f"(open={columns.bar_open[bar]}, high={columns.bar_high[bar]}, "
            f"low={columns.bar_low[bar]}, close={columns.bar_close[bar]}, "
            f"ema={columns.ema[bar]})."
        )

    # -- entry geometry -----------------------------------------------------

    def _build_emission(
        self,
        columns: _BarColumns,
        alert_index: int,
        bar: int,
        trigger: float,
        replacements: int,
        stats: _RunStats,
    ) -> _Emission:
        """Compute the entry geometry and gates for a bar whose trigger broke.

        Args:
            columns: The precomputed per-bar arrays.
            alert_index: Positional index of the alert candle.
            bar: Positional index of the emitting bar.
            trigger: The trigger level that broke.
            replacements: Replacements accumulated in this armed chain.
            stats: Run counters, updated in place.

        Returns:
            The emission record, carrying a skip reason when a gate suppressed
            the entry.
        """
        plan = self._plan_entry(columns, alert_index, bar, trigger)
        skip_reason = self._entry_skip_reason(columns, bar, plan.risk_points)
        if skip_reason is None:
            stats.entries_emitted += 1
        else:
            stats.entries_skipped[skip_reason.value] += 1
        return _Emission(
            bar_index=bar,
            alert_index=alert_index,
            armed_bars_count=bar - alert_index,
            alert_replacements_count=replacements,
            plan=plan,
            skip_reason=skip_reason,
        )

    def _plan_entry(
        self, columns: _BarColumns, alert_index: int, bar: int, trigger: float
    ) -> _EntryPlan:
        """Derive stop and target from one final risk number.

        Both emitted levels come from ``risk_points``; the stop is re-derived
        from it rather than left at the structural level. Stopping out on floored
        risk while targeting raw risk would silently change the realised
        reward-to-risk of every trade and corrupt every statistic built on it.

        Args:
            columns: The precomputed per-bar arrays.
            alert_index: Positional index of the alert candle.
            bar: Positional index of the emitting bar.
            trigger: The trigger level that broke.

        Returns:
            The complete entry geometry.
        """
        params = self.params
        if self._is_short:
            structural_sl, sl_source = self._sell_structural_stop(columns, alert_index)
            raw_risk = structural_sl - trigger
        else:
            structural_sl, sl_source = self._buy_structural_stop(columns, alert_index, bar)
            raw_risk = trigger - structural_sl

        # The ATR of the emitting bar, not the alert bar: it is the freshest
        # information legitimately available when the order fills.
        atr_at_signal = float(columns.atr[bar])
        if math.isnan(atr_at_signal):
            atr_at_signal = 0.0
        min_sl_points = max(params.min_sl_floor_points, params.min_sl_atr_multiple * atr_at_signal)
        # The floor also rescues the degenerate case where the structural stop
        # sits on the wrong side of the trigger, which would give risk <= 0.
        risk_points = max(raw_risk, min_sl_points)
        sl_floor_applied = risk_points > raw_risk
        if sl_floor_applied:
            sl_source = SlSource.FLOOR

        if self._is_short:
            stop_loss = trigger + risk_points
            target = trigger - params.rr_multiple * risk_points
        else:
            stop_loss = trigger - risk_points
            target = trigger + params.rr_multiple * risk_points

        return _EntryPlan(
            trigger=trigger,
            structural_sl=structural_sl,
            raw_risk_points=raw_risk,
            min_sl_points=min_sl_points,
            risk_points=risk_points,
            sl_source=sl_source,
            sl_floor_applied=sl_floor_applied,
            atr_at_signal=atr_at_signal,
            stop_loss=stop_loss,
            target=target,
        )

    def _sell_structural_stop(
        self, columns: _BarColumns, alert_index: int
    ) -> tuple[float, SlSource]:
        """Take the tighter of the alert candle's high and the nearest swing high.

        A confirmed swing high can therefore only ever reduce risk, never raise
        it. When no confirmed pivot lies within the search window the alert
        candle's high is used, which is also the value a frame carrying no swing
        column degrades to.

        Args:
            columns: The precomputed per-bar arrays.
            alert_index: Positional index of the alert candle.

        Returns:
            The structural stop level and the rule that produced it.
        """
        alert_high = float(columns.bar_high[alert_index])
        swing_levels = columns.swing_high
        swing = float(swing_levels[alert_index]) if swing_levels is not None else math.nan
        if math.isnan(swing):
            swing = alert_high
        structural_sl = min(alert_high, swing)
        source = SlSource.SWING if swing < alert_high else SlSource.ALERT_EXTREME
        return structural_sl, source

    def _buy_structural_stop(
        self, columns: _BarColumns, alert_index: int, bar: int
    ) -> tuple[float, SlSource]:
        """Take the lower of the alert candle's low and the trigger candle's low.

        Note the asymmetry against the sell side, which is preserved from the
        source strategy rather than harmonised away.

        Args:
            columns: The precomputed per-bar arrays.
            alert_index: Positional index of the alert candle.
            bar: Positional index of the emitting (trigger) bar.

        Returns:
            The structural stop level and the rule that produced it.
        """
        alert_low = float(columns.bar_low[alert_index])
        trigger_low = float(columns.bar_low[bar])
        structural_sl = min(alert_low, trigger_low)
        source = SlSource.TRIGGER_CANDLE if trigger_low < alert_low else SlSource.ALERT_EXTREME
        return structural_sl, source

    def _entry_skip_reason(
        self, columns: _BarColumns, bar: int, risk_points: float
    ) -> Nifty5EmaSkipReason | None:
        """Decide whether a gate suppresses this entry.

        A suppressed entry still consumes the alert: the trigger broke, so the
        setup is spent either way. Alerts may still *form* outside the entry
        window; the cutoffs gate entries, not arming.

        Args:
            columns: The precomputed per-bar arrays.
            bar: Positional index of the emitting bar.
            risk_points: The final risk this entry would carry.

        Returns:
            The reason the entry is suppressed, or ``None`` to emit it.
        """
        if columns.is_before_cutoff[bar]:
            return Nifty5EmaSkipReason.BEFORE_CUTOFF
        if columns.is_after_cutoff[bar]:
            return Nifty5EmaSkipReason.AFTER_CUTOFF
        # Tested against final risk, not structural risk: final risk is what the
        # trade actually carries and what the target is built from, so a floor
        # that alone exceeds the maximum must not slip through.
        if risk_points > self.params.max_sl_points:
            return Nifty5EmaSkipReason.RISK_TOO_WIDE
        return None

    # -- output -------------------------------------------------------------

    def _assemble_signals(
        self, data: pd.DataFrame, columns: _BarColumns, result: _RunResult
    ) -> pd.DataFrame:
        """Build the signal frame from the state machine's output.

        Args:
            data: The indicator-enriched frame.
            columns: The precomputed per-bar arrays.
            result: The state machine's output.

        Returns:
            A signal frame aligned to ``data.index``.
        """
        index = data.index
        bar_count = len(index)
        signals = empty_signal_frame(index)
        signals[EMA_COLUMN] = data[EMA_COLUMN]
        signals[IS_ALERT] = data[IS_ALERT]
        signals[STRETCH_POINTS] = data[STRETCH_POINTS]
        signals[ARMED_TRIGGER_PRICE] = result.armed_trigger

        enter_action = (
            SignalAction.ENTER_SHORT.value if self._is_short else SignalAction.ENTER_LONG.value
        )
        action = np.full(bar_count, SignalAction.NONE.value, dtype=object)
        levels = {name: _nan_array(bar_count) for name in (TRIGGER_PRICE, STOP_LOSS, TARGET)}
        numeric = {
            name: _nan_array(bar_count)
            for name in (
                ALERT_OPEN,
                ALERT_HIGH,
                ALERT_LOW,
                ALERT_CLOSE,
                EMA_AT_ALERT,
                ARMED_BARS_COUNT,
                ALERT_REPLACEMENTS_COUNT,
                STRUCTURAL_SL_LEVEL,
                RAW_RISK_POINTS,
                MIN_SL_POINTS,
                RISK_POINTS,
                ATR_AT_SIGNAL,
                RR_PLANNED,
            )
        }
        flags = {
            name: _none_array(bar_count)
            for name in (ALERT_TIME, SL_SOURCE, SL_FLOOR_APPLIED, SKIP_REASON)
        }

        for emission in result.emissions:
            bar = emission.bar_index
            alert = emission.alert_index
            plan = emission.plan
            if emission.skip_reason is None:
                action[bar] = enter_action
                levels[TRIGGER_PRICE][bar] = plan.trigger
                levels[STOP_LOSS][bar] = plan.stop_loss
                levels[TARGET][bar] = plan.target
            else:
                flags[SKIP_REASON][bar] = emission.skip_reason.value
            flags[ALERT_TIME][bar] = index[alert]
            flags[SL_SOURCE][bar] = plan.sl_source.value
            flags[SL_FLOOR_APPLIED][bar] = plan.sl_floor_applied
            numeric[ALERT_OPEN][bar] = columns.bar_open[alert]
            numeric[ALERT_HIGH][bar] = columns.bar_high[alert]
            numeric[ALERT_LOW][bar] = columns.bar_low[alert]
            numeric[ALERT_CLOSE][bar] = columns.bar_close[alert]
            numeric[EMA_AT_ALERT][bar] = columns.ema[alert]
            numeric[ARMED_BARS_COUNT][bar] = emission.armed_bars_count
            numeric[ALERT_REPLACEMENTS_COUNT][bar] = emission.alert_replacements_count
            numeric[STRUCTURAL_SL_LEVEL][bar] = plan.structural_sl
            numeric[RAW_RISK_POINTS][bar] = plan.raw_risk_points
            numeric[MIN_SL_POINTS][bar] = plan.min_sl_points
            numeric[RISK_POINTS][bar] = plan.risk_points
            numeric[ATR_AT_SIGNAL][bar] = plan.atr_at_signal
            numeric[RR_PLANNED][bar] = self.params.rr_multiple

        signals[ACTION] = action
        for name, prices in levels.items():
            # Emitted levels are rounded to the same precision the comparisons
            # used. Rounding to the exchange tick is the execution layer's job.
            signals[name] = pd.Series(prices, index=index).round(PRICE_DECIMALS)
        for name, values in numeric.items():
            signals[name] = values
        for name, labels in flags.items():
            signals[name] = labels
        return signals

    def _log_run(self, bar_count: int, stats: _RunStats) -> None:
        """Emit one summary record for the whole pass.

        Per-bar logging is deliberately absent: it would produce hundreds of
        thousands of lines on a realistic backtest.

        Args:
            bar_count: Number of bars processed.
            stats: The run counters.
        """
        _log.debug(
            "{name}: bars={bars} alerts={alerts} replacements={replacements} "
            "ema_touch_invalidations={touch} stale_invalidations={stale} "
            "session_end_invalidations={session} entries={entries} skipped={skipped}",
            name=self.name,
            bars=bar_count,
            alerts=stats.alerts_armed,
            replacements=stats.replacements,
            touch=stats.ema_touch_invalidations,
            stale=stats.stale_invalidations,
            session=stats.session_end_invalidations,
            entries=stats.entries_emitted,
            skipped=dict(sorted(stats.entries_skipped.items())),
        )
