"""Tests for the 5 EMA mean-reversion strategy.

All fixtures are hand-built: a flat prefix of identical candles pins the EMA at
exactly 100.00 and the ATR at exactly 1.00, so every interesting bar's EMA can
be computed by hand from the recursion ``ema = (close + 2 * prev_ema) / 3``.
No real market data, no network, no randomness.
"""

from __future__ import annotations

import datetime as dt
import inspect
import re
from dataclasses import replace
from typing import Any

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from core.enums import CandleInterval, SignalAction
from market_data.schema import CLOSE, HIGH, LOW, OPEN, VOLUME
from strategies import nifty_5ema
from strategies.base import (
    ACTION,
    STOP_LOSS,
    TARGET,
    TRIGGER_PRICE,
    StrategyError,
    ensure_signal_schema,
)
from strategies.nifty_5ema import (
    ALERT_REPLACEMENTS_COUNT,
    ARMED_BARS_COUNT,
    ARMED_TRIGGER_PRICE,
    ATR_AT_SIGNAL,
    EMA_COLUMN,
    IS_ALERT,
    MIN_SL_POINTS,
    RAW_RISK_POINTS,
    RISK_POINTS,
    SKIP_REASON,
    SL_FLOOR_APPLIED,
    SL_SOURCE,
    STRETCH_POINTS,
    STRUCTURAL_SL_LEVEL,
    SWING_HIGH_COLUMN,
    Nifty5EmaParams,
    Nifty5EmaSkipReason,
    Nifty5EmaStrategy,
    SlSource,
)

# --- fixture vocabulary ----------------------------------------------------

IST = "Asia/Kolkata"
DAYS = ("2026-01-05", "2026-01-06")

# The flat candle: its close never moves the EMA (which therefore stays at
# 100.00) and its true range is exactly 1.00 (so the ATR stays at 1.00, keeping
# 0.30 * ATR far below the 10-point static floor).
FLAT_OPEN = 100.00
FLAT_HIGH = 100.50
FLAT_LOW = 99.50
FLAT_CLOSE = 100.00

BARS_PER_5MIN_SESSION = 75  # 09:15 .. 15:25
BARS_PER_15MIN_SESSION = 25  # 09:15 .. 15:15

# Tests lower the configured warmup, but the effective warmup is the max of it,
# atr_period (14) and swing_search_bars + swing_lookback_bars (22). Fixtures
# therefore place their first interesting bar at position 24.
TEST_WARMUP_BARS = 3
EFFECTIVE_WARMUP = 22
FIRST_ACTION_BAR = 24

# The standard sell alert candle: a close of 100.60 lifts the EMA from 100.00 to
# (100.60 + 2 * 100.00) / 3 = 100.20, so a low of 100.30 clears it by 0.10.
SELL_ALERT_CLOSE = 100.60
SELL_ALERT_EMA = 100.20
SELL_TRIGGER = 100.30
SELL_ALERT_HIGH = 100.80

# The standard buy alert candle: a close of 99.40 pulls the EMA to 99.80, so a
# high of 99.70 stays 0.10 clear of it.
BUY_ALERT_EMA = 99.80
BUY_TRIGGER = 99.70


# `Any` rather than `object`: dataclasses.replace cannot type-check a
# **dict[str, object] splat against Nifty5EmaParams' concrete field types.
def _sell_params(**overrides: Any) -> Nifty5EmaParams:
    base = replace(Nifty5EmaParams.sell_defaults(), warmup_bars=TEST_WARMUP_BARS)
    return replace(base, **overrides)


def _buy_params(**overrides: Any) -> Nifty5EmaParams:
    base = replace(Nifty5EmaParams.buy_defaults(), warmup_bars=TEST_WARMUP_BARS)
    return replace(base, **overrides)


def _sell_strategy(**overrides: Any) -> Nifty5EmaStrategy:
    return Nifty5EmaStrategy(_sell_params(**overrides))


def _buy_strategy(**overrides: Any) -> Nifty5EmaStrategy:
    return Nifty5EmaStrategy(_buy_params(**overrides))


