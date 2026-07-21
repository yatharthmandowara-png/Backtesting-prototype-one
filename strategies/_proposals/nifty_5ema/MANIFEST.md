# Proposal Manifest: nifty_5ema

Plan: `strategies/_plans/nifty_5ema.plan.md`
Spec (context only): `.claude/specs/5EMA_NIFTY.md`

## Install map

| Proposal file | Final destination |
|---------------|-------------------|
| `nifty_5ema.py` | `strategies/nifty_5ema.py` |
| `tests/test_nifty_5ema.py` | `tests/test_nifty_5ema.py` |
| `MANIFEST.md` | *(stays in staging)* |

The proposal is exactly these three files. Nothing else is created or modified:
no new indicator module (EMA, ATR and swings are all reused as-is), no edits to
`strategies/base.py`, `core/enums.py`, `indicators/*`, `market_data/*`,
`config/*`, `utils/*`, and no `__init__.py` re-export churn — matching plan
§11's "MUST NOT be created or modified" list.

---

## How this satisfies the plan

### §0 / §7 / §8 — scope
Trading logic only. The module emits `NONE` plus exactly one
direction-appropriate `ENTER_*`; never `EXIT_*`. No trailing, no square-off, no
sizing, no costs, no fills, no plotting, no I/O. Exits are carried as *levels*
on the entry row (`stop_loss`, `target`), never as events.

### §2.1 — Option A architecture
One class parameterised by `(direction, timeframe)`, instantiated twice via
`Nifty5EmaParams.sell_defaults()` / `.buy_defaults()`. `BaseStrategy.run(data)`
is honoured verbatim; no signature widening, no second frame, no resampling code
path. The combiner is **not** written and not stubbed. The combiner hand-off
note (row indexed by bar *open* time, intent knowable at
`index + timeframe.minutes`) is in the module docstring, and the read-only
`timeframe` property exists for exactly that computation.

### §3 — data requirements
`warmup_bars` property returns
`max(params.warmup_bars, atr_period, swing_search_bars + swing_lookback_bars)`
(50 by default). The state machine loop starts at that index, so no alert can
arm inside the warmup prefix. `validate()` enforces `len(data) > warmup_bars`,
uniqueness, monotonicity, tz-awareness, absence of NaN prices, and modal
same-session bar spacing equal to `timeframe.minutes`.

### §4 — indicators
`indicators.ema.ema`, `indicators.atr.atr` and
`indicators.swings.last_confirmed_swing_high` are used unmodified.
`swing_high_pivots` is never imported (the §5.5 look-ahead trap). The swing
column is created **only** for the sell setup (plan §4 note 5); the buy path has
no way to consult it, which `test_the_buy_setup_stops_on_the_trigger_candle_and_ignores_swings`
asserts directly.

### §5 — parameters
One frozen, slotted `Nifty5EmaParams` with every tunable and defaults exactly as
tabulated. `direction` and `timeframe` are required. `PRICE_DECIMALS` is a
module constant, not a parameter. No `get_settings()` import; no config edits.
All fifteen validation rules live in `initialize()` and raise `StrategyError`
(`test_invalid_parameters_are_rejected` covers fourteen of them; the fifteenth,
`direction`, is unreachable through the typed API).

### §6.0 — rounding (the TRAP)
`calculate_indicators` writes `ema_rounded`, `open_rounded`, `high_rounded`,
`low_rounded`, `close_rounded` once. Every comparison the state machine makes
reads one of those arrays; no raw price or raw EMA is ever compared. The
buffered threshold is itself rounded before use. Touch comparisons are strict
(`>`, `<`). Rounding is done exclusively through `Series.round` — including the
output rounding of `trigger_price` / `stop_loss` / `target`, which is applied
vectorised at assembly time so no scalar `round()` exists in the module. Swings
are computed on the *rounded* highs so the level they return is directly
comparable with the other rounded columns (see Assumptions).

### §6.1 / §6.2 — alert candle and EMA continuity
`is_alert` and `stretch_points` are vectorised; `stretch_points` is written for
**every** alert candle, triggered or not. With `reset_ema_daily=False` (default)
`ema()` is called once over the whole frame — no per-day grouping anywhere on
that path, so gap setups arise with no gap-specific code. The session-end alert
reset is a separate mechanism in the state machine and never touches the EMA
(`test_the_session_boundary_disarms_without_disturbing_the_ema`).

