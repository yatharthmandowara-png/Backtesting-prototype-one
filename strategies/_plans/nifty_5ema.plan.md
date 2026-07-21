# Strategy Plan: 5 EMA Mean-Reversion — Nifty 50

- **Slug:** `nifty_5ema`
- **Author of spec:** Yatharth Mandowara — `.claude/specs/5EMA_NIFTY.md` (spec v1.0)
- **Status:** DRAFT

---

## 0. Scope contract (read this before anything else)

The spec describes an entire backtesting system. **This plan covers exactly one
strategy file** — the signal-generation layer and nothing else. `01_CLAUDE.md`
is unambiguous: the Strategy Layer is "Given market data → Return signals.
Nothing else. No plotting. No metrics. No reporting. No file saving. No database
logic."

**IN SCOPE** (implemented in `strategies/nifty_5ema.py`):

| Spec section | Content |
|---|---|
| §4.1 | 5 EMA definition, warmup |
| §4.2 | EMA cross-session continuity + `reset_ema_daily` |
| §4.3 | The touch test — rounding, strict inequalities, stretch measurement |
| §5.1 | The `IDLE` / `ARMED` subset of the state machine (the strategy-owned states) |
| §5.2 | SELL setup: alert, trigger, structural SL, target |
| §5.3 | BUY setup: alert, trigger, structural SL, target (asymmetric) |
| §5.4 | Alert reset / invalidate order of evaluation, `max_armed_bars`, session-end invalidation |
| §5.5 | Nearest confirmed swing high (sell side) |
| §5.6 | Volatility-normalised SL floor, `max_sl_points` skip |
| §5.7 | Target from **final** risk |
| §5.13 | Entry-time cutoffs (`no_new_entries_before` / `_after`) |
| §5.8 (partial) | `allow_entry_on_alert_candle` only — the *which bar may trigger* rule |
| §7.6 (partial) | Gap setups arise naturally from §4.2; **no special-case code** |
| §9.1 (partial) | Per-bar diagnostic columns the strategy can compute from its own data |

**OUT OF SCOPE** — every other section. See §14 for the owning layer/milestone
of each. The implementer **MUST NOT** add any of it to the strategy file.

---

## 1. Overview

The 5-period EMA tracks price tightly. When a candle forms entirely on one side
of the 5 EMA — its *nearest* extreme failing even to touch the line — price is
in a measurable state of stretch, and the strategy asserts that stretch reverts.
A candle satisfying that condition becomes an **alert candle**; a later candle
breaking the alert candle's near extreme is the entry trigger; the stop sits at
structural risk floored by volatility, and the target is a fixed multiple of
that risk.

The claimed 50–70% accuracy and guaranteed 1:3 profitability are **unverified
marketing claims from the source PDF**. Nothing in this implementation may
presuppose the strategy works. The strategy file's only job is to emit the
signal honestly and to carry enough diagnostics that a later analytics layer can
falsify the thesis (in particular the stretch-quintile test of §9.3).

---

## 2. Market & Timeframe

- **Market:** NSE — signals computed on **NIFTY 50 spot index** candles.
  §2.3 is LOCKED: not futures, not option premium. Applying a mean-reversion
  indicator to a premium series is invalid (theta drift + IV contamination) and
  **MUST NOT** be implemented even as an option.
- **Traded product:** NIFTY index options (BUY PE for a bearish signal, BUY CE
  for a bullish one). The strategy file does **not** know this. It emits
  spot-level intent; the options translation layer (§7, out of scope) maps
  `ENTER_SHORT → BUY PE` and `ENTER_LONG → BUY CE`.
- **Timeframe(s):** asymmetric by design (§5.3).
  - SELL setup: **5-minute** (`CandleInterval.MIN_5`)
  - BUY setup: **15-minute** (`CandleInterval.MIN_15`)
  Both are parameters so the asymmetry itself can be swept ({3, 5, 15, 30 min}).
- **Session:** 09:15:00–15:30:00 IST. All timestamps **MUST** be tz-aware
  `Asia/Kolkata`. Bar timestamps are **open time** (§3.3): a 5-minute bar
  stamped 09:15 covers `[09:15, 09:20)`.

### 2.1 Resolving the multi-timeframe problem (ARCHITECTURAL DECISION)

`BaseStrategy.generate_signals(data)` takes a single DataFrame, but §5.2/§5.3
require a 5-min sell setup and a 15-min buy setup to run together, with the
asymmetry preserved *and* config-testable. Three candidate designs:

**Option A — one class parameterised by `(direction, timeframe)`, instantiated
twice; combination handled downstream. ✅ RECOMMENDED.**

- Each instance receives exactly one OHLCV frame at its own timeframe, so the
  `BaseStrategy` contract is honoured verbatim — no signature widening, no
  smuggling a second frame through the constructor.
- §5.1 mandates "an explicit finite state machine, **one instance per direction
  per timeframe**". Option A *is* that sentence expressed in code; the object
  graph mirrors the spec's own decomposition.
- The timeframe becomes a property of the data handed in, so §3.4's rule
  ("resampling is the data layer's job") is satisfied structurally: the strategy
  never resamples and has no code path that could. `validate()` asserts the bar
  spacing matches the declared `timeframe`, so mis-wiring 15-min data into the
  sell setup is a hard error rather than a silent wrong answer.
- Sweeping the asymmetry (§9.5) is trivial: change `timeframe` and feed the
  correspondingly resampled frame. `sell.timeframe` and `buy.timeframe` remain
  independent knobs.
- Testable in isolation: each direction gets its own deterministic fixture with
  a single bar grid. No cross-timeframe alignment appears in any unit test.
- Cost: something must combine the two signal streams. That is correct — the
  combination rules are §6.2 (`max_concurrent_positions`, `SKIPPED_CONFLICT`)
  and §6.1 (daily SL counter), which are Risk Engine concerns by `01_CLAUDE.md`
  ("maximum concurrent trades", "daily loss limit"). Putting them in the
  strategy would be a layering violation.

**Option B — single class accepting multi-timeframe input** (dict of frames, or
a second frame injected at construction).

- Breaks the `BaseStrategy.run(data: pd.DataFrame)` contract; `ensure_schema`
  and `ensure_signal_schema` no longer apply cleanly.
