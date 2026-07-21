"""Tests for core domain enumerations."""

from __future__ import annotations

import pytest

from core.enums import CandleInterval, Exchange, InstrumentType, Segment


def test_string_enums_carry_expected_values() -> None:
    assert Exchange.NSE.value == "NSE"
    assert Segment.FNO.value == "FNO"
    assert InstrumentType.CALL_OPTION.value == "CE"
    assert CandleInterval.MIN_5.value == "5m"
    # StrEnum members are real strings at runtime.
    assert isinstance(Exchange.NSE, str)


@pytest.mark.parametrize(
    ("interval", "expected_minutes"),
    [
        (CandleInterval.MIN_1, 1),
        (CandleInterval.MIN_30, 30),
        (CandleInterval.HOUR_1, 60),
        (CandleInterval.HOUR_4, 240),
        (CandleInterval.DAY_1, 1440),
    ],
)
def test_interval_minutes(interval: CandleInterval, expected_minutes: int) -> None:
    assert interval.minutes == expected_minutes


def test_calendar_intervals_have_no_fixed_minutes() -> None:
    assert CandleInterval.WEEK_1.minutes is None
    assert CandleInterval.MONTH_1.minutes is None


@pytest.mark.parametrize(
    ("interval", "is_intraday"),
    [
        (CandleInterval.MIN_1, True),
        (CandleInterval.HOUR_4, True),
        (CandleInterval.DAY_1, False),
        (CandleInterval.WEEK_1, False),
        (CandleInterval.MONTH_1, False),
    ],
)
def test_is_intraday(interval: CandleInterval, is_intraday: bool) -> None:
    assert interval.is_intraday is is_intraday