### §6.3 — the state machine
`_SetupState` declares `IDLE` and `ARMED` only, with a docstring explaining why
the three position states cannot live here. All machine state is **local** to
`generate_signals` (`state`, `alert_index`, `trigger`, `replacements`); the only
instance mutation anywhere is `BaseStrategy._is_initialized`. The per-bar order
is exactly: session boundary → arm-from-IDLE → (1) trigger → (2) replace →
(3) invalidate-on-touch → (4) buffer band or `StrategyError` →
(5) staleness → record `armed_trigger_price`. Branch 4 raises only when
`touch_buffer_points == 0`, naming the timestamp and the bar's OHLC + EMA; with
a buffer it holds the alert unchanged.

### §6.4 — entry emission
`sl_source` starts from the structural rule (`SWING` / `ALERT_EXTREME` for sell,
`TRIGGER_CANDLE` / `ALERT_EXTREME` for buy), then becomes `FLOOR` when the floor
binds. ATR is read at the **emitting** bar, with `NaN` treated as `0.0`. The
stop is re-derived from `risk_points` (never left at `structural_sl`) and the
target uses the same `risk_points`, so raw-versus-floored risk cannot diverge.
The trigger break is inclusive (`<=` / `>=`), matching the future fill layer.

### §6.5 — entry gates
`Nifty5EmaSkipReason` declares `BEFORE_CUTOFF`, `AFTER_CUTOFF`, `RISK_TOO_WIDE`
and nothing else. Gates are evaluated in plan order; `max_sl_points` is tested
against **final** risk. A gated bar emits `NONE` with `NaN` levels, writes
`skip_reason`, and still consumes the alert.

### §10 — determinism
No RNG imported. One forward pass. `calculate_indicators` returns a copy.
`reset_ema_daily=True` re-indexes on the original index. The float formulas in
`_plan_entry` are written in the plan's order and not algebraically refactored.
`test_running_the_same_instance_twice_gives_identical_frames` asserts
`assert_frame_equal` on two runs of one instance.

### §12 — public interface
`Nifty5EmaStrategy(params)`, properties `name`
(`nifty_5ema_sell_5m` / `nifty_5ema_buy_15m`), `warmup_bars`, `timeframe`, and
the four lifecycle methods. `name` is set in `__init__` rather than declared as
a property, because `BaseStrategy` declares `name` as a writable class attribute
and overriding a writable attribute with a read-only property is a `mypy` error.
All §12.1 diagnostic columns are emitted, and no §9.1 field that would require
an absent layer is faked.

### §12.2 — logging
`_log = get_logger()` at module level (matching `market_data/cleaner.py`), a
single `DEBUG` record at the end of `generate_signals` with bar/alert/
replacement/invalidation/entry/skip counts. No per-bar logging, no `print`, no
file writes.

