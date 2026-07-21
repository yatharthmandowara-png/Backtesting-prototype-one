"""Tests for the BaseStrategy lifecycle and the signal-frame contract."""

from __future__ import annotations

import pandas as pd
import pytest

from core.enums import SignalAction
from market_data.exceptions import SchemaError
from strategies.base import (
    ACTION,
    SIGNAL_COLUMNS,
    STOP_LOSS,
    TARGET,
    TRIGGER_PRICE,
    BaseStrategy,
    StrategyError,
    empty_signal_frame,
    ensure_signal_schema,
)


def _ohlcv(rows: int = 5) -> pd.DataFrame:
    index = pd.date_range("2026-01-01 09:15", periods=rows, freq="5min", name="timestamp")
    return pd.DataFrame(
        {
            "open": [100.0] * rows,
            "high": [101.0] * rows,
            "low": [99.0] * rows,
            "close": [100.5] * rows,
            "volume": [1000] * rows,
        },
        index=index,
    )


class _RecordingStrategy(BaseStrategy):
    """Minimal concrete strategy that records its lifecycle calls."""

    name = "recording"

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[str] = []

    def initialize(self) -> None:
        self.calls.append("initialize")

    def validate(self, data: pd.DataFrame) -> None:
        self.calls.append("validate")

    def calculate_indicators(self, data: pd.DataFrame) -> pd.DataFrame:
        self.calls.append("calculate_indicators")
        enriched = data.copy()
        enriched["marker"] = 1.0
        return enriched

    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        self.calls.append("generate_signals")
        signals = empty_signal_frame(data.index)
        signals.loc[data.index[0], ACTION] = SignalAction.ENTER_SHORT.value
        return signals


# ---------------------------------------------------------------------------
# Signal frame helpers
# ---------------------------------------------------------------------------


def test_empty_signal_frame_has_the_canonical_shape() -> None:
    frame = empty_signal_frame(_ohlcv().index)

    assert list(frame.columns) == list(SIGNAL_COLUMNS)
    assert (frame[ACTION] == SignalAction.NONE.value).all()
    assert frame[[TRIGGER_PRICE, STOP_LOSS, TARGET]].isna().all().all()


def test_empty_signal_frame_aligns_to_the_given_index() -> None:
    index = _ohlcv(rows=7).index

    assert empty_signal_frame(index).index.equals(index)


def test_ensure_signal_schema_accepts_extra_diagnostic_columns() -> None:
    frame = empty_signal_frame(_ohlcv().index)
    frame["stretch_points"] = 3.25

    ensure_signal_schema(frame)


def test_ensure_signal_schema_rejects_a_missing_column() -> None:
    frame = empty_signal_frame(_ohlcv().index).drop(columns=[TARGET])

    with pytest.raises(StrategyError, match="missing column"):
        ensure_signal_schema(frame)


def test_ensure_signal_schema_rejects_an_unknown_action() -> None:
    frame = empty_signal_frame(_ohlcv().index)
    frame.loc[frame.index[0], ACTION] = "GO_LONG_ISH"

    with pytest.raises(StrategyError, match="unknown action"):
        ensure_signal_schema(frame)


# ---------------------------------------------------------------------------
# Lifecycle
# ---------------------------------------------------------------------------


def test_run_executes_the_lifecycle_in_order() -> None:
    strategy = _RecordingStrategy()

    strategy.run(_ohlcv())

    assert strategy.calls == [
        "validate",
        "initialize",
        "calculate_indicators",
        "generate_signals",
    ]


def test_run_initializes_only_once_across_calls() -> None:
    strategy = _RecordingStrategy()
    data = _ohlcv()

    strategy.run(data)
    strategy.run(data)

    assert strategy.calls.count("initialize") == 1


def test_run_returns_a_signal_frame_aligned_to_the_input() -> None:
    data = _ohlcv()

    signals = _RecordingStrategy().run(data)

    assert signals.index.equals(data.index)
    assert signals[ACTION].iloc[0] == SignalAction.ENTER_SHORT.value


def test_run_rejects_data_that_breaks_the_ohlcv_schema() -> None:
    index = pd.date_range("2026-01-01", periods=3, freq="5min", name="timestamp")
    malformed = pd.DataFrame({"close": [1.0, 2.0, 3.0]}, index=index)

    with pytest.raises(SchemaError):
        _RecordingStrategy().run(malformed)


def test_run_rejects_signals_that_break_the_signal_contract() -> None:
    class _BadStrategy(_RecordingStrategy):
        def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
            return pd.DataFrame(index=data.index)

    with pytest.raises(StrategyError, match="missing column"):
        _BadStrategy().run(_ohlcv())


def test_calculate_indicators_must_not_mutate_the_caller_s_frame() -> None:
    data = _ohlcv()
    original_columns = list(data.columns)

    _RecordingStrategy().run(data)

    assert list(data.columns) == original_columns


def test_warmup_bars_defaults_to_zero() -> None:
    assert _RecordingStrategy().warmup_bars == 0


def test_base_strategy_cannot_be_instantiated_directly() -> None:
    with pytest.raises(TypeError):
        BaseStrategy()  # type: ignore[abstract]