- The output signal frame must be indexed by *something*. Emitting 15-min intent
  on a 5-min index requires reindexing a coarse grid onto a fine one — and doing
  that naively (`reindex(...).ffill()` from the bar's open timestamp) leaks a
  15-min bar's close into 5-min bars that had not yet happened. That is exactly
  the look-ahead class §10 exists to prevent, introduced purely by the design.
- Couples the two directions into one object whose tests need two bar grids.
- Rejected.

**Option C — single class that resamples internally.** Forbidden outright: §3.4
assigns resampling to the data layer, and `01_CLAUDE.md` says the Indicator/
Strategy layers must not do data preparation. Rejected.

**Decision: Option A.** Concretely:

```
Nifty5EmaStrategy(params=Nifty5EmaParams.sell_defaults())   # SHORT, 5m
Nifty5EmaStrategy(params=Nifty5EmaParams.buy_defaults())    # LONG, 15m
```

The "thin combiner" is **NOT part of this deliverable.** It belongs to the
engine/risk layer (Milestone 5–6) and is listed in §14 as MISSING. Do not write
it now, and do not stub it.

**Combiner hand-off note (record this in the module docstring so the future
combiner author cannot get it wrong):** a signal row is indexed by its bar's
*open* time. Its intent becomes knowable at that bar's *close*, i.e. at
`index + timeframe.minutes`. The class therefore exposes a read-only
`timeframe` property so the engine can compute the actionable instant without
hard-coding it. See §12.1 for why an `ENTER_*` row is nevertheless fillable
*inside* its own bar without look-ahead.

---

## 3. Data Requirements

- **Columns required:** the canonical schema from `market_data.schema` —
  `open`, `high`, `low`, `close`, `volume`, on a named `DatetimeIndex`.
  `volume` is required by `ensure_schema` but **unused** by this strategy (spot
  index volume is frequently absent — §3.1).
- **Index:** strictly increasing, unique, tz-aware `Asia/Kolkata`, open-time
  stamped, one row per non-empty resampled bin (§3.4 drops empty bins rather
  than forward-filling).
- **Warmup / history:**

  ```
  warmup_bars = max(
      params.warmup_bars,                                    # 50 (§4.1)
      params.atr_period,                                     # 14
      params.swing_search_bars + params.swing_lookback_bars,  # 20 + 2 = 22
  )
  ```

  Default = **50 bars**. The `max(...)` exists so that lowering
  `indicator.warmup_bars` during a sweep cannot silently starve ATR or the swing
  search. Bars at positional index `< warmup_bars` are **excluded from signal
  eligibility**: they emit `NONE`, and the state machine is not even run over
  them (no arming during warmup). This satisfies §4.1's MUST that the EMA seed
  choice cannot affect results.
- **Minimum length:** `len(data) > warmup_bars`, else `StrategyError`.
- The strategy consumes **one** frame. It does **not** read 1-minute data,
  option chains, or a holiday calendar. Session boundaries are detected from the
  index's calendar date, so no holiday calendar is needed.

---

## 4. Indicators

| Indicator | Params | Source module | Exists? |
|-----------|--------|---------------|---------|
| EMA (recursive, TradingView form) | `period=5` (`ema_period`), on `close` | `indicators/ema.py` → `ema(source, period)` | **yes** |
| ATR | `period=14`, `smoothing=WILDER` | `indicators/atr.py` → `atr(frame, period, smoothing)` | **yes** |
| Confirmed swing high | `left=2, right=2, search_bars=20` | `indicators/swings.py` → `last_confirmed_swing_high(...)` | **yes** |

Notes binding on the implementer:

1. `indicators/ema.py` uses `ewm(span=period, adjust=False)`, which is exactly
   `alpha = 2/(period+1)`, `ema[0] = source[0]`, `ema[i] = alpha*src[i] +
   (1-alpha)*ema[i-1]` — §4.1 verbatim. **MUST NOT** reimplement, and **MUST
   NOT** substitute SMA/WMA/Wilder smoothing.
2. **MUST** use `last_confirmed_swing_high`, never `swing_high_pivots`. The raw
   pivot function marks the pivot on its own bar, which is `right` bars before
   it could be known — using it is the §5.5 TRAP (look-ahead). The confirmation
   lag is applied structurally inside `last_confirmed_swing_high`, which is why
   it is the only acceptable choice.
3. `last_confirmed_swing_high` returns `NaN` when no confirmed pivot lies within
   `search_bars`. §5.5 fallback: use `alert_candle.high`.
4. **No new indicator modules.** §12 of the spec forbids any additional
   indicator (no RSI, VWAP, supertrend, volume filter). The strategy is the
   5 EMA alone; ATR and swings serve only risk geometry.
5. The BUY setup does **not** use swings at all (§5.3 uses the trigger candle's
   low). Compute the swing column only when `direction is SHORT`, to keep the
   asymmetry explicit and avoid an unused column.

---

## 5. Parameters (typed, with defaults)

All parameters live in one frozen dataclass. **No magic numbers anywhere else in
the module.**

```python
@dataclass(frozen=True, slots=True)
class Nifty5EmaParams: ...
```

`direction` and `timeframe` have no defaults (they must be chosen explicitly);
two classmethods supply the spec's defaults:
`Nifty5EmaParams.sell_defaults()` → `(SHORT, MIN_5)`,
`Nifty5EmaParams.buy_defaults()` → `(LONG, MIN_15)`.

| Name | Type | Default | Spec CONFIG key | Description |
|------|------|---------|-----------------|-------------|
| `direction` | `TradeDirection` | *required* | (implied by §5.2/§5.3) | `SHORT` = sell setup (BUY PE downstream); `LONG` = buy setup (BUY CE). |
| `timeframe` | `CandleInterval` | *required* | `sell.timeframe` = `5min`, `buy.timeframe` = `15min` | Bar interval this instance expects; asserted against the data in `validate()`. |
| `ema_period` | `int` | `5` | `indicator.ema_period` | EMA lookback. |
| `ema_source` | `str` | `"close"` (`schema.CLOSE`) | `indicator.ema_source` | Price column the EMA is computed on; must be one of `schema.PRICE_COLUMNS`. |
| `warmup_bars` | `int` | `50` | `indicator.warmup_bars` | Leading bars excluded from signal eligibility (§4.1). |
| `reset_ema_daily` | `bool` | `False` | `indicator.reset_ema_daily` | `False` = EMA carries across sessions (§4.2 MUST). `True` exists only so the alternative can be measured. |
| `touch_buffer_points` | `float` | `0.0` | `signal.touch_buffer_points` | Extra index points the near extreme must clear the EMA by. Sensitivity analysis only. |
| `invalidate_on_ema_touch` | `bool` | `True` | `signal.invalidate_on_ema_touch` | §5.4 reading (A) = default. `False` selects reading (B): keep the alert armed until it triggers or times out. |
| `max_armed_bars` | `int` | `20` | `signal.max_armed_bars` | Invalidate an alert that has been armed for **more than** this many bars. |
| `swing_lookback_bars` | `int` | `2` | `signal.swing_lookback_bars` | Fractal half-width (`left` = `right` = this). 2 ⇒ 5-bar fractal. |
| `swing_search_bars` | `int` | `20` | `signal.swing_search_bars` | Max age in bars of an acceptable confirmed pivot. |
| `atr_period` | `int` | `14` | *(plan-added: `risk.atr_period`)* | §5.6 says "ATR(period=14)" without naming a key; exposed to avoid a magic number. |
| `atr_smoothing` | `AtrSmoothing` | `AtrSmoothing.WILDER` | *(plan-added: `risk.atr_smoothing`)* | Standard ATR. Exposed for the same reason. |
| `min_sl_floor_points` | `float` | `10.0` | `risk.min_sl_floor_points` | Hard Nifty-point floor. **MUST NOT** be set to the source's Bank Nifty 30–40 (§2.2, §5.6). |
| `min_sl_atr_multiple` | `float` | `0.30` | `risk.min_sl_atr_multiple` | Volatility component of the floor. |
| `max_sl_points` | `float` | `40.0` | `risk.max_sl_points` | If final risk exceeds this, emit no entry; tag `RISK_TOO_WIDE`. |
| `rr_multiple` | `float` | `3.0` | `risk.rr_multiple` | Target distance as a multiple of **final** risk (§5.7). |
| `no_new_entries_before` | `datetime.time` | `09:20:00` | `execution.no_new_entries_before` | Bars opening before this may arm but may not emit an entry. |
| `no_new_entries_after` | `datetime.time` | `15:00:00` | `execution.no_new_entries_after` | Bars opening at or after this may not emit an entry. |
| `allow_entry_on_alert_candle` | `bool` | `False` | `execution.allow_entry_on_alert_candle` | §5.8 MUST: the alert candle cannot trigger itself. |

**Module-level constant, deliberately NOT a parameter:**

```python
PRICE_DECIMALS: Final[int] = 2   # §4.3 MUST — not configurable
```

§4.3 states rounding to 2 decimals as a MUST with a named TRAP attached. Making
it tunable would let a caller re-enable the phantom-setup bug, so it is a
constant.

**Config wiring is out of scope.** The dataclass defaults are the single source
of truth for this deliverable. Do **not** edit `config/default.yaml` or
`config/settings.py`; a future `StrategySettings` section can construct the
dataclass. The strategy **MUST NOT** import `get_settings()` — that would couple
the strategy to global state and break parameter sweeps.

**Validation of parameters belongs in `initialize()`**, per the `BaseStrategy`
docstring ("reject invalid parameter combinations early"). Do not duplicate it
in `__post_init__`. Checks, each raising `StrategyError`:

- `ema_period >= 1`; `atr_period >= 1`; `warmup_bars >= 1`
- `ema_source in schema.PRICE_COLUMNS`
- `touch_buffer_points >= 0`
- `max_armed_bars >= 1`
- `swing_lookback_bars >= 1`; `swing_search_bars >= swing_lookback_bars`
- `min_sl_floor_points > 0`; `min_sl_atr_multiple >= 0`
- `max_sl_points > min_sl_floor_points` (otherwise every trade is skipped)
- `rr_multiple > 0`
- `no_new_entries_before < no_new_entries_after`
- `timeframe.is_intraday` is `True` and `timeframe.minutes is not None`
- `direction in (TradeDirection.LONG, TradeDirection.SHORT)`

---

## 6. Entry Rules

### 6.0 Rounding — §4.3, "the single most important line of code"

This must be unambiguous, so it is specified as a mechanical procedure.

In `calculate_indicators`, produce **rounded companion columns once** and use
**only those** for every comparison in `generate_signals`:

```
ema_rounded   = ema_raw.round(PRICE_DECIMALS)
open_rounded  = data[OPEN ].round(PRICE_DECIMALS)
high_rounded  = data[HIGH ].round(PRICE_DECIMALS)
low_rounded   = data[LOW  ].round(PRICE_DECIMALS)
close_rounded = data[CLOSE].round(PRICE_DECIMALS)
```

Rules:

1. **Round first, compare second.** No comparison in `generate_signals` may
   reference an unrounded price or EMA. Unrounded float comparison is the §4.3
   TRAP: it manufactures "0.0000001 point non-touches" that never existed on the
   chart.
2. Comparisons **MUST be strict** (`>`, `<`) in the touch test. Equality is a
   touch, and a touch invalidates.
3. The buffered thresholds are themselves rounded before comparison, so the
   comparison stays exact when `touch_buffer_points != 0`:
   `sell_threshold = round(ema_rounded + touch_buffer_points, PRICE_DECIMALS)`
   `buy_threshold  = round(ema_rounded - touch_buffer_points, PRICE_DECIMALS)`
   With the default buffer of `0.0` these are identical to `ema_rounded`.
4. `pandas.Series.round` uses NumPy half-to-even. That is deterministic, which
   is all §11.3 requires. Do not substitute `decimal` or Python's `round` on
   scalars — one rounding implementation only.
5. Emitted levels (`trigger_price`, `stop_loss`, `target`) are rounded to
   `PRICE_DECIMALS` on output. Rounding to the 0.05 tick is the execution
   layer's job and **MUST NOT** be done here.

### 6.1 Alert candle (§4.3) — vectorised, per bar

```
# SELL setup (direction = SHORT)
is_alert[t] = (close_rounded[t] > ema_rounded[t]) AND
              (low_rounded[t]   > sell_threshold[t])
stretch_points[t] = low_rounded[t] - ema_rounded[t]        # §4.3, logged for every alert

# BUY setup (direction = LONG)
is_alert[t] = (close_rounded[t] < ema_rounded[t]) AND
              (high_rounded[t]  < buy_threshold[t])
stretch_points[t] = ema_rounded[t] - high_rounded[t]
```

`stretch_points` is written for **every** alert candle, whether or not it ever
triggers — §4.3 makes that a MUST, and it is the input to the §9.3
stretch-quintile cohort, the single most important test of the strategy's stated
mechanism. `NaN` on non-alert bars.

### 6.2 EMA continuity (§4.2)

- `reset_ema_daily = False` (default, MUST): call `ema(data[ema_source],
  ema_period)` **once over the entire frame**. Continuity is then automatic —
  there is no per-day grouping anywhere in the code path.
- `reset_ema_daily = True`: group by session date and apply `ema` within each
  group, concatenating in index order.
- **ATR is never reset by this flag**, and neither is the swing series. §4.2
  speaks only of the EMA.
- **Session-end alert invalidation (§5.4) is a separate mechanism and MUST NOT
  reset the EMA.** These two rules are frequently conflated; they are
  independent. Killing the EMA at the session boundary would destroy §7.6's
  gap-open setups, which are the source's highest-conviction class.
- §7.6 gap setups therefore require **no special-case code**. This is an
  explicit MUST: if the EMA carries correctly, gap-day alert candles form by
  themselves. Do not write a gap detector in the strategy.

### 6.3 The state machine (§5.1, §5.4)

**States owned by the strategy: `IDLE` and `ARMED` only.** Define a private
`_SetupState` StrEnum with exactly those two members and a docstring stating
that §5.1's `IN_POSITION`, `PARTIAL_TRAILING` and `FLAT_FOR_DAY` are *position*
states owned by the engine/risk layers — a strategy that returns intent cannot
know whether a fill occurred, so it cannot host them. Do not declare unreachable
members.

State is **function-local** to `generate_signals` (locals, not `self.*`), so
running the same instance twice yields identical output.

The FSM is a single forward `for` loop over positional indices
`warmup_bars .. len(data)-1`, reading only precomputed columns at index `t`.
It is inherently path-dependent (§5.4's replacement chain) and cannot be
vectorised; this is the one accepted exception to `01_CLAUDE.md`'s
"prefer vectorized operations", and the module docstring should say so.

**Per-bar procedure at bar `c` (positional index `t`):**

**Step 0 — session boundary.** If `session_date[t] != session_date[t-1]`, force
`state = IDLE` and clear the active alert *before* evaluating anything else.
§5.4: "An alert candle MUST be invalidated at end of session. No alert survives
overnight." Resetting at the first bar of the next session is equivalent and
needs no holiday calendar.

**If `state is IDLE`:**

```
if is_alert[t]:
    arm(alert_index = t)
    alert_replacements_count = 0
    # armed_bars_count is derived: t_current - alert_index
```

**If `state is ARMED` — evaluate in EXACTLY this order (§5.4, HIGH BUG RISK).**
Sell-side shown; the buy side is the mirror noted in brackets.

```
ON_CANDLE_CLOSE(c) while ARMED:

  # ---- 1. TRIGGER (entry wins over everything else) ----
  if t > alert_index                      # §5.8: the alert candle cannot trigger itself,
                                          #       unless allow_entry_on_alert_candle is True
     and low_rounded[t]  <= trigger:      # [BUY: high_rounded[t] >= trigger]
        -> emit entry intent for bar t (see §6.4)
        -> consume the alert; state = IDLE
        -> STOP evaluating this bar

  # ---- 2. REPLACE ----
  elif is_alert[t]:
        -> alert_index = t
        -> trigger = low_rounded[t]       # [BUY: high_rounded[t]]
        -> alert_replacements_count += 1
        -> armed_bars_count resets to 0 (it is derived from the new alert_index)
        -> state stays ARMED
        -> STOP

  # ---- 3. INVALIDATE ON EMA TOUCH ----
  elif low_rounded[t] <= ema_rounded[t]:  # [BUY: high_rounded[t] >= ema_rounded[t]]
        if params.invalidate_on_ema_touch:      # default True = spec reading (A)
            -> discard the alert; state = IDLE
        else:                                    # reading (B), for measurement only
            -> state stays ARMED with the OLD alert and OLD trigger
        -> STOP

  # ---- 4. THE "UNREACHABLE" BRANCH ----
  else:
        # Reaching here means: the near extreme did NOT touch the EMA, yet the
        # bar is not a valid alert.
        if params.touch_buffer_points == 0:
            raise StrategyError(...)     # genuinely impossible geometry - see below
        else:
            -> BUFFER BAND: state stays ARMED, alert unchanged. STOP.

  # ---- 5. STALENESS BOUND (evaluated only if still ARMED after 1-4) ----
  if (t - alert_index) > params.max_armed_bars:
        -> discard the alert; state = IDLE
```

**Why branch 4 is unreachable when `touch_buffer_points == 0` — and reachable
when it is not.** This is a latent defect in the spec and the implementer must
handle both halves:

- With buffer `= 0`: reaching branch 4 requires `low > ema` and
  `NOT(close > ema AND low > ema)`, which reduces to `close <= ema`. But
  `close >= low > ema`, so `close > ema`. Contradiction — the branch is
  unreachable, exactly as §5.4 asserts. If it *is* reached, the input data is
  corrupt (e.g. `low > close`, an OHLC violation §3.5 should have caught).
  Therefore: **raise `StrategyError` including the bar timestamp and the bar's
  OHLC + EMA**, rather than a bare `assert False` (asserts vanish under `-O`,
  and `01_CLAUDE.md` requires meaningful exceptions). The spec's intent —
  "assert it and raise if hit" — is preserved.
- With buffer `> 0`: the band `ema < low <= ema + buffer` is a real, reachable
  state — no touch, but not enough stretch to qualify as an alert. Raising there
  would crash every sensitivity run with a non-zero buffer. **Resolution: hold.**
  The bar neither replaced nor invalidated the alert, because §5.4's
  invalidation premise is "the stretch has resolved; price reverted to the
  mean" — and price did not reach the mean. The buffer governs *alert formation*
  only and must not silently change *invalidation* semantics.

**Derived counters** (both are §9.1 fields):
- `armed_bars_count = t - alert_index` at the emitting bar. It is 0 on the alert
  bar itself and 1 on the next bar. Staleness fires when it exceeds
  `max_armed_bars`, i.e. at 21 with the default of 20 — matching §11.4 test 5
  ("armed for `max_armed_bars + 1` → invalidated").
- `alert_replacements_count` resets to 0 each time the FSM re-arms from `IDLE`,
  and increments on each branch-2 replacement.

**Trigger-monotonicity invariant** (a free consequence of the ordering, worth
asserting in tests): within one armed chain, branch 1 precedes branch 2, so a
replacement candle's low must be *above* the current sell trigger. Sell triggers
therefore only ever move up within a chain, and buy triggers only ever move
down.

### 6.4 Entry emission at bar `c`

The trigger comparison uses `<=` / `>=`, **not** strict inequality, deliberately:
§5.8's fill loop tests `m.low <= trigger` (sell) and `m.open <= trigger` for the
gap case. Making the strategy stricter than the fill layer would produce fills
the strategy never signalled, and vice versa. Consistency with §5.8 wins here;
§4.3's strictness mandate applies to the *touch test*, not the trigger break.

At the emitting bar, compute in this order:

```
trigger      = the active trigger level (alert low  [BUY: alert high])

# ---- structural stop (§5.5 sell / §5.3 buy — NOTE THE ASYMMETRY) ----
SELL: swing = swing_high_level[alert_index]          # last_confirmed_swing_high
      if isna(swing): swing = high_rounded[alert_index]      # §5.5 fallback
      structural_sl = min(high_rounded[alert_index], swing)  # the TIGHTER stop
      sl_source     = SWING if swing < high_rounded[alert_index] else ALERT_EXTREME

BUY:  structural_sl = min(low_rounded[alert_index], low_rounded[t])   # trigger candle's low
      sl_source     = TRIGGER_CANDLE if low_rounded[t] < low_rounded[alert_index]
                      else ALERT_EXTREME

# ---- raw risk ----
SELL: raw_risk = structural_sl - trigger
BUY:  raw_risk = trigger - structural_sl

# ---- volatility floor (§5.6) ----
atr_at_signal = atr_series[t]            # NaN -> treat as 0.0
min_sl_points = max(params.min_sl_floor_points,
                    params.min_sl_atr_multiple * atr_at_signal)
risk_points   = max(raw_risk, min_sl_points)
sl_floor_applied = risk_points > raw_risk
if sl_floor_applied: sl_source = FLOOR

# ---- emitted levels, derived from FINAL risk (§5.7 TRAP) ----
SELL: stop_loss = trigger + risk_points ; target = trigger - rr_multiple * risk_points
BUY:  stop_loss = trigger - risk_points ; target = trigger + rr_multiple * risk_points
```

Points the implementer must not get wrong:

- **The stop is re-derived from `risk_points`, not left at `structural_sl`.**
  §5.7's TRAP is explicit: computing the target from raw risk while stopping out
  on floored risk silently changes the realised RR and corrupts every statistic.
  Deriving both levels from one `risk_points` number makes that impossible.
- This also rescues the degenerate case where the confirmed swing high sits
  *below* the sell trigger (possible after a sharp rally), giving
  `raw_risk <= 0`. The floor is at least `min_sl_floor_points > 0`, so
  `risk_points` is always positive and `sl_source` correctly reads `FLOOR`.
- `atr_at_signal` is taken at the **emitting bar `t`**, not the alert bar: it is
  the most recent information legitimately available, and it matches §9.1's
  `atr_at_entry` field. (Spec-silent; see §15.)
- The strategy computes **planned** levels from `trigger`, because it cannot
  know the fill price. §5.8's gap-fill recomputation (`fill = m.open`, then
  recompute risk/target and re-check `max_sl_points` → `SKIPPED_GAP_RISK`) is
  the execution layer's responsibility and **MUST NOT** appear here.

### 6.5 Entry gates (suppress emission, still consume the alert)

Evaluated at the emitting bar, in this order. If any gate fires: emit `NONE`
with the level columns left `NaN`, write the `skip_reason` diagnostic, and
**still** consume the alert (`state = IDLE`) — the trigger broke, so the setup
is spent either way.

1. **Entry-time window (§5.13).** With `bar_time = index[t].time()` (an *open*
   time, §3.3):
   - `bar_time < no_new_entries_before` → `skip_reason = BEFORE_CUTOFF`
   - `bar_time >= no_new_entries_after` → `skip_reason = AFTER_CUTOFF`
   The eligible window is `no_new_entries_before <= bar_time < no_new_entries_after`.
   The `>=` on the upper bound is the conservative reading: a 5-min bar stamped
   15:00 is filled at some instant `>= 15:00`, which is "after 15:00". Under the
   defaults the last eligible bars are 14:55 (5-min) and 14:45 (15-min).
   Alerts may still **form** outside the window — §5.13 gates entries, not arming.
2. **Excess risk (§5.6).** `risk_points > max_sl_points` →
   `skip_reason = RISK_TOO_WIDE`.

Define these values in a `Nifty5EmaSkipReason` StrEnum. `RISK_TOO_WIDE` and
`AFTER_CUTOFF` come straight from §9.1's skip vocabulary; `BEFORE_CUTOFF` is a
plan-added member (§9.1 lists only `AFTER_CUTOFF` — see §15). The remaining
§9.1 reasons (`NO_DATA`, `GAP_RISK`, `CONFLICT`, `DAILY_SL_LIMIT`, `ZERO_LOTS`,
`ILLIQUID`) are **not** determinable by the strategy and **MUST NOT** be
declared here.

---

## 7. Exit Rules

**The strategy emits exit *levels*, never exit *events*.** It produces only
`NONE` and one `ENTER_*` action. It never emits `EXIT_LONG` / `EXIT_SHORT`.

- **Stop-loss:** carried on the `ENTER_*` row as `stop_loss`, computed per §6.4
  (structural stop, floored by §5.6, re-derived from final risk).
- **Target:** carried as `target` = `trigger ∓ rr_multiple * risk_points` (§5.7).
- **Trailing:** **OUT OF SCOPE.** §5.11's partial booking, breakeven shift and
  bearish/bullish-candle trail (with the monotonicity MUST) require position
  state and fill outcomes. Owner: Risk Engine + Trade Simulator (Milestones 5–6).
- **Time-based / EOD:** **OUT OF SCOPE.** §5.12's 15:20 forced square-off acts
  on open positions, which the strategy does not track. Owner: Trade Simulator.
  The *entry-side* time rules (§5.13) **are** in scope and are implemented as
  §6.5 gates.
- **Same-bar SL/target ambiguity (§5.9)** and **exit priority (§5.10)** are
  execution-layer concerns and **MUST NOT** be modelled here.

---

## 8. Position Sizing & Risk

**Entirely out of scope for the strategy file.** `01_CLAUDE.md` assigns position
sizing, capital allocation, risk per trade, daily loss limits, max exposure and
max concurrent trades to the **Risk Engine**.

Specifically deferred:

- §6.2 sizing modes (`fixed_lots` / `fixed_rupee_risk` / `percent_equity`),
  lot size 65, whole-lot rounding, `ZERO_LOTS` skip.
- §6.2 `max_concurrent_positions = 1` and the `SKIPPED_CONFLICT` rule when the
  5-min sell and 15-min buy fire in opposite directions simultaneously. This is
  structurally impossible to implement inside a single-direction strategy
  instance (Option A) — and that is a feature, not a gap: the conflict rule is a
  portfolio-level constraint.
- §6.1 the three-SL-per-day rule → **see §15, open question 1.**

What the strategy *does* contribute to risk: the `risk_points`, `stop_loss`,
`target`, `atr_at_signal`, `sl_source` and `sl_floor_applied` diagnostics, which
give the Risk Engine everything it needs to size the position without
recomputing strategy geometry.

---

## 9. Edge Cases & Assumptions

| Case | Handling |
|---|---|
| Fewer bars than `warmup_bars` | `validate()` raises `StrategyError`. |
| Empty frame / single bar | `validate()` raises `StrategyError`. |
| Duplicate or unsorted timestamps | `validate()` raises `StrategyError` (uniqueness + monotonic increasing). |
| tz-naive index | `validate()` raises `StrategyError`. §2.1 MUST: timestamps are tz-aware IST, and both the session-boundary and time-cutoff logic depend on local time. |
| Wrong timeframe fed in | `validate()` raises. Compute consecutive index diffs, keep only *same-session* pairs, and require the modal diff to equal `timeframe.minutes`. Mode (not `all`) because §3.4 legitimately drops empty bins, leaving larger gaps. |
| NaN in any OHLC column | `validate()` raises. A NaN close poisons the EMA recursion for the entire remainder of the series — silently. |
| Missing bins inside a session | Accepted. `armed_bars_count` counts *available* bars, so a dropped bin shortens the staleness clock in wall-clock terms. Documented, not corrected — inventing bars would violate §3.4's "MUST drop bins … rather than forward-filling". |
| Half-days / holidays | No calendar needed. Session detection is a calendar-date change in the index. |
| Overnight gap | Handled by EMA continuity (§4.2). No gap-specific code (§7.6 MUST). |
| Alert forms on the session's last bar | Invalidated at the next session boundary; it can never trigger. Correct per §5.4. |
| `low == ema` exactly | Not an alert (strict inequality, §4.3) and, while armed, an invalidating touch (branch 3). |
| `low == trigger` exactly | Triggers (`<=`), matching §5.8's fill test. |
| `structural_sl` on the wrong side of `trigger` (`raw_risk <= 0`) | Floor makes `risk_points > 0`; `sl_source = FLOOR`. |
| `atr_at_signal` is `NaN` | Treated as `0.0`, so the floor degrades to `min_sl_floor_points`. Cannot occur past a 50-bar warmup with Wilder smoothing, but must not raise. |
| `touch_buffer_points > 0` | Branch 4 becomes reachable; hold semantics (§6.3). |
| Corrupt bar (`low > close` etc.) | Branch 4 with buffer 0 → `StrategyError` naming the timestamp. This is the assert doing its job. |
| Multiple entries in one day | Permitted. The strategy re-arms after each emission. Concurrency and the daily SL limit are the Risk Engine's to enforce. |
| Look-ahead | Every column at bar `t` is a function of bars `<= t`: `ewm` is causal, `atr` is causal, `last_confirmed_swing_high` applies the confirmation lag internally, and the FSM loop reads only index `t` and its own prior state. **No `.shift(-n)` anywhere** (§10 item 10) — enforced by a unit test. |

---

## 10. Determinism

- **No randomness of any kind.** No RNG is imported, seeded or used. §11.3
  requires byte-identical output for identical config + data; nothing here
  varies between runs.
- **Ordering assumptions:** the input index is strictly increasing and unique
  (enforced in `validate()`); the FSM makes exactly one forward pass in index
  order; no `groupby` output ordering is relied on except the
  `reset_ema_daily=True` path, which re-sorts by the original index.
- **No mutable instance state across runs.** FSM state lives in local variables
  inside `generate_signals`. The only instance mutation is
  `BaseStrategy._is_initialized`. Calling `run()` twice on one instance with the
  same data **MUST** produce equal frames — asserted in tests.
- **`calculate_indicators` MUST NOT mutate its input** (`BaseStrategy` contract);
  it returns a copy with columns added.
- `Series.round` (NumPy half-to-even) and `ewm(adjust=False)` are deterministic
  across runs on a given platform.
- Float summation order is fixed by the explicit formulas in §6.4; do not
  refactor them into algebraically equivalent but differently-ordered
  expressions.

---

## 11. Files to Create

| Proposal path (staging) | Final destination | Purpose |
|-------------------------|-------------------|---------|
| `strategies/_proposals/nifty_5ema/nifty_5ema.py` | `strategies/nifty_5ema.py` | `Nifty5EmaStrategy`, `Nifty5EmaParams`, `Nifty5EmaSkipReason`, `SlSource`, private `_SetupState` |
| `strategies/_proposals/nifty_5ema/tests/test_nifty_5ema.py` | `tests/test_nifty_5ema.py` | Unit tests (§13), hand-built fixtures inline |
| `strategies/_proposals/nifty_5ema/MANIFEST.md` | *(stays in staging)* | Install map for the reviewer |

**Files that MUST NOT be created or modified:**

- Nothing new under `indicators/` — EMA, ATR and swings all exist.
- No changes to `strategies/base.py`, `core/enums.py`, `market_data/*`,
  `config/default.yaml`, `config/settings.py`, `utils/*`.
- Nothing under `engine/`, `broker/`, `reports/`, `analytics/`.
- No `__init__.py` re-export churn.

The whole deliverable is **one strategy module plus its test module.**

---

## 12. Public Interface

- **Class:** `Nifty5EmaStrategy(BaseStrategy)`
- **Constructor:** `__init__(self, params: Nifty5EmaParams) -> None` — stores
  params, calls `super().__init__()`. No side effects, no I/O, no settings read.
- **Convenience constructors:** `Nifty5EmaParams.sell_defaults()` and
  `Nifty5EmaParams.buy_defaults()` (classmethods on the params dataclass, so the
  strategy class stays free of default-hunting logic).
- **Properties:**
  - `name` → `"nifty_5ema_sell_5m"` / `"nifty_5ema_buy_15m"`, derived from
    `direction` and `timeframe` so two live instances are distinguishable in logs.
  - `warmup_bars` → the `max(...)` from §3 (overrides `BaseStrategy`).
  - `timeframe` → `CandleInterval`, read-only; lets the engine compute when a
    row's intent becomes knowable (`index + timeframe.minutes`).
- **Methods to implement:** `initialize` / `calculate_indicators` /
  `generate_signals` / `validate`. Callers use `BaseStrategy.run(data)`, which
  chains them and validates both ends.

### 12.1 Signal contract

`generate_signals` returns a DataFrame aligned to `data.index` carrying the four
canonical columns from `strategies.base` plus diagnostics.

**Canonical columns:**

| Column | Values |
|---|---|
| `action` | `SignalAction.NONE` on every bar except an emitting bar; `SignalAction.ENTER_SHORT` (sell setup) or `SignalAction.ENTER_LONG` (buy setup). **Never** `EXIT_LONG` / `EXIT_SHORT`. |
| `trigger_price` | The alert candle's near extreme (sell: low; buy: high). `NaN` on non-`ENTER` rows. |
| `stop_loss` | `trigger ± risk_points` (§6.4). `NaN` otherwise. |
| `target` | `trigger ∓ rr_multiple * risk_points`. `NaN` otherwise. |

**Meaning of an `ENTER_*` row — state this in the docstring.** A row at bar `c`
means: *a stop order resting at `trigger_price`, whose level was fixed at the
close of an earlier bar, was hit at some instant inside bar `c`.* The execution
layer must locate the fill **inside** bar `c` via the §5.8 one-minute
drill-down. This is not look-ahead: the trigger level pre-dates bar `c` entirely
(guaranteed by `allow_entry_on_alert_candle = False` plus the `t > alert_index`
guard), so no information from bar `c` was needed to place the order. The only
thing bar `c` tells us is that the order filled. Getting this wrong in either
direction — filling at bar `c`'s close, or deferring to bar `c+1` — is a
material bug; §5.8 forbids the former explicitly ("MUST NOT fill at the signal
bar's close, open, or any average").

**Diagnostic columns** (extra columns are explicitly allowed and encouraged by
`ensure_signal_schema`). All `float`/`object` with `NaN`/`None` where not
applicable:

*On every bar:* `ema`, `is_alert` (bool), `stretch_points` (§4.3 MUST — present
on all alert bars, triggered or not), `armed_trigger_price` (the live trigger
while `ARMED`, else `NaN`; lets the execution layer know when the resting order
should be considered placed).

*On emitting and skipped-emission bars:* `alert_time`, `alert_open`,
`alert_high`, `alert_low`, `alert_close`, `ema_at_alert`, `armed_bars_count`,
`alert_replacements_count`, `structural_sl_level`, `raw_risk_points`,
`min_sl_points`, `risk_points`, `sl_source` (`ALERT_EXTREME` | `SWING` |
`TRIGGER_CANDLE` | `FLOOR`), `sl_floor_applied` (bool), `atr_at_signal`,
`rr_planned`, `skip_reason` (`None` when the entry was emitted).

These are the §9.1 trade-log fields the strategy can honestly compute. Every
other §9.1 field (option symbol, premiums, costs, MAE/MFE, outcome, expiry,
regime label, `daily_sl_count_at_entry`, `ambiguous_bar_flag`) requires layers
that do not exist and **MUST NOT** be faked here.

### 12.2 Logging

Use `utils.logging.get_logger()`. **No per-bar logging** — it would emit
hundreds of thousands of lines. Emit a single `DEBUG` record at the end of
`generate_signals` with counts (bars, alerts, replacements, invalidations,
entries emitted, entries skipped by reason). No `print`. No file writes.

---

## 13. Test Plan

All tests use **hand-built synthetic fixtures** (§11.4) — no real market data,
no network. Build small OHLCV frames with an explicit tz-aware IST
`DatetimeIndex` at the instance's timeframe. Because the EMA seeds on the first
close, fixtures should either prepend a flat run of bars so the EMA sits at a
known value, or set `warmup_bars` low and compute expected EMA values by hand
from §4.1's recursion.

### 13.1 §11.4 required tests — in-scope subset

| §11.4 # | Test | Assertion |
|---|---|---|
| 1 | Close above EMA, `low == ema` exactly | `is_alert` is `False`; FSM stays `IDLE`. |
| 2 | Close above EMA, `low = ema + 0.05` | `is_alert` is `True`; state becomes `ARMED`; `trigger_price` diagnostic equals that bar's low; `stretch_points == 0.05`. |
| 3 | Three consecutive valid alert candles, none triggering | Only the third is active (`armed_trigger_price` equals bar 3's low); on the eventual entry row `alert_replacements_count == 2`. |
| 4 | Armed, next candle's low touches the EMA | State returns to `IDLE`; no entry on any later bar from that alert; with `invalidate_on_ema_touch=False` the alert survives and can still trigger. |
| 5 | Armed for `max_armed_bars + 1` bars without triggering | No entry emitted; the alert is discarded on the bar where `t - alert_index == max_armed_bars + 1`. |
| 6* | Trigger broken by a gap-down open | Strategy-side portion only: an `ENTER_SHORT` **is** emitted on that bar with `trigger_price` unchanged. Risk/target recomputation from the actual fill is §5.8 (execution) and is explicitly **not** asserted here. |
| 7* | Final risk exceeds `max_sl_points` | `action == NONE`, levels `NaN`, `skip_reason == RISK_TOO_WIDE`, and the alert is consumed (a later bar cannot re-trigger the same alert). |
| 9 | Structural risk 4 points, floor 10, `rr_multiple=3` | `raw_risk_points == 4`; `risk_points == 10`; `sl_floor_applied is True`; `sl_source == FLOOR`; `stop_loss == trigger + 10` and `target == trigger - 30` (sell), mirrored for buy. |
| 14 | EMA continuity across sessions | With `reset_ema_daily=False`, the first bar of day 2 satisfies `ema[d2_0] == alpha*close[d2_0] + (1-alpha)*ema[d1_last]` to 1e-9. With `reset_ema_daily=True`, `ema[d2_0] == close[d2_0]`. Also assert the session boundary reset `IDLE`s an armed alert **without** disturbing the EMA. |

`*` = partially in scope; assert only the strategy-side half.

**§11.4 tests 8, 10, 11, 12, 13 are out of scope** (same-bar ambiguity, trailing
monotonicity, 3-SL daily rule, 15:20 forced exit, costs on both legs). They
belong to the Trade Simulator / Risk Engine and must be written when those
layers exist.

### 13.2 §10 look-ahead checklist — items testable at strategy level

| §10 item | Testable here? | Test |
|---|---|---|
| 1. Open-time bar stamps asserted | **No** — loader's job (§3.3). Document the assumption. |
| 2. EMA at bar `i` uses only closes `<= i` | **Yes** | *Truncation test*: run on `data[:k]` and on the full frame; assert the first `k` rows of both signal frames are identical (`assert_frame_equal`). This one test structurally proves items 2, 3, 5 and 9 at once. |
| 3. Alert validity decided only at that candle's close | **Yes** | Covered by the truncation test; plus a direct test that mutating bar `t+1`'s OHLC leaves row `t` unchanged. |
| 4. Entry never on the alert candle itself | **Yes** | Fixture where the alert candle's own low is below the *previous* alert's trigger: assert no `ENTER` on the alert bar with `allow_entry_on_alert_candle=False`; assert it does fire when the flag is `True`. |
| 5. Swing pivots used only after confirmation | **Yes** | Fixture with a pivot at bar `p`: assert an alert at bar `p+1` cannot use it, and one at `p+2` can. Covered again by the truncation test. |
| 6. Trailing on closed candles only | **No** — no trailing here. |
| 7. Same-bar ambiguity | **No** — execution layer. |
| 8. Strike chosen from entry-time spot | **No** — options layer. |
| 9. ATR / regime from data at or before entry | **Partly** | `atr_at_signal` covered by the truncation test. Regime labels are out of scope. |
| 10. No `.shift(-n)` in signal code | **Yes** | Read the strategy module's source (`inspect.getsource`) and assert it contains no `shift(-` and no negative-argument `shift`. Cheap, and exactly what §10 asks CI to grep for. |
| 11. Resampling left-closed/left-labelled | **Indirectly** | Assert `validate()` raises when bar spacing does not match the declared `timeframe`. |
| 12. Walk-forward IS/OOS separation | **No** — optimisation layer. |
| Shuffle test (§10 final) | **No** — needs a full backtest with P&L. Defer to CI once the engine exists. |

### 13.3 Additional strategy-level tests

1. **Determinism:** `run(data)` twice on the same instance →
   `assert_frame_equal` passes exactly.
2. **No input mutation:** `calculate_indicators(data)` leaves `data` unchanged
   (compare a pre-call copy).
3. **Schema:** the returned frame passes `ensure_signal_schema`, is aligned to
   `data.index`, and contains only `NONE` plus the single direction-appropriate
   `ENTER_*` action (never `EXIT_*`, never the opposite direction's `ENTER_*`).
4. **Warmup suppression:** with `warmup_bars=50`, every one of the first 50 rows
   has `action == NONE` and `is_alert` is not consulted by the FSM (no arming),
   even if the fixture contains a textbook alert at bar 3.
5. **Parameter validation:** each `initialize()` check raises `StrategyError`
   (parametrised over invalid params: `max_sl_points <= min_sl_floor_points`,
   `no_new_entries_before >= no_new_entries_after`, `ema_source="volume"`,
   `timeframe=CandleInterval.DAY_1`, etc.).
6. **Data validation:** `validate()` raises on tz-naive index, duplicate
   timestamps, unsorted index, NaN close, too-few bars, wrong bar spacing.
7. **Entry-window gates:** an entry that would fire at 15:00 is skipped with
   `AFTER_CUTOFF`; one at 09:15 is skipped with `BEFORE_CUTOFF`; one at 14:55
   fires. Assert the alert is consumed in the skip cases.
8. **Branch-4 guard:** a deliberately corrupt bar with `low > close` while
   `ARMED` and `touch_buffer_points=0` raises `StrategyError` naming the
   timestamp. With `touch_buffer_points=5.0`, a bar in the buffer band
   (`ema < low <= ema + 5`) does **not** raise and leaves the alert armed
   unchanged.
9. **Buy/sell asymmetry:** on identical (mirrored) fixtures, the sell instance
   derives its stop from `min(alert_high, confirmed_swing_high)` while the buy
   instance derives its stop from `min(alert_low, trigger_candle_low)` — assert
   the buy path never consults the swing series.
10. **Trigger monotonicity:** across a replacement chain, sell triggers are
    non-decreasing and buy triggers non-increasing.
11. **`invalidate_on_ema_touch=False` (reading B):** the alert survives an EMA
    touch and can still fire later, bounded by `max_armed_bars`.

---

## 14. Prerequisites / Blockers

### PRESENT — verified by reading the source

| Piece | Path | Notes |
|---|---|---|
| `BaseStrategy` ABC + signal contract | `strategies/base.py` | `initialize` / `validate` / `calculate_indicators` / `generate_signals`, `run()` template, `warmup_bars` property, `empty_signal_frame`, `ensure_signal_schema`, `StrategyError`, column constants `ACTION` / `TRIGGER_PRICE` / `STOP_LOSS` / `TARGET`. |
| EMA | `indicators/ema.py` → `ema(source, period)` | `ewm(span, adjust=False)` = §4.1 exactly. |
| ATR | `indicators/atr.py` → `atr(frame, period, smoothing)`, `AtrSmoothing` | Wilder default. |
| Swings | `indicators/swings.py` → `last_confirmed_swing_high` / `last_confirmed_swing_low` | Confirmation lag applied structurally (§5.5 MUST). Raw `swing_*_pivots` exist but **MUST NOT** be used. |
| Enums | `core/enums.py` → `SignalAction`, `TradeDirection`, `CandleInterval` | `CandleInterval.minutes` used for the spacing check. |
| OHLCV schema | `market_data/schema.py` → `ensure_schema`, `OPEN/HIGH/LOW/CLOSE/VOLUME`, `PRICE_COLUMNS` | Called by `BaseStrategy.run`. |
| Logging | `utils/logging.py` → `get_logger()` | Process-wide loguru logger. |
| Test framework | `pytest`, existing tests under `tests/` | Style reference: `tests/test_core_enums.py`. |

**Nothing this plan depends on is missing.** The strategy file can be written
and fully unit-tested today.

### MISSING — deferred spec sections and their owning layer/milestone

| Spec section | What it needs | Owner | Milestone | Status |
|---|---|---|---|---|
| §3.1–3.3 spot/option/holiday loading, open-time assertion | Loaders + hard-fail convention check | Data Loader (`market_data/`) | M2 (in progress) | MISSING |
| §3.4 resampling (left-closed/left-labelled, no cross-session bins) | `market_data/resample.py` | Data Cleaner | M2 | **MISSING — blocks running the strategy on real data, not writing it.** The strategy consumes already-resampled bars and must never resample. |
| §3.5 data quality gates | Validators, `SKIPPED_NO_DATA` accounting | Data Cleaner | M2 | MISSING |
| §5.8 fill mechanics, 1-min drill-down, gap-fill risk recomputation, `SKIPPED_GAP_RISK` | Bar-replay fill engine | Trade Simulator (`engine/`) | M5 | MISSING |
| §5.9 same-bar SL/target ambiguity, `pessimistic` \| `one_minute` | Fill resolver + ambiguous-bar counter | Trade Simulator | M5 | MISSING |
| §5.10 exit priority within a bar | Position state machine | Trade Simulator | M5 | MISSING |
| §5.11 partial booking, breakeven shift, trailing + monotonicity | Position + risk state | Risk Engine / Position Manager | M5–M6 | MISSING |
| §5.12 forced square-off 15:20 | EOD handler | Trade Simulator | M5 | MISSING |
| §6.1 three-SL daily counter, `FLAT_FOR_DAY` | Cross-direction daily state | **Risk Engine (recommended)** | M6 | MISSING — **see §15 Q1** |
| §6.2 sizing modes, lots, `max_concurrent_positions`, `SKIPPED_CONFLICT` | Portfolio-level constraints | Risk Engine | M6 | MISSING |
| §7.1–7.6 options translation: direction mapping, strike, expiry, expiry-day hazards, option fill pricing, gap/regime tagging | Whole options layer + option chain data | New `options/` package | post-M5 | MISSING |
| §8.1–8.2 costs and slippage | `compute_costs(...)`, slippage models, multipliers | Trade Simulator | M5 | MISSING |
| §9.1–9.4 trade log, metrics, cohorts, charts | Trade log writer, metrics, cohorts, plots | Performance Analyzer + Report Generator | M7–M8 | MISSING |
| §9.5 sweeps, walk-forward, cost sensitivity, randomised-entry control, Monte Carlo | Optimisation harness (needs seeded RNG per §11.3) | Optimisation | M9 | MISSING |
| §10 CI look-ahead harness incl. the shuffle test | Full backtest loop | CI + engine | M5+ | MISSING (strategy-level subset is in §13.2) |
| §11.2 forward-only engine loop with sliced views | `engine/` is an empty package | Engine | M5 | MISSING |
| Strategy config wiring (`StrategySettings`) | Pydantic section constructing `Nifty5EmaParams` | Config | later | MISSING — **not needed**; dataclass defaults suffice for this deliverable. |
| Multi-timeframe combiner (two instances → one intent stream) | Needs the concurrency + daily-SL rules above | Engine + Risk Engine | M5–M6 | MISSING — deliberately not part of this plan (see §2.1). |

**None of the above blocks writing or unit-testing `strategies/nifty_5ema.py`.**
They block *running a backtest*, which is not what was asked for.

---

## 15. Open Questions

1. **Where does the §6.1 three-SL-per-day rule live? (the one the user flagged)**
   §6.1 mandates a counter that (a) resets at session start, (b) counts only
   full-SL outcomes — not `TRAIL`, not `TARGET`-then-trail, not `EOD` losses
   under the default `eod_loss_counts_as_sl=false`, not `SKIPPED_*` — and
   (c) applies **across both directions and both timeframes combined**, because
   it is "a daily limit on the trader, not per-setup."
   **Recommendation: Risk Engine, not the strategy.**
   - The counter's input is a *trade outcome*, which a signals-only strategy
     cannot observe. Feeding outcomes back into the strategy would invert the
     data flow of `01_CLAUDE.md`'s pipeline (Strategy → Risk Engine → Trade
     Simulator) and create a circular dependency.
   - It is explicitly cross-instance under the recommended Option A
     architecture: neither the 5-min sell instance nor the 15-min buy instance
     can see the other's stops. Only a layer above both can.
   - `01_CLAUDE.md` names "daily loss limit" as a Risk Engine responsibility
     verbatim.
   - **Trade-off:** the cost is that the strategy will keep emitting `ENTER_*`
     rows after the third stop, and the Risk Engine must discard them as
     `SKIPPED_DAILY_SL_LIMIT`. That is arguably *better* — the skipped signals
     are still logged, which §9.1 requires ("Skipped trades are evidence"), and
     it lets the analysis measure what the 3-SL rule cost or saved (§6.3 point 4
     explicitly wants that measured). The alternative — a stateful strategy that
     silently stops emitting — destroys that evidence.
   **Decision needed from the user before Milestone 6.** This plan assumes the
   Risk Engine owns it and the strategy stays stateless.

2. **`max_sl_points`: structural risk or final risk?** §5.6's table says "If
   *structural* risk exceeds this, SKIP", but the code block immediately above
   defines `risk = max(raw_risk_from_structure, min_sl_points)`, and §5.7 says
   the target uses the final risk. This plan checks **final** risk, because that
   is the risk actually carried and the number the 1:3 target is built from — in
   a high-volatility regime the ATR floor alone can exceed 40 points, and taking
   that trade would silently breach the stated maximum. Confirm.

3. **`sl_source` vocabulary.** §9.1 defines `sl_source ∈ {ALERT_EXTREME, SWING,
   FLOOR}`, which was written from the sell side. The buy side's stop comes from
   the **trigger candle's low** (§5.3), which fits none of the three. This plan
   adds a fourth member `TRIGGER_CANDLE`. Confirm, or specify that the buy side
   should reuse `SWING` (not recommended — it would be actively misleading in
   the trade log).

4. **`BEFORE_CUTOFF` skip reason.** §9.1's skip vocabulary contains
   `AFTER_CUTOFF` but no counterpart for `no_new_entries_before` (§5.13), even
   though that cutoff exists and defaults to 09:20. This plan adds
   `BEFORE_CUTOFF` so the two are distinguishable in analysis. Confirm.

5. **Branch 4 of §5.4 is not truly unreachable.** With
   `touch_buffer_points > 0`, the band `ema < low <= ema + buffer` is a real
   state that is neither a valid alert nor an EMA touch, so the spec's
   `assert False` would crash every buffer sensitivity run. This plan resolves
   it as **hold the alert unchanged** and restricts the hard error to
   `touch_buffer_points == 0` (where it is a genuine data-corruption detector).
   Confirm this reading, since §5.4 is marked HIGH BUG RISK and the resolution
   changes behaviour under a non-default config.

6. **Which bar's ATR feeds the §5.6 floor?** §5.6 says "ATR(period=14) on the
   signal timeframe" without naming a bar. This plan uses the **emitting
   (trigger) bar**, matching §9.1's `atr_at_entry` and using the freshest
   legitimately available data. The alternative — the alert bar, so that the
   whole setup's geometry is fixed at arm time — is also defensible. Confirm.

7. **Trigger break uses `<=` / `>=`, not strict.** §5.2/§5.3 say "trades below /
   above" the trigger, but §5.8's fill code tests `m.low <= trigger`. This plan
   follows §5.8 so the strategy and the future fill engine agree bar-for-bar.
   Confirm.

8. **Not asked, but worth surfacing:** §2.1 marks lot size (65), weekly expiry
   day (Tuesday) and strike interval (50) as **VERIFY**, and §8.1 marks every
   cost rate as VERIFY. None of these touch the strategy file, but all must be
   re-checked against current NSE/broker documentation before any backtest
   result is interpreted.