### §13 — tests
| Plan item | Test(s) |
|---|---|
| §13.1 #1 | `test_a_low_exactly_on_the_ema_is_not_an_alert` |
| §13.1 #2 | `test_a_low_five_paise_above_the_ema_is_an_alert` |
| §13.1 #3 | `test_only_the_newest_of_three_alert_candles_is_active` |
| §13.1 #4 | `test_an_ema_touch_disarms_the_alert`, `test_reading_b_keeps_the_alert_armed_through_an_ema_touch` |
| §13.1 #5 | `test_an_alert_armed_past_max_armed_bars_is_discarded` |
| §13.1 #6 | `test_a_gap_through_the_trigger_still_signals_at_the_planned_level` |
| §13.1 #7 | `test_final_risk_above_max_sl_points_skips_and_consumes_the_alert` |
| §13.1 #9 | `test_the_floor_lifts_four_point_risk_to_ten_and_the_target_to_thirty`, `test_the_buy_side_mirrors_the_floored_geometry` |
| §13.1 #14 | `test_the_ema_carries_across_the_session_boundary`, `test_reset_ema_daily_reseeds_on_the_first_bar_of_each_session`, `test_the_session_boundary_disarms_without_disturbing_the_ema` |
| §13.2 #2/3/5/9 | `test_truncating_the_input_does_not_change_the_surviving_signals`, `test_mutating_a_later_bar_leaves_earlier_rows_unchanged` |
| §13.2 #4 | `test_the_alert_candle_cannot_trigger_itself`, `test_allow_entry_on_alert_candle_lets_the_alert_trigger_itself` |
| §13.2 #5 | `test_an_unconfirmed_swing_high_is_not_used`, `test_a_swing_high_becomes_usable_on_its_confirmation_bar` |
| §13.2 #10 | `test_the_strategy_module_never_shifts_a_series_forward` |
| §13.2 #11 | `test_validate_rejects_the_wrong_bar_spacing` |
| §13.3.1 | `test_running_the_same_instance_twice_gives_identical_frames` |
| §13.3.2 | `test_calculate_indicators_does_not_mutate_its_input` |
| §13.3.3 | `test_the_signal_frame_honours_the_contract`, `test_the_buy_setup_emits_only_long_intent` |
| §13.3.4 | `test_the_warmup_prefix_emits_nothing_and_arms_nothing`, `test_the_effective_warmup_covers_the_slowest_indicator` |
| §13.3.5 | `test_invalid_parameters_are_rejected` (parametrised) |
| §13.3.6 | the six `test_validate_rejects_*` tests |
| §13.3.7 | `test_an_entry_at_the_closing_cutoff_is_skipped`, `test_an_entry_in_the_last_eligible_bar_is_emitted`, `test_an_entry_before_the_opening_cutoff_is_skipped` |
| §13.3.8 | `test_a_corrupt_bar_while_armed_is_reported_with_its_timestamp`, `test_a_bar_inside_the_touch_buffer_band_holds_the_alert` |
| §13.3.9 | `test_the_buy_setup_stops_on_the_trigger_candle_and_ignores_swings`, `test_the_sell_setup_computes_a_swing_series` |
| §13.3.10 | `test_sell_triggers_only_rise_across_a_replacement_chain`, `test_buy_triggers_only_fall_across_a_replacement_chain` |
| §13.3.11 | `test_reading_b_keeps_the_alert_armed_through_an_ema_touch`, `test_a_held_alert_can_still_fire_inside_the_staleness_bound` |
| extra | `test_the_instance_name_and_timeframe_reflect_the_configuration`, `test_the_volatility_floor_stays_static_when_the_atr_is_small` |

All fixtures are hand-built. A flat prefix of `O=100.00 H=100.50 L=99.50
C=100.00` candles pins the EMA at exactly 100.00 and the ATR at exactly 1.00, so
each interesting bar's EMA follows `(close + 2 * prev_ema) / 3` and is written
out in a comment beside the bar that produces it.

---

## User decisions implemented

| Decision | Where |
|---|---|
| `max_sl_points` tests **final** risk | `_entry_skip_reason`, with a comment saying why |
| Branch 4 holds when `touch_buffer_points > 0`, raises only at `0` | `_run_state_machine`, branches 4a/4b |
| ATR for the floor comes from the **emitting** bar | `_plan_entry`, with a comment |
| Trigger break is inclusive (`<=` / `>=`) | `_breaks_trigger`, with a comment |
| `TRIGGER_CANDLE` member of `sl_source` | `SlSource` |
| `BEFORE_CUTOFF` skip reason | `Nifty5EmaSkipReason` |
| Three-SL-per-day rule deferred to the Risk Engine | no daily counter exists; the strategy keeps emitting |

---

## Assumptions

1. **`allow_entry_on_alert_candle` semantics.** Plan §6.3 attaches the comment
   "the alert candle cannot trigger itself, unless `allow_entry_on_alert_candle`
   is True" to the guard `t > alert_index`. For the flag to mean anything, it
   must relax that guard to permit `t == alert_index`, so a bar that arms the
   machine from `IDLE` is evaluated as a trigger bar on the same bar when the
   flag is set (and then trivially breaks its own extreme). The default of
   `False` leaves the plan's behaviour untouched, and the guard is also what
   stops a freshly armed bar from "replacing" itself via branch 2. A bar that
   *replaces* an existing alert still stops there, exactly as §6.3 branch 2
   states. Note that under the plan's branch ordering a bar which is both a
   valid alert and a trigger break emits an **entry** (branch 1 precedes branch
   2) — that is what makes the trigger-monotonicity invariant true, so the
   §13.2 item-4 fixture is built with the previous alert already dead
   (session boundary) rather than still armed.
2. **Swings are detected on rounded highs.** §6.0 rule 1 says no comparison may
   reference an unrounded price, and the swing level is compared against
   `high_rounded`. Rounding first also means a sub-tick difference cannot create
   a pivot that would not exist on the chart.