def _flat_session(day: str, *, bars: int, freq: str) -> pd.DataFrame:
    index = pd.date_range(f"{day} 09:15", periods=bars, freq=freq, tz=IST, name="timestamp")
    return pd.DataFrame(
        {
            OPEN: [FLAT_OPEN] * bars,
            HIGH: [FLAT_HIGH] * bars,
            LOW: [FLAT_LOW] * bars,
            CLOSE: [FLAT_CLOSE] * bars,
            VOLUME: [0] * bars,
        },
        index=index,
    )


def _sell_frame(days: int = 1) -> pd.DataFrame:
    sessions = [_flat_session(day, bars=BARS_PER_5MIN_SESSION, freq="5min") for day in DAYS[:days]]
    return pd.concat(sessions)


def _buy_frame(days: int = 2) -> pd.DataFrame:
    sessions = [
        _flat_session(day, bars=BARS_PER_15MIN_SESSION, freq="15min") for day in DAYS[:days]
    ]
    return pd.concat(sessions)


def _set_bar(
    frame: pd.DataFrame,
    position: int,
    *,
    bar_open: float,
    high: float,
    low: float,
    close: float,
) -> None:
    frame.loc[frame.index[position], [OPEN, HIGH, LOW, CLOSE]] = [bar_open, high, low, close]


def _arm_sell(frame: pd.DataFrame, position: int, *, high: float = SELL_ALERT_HIGH) -> None:
    """Write the standard sell alert candle; the previous EMA must be 100.00."""
    _set_bar(
        frame,
        position,
        bar_open=100.40,
        high=high,
        low=SELL_TRIGGER,
        close=SELL_ALERT_CLOSE,
    )


def _break_sell_trigger(frame: pd.DataFrame, position: int, *, low: float = 100.00) -> None:
    _set_bar(frame, position, bar_open=100.35, high=100.45, low=low, close=100.10)


def _arm_buy(frame: pd.DataFrame, position: int, *, low: float = 95.70) -> None:
    """Write the standard buy alert candle; the previous EMA must be 100.00."""
    _set_bar(frame, position, bar_open=99.50, high=BUY_TRIGGER, low=low, close=99.40)


def _break_buy_trigger(frame: pd.DataFrame, position: int, *, low: float = 99.50) -> None:
    _set_bar(frame, position, bar_open=99.60, high=100.00, low=low, close=99.90)


def _sell_chain_frame() -> pd.DataFrame:
    """Three consecutive sell alerts (rising lows) followed by a trigger break."""
    frame = _sell_frame()
    _arm_sell(frame, 24)  # EMA 100.20, trigger 100.30
    # EMA (101.40 + 2 * 100.20) / 3 = 100.60; low 100.70 clears it and sits above
    # the previous trigger, so it replaces rather than triggers.
    _set_bar(frame, 25, bar_open=100.80, high=101.60, low=100.70, close=101.40)
    # EMA (102.20 + 2 * 100.60) / 3 = 101.13; low 101.20 clears it.
    _set_bar(frame, 26, bar_open=101.30, high=102.40, low=101.20, close=102.20)
    # Breaks the newest trigger of 101.20.
    _set_bar(frame, 27, bar_open=101.40, high=101.50, low=101.00, close=101.00)
    return frame


def _ema_touch_frame() -> pd.DataFrame:
    """An armed alert, then an EMA touch, then a bar that would have triggered."""
    frame = _sell_frame()
    _arm_sell(frame, 24)  # EMA 100.20, trigger 100.30
    # EMA (101.10 + 2 * 100.20) / 3 = 100.50; low 100.40 misses the trigger but
    # reaches the EMA.
    _set_bar(frame, 25, bar_open=100.50, high=101.30, low=100.40, close=101.10)
    # Would have broken the trigger of 100.30 had the alert survived.
    _set_bar(frame, 26, bar_open=101.00, high=101.20, low=100.00, close=100.20)
    return frame


def _held_through_touches_frame() -> pd.DataFrame:
    """An alert armed through four EMA touches, then a bar breaking its trigger."""
    frame = _sell_frame()
    _arm_sell(frame, 24)  # EMA 100.20, trigger 100.30
    for position in range(25, 29):
        # EMA climbs 100.50 -> 100.70 -> 100.83 -> 100.92, always at or above the
        # 100.40 low, so each bar touches without triggering or re-alerting.
        _set_bar(frame, position, bar_open=101.00, high=101.30, low=100.40, close=101.10)
    _set_bar(frame, 29, bar_open=101.00, high=101.20, low=100.00, close=100.50)
    return frame


