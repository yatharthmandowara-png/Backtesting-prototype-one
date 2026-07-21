"""Core package: shared constants, enums, and domain primitives.

Public API:
    Exchange, Segment, InstrumentType, CandleInterval: framework-native
    enumerations, decoupled from any broker SDK.
"""

from __future__ import annotations

from core.enums import CandleInterval, Exchange, InstrumentType, Segment

__all__ = [
    "CandleInterval",
    "Exchange",
    "InstrumentType",
    "Segment",
]