3. **`ema_at_alert` and `alert_open/high/low/close` are the rounded values** —
   the numbers the decision was actually made on. The raw EMA is still available
   on every row in the `ema` column.
4. **`atr_at_signal` records the substituted `0.0`** when the ATR is `NaN`, so
   the diagnostic explains the floor that was applied.
5. **`armed_trigger_price` is end-of-bar state**: on bar `t` it holds the level
   resting from `t`'s close into `t+1`. It is therefore populated on the alert
   bar itself and `NaN` on the bar that consumes the alert (which carries
   `trigger_price` instead).
6. **Staleness is only reachable under a non-default configuration.** With
   `touch_buffer_points = 0` and `invalidate_on_ema_touch = True`, every armed
   bar must take branch 1, 2 or 3, and branch 2 resets the clock — so
   `max_armed_bars` can only bite under reading (B) or inside a buffer band.
   The §13.1 #5 test therefore uses `invalidate_on_ema_touch=False`. This is a
   property of the plan's own rules, not a deviation from them.
7. **`BEFORE_CUTOFF` is unreachable at its 09:20 default on 5-minute bars**
   (only the 09:15 bar is earlier, and a session's first bar cannot host an
   entry because no alert survives the night). The test moves the cutoff to make
   the branch observable and says so in a comment.
8. Bar timestamps are open-time; asserting that convention is the loader's job
   (§13.2 item 1) and is documented rather than tested here.

---

## Dependencies not yet present

None. Everything this module imports exists and was read before coding:
`strategies/base.py`, `indicators/{ema,atr,swings}.py`, `core/enums.py`,
`market_data/schema.py`, `utils/logging.py`. The MISSING items in plan §14
(resampling, fill engine, risk engine, options layer, analytics) block *running
a backtest*, not writing or unit-testing this strategy.

Note for the reviewer: `pyproject.toml` excludes `strategies/_proposals` from
both `ruff` and `mypy`, so neither tool inspects this staging copy by default.
Both must be run after installation, against `strategies/nifty_5ema.py` and
`tests/test_nifty_5ema.py`. The code was written to the installed paths (the
test module imports `strategies.nifty_5ema`), so no edits are needed on install
— only the move. Two diagnostics appear only while the files sit in staging and
disappear on install; they must not be "fixed":

- `D103` on every test function — the `"tests/**" = ["D"]` per-file-ignore does
  not match `strategies/_proposals/nifty_5ema/tests/...` but does match the
  installed `tests/test_nifty_5ema.py`.
- `I001` on the strategy module — ruff classifies `strategies.nifty_5ema` as
  third-party only because the installed file does not exist yet. The import
  block is already in correct first-party order.

---

## CHANGELOG (revision cycles)

- v1: initial proposal.
- v2: reviewer-requested fixes, three items, no behaviour change.
  1. **`nifty_5ema.py` module docstring — ruff `D301`.** The "Meaning of an
     `ENTER_*` row" paragraph used the RST escaped-space idiom (`\\`) to attach
     a comma to an inline-literal, which was the file's only backslash and
     tripped `D301 Use r""" if any backslashes in a docstring`. Rewritten with
     em-dashes so no escape is needed:
     *"a stop order resting at ``trigger_price`` -- whose level was fixed at the
     close of an earlier bar -- was hit at some instant inside bar ``c``."*
     The meaning of the paragraph is unchanged. Ruff's own suggestion (`r"""`)
     was **not** applied: it would render the escape as two literal backslashes.
  2. **`nifty_5ema.py` `_ema_series` — mypy `no-any-return`.** Under the
     installed pandas-stubs `pd.concat(...)` reveals as `Any`, so the chained
     `pd.concat(per_session).reindex(source.index)` return expression was `Any`
     and tripped `warn_return_any` under `strict = true`. Split into an
     annotated intermediate (`combined: pd.Series = pd.concat(per_session)`,
     then `return combined.reindex(source.index)`). No `# type: ignore` was
     used, and the `reset_ema_daily=True` code path is byte-for-byte equivalent.
  3. **`MANIFEST.md` install map.** Removed the stale row for
     `nifty_5ema_patch_note.txt` (an accidental file from the v1 cycle, since
     deleted) along with its dangling "see note at the end" reference. The
     install map now describes exactly the three files present. Also folded the
     reviewer's staging-artifact findings (`D103`, `I001`) into the
     "Dependencies not yet present" note so a future reviewer does not
     re-litigate them.