def _overnight_frame() -> pd.DataFrame:
    """A day-1 closing alert, then a day-2 opening alert with a lower low."""
    frame = _sell_frame(days=2)
    last = BARS_PER_5MIN_SESSION - 1
    # EMA (103.00 + 2 * 100.00) / 3 = 101.00; low 101.50 clears it.
    _set_bar(frame, last, bar_open=101.60, high=103.50, low=101.50, close=103.00)
    # EMA (101.20 + 2 * 101.00) / 3 = 101.07; low 101.10 clears it and is below
    # the previous session's trigger of 101.50.
    _set_bar(frame, last + 1, bar_open=101.15, high=101.60, low=101.10, close=101.20)
    return frame


def _swing_frame(*, alert_at: int) -> pd.DataFrame:
    """Two swing-high pivots, with the alert candle placed after one of them.

    The pivot at bar 26 (118.00) confirms at bar 28; the pivot at bar 30
    (130.00) confirms at bar 32. An alert at bar 31 may therefore use only the
    older pivot, while one at bar 32 may use the newer one.
    """
    frame = _sell_frame()
    _set_bar(frame, 26, bar_open=FLAT_OPEN, high=118.00, low=FLAT_LOW, close=FLAT_CLOSE)
    _set_bar(frame, 30, bar_open=FLAT_OPEN, high=130.00, low=FLAT_LOW, close=FLAT_CLOSE)
    _arm_sell(frame, alert_at, high=125.00)
    _break_sell_trigger(frame, alert_at + 1)
    return frame


# ---------------------------------------------------------------------------
# Required unit tests, in-scope subset
# ---------------------------------------------------------------------------


def test_a_low_exactly_on_the_ema_is_not_an_alert() -> None:
    frame = _sell_frame()
    _set_bar(
        frame,
        FIRST_ACTION_BAR,
        bar_open=100.30,
        high=100.80,
        low=SELL_ALERT_EMA,
        close=SELL_ALERT_CLOSE,
    )

    signals = _sell_strategy().run(frame)

    assert not bool(signals[IS_ALERT].iloc[FIRST_ACTION_BAR])
    assert np.isnan(signals[ARMED_TRIGGER_PRICE].iloc[FIRST_ACTION_BAR])


def test_a_low_five_paise_above_the_ema_is_an_alert() -> None:
    frame = _sell_frame()
    _set_bar(
        frame,
        FIRST_ACTION_BAR,
        bar_open=100.30,
        high=100.80,
        low=100.25,
        close=SELL_ALERT_CLOSE,
    )

    signals = _sell_strategy().run(frame)

    assert bool(signals[IS_ALERT].iloc[FIRST_ACTION_BAR])
    assert signals[ARMED_TRIGGER_PRICE].iloc[FIRST_ACTION_BAR] == pytest.approx(100.25)
    assert signals[STRETCH_POINTS].iloc[FIRST_ACTION_BAR] == pytest.approx(0.05)


def test_only_the_newest_of_three_alert_candles_is_active() -> None:
    signals = _sell_strategy().run(_sell_chain_frame())

    armed = signals[ARMED_TRIGGER_PRICE]
    assert armed.iloc[24] == pytest.approx(100.30)
    assert armed.iloc[25] == pytest.approx(100.70)
    assert armed.iloc[26] == pytest.approx(101.20)
    assert signals[ACTION].iloc[27] == SignalAction.ENTER_SHORT.value
    assert signals[TRIGGER_PRICE].iloc[27] == pytest.approx(101.20)
    assert signals[ALERT_REPLACEMENTS_COUNT].iloc[27] == 2
    assert signals[ARMED_BARS_COUNT].iloc[27] == 1


def test_an_ema_touch_disarms_the_alert() -> None:
    signals = _sell_strategy().run(_ema_touch_frame())

    assert np.isnan(signals[ARMED_TRIGGER_PRICE].iloc[25])
    assert (signals[ACTION] == SignalAction.NONE.value).all()
    assert signals[SKIP_REASON].isna().all()


def test_reading_b_keeps_the_alert_armed_through_an_ema_touch() -> None:
    signals = _sell_strategy(invalidate_on_ema_touch=False).run(_ema_touch_frame())

    assert signals[ARMED_TRIGGER_PRICE].iloc[25] == pytest.approx(SELL_TRIGGER)
    assert signals[ACTION].iloc[26] == SignalAction.ENTER_SHORT.value
    assert signals[TRIGGER_PRICE].iloc[26] == pytest.approx(SELL_TRIGGER)


