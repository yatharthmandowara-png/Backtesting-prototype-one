"""Tests for the indicator engine: EMA, ATR, and confirmed swing pivots."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from indicators.atr import DEFAULT_ATR_PERIOD, AtrSmoothing, atr, true_range
from indicators.ema import ema
from indicators.swings import (
    last_confirmed_swing_high,
    last_confirmed_swing_low,
    swing_high_pivots,
    swing_low_pivots,
)
from market_data.exceptions import SchemaError


def _ohlcv(highs: list[float], lows: list[float], closes: list[float]) -> pd.DataFrame:
    index = pd.date_range("2026-01-01 09:15", periods=len(closes), freq="5min", name="timestamp")
    return pd.DataFrame(
        {
            "open": closes,
            "high": highs,
            "low": lows,
            "close": closes,
            "volume": [0] * len(closes),
        },
        index=index,
    )


# ---------------------------------------------------------------------------
# EMA
# ---------------------------------------------------------------------------


def test_ema_matches_the_recursive_definition() -> None:
    # alpha = 2 / (5 + 1) = 1/3; seeded with the first close.
    closes = pd.Series([10.0, 11.0, 12.0])
    alpha = 2 / 6
    expected = [10.0, alpha * 11.0 + (1 - alpha) * 10.0]
    expected.append(alpha * 12.0 + (1 - alpha) * expected[1])

    result = ema(closes, period=5)

    assert result.tolist() == pytest.approx(expected)


def test_ema_seeds_on_the_first_value() -> None:
    assert ema(pd.Series([42.0, 1.0, 2.0]), period=5).iloc[0] == 42.0


def test_ema_of_a_flat_series_is_that_constant() -> None:
    assert ema(pd.Series([100.0] * 20), period=5).tolist() == pytest.approx([100.0] * 20)


def test_ema_uses_no_future_data() -> None:
    """Truncating the input must not change the EMA of the surviving bars."""
    closes = pd.Series([10.0, 12.0, 11.0, 15.0, 14.0, 9.0])
    full = ema(closes, period=5)
    truncated = ema(closes.iloc[:4], period=5)

    assert truncated.tolist() == pytest.approx(full.iloc[:4].tolist())


def test_ema_rejects_a_period_below_one() -> None:
    with pytest.raises(ValueError, match="period must be >= 1"):
        ema(pd.Series([1.0]), period=0)


# ---------------------------------------------------------------------------
# ATR
# ---------------------------------------------------------------------------


def test_true_range_takes_the_widest_of_the_three_measures() -> None:
    frame = _ohlcv(highs=[105.0, 120.0], lows=[95.0, 118.0], closes=[100.0, 119.0])

    result = true_range(frame)

    # Bar 0 has no previous close, so it falls back to high - low.
    assert result.iloc[0] == pytest.approx(10.0)
    # Bar 1 gaps up: high(120) - prev_close(100) = 20 beats its own range of 2.
    assert result.iloc[1] == pytest.approx(20.0)


def test_atr_of_constant_ranges_equals_that_range() -> None:
    highs = [102.0] * 30
    lows = [98.0] * 30
    closes = [100.0] * 30

    result = atr(_ohlcv(highs, lows, closes), period=DEFAULT_ATR_PERIOD)

    assert result.iloc[-1] == pytest.approx(4.0)


def test_atr_smoothing_methods_differ() -> None:
    highs = [100.0 + i for i in range(30)]
    lows = [95.0 + i * 0.5 for i in range(30)]
    closes = [98.0 + i * 0.8 for i in range(30)]
    frame = _ohlcv(highs, lows, closes)

    wilder = atr(frame, smoothing=AtrSmoothing.WILDER).iloc[-1]
    exponential = atr(frame, smoothing=AtrSmoothing.EMA).iloc[-1]
    simple = atr(frame, smoothing=AtrSmoothing.SMA).iloc[-1]

    assert wilder != pytest.approx(exponential)
    assert simple == pytest.approx(
        true_range(frame).iloc[-DEFAULT_ATR_PERIOD:].mean()
    )


def test_atr_sma_leaves_a_nan_warmup_prefix() -> None:
    frame = _ohlcv([102.0] * 20, [98.0] * 20, [100.0] * 20)

    result = atr(frame, period=DEFAULT_ATR_PERIOD, smoothing=AtrSmoothing.SMA)

    assert result.iloc[: DEFAULT_ATR_PERIOD - 1].isna().all()
    assert not math.isnan(result.iloc[DEFAULT_ATR_PERIOD - 1])


def test_atr_rejects_a_period_below_one() -> None:
    with pytest.raises(ValueError, match="period must be >= 1"):
        atr(_ohlcv([1.0], [1.0], [1.0]), period=0)


def test_atr_rejects_a_frame_missing_price_columns() -> None:
    index = pd.date_range("2026-01-01", periods=2, freq="5min", name="timestamp")
    with pytest.raises(SchemaError):
        atr(pd.DataFrame({"close": [1.0, 2.0]}, index=index))


# ---------------------------------------------------------------------------
# Swing pivots
# ---------------------------------------------------------------------------


def test_swing_high_pivot_is_detected_at_its_own_bar() -> None:
    highs = pd.Series([1.0, 2.0, 5.0, 3.0, 2.5, 2.0])

    assert swing_high_pivots(highs, left=2, right=2).tolist() == [
        False,
        False,
        True,
        False,
        False,
        False,
    ]


def test_swing_low_pivot_is_detected_at_its_own_bar() -> None:
    lows = pd.Series([5.0, 4.0, 1.0, 3.0, 3.5, 4.0])

    assert swing_low_pivots(lows, left=2, right=2).tolist() == [
        False,
        False,
        True,
        False,
        False,
        False,
    ]


def test_equal_highs_do_not_form_a_pivot() -> None:
    """Comparisons are strict, so a flat top is not a swing high."""
    highs = pd.Series([1.0, 2.0, 5.0, 5.0, 2.0, 1.0])

    assert not swing_high_pivots(highs, left=2, right=2).any()


def test_confirmed_swing_high_is_withheld_until_its_confirmation_bar() -> None:
    """The §5.5 look-ahead guard: a pivot at bar 2 is unusable before bar 4."""
    highs = pd.Series([1.0, 2.0, 5.0, 3.0, 2.5, 2.0])

    result = last_confirmed_swing_high(highs, left=2, right=2)

    assert result.iloc[:4].isna().all()
    assert result.iloc[4] == pytest.approx(5.0)
    assert result.iloc[5] == pytest.approx(5.0)


def test_confirmed_swing_low_is_withheld_until_its_confirmation_bar() -> None:
    lows = pd.Series([5.0, 4.0, 1.0, 3.0, 3.5, 4.0])

    result = last_confirmed_swing_low(lows, left=2, right=2)

    assert result.iloc[:4].isna().all()
    assert result.iloc[4] == pytest.approx(1.0)


def test_a_stale_pivot_falls_out_of_the_search_window() -> None:
    highs = pd.Series([1.0, 2.0, 5.0, 3.0, 2.5] + [2.0] * 10)

    result = last_confirmed_swing_high(highs, left=2, right=2, search_bars=4)

    # Pivot sits at bar 2; it is visible from bar 4 and stale once bar - 2 > 4.
    assert result.iloc[4] == pytest.approx(5.0)
    assert result.iloc[6] == pytest.approx(5.0)
    assert result.iloc[7:].isna().all()


def test_a_later_pivot_replaces_an_earlier_one() -> None:
    highs = pd.Series([1.0, 2.0, 5.0, 3.0, 2.5, 4.0, 9.0, 4.5, 4.0, 3.0])

    result = last_confirmed_swing_high(highs, left=2, right=2, search_bars=20)

    assert result.iloc[4] == pytest.approx(5.0)
    # The bar-6 pivot confirms at bar 8 and supersedes the earlier one.
    assert result.iloc[8] == pytest.approx(9.0)


def test_no_pivot_in_range_yields_nan() -> None:
    highs = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])

    assert last_confirmed_swing_high(highs, left=2, right=2).isna().all()


@pytest.mark.parametrize(("left", "right"), [(0, 2), (2, 0)])
def test_pivot_lookbacks_below_one_are_rejected(left: int, right: int) -> None:
    with pytest.raises(ValueError, match="Pivot lookbacks must be >= 1"):
        swing_high_pivots(pd.Series([1.0, 2.0, 3.0]), left=left, right=right)