def test_an_alert_armed_past_max_armed_bars_is_discarded() -> None:
    strategy = _sell_strategy(invalidate_on_ema_touch=False, max_armed_bars=3)

    signals = strategy.run(_held_through_touches_frame())

    armed = signals[ARMED_TRIGGER_PRICE]
    assert armed.iloc[25:28].notna().all()
    assert np.isnan(armed.iloc[28])
    assert (signals[ACTION] == SignalAction.NONE.value).all()


def test_a_held_alert_can_still_fire_inside_the_staleness_bound() -> None:
    strategy = _sell_strategy(invalidate_on_ema_touch=False)

    signals = strategy.run(_held_through_touches_frame())

    assert signals[ACTION].iloc[29] == SignalAction.ENTER_SHORT.value
    assert signals[ARMED_BARS_COUNT].iloc[29] == 5


def test_a_gap_through_the_trigger_still_signals_at_the_planned_level() -> None:
    frame = _sell_frame()
    _arm_sell(frame, 24)
    _set_bar(frame, 25, bar_open=99.00, high=99.20, low=98.50, close=98.80)

    signals = _sell_strategy().run(frame)

    # The strategy emits planned levels only; recomputing risk from the actual
    # gap fill belongs to the execution layer and is deliberately not asserted.
    assert signals[ACTION].iloc[25] == SignalAction.ENTER_SHORT.value
    assert signals[TRIGGER_PRICE].iloc[25] == pytest.approx(SELL_TRIGGER)


def test_final_risk_above_max_sl_points_skips_and_consumes_the_alert() -> None:
    frame = _sell_frame()
    _arm_sell(frame, 24, high=145.00)  # structural risk 44.70 > max_sl_points
    _break_sell_trigger(frame, 25)
    _set_bar(frame, 26, bar_open=100.20, high=100.30, low=99.00, close=99.50)

    signals = _sell_strategy().run(frame)

    assert signals[ACTION].iloc[25] == SignalAction.NONE.value
    assert signals[[TRIGGER_PRICE, STOP_LOSS, TARGET]].iloc[25].isna().all()
    assert signals[SKIP_REASON].iloc[25] == Nifty5EmaSkipReason.RISK_TOO_WIDE
    assert signals[RISK_POINTS].iloc[25] == pytest.approx(44.70)
    # The alert is spent even though no entry was emitted.
    assert signals[ACTION].iloc[26] == SignalAction.NONE.value


def test_the_floor_lifts_four_point_risk_to_ten_and_the_target_to_thirty() -> None:
    frame = _sell_frame()
    _arm_sell(frame, 24, high=104.30)  # structural risk 104.30 - 100.30 = 4.00
    _break_sell_trigger(frame, 25)

    signals = _sell_strategy().run(frame)

    assert signals[RAW_RISK_POINTS].iloc[25] == pytest.approx(4.00)
    assert signals[MIN_SL_POINTS].iloc[25] == pytest.approx(10.00)
    assert signals[RISK_POINTS].iloc[25] == pytest.approx(10.00)
    assert signals[SL_FLOOR_APPLIED].iloc[25] is True
    assert signals[SL_SOURCE].iloc[25] == SlSource.FLOOR
    assert signals[STOP_LOSS].iloc[25] == pytest.approx(SELL_TRIGGER + 10.00)
    assert signals[TARGET].iloc[25] == pytest.approx(SELL_TRIGGER - 30.00)


def test_the_buy_side_mirrors_the_floored_geometry() -> None:
    frame = _buy_frame()
    _arm_buy(frame, 30)  # structural risk 99.70 - 95.70 = 4.00
    _break_buy_trigger(frame, 31)

    signals = _buy_strategy().run(frame)

    assert signals[ACTION].iloc[31] == SignalAction.ENTER_LONG.value
    assert signals[RAW_RISK_POINTS].iloc[31] == pytest.approx(4.00)
    assert signals[RISK_POINTS].iloc[31] == pytest.approx(10.00)
    assert signals[SL_SOURCE].iloc[31] == SlSource.FLOOR
    assert signals[STOP_LOSS].iloc[31] == pytest.approx(BUY_TRIGGER - 10.00)
    assert signals[TARGET].iloc[31] == pytest.approx(BUY_TRIGGER + 30.00)


def test_the_ema_carries_across_the_session_boundary() -> None:
    frame = _overnight_frame()
    strategy = _sell_strategy()
    last = BARS_PER_5MIN_SESSION - 1
    alpha = 2 / (strategy.params.ema_period + 1)

    enriched = strategy.calculate_indicators(frame)

    expected = alpha * frame[CLOSE].iloc[last + 1] + (1 - alpha) * enriched[EMA_COLUMN].iloc[last]
    assert enriched[EMA_COLUMN].iloc[last + 1] == pytest.approx(expected, abs=1e-9)


def test_reset_ema_daily_reseeds_on_the_first_bar_of_each_session() -> None:
    frame = _overnight_frame()
    last = BARS_PER_5MIN_SESSION - 1

    enriched = _sell_strategy(reset_ema_daily=True).calculate_indicators(frame)

    assert enriched[EMA_COLUMN].iloc[last + 1] == pytest.approx(frame[CLOSE].iloc[last + 1])


def test_the_session_boundary_disarms_without_disturbing_the_ema() -> None:
    frame = _overnight_frame()
    last = BARS_PER_5MIN_SESSION - 1

    signals = _sell_strategy().run(frame)

    # Day 1's alert was armed at 101.50 and day 2 opens below it, yet nothing is
    # signalled on that opening bar: the alert did not survive the night.
    assert signals[ARMED_TRIGGER_PRICE].iloc[last] == pytest.approx(101.50)
    assert signals[ACTION].iloc[last + 1] == SignalAction.NONE.value
    assert pd.isna(signals[SKIP_REASON].iloc[last + 1])
    # The EMA, however, is untouched by that reset.
    assert signals[EMA_COLUMN].iloc[last + 1] == pytest.approx(101.0667, abs=1e-3)


# ---------------------------------------------------------------------------
# Look-ahead checks
# ---------------------------------------------------------------------------


def test_truncating_the_input_does_not_change_the_surviving_signals() -> None:
    frame = _sell_chain_frame()
    cut = 40

    full = _sell_strategy().run(frame)
    truncated = _sell_strategy().run(frame.iloc[:cut])

    assert_frame_equal(full.iloc[:cut], truncated)


def test_mutating_a_later_bar_leaves_earlier_rows_unchanged() -> None:
    frame = _sell_chain_frame()
    mutated = frame.copy()
    # Bar 26 is a swing-high pivot in the original and not one here, but that
    # pivot is only knowable from bar 28 onward, so rows 0..27 must be identical.
    _set_bar(mutated, 28, bar_open=120.00, high=125.00, low=118.00, close=122.00)

    base = _sell_strategy().run(frame)
    after = _sell_strategy().run(mutated)

    assert_frame_equal(base.iloc[:28], after.iloc[:28])


def test_the_alert_candle_cannot_trigger_itself() -> None:
    frame = _overnight_frame()
    first_of_day_two = BARS_PER_5MIN_SESSION

    signals = _sell_strategy(no_new_entries_before=dt.time(9, 15)).run(frame)

    assert bool(signals[IS_ALERT].iloc[first_of_day_two])
    assert signals[ACTION].iloc[first_of_day_two] == SignalAction.NONE.value
    assert signals[ARMED_TRIGGER_PRICE].iloc[first_of_day_two] == pytest.approx(101.10)


def test_allow_entry_on_alert_candle_lets_the_alert_trigger_itself() -> None:
    frame = _overnight_frame()
    first_of_day_two = BARS_PER_5MIN_SESSION
    strategy = _sell_strategy(
        allow_entry_on_alert_candle=True, no_new_entries_before=dt.time(9, 15)
    )

    signals = strategy.run(frame)

    assert signals[ACTION].iloc[first_of_day_two] == SignalAction.ENTER_SHORT.value
    assert signals[TRIGGER_PRICE].iloc[first_of_day_two] == pytest.approx(101.10)
    assert signals[ARMED_BARS_COUNT].iloc[first_of_day_two] == 0


def test_an_unconfirmed_swing_high_is_not_used() -> None:
    # The 130.00 pivot forms at bar 30 but is not knowable until bar 32, so an
    # alert at bar 31 must fall back to the older, already confirmed 118.00.
    signals = _sell_strategy().run(_swing_frame(alert_at=31))

    assert signals[ACTION].iloc[32] == SignalAction.ENTER_SHORT.value
    assert signals[SL_SOURCE].iloc[32] == SlSource.SWING
    assert signals[STRUCTURAL_SL_LEVEL].iloc[32] == pytest.approx(118.00)
    assert signals[RAW_RISK_POINTS].iloc[32] == pytest.approx(17.70)


def test_a_swing_high_becomes_usable_on_its_confirmation_bar() -> None:
    # An alert at bar 32 does see the 130.00 pivot, which no longer undercuts the
    # alert candle's own high, so the alert extreme becomes the tighter stop.
    signals = _sell_strategy().run(_swing_frame(alert_at=32))

    assert signals[ACTION].iloc[33] == SignalAction.ENTER_SHORT.value
    assert signals[SL_SOURCE].iloc[33] == SlSource.ALERT_EXTREME
    assert signals[STRUCTURAL_SL_LEVEL].iloc[33] == pytest.approx(125.00)


def test_the_strategy_module_never_shifts_a_series_forward() -> None:
    source = inspect.getsource(nifty_5ema)

    assert "shift(-" not in source
    assert re.search(r"shift\(\s*-", source) is None


# ---------------------------------------------------------------------------
# Contract, determinism and configuration
# ---------------------------------------------------------------------------


def test_running_the_same_instance_twice_gives_identical_frames() -> None:
    frame = _sell_chain_frame()
    strategy = _sell_strategy()

    assert_frame_equal(strategy.run(frame), strategy.run(frame))


def test_calculate_indicators_does_not_mutate_its_input() -> None:
    frame = _sell_chain_frame()
    original = frame.copy()

    _sell_strategy().calculate_indicators(frame)

    assert_frame_equal(frame, original)


def test_the_signal_frame_honours_the_contract() -> None:
    frame = _sell_chain_frame()

    signals = _sell_strategy().run(frame)

    ensure_signal_schema(signals)
    assert signals.index.equals(frame.index)
    assert set(signals[ACTION].unique()) <= {
        SignalAction.NONE.value,
        SignalAction.ENTER_SHORT.value,
    }
    assert (signals[ACTION] == SignalAction.ENTER_SHORT.value).any()


def test_the_buy_setup_emits_only_long_intent() -> None:
    frame = _buy_frame()
    _arm_buy(frame, 30)
    _break_buy_trigger(frame, 31)

    signals = _buy_strategy().run(frame)

    assert set(signals[ACTION].unique()) <= {
        SignalAction.NONE.value,
        SignalAction.ENTER_LONG.value,
    }


def test_the_warmup_prefix_emits_nothing_and_arms_nothing() -> None:
    frame = _sell_frame()
    _arm_sell(frame, 3)  # a textbook alert, but deep inside the warmup
    _break_sell_trigger(frame, 4)
    _arm_sell(frame, 55)
    _break_sell_trigger(frame, 56)
    strategy = _sell_strategy(warmup_bars=50)

    signals = strategy.run(frame)

    assert strategy.warmup_bars == 50
    assert bool(signals[IS_ALERT].iloc[3])
    assert (signals[ACTION].iloc[:50] == SignalAction.NONE.value).all()
    assert signals[ARMED_TRIGGER_PRICE].iloc[:50].isna().all()
    assert signals[ACTION].iloc[56] == SignalAction.ENTER_SHORT.value


def test_the_effective_warmup_covers_the_slowest_indicator() -> None:
    assert _sell_strategy(warmup_bars=1).warmup_bars == EFFECTIVE_WARMUP


def test_the_instance_name_and_timeframe_reflect_the_configuration() -> None:
    assert _sell_strategy().name == "nifty_5ema_sell_5m"
    assert _buy_strategy().name == "nifty_5ema_buy_15m"
    assert _sell_strategy().timeframe is CandleInterval.MIN_5
    assert _buy_strategy().timeframe is CandleInterval.MIN_15


@pytest.mark.parametrize(
    "overrides",
    [
        {"ema_period": 0},
        {"atr_period": 0},
        {"warmup_bars": 0},
        {"ema_source": VOLUME},
        {"touch_buffer_points": -1.0},
        {"max_armed_bars": 0},
        {"swing_lookback_bars": 0},
        {"swing_search_bars": 1, "swing_lookback_bars": 2},
        {"min_sl_floor_points": 0.0},
        {"min_sl_atr_multiple": -0.10},
        {"max_sl_points": 10.0},
        {"rr_multiple": 0.0},
        {"no_new_entries_before": dt.time(15, 30)},
        {"timeframe": CandleInterval.DAY_1},
    ],
)
def test_invalid_parameters_are_rejected(overrides: dict[str, object]) -> None:
    with pytest.raises(StrategyError):
        _sell_strategy(**overrides).initialize()


def test_validate_rejects_a_timezone_naive_index() -> None:
    frame = _sell_frame().tz_localize(None)

    with pytest.raises(StrategyError, match="timezone-aware"):
        _sell_strategy().validate(frame)


def test_validate_rejects_duplicate_timestamps() -> None:
    frame = _sell_frame()
    stamps = frame.index.to_list()
    stamps[30] = stamps[29]
    frame.index = pd.DatetimeIndex(stamps, name="timestamp")

    with pytest.raises(StrategyError, match="duplicate"):
        _sell_strategy().validate(frame)


def test_validate_rejects_an_unsorted_index() -> None:
    frame = _sell_frame().iloc[::-1]

    with pytest.raises(StrategyError, match="increasing"):
        _sell_strategy().validate(frame)


def test_validate_rejects_a_nan_price() -> None:
    frame = _sell_frame()
    frame.loc[frame.index[30], CLOSE] = np.nan

    with pytest.raises(StrategyError, match="NaN"):
        _sell_strategy().validate(frame)


def test_validate_rejects_a_frame_shorter_than_the_warmup() -> None:
    frame = _sell_frame().iloc[:10]

    with pytest.raises(StrategyError, match="warmup history"):
        _sell_strategy().validate(frame)


def test_validate_rejects_the_wrong_bar_spacing() -> None:
    with pytest.raises(StrategyError, match="5-minute bars"):
        _sell_strategy().validate(_buy_frame())


# ---------------------------------------------------------------------------
# Entry gates, branch 4, and the sell/buy asymmetry
# ---------------------------------------------------------------------------


def test_an_entry_at_the_closing_cutoff_is_skipped() -> None:
    frame = _sell_frame()
    _arm_sell(frame, 68)
    _break_sell_trigger(frame, 69)
    _set_bar(frame, 70, bar_open=100.20, high=100.30, low=99.00, close=99.50)

    signals = _sell_strategy().run(frame)

    assert frame.index[69].time() == dt.time(15, 0)
    assert signals[ACTION].iloc[69] == SignalAction.NONE.value
    assert signals[SKIP_REASON].iloc[69] == Nifty5EmaSkipReason.AFTER_CUTOFF
    assert signals[[TRIGGER_PRICE, STOP_LOSS, TARGET]].iloc[69].isna().all()
    assert signals[ACTION].iloc[70] == SignalAction.NONE.value


def test_an_entry_in_the_last_eligible_bar_is_emitted() -> None:
    frame = _sell_frame()
    _arm_sell(frame, 67)
    _break_sell_trigger(frame, 68)

    signals = _sell_strategy().run(frame)

    assert frame.index[68].time() == dt.time(14, 55)
    assert signals[ACTION].iloc[68] == SignalAction.ENTER_SHORT.value


def test_an_entry_before_the_opening_cutoff_is_skipped() -> None:
    # With the 09:20 default this gate can only bite on a session's first bar,
    # which cannot host an entry anyway, so the cutoff is moved to make the
    # branch observable.
    frame = _sell_frame()
    _arm_sell(frame, 30)
    _break_sell_trigger(frame, 31)

    signals = _sell_strategy(no_new_entries_before=dt.time(12, 0)).run(frame)

    assert frame.index[31].time() == dt.time(11, 50)
    assert signals[ACTION].iloc[31] == SignalAction.NONE.value
    assert signals[SKIP_REASON].iloc[31] == Nifty5EmaSkipReason.BEFORE_CUTOFF


def test_a_corrupt_bar_while_armed_is_reported_with_its_timestamp() -> None:
    frame = _sell_frame()
    _arm_sell(frame, 24)
    # Close below low: impossible geometry, so the bar is neither a trigger
    # break, nor a valid alert, nor an EMA touch.
    _set_bar(frame, 25, bar_open=100.60, high=100.70, low=100.50, close=100.10)

    with pytest.raises(StrategyError) as excinfo:
        _sell_strategy().run(frame)

    assert str(frame.index[25]) in str(excinfo.value)


def test_a_bar_inside_the_touch_buffer_band_holds_the_alert() -> None:
    frame = _sell_frame()
    # EMA (110.00 + 2 * 100.00) / 3 = 103.33; with a 5-point buffer the alert
    # needs a low above 108.33.
    _set_bar(frame, 24, bar_open=109.00, high=110.50, low=108.50, close=110.00)
    # EMA 105.56: the low of 109.00 neither touches it nor clears the 110.56
    # buffered threshold, so it lands in the band and must not raise.
    _set_bar(frame, 25, bar_open=109.50, high=110.50, low=109.00, close=110.00)

    signals = _sell_strategy(touch_buffer_points=5.0).run(frame)

    assert signals[ARMED_TRIGGER_PRICE].iloc[24] == pytest.approx(108.50)
    assert signals[ARMED_TRIGGER_PRICE].iloc[25] == pytest.approx(108.50)
    assert signals[ACTION].iloc[24] == SignalAction.NONE.value
    assert signals[ACTION].iloc[25] == SignalAction.NONE.value


def test_the_buy_setup_stops_on_the_trigger_candle_and_ignores_swings() -> None:
    frame = _buy_frame()
    _arm_buy(frame, 30, low=99.00)
    _break_buy_trigger(frame, 31, low=84.00)
    strategy = _buy_strategy()

    enriched = strategy.calculate_indicators(frame)
    signals = strategy.generate_signals(enriched)

    assert SWING_HIGH_COLUMN not in enriched.columns
    assert signals[SL_SOURCE].iloc[31] == SlSource.TRIGGER_CANDLE
    assert signals[STRUCTURAL_SL_LEVEL].iloc[31] == pytest.approx(84.00)
    assert signals[RAW_RISK_POINTS].iloc[31] == pytest.approx(15.70)
    assert signals[STOP_LOSS].iloc[31] == pytest.approx(84.00)


def test_the_sell_setup_computes_a_swing_series() -> None:
    enriched = _sell_strategy().calculate_indicators(_sell_frame())

    assert SWING_HIGH_COLUMN in enriched.columns


def test_sell_triggers_only_rise_across_a_replacement_chain() -> None:
    signals = _sell_strategy().run(_sell_chain_frame())

    chain = signals[ARMED_TRIGGER_PRICE].iloc[24:27].to_numpy(dtype=float)
    assert np.all(np.diff(chain) >= 0)


def test_buy_triggers_only_fall_across_a_replacement_chain() -> None:
    frame = _buy_frame()
    _arm_buy(frame, 30)  # EMA 99.80, trigger 99.70
    # EMA (98.60 + 2 * 99.80) / 3 = 99.40; a high of 99.30 clears it downward and
    # stays under the previous trigger, so it replaces rather than triggers.
    _set_bar(frame, 31, bar_open=99.20, high=99.30, low=98.50, close=98.60)
    _set_bar(frame, 32, bar_open=99.00, high=99.50, low=98.90, close=99.40)

    signals = _buy_strategy().run(frame)

    chain = signals[ARMED_TRIGGER_PRICE].iloc[30:32].to_numpy(dtype=float)
    assert np.all(np.diff(chain) <= 0)
    assert signals[ACTION].iloc[32] == SignalAction.ENTER_LONG.value
    assert signals[ALERT_REPLACEMENTS_COUNT].iloc[32] == 1


def test_the_volatility_floor_stays_static_when_the_atr_is_small() -> None:
    frame = _sell_frame()
    _arm_sell(frame, 24, high=104.30)
    _break_sell_trigger(frame, 25)

    signals = _sell_strategy().run(frame)

    # The flat prefix pins the ATR near 1.00, so the volatility term (0.30 x ATR)
    # never displaces the 10-point static floor.
    assert signals[ATR_AT_SIGNAL].iloc[25] == pytest.approx(1.19, abs=1e-2)
    assert signals[MIN_SL_POINTS].iloc[25] == pytest.approx(10.00)
