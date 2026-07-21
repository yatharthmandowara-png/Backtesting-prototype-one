SPEC: 5 EMA Mean-Reversion Strategy — Nifty 50 Options Backtester
Spec version: 1.0 Target consumer: Claude Code (implementation agent) Instrument scope: Nifty 50 index options ONLY. No Bank Nifty. No stocks. No futures. Deliverable: A historical backtesting engine, not a live trading system.


0. HOW TO READ THIS SPEC
This document is written to be executed literally. It is deliberately over-specified because the source strategy (a retail trading PDF) is written in natural language full of ambiguities that silently destroy backtest validity if resolved incorrectly.

Conventions used throughout:

Marker
Meaning
MUST
Non-negotiable. Implement exactly as written.
MUST NOT
Forbidden. If the code does this, the backtest is invalid.
SHOULD
Strong default. Deviate only with a config flag and a comment explaining why.
CONFIG
Exposed as a tunable parameter in the config file. Do not hardcode.
VERIFY
A value that changes over time. Confirm against a live source before running.
AMBIGUITY
A place the source document is unclear. The spec's resolution is authoritative.
TRAP
A known way to accidentally produce a fake-profitable backtest.


Prime directive: If any instruction in this spec conflicts with an intuition about "what the strategy probably means," follow this spec. If this spec is silent on something, stop and ask the user rather than guessing — a guess in backtest logic is indistinguishable from a bug.


1. STRATEGY THESIS (WHY THIS IS SUPPOSED TO WORK)
The 5-period EMA tracks price more tightly than any longer moving average. When a candle forms entirely on one side of the 5 EMA — i.e. even its nearest extreme fails to touch the EMA line — price is in a state of measurable stretch. The strategy asserts that stretch resolves via reversion toward the mean.

The mental model from the source: an elastic band between price and the 5 EMA. More stretch = more tension = stronger snap-back.

Critical honesty note for the implementer: the source document claims 50–70% accuracy and guarantees profitability at 1:3 RR. These are marketing claims with no published evidence. The entire purpose of this backtester is to test those claims, not to assume them. Do not build anything that presupposes the strategy works. Report results even when — especially when — they are bad. A backtest that confirms the strategy loses money is a successful backtest.


2. INSTRUMENT AND MARKET CONTEXT
2.1 Traded instrument
Parameter
Value
Notes
Underlying
NIFTY 50 index
Signals generated on spot, not futures, not premium
Traded product
NIFTY weekly/monthly index options (CE and PE)


Exchange
NSE


Lot size
65
VERIFY — revised effective Jan 2026, was 75. CONFIG
Weekly expiry day
Tuesday
VERIFY — moved from Thursday effective 01-Sep-2025. CONFIG
Holiday rule
If expiry Tuesday is a market holiday, expiry moves to the previous trading day


Strike interval
50 points
VERIFY. CONFIG
Tick size
0.05


Session
09:15:00 – 15:30:00 IST


Timezone
Asia/Kolkata. MUST store all timestamps tz-aware.



2.2 Why Nifty-only changes the source strategy
The source document is written for Bank Nifty. Bank Nifty weekly options were discontinued by NSE in Nov 2024 (monthly only now), which is one practical reason the user trades Nifty. Two adaptations follow and MUST be applied:

The ₹30–40 minimum stop-loss in the source is a Bank Nifty number and MUST NOT be copied to Nifty verbatim. Bank Nifty trades at a materially higher index level and higher absolute point volatility. Using a 30–40 point floor on Nifty would be a disproportionately wide stop, which inflates risk per trade and — because targets are 3× the stop — produces unreachable targets. See §5.6 for the correct volatility-normalised formulation.

Expiry-day dynamics differ. Nifty weekly options on expiry Tuesday have near-zero extrinsic value and violent gamma behaviour. See §7.4.
2.3 Signal source decision (LOCKED)
Signals are computed on NIFTY 50 spot index candles. Not futures. Not option premium.

Rationale, so the implementer does not "improve" this later:

Spot has no basis, no roll discontinuity, no expiry-week distortion. The 5 EMA relationship is clean.
Futures carry basis that varies with time-to-expiry and dividend expectations, and roll gaps create artificial EMA breaks.
Option premium is disqualified outright. Applying a mean-reversion indicator to a premium series is invalid because premium is contaminated by theta decay (a monotone downward drift unrelated to direction) and IV changes (which move premium without moving the underlying). A "stretch from the 5 EMA" on a premium chart may be pure vol expansion. MUST NOT implement premium-based signalling, even as an option.
2.4 Execution decision (LOCKED)
Signal, stop-loss, and target are all defined in NIFTY SPOT POINTS.
The position is an option.
When spot touches the SL level or the target level, the option is exited at market.

This means the option position has no stop-loss order resting on it in the backtest. The trigger is a spot level; the fill is an option price. Implement exactly this. See §7.5 for the exit-pricing mechanics.


3. DATA REQUIREMENTS
3.1 Required datasets
Dataset A — Nifty 50 spot OHLC (signal generation)

Field
Type
Notes
timestamp
datetime, tz-aware IST
Bar OPEN time. See §3.3.
open, high, low, close
float


volume
int, nullable
Spot index volume is often absent; not used by the strategy


Required timeframes: 1-minute (base), from which 5-min and 15-min are resampled.

Dataset B — Nifty option chain historical quotes (execution)

Field
Type
Notes
timestamp
datetime, tz-aware IST


expiry
date


strike
int


option_type
enum CE/PE


open, high, low, close
float
Premium
bid, ask
float, nullable
If present, use for realistic fills (§8.2)
volume, open_interest
int, nullable
Used for liquidity filter (§7.3)


Required timeframe: 1-minute, matching the spot base timeframe.

Dataset C — NSE trading holiday calendar for the backtest period. Needed for expiry rolling.
3.2 Minimum history
CONFIG backtest.start_date, backtest.end_date.

SHOULD cover a minimum of 3 years and MUST span at least one high-volatility regime and one low-volatility/range-bound regime. A mean-reversion strategy tested only in a chop regime will look excellent and then fail in a trend regime. If the available data is shorter, the report MUST print a prominent warning stating the regime coverage is insufficient.
3.3 Timestamp convention (CRITICAL)
AMBIGUITY: Indian data vendors are inconsistent about whether a bar's timestamp is its open time or close time.

Resolution — MUST: Normalise all bars to open time. A 5-minute bar stamped 09:15:00 covers [09:15:00, 09:20:00). Its close is knowable only at 09:20:00.

TRAP: If bars are stamped at close time and the code treats them as open time, every signal is evaluated one bar early — a full look-ahead bias that will make almost any strategy look profitable. The loader MUST contain an explicit assertion validating the convention (e.g. the first bar of the session is 09:15, not 09:20), and MUST raise a hard error on violation. Do not auto-correct silently.
3.4 Resampling rules
Resample from 1-minute using left-closed, left-labelled bins anchored at 09:15:00.

5-min bars: 09:15, 09:20, 09:25, ..., 15:25. Final bar covers [15:25, 15:30).
15-min bars: 09:15, 09:30, 09:45, ..., 15:15. Final bar covers [15:15, 15:30).

Aggregation: open=first, high=max, low=min, close=last, volume=sum.

MUST NOT resample across session boundaries. Each trading day is resampled independently, then concatenated. A bin MUST NOT contain minutes from two different dates.

MUST drop bins with zero underlying 1-minute bars rather than forward-filling them.
3.5 Data quality gates
Before any backtest runs, the loader MUST check and report:

Missing sessions vs. the holiday calendar.
Sessions with fewer than the expected number of 1-min bars (375 for a full session).
Zero or negative prices; high < low; close outside [low, high].
Spot gaps > CONFIG data.max_gap_pct (default 3%) between consecutive closes — flag, do not drop; these are real gap days and are strategically relevant (§7.6).
Option records where close <= 0.
Option chain coverage: for every spot signal timestamp, at least one valid tradable strike must exist. If option data is missing for a signal, the trade MUST be recorded as SKIPPED_NO_DATA, not silently dropped. Skipped-trade count MUST appear in the final report.

TRAP: Silently dropping trades with missing option data biases results upward, because missing data correlates with illiquid/fast-moving conditions where fills are worst.


4. INDICATOR SPECIFICATION
4.1 The 5 EMA — exact definition
The only indicator. Computed on the close of the signal timeframe.

alpha = 2 / (period + 1) = 2 / 6 = 0.333333...

EMA[0] = close[0]                       # seed

EMA[i] = alpha * close[i] + (1 - alpha) * EMA[i-1]

CONFIG indicator.ema_period (default 5). CONFIG indicator.ema_source (default close).

Requirements:

MUST use the standard recursive EMA above, matching TradingView/most Indian charting platforms. MUST NOT use SMA, WMA, or a Wilder-smoothed variant.
MUST seed with a simple close (or SMA of first N) and then discard the first warmup_bars = 50 bars of the whole series from signal eligibility so the seed choice cannot affect results. CONFIG indicator.warmup_bars.
The EMA value used to classify a candle is the EMA computed at that candle's own index, i.e. including that candle's own close. AMBIGUITY resolved: the source says "closes above the 5 EMA" — this means above the EMA value of that bar, not the previous bar's EMA.
MUST compute the 5-min EMA and the 15-min EMA as fully independent series. They are unrelated numbers. MUST NOT derive one from the other.
4.2 EMA continuity across sessions (CRITICAL)
AMBIGUITY: Does the EMA reset each morning, or carry over from the previous session's close?

Resolution — MUST: carry over. The EMA series is continuous across trading days.

Rationale, and this is load-bearing for the strategy: §7.6 of the source describes gap openings as the best setups, precisely because a gap places price far from the 5 EMA at the open. That deviation only exists if the EMA carries yesterday's level into today. Resetting the EMA daily would destroy the single highest-conviction setup class in the strategy.

CONFIG indicator.reset_ema_daily (default false). Expose it so the alternative can be measured, but default MUST be false.
4.3 The "touch" test — exact definition
This is the single most important line of code in the system.

For a SELL alert candle, the candle's low MUST NOT touch the EMA:

is_valid_sell_alert  =  (close > ema)  AND  (low  > ema + touch_buffer)

For a BUY alert candle, the candle's high MUST NOT touch the EMA:

is_valid_buy_alert   =  (close < ema)  AND  (high < ema - touch_buffer)

Rules:

Comparisons MUST be strict (>, <). Equality is a touch, and a touch invalidates.
CONFIG signal.touch_buffer_points, default 0.0. This exists for sensitivity analysis only.
MUST round both the EMA and the OHLC to 2 decimals before comparing, to avoid float noise producing a "0.0000001 point non-touch." TRAP: unrounded float comparison creates phantom valid setups that would never be valid on a real chart.
MUST log, for every alert candle, the measured stretch:
Sell: stretch = low - ema
Buy: stretch = ema - high This becomes a per-trade feature for the analysis in §9.4.


5. TRADE LOGIC — THE STATE MACHINE
Implement as an explicit finite state machine, one instance per direction per timeframe. MUST NOT implement as ad-hoc boolean flags; the reset logic in §5.4 is where naive implementations break.
5.1 States
IDLE            -> no valid alert candle exists

ARMED           -> a valid alert candle exists; waiting for the trigger level to break

IN_POSITION     -> entered; managing SL / target

PARTIAL_TRAILING-> target hit, partial booked, trailing the remainder

FLAT_FOR_DAY    -> 3-SL rule tripped, or forced square-off time reached
5.2 The SELL setup (bearish / buy PE)
Timeframe: 5-minute. CONFIG sell.timeframe (default 5min).

Step
Rule
1. Alert candle
Candle closes above the 5 EMA AND its low does not touch the EMA (§4.3).
2. Trigger level
trigger = alert_candle.low
3. Entry
A subsequent candle trades below trigger. Entry is a stop order at trigger.
4. Stop loss
SL = min(alert_candle.high, nearest_swing_high) — whichever is closer to entry. See §5.5.
5. Minimum SL
Apply the volatility floor of §5.6.
6. Target
target = entry - 3 × risk, where risk = SL - entry. See §5.7.


Direction of the option trade: BUY PE (see §7.1 for why not sell CE).
5.3 The BUY setup (bullish / buy CE)
Timeframe: 15-minute. CONFIG buy.timeframe (default 15min).

Step
Rule
1. Alert candle
Candle closes below the 5 EMA AND its high does not touch the EMA (§4.3).
2. Trigger level
trigger = alert_candle.high
3. Entry
A subsequent candle trades above trigger. Entry is a stop order at trigger.
4. Stop loss
SL = min(alert_candle.low, trigger_candle.low) — i.e. whichever is lower. Note this differs from the sell side.
5. Minimum SL
Apply the volatility floor of §5.6.
6. Target
target = entry + 3 × risk, where risk = entry - SL.


Direction: BUY CE.

Note the asymmetry and preserve it: sells use 5-min, buys use 15-min. The source's stated reason is that downside moves are driven by panic and resolve fast, while upside moves need accumulation and therefore more confirmation. CONFIG both timeframes so the asymmetry itself can be tested — one of the most valuable experiments this backtester can run is whether the asymmetry is justified or folklore.
5.4 Alert candle reset / re-entry logic (HIGH BUG RISK)
The source says: if the alert candle's trigger is not broken by the next candle, and that next candle also does not touch the EMA, the new candle becomes the alert candle and the old one is discarded. "The most recently formed alert candle is always the active one."

Evaluate at the close of every candle while in ARMED, in this exact order:

ON_CANDLE_CLOSE(c) while ARMED (sell-side example):

  1. If c traded below trigger during its formation  -> handled by §5.8 (entry). Stop.

  2. If c is a valid sell alert candle (§4.3)

         -> REPLACE the active alert candle with c.

            trigger = c.low ; stay ARMED.

  3. Else if c.low <= ema[c]  (c touched or crossed the EMA)

         -> INVALIDATE. Discard the alert candle. -> IDLE

  4. Else (c did not touch the EMA but also is not a valid alert —

           i.e. it closed below the EMA while its low stayed above it,

           a geometric impossibility, so this branch is unreachable;

           assert it and raise if hit)

         -> assert False

AMBIGUITY — the invalidation question. The source never states what happens when a candle touches the EMA while an alert candle is armed. Two defensible readings:

(A) Invalidate. The stretch has resolved; price reverted to the mean without a trigger. The setup's premise is gone. This spec adopts (A) as the default.
(B) Keep the old alert candle armed indefinitely until its trigger breaks.

MUST implement (A) as default and expose CONFIG signal.invalidate_on_ema_touch (default true) to test (B). Reading (B) allows an alert candle to sit armed for hours and fire on a stale level; expect it to degrade results, but measure it rather than assuming.

Additional bounds — MUST:

CONFIG signal.max_armed_bars (default 20). If the alert candle has been armed for more than this many bars without triggering, invalidate and return to IDLE. Prevents stale-level entries.
An alert candle MUST be invalidated at end of session. No alert survives overnight.
The reset chain can repeat any number of times within the bound above.
5.5 "Nearest swing high" — exact definition (sell side)
The source says "nearest swing high" without defining it. AMBIGUITY resolved:

A swing high is a fractal pivot: bar i where

high[i] > high[i-1] AND high[i] > high[i-2] AND

high[i] > high[i+1] AND high[i] > high[i+2]

CONFIG signal.swing_lookback_bars (default 2 on each side, i.e. a 5-bar fractal).

"Nearest" means the most recent confirmed swing high at or before the alert candle, searched back a maximum of CONFIG signal.swing_search_bars (default 20) bars.

MUST use only confirmed pivots — a pivot at bar i is confirmed only after bar i+2 closes. TRAP: using an unconfirmed pivot is look-ahead bias. The confirmation lag MUST be enforced in code, not assumed.

If no swing high is found in the window, fall back to alert_candle.high.

The rule is SL = min(alert_candle.high, nearest_swing_high) — the tighter stop. Note this means the swing high can only ever reduce risk, never increase it.
5.6 Minimum stop-loss floor — NIFTY-ADAPTED (DO NOT COPY BANK NIFTY)
The source prescribes ₹30–40 minimum SL. That is a Bank Nifty figure and MUST NOT be applied to Nifty. Bank Nifty's index level and absolute point range are substantially larger; the same absolute floor on Nifty is a much larger fraction of a typical candle, which both over-risks each trade and pushes the 3× target beyond what a typical reversion move delivers.

MUST implement the floor as volatility-normalised, with a static fallback:

atr = ATR(period=14) on the signal timeframe, in index points

min_sl_points = max(

    config.min_sl_floor_points,              # hard floor, default 10.0

    config.min_sl_atr_multiple * atr         # default 0.30

)

risk = max(raw_risk_from_structure, min_sl_points)

CONFIG:

Key
Default
Notes
risk.min_sl_floor_points
10.0
Absolute Nifty-point floor
risk.min_sl_atr_multiple
0.30
Fraction of 14-period ATR
risk.max_sl_points
40.0
If structural risk exceeds this, SKIP the trade


MUST record, per trade, whether the floor was binding (sl_floor_applied: bool) and whether the trade was skipped for excess risk (SKIPPED_RISK_TOO_WIDE). A strategy whose results depend heavily on the floor is fitting the floor, not the edge.

MUST calibrate before trusting results: run a sweep of min_sl_floor_points over [6, 8, 10, 12, 15, 20, 25, 30, 40] and report the performance surface (§9.5). If the surface has a single sharp peak, the parameter is overfit and the result MUST be reported as unreliable.
5.7 Target
SELL:  target = entry - (rr_multiple × risk)

BUY:   target = entry + (rr_multiple × risk)

CONFIG risk.rr_multiple (default 3.0).

risk is the final risk after the §5.6 floor is applied, not the raw structural risk. TRAP: computing the target from raw risk while stopping out on floored risk silently changes the RR and corrupts every statistic.
5.8 Entry fill mechanics (LOOK-AHEAD CRITICAL)
Entry is conceptually a stop order resting at trigger. On the signal timeframe alone, OHLC data cannot tell you when within the bar the level was hit. Resolve as follows:

MUST — primary method: 1-minute drill-down. For each signal-timeframe bar after the alert candle, walk its constituent 1-minute bars in order:

SELL side:

  for each 1-min bar m in the signal bar:

      if m.open <= trigger:                    # gapped through

          fill = m.open

          fill_time = m.timestamp

          break

      elif m.low <= trigger:                   # traded through

          fill = trigger

          fill_time = m.timestamp

          break

Mirror for the buy side (m.open >= trigger / m.high >= trigger).

MUST NOT fill at the signal bar's close, open, or any average. Those are all wrong and all flattering.

Gap handling: if the market gaps past the trigger, the fill is the open, not the trigger. The resulting risk is larger than planned. MUST recompute risk from the actual fill, then recompute the target from that actual risk, then re-apply the max_sl_points check — if actual risk now exceeds risk.max_sl_points, MUST skip the trade entirely rather than take it with a degraded RR. Log as SKIPPED_GAP_RISK.

CONFIG execution.allow_entry_on_alert_candle (default false). The trigger MUST be broken by a subsequent candle. The alert candle cannot trigger itself.
5.9 Same-bar SL and target ambiguity
If, within a single signal-timeframe bar, both the SL level and the target level are touched, the outcome is ambiguous from OHLC alone.

MUST — primary method: resolve using 1-minute bars, walking chronologically, first level touched wins. Within a single 1-minute bar that touches both, apply the pessimistic rule below.

MUST — fallback when 1-min data is unavailable: assume the stop-loss was hit first. Always.

CONFIG execution.ambiguous_bar_resolution, allowed values pessimistic (default) | one_minute. MUST NOT offer an optimistic setting.

TRAP: This single assumption can swing a 1:3 strategy from apparently profitable to clearly unprofitable. Any backtest that resolves ambiguity favourably is worthless. The report MUST state which method was used and MUST report the count of ambiguous bars encountered.
5.10 Exit priority within a bar
Evaluate in this fixed order at each 1-minute step while IN_POSITION:

Stop-loss touched → exit full, outcome = SL
Target touched → book partial, transition to PARTIAL_TRAILING
Trailing SL touched (if PARTIAL_TRAILING) → exit remainder, outcome = TRAIL
Forced square-off time reached → exit all, outcome = EOD
5.11 Partial booking and trailing stop
On target:

Book CONFIG risk.partial_book_pct of the position (default 0.50, i.e. half the lots).
MUST round to whole lots. With lot size 65 and a 1-lot position, 50% is not expressible — MUST define behaviour: CONFIG risk.partial_rounding = book_all (default for single-lot) | book_none | round_down. Default book_all means a 1-lot trade simply exits fully at target and never trails. MUST report how many trades were affected by this.
Move the stop on the remainder to breakeven immediately on partial booking. CONFIG risk.move_to_breakeven_on_partial (default true).

Then trail, per the source:

SELL trades: after each new BEARISH candle closes (close < open),

             SL := that candle's HIGH

BUY trades:  after each new BULLISH candle closes (close > open),

             SL := that candle's LOW

MUST enforce monotonicity: the trailing stop MUST NOT ever move against the position. For a sell, the new SL is accepted only if it is lower than the current SL. For a buy, only if higher. A candle that would loosen the stop is ignored.

MUST evaluate the trail only on closed candles of the signal timeframe. MUST NOT trail intrabar — that is look-ahead.
5.12 Forced square-off
CONFIG execution.square_off_time (default 15:20:00 IST).

MUST exit all open positions at market at this time.
MUST NOT hold any position overnight. This is an intraday scalping strategy; overnight gap risk on a long-option position is not part of the tested edge.
Outcome tagged EOD.
5.13 New entries cutoff
CONFIG execution.no_new_entries_after (default 15:00:00 IST).

No new position may be opened after this time. A trade entered at 15:18 cannot reach a 1:3 target before square-off; including such trades adds noise, not edge.

CONFIG execution.no_new_entries_before (default 09:20:00 IST). The first 5-min bar of the session is frequently distorted; expose the option to skip it and measure the difference.


6. RISK MANAGEMENT RULES
6.1 The 3-SL daily rule
If three stop-losses are hit in a single session, stop trading for the remainder of that session.

CONFIG risk.max_daily_sl (default 3).

AMBIGUITY resolved — what counts as an SL:

Outcome
Counts toward the 3-SL limit?
SL (full stop hit, loss)
Yes
TRAIL exit at a profit
No
TRAIL exit at breakeven
No
TARGET partial then trail
No
EOD square-off at a loss
No — CONFIG risk.eod_loss_counts_as_sl, default false
SKIPPED_*
No


MUST track the counter per calendar trading day and reset at session start. MUST apply the counter across both directions and both timeframes combined — it is a daily limit on the trader, not per-setup.

On tripping, transition to FLAT_FOR_DAY. Open positions at the moment of tripping are MUST managed to their normal exit — the rule stops new entries, it does not force liquidation.
6.2 Position sizing
CONFIG risk.sizing_mode:

fixed_lots (default): CONFIG risk.lots (default 1).
fixed_rupee_risk: CONFIG risk.rupee_risk_per_trade. Lots derived from the option-premium risk estimate, MUST round down to whole lots, MUST skip the trade if the result is 0.
percent_equity: CONFIG risk.equity_risk_pct (default 1.0), against a running equity curve seeded at CONFIG backtest.initial_capital.

MUST enforce a maximum of one open position at a time by default. CONFIG risk.max_concurrent_positions (default 1). If the 5-min sell setup and the 15-min buy setup fire simultaneously in opposite directions, MUST take neither and log SKIPPED_CONFLICT. Do not hedge; do not pick one arbitrarily.
6.3 Why 50% accuracy is claimed to be profitable — and how to actually test it
The source's arithmetic: at 1:3 RR, 10 trades at 50% accuracy = 5 × (+3R) + 5 × (−1R) = +10R.

This arithmetic is correct and also misleading, for reasons the backtester MUST quantify:

It assumes every win is a full 3R. In reality, trailing exits, EOD square-offs, and partial booking mean the average win is materially below 3R. MUST report the true realised average win in R, not the theoretical 3R.
It ignores costs. See §8. On Nifty options, round-trip costs plus slippage can consume a meaningful fraction of a small-R move.
It ignores that RR and win rate are inversely related. Demanding 3R lowers hit rate. The 50% and the 1:3 cannot be assumed independent; the backtest measures the actual joint outcome.
It ignores the 3-SL rule's effect on the distribution, which truncates bad days (good) but also removes recovery trades (measurable, not obviously good).

MUST produce a dedicated report section comparing the source's theoretical +10R/10-trades claim against the measured result, stated plainly.


7. OPTIONS TRANSLATION LAYER
This layer converts an index-level signal into an option position. It is where most of the real-world slippage between "the chart said 1:3" and "my P&L" lives.
7.1 Direction mapping
Spot signal
Option action
Rationale
SELL (bearish)
BUY PE


BUY (bullish)
BUY CE




MUST NOT implement option selling (short CE / short PE), despite the source mentioning it. Reasons:

Short options carry undefined risk and large margin requirements that this spec does not model.
The strategy's stop-loss is a spot level; a short-option position stopped at a spot level has a loss profile the 1:3 arithmetic does not describe.
The user's stated scope is buying Nifty options.

If short-selling is ever added, it requires a separate spec with a margin model. Do not add it here.
7.2 Strike selection
CONFIG options.strike_selection, default ATM.

Mode
Definition
ATM
Strike nearest to spot at entry time, rounded to the nearest 50
ITM_1
One strike in-the-money (higher delta, lower gamma risk, more expensive)
OTM_1
One strike out-of-the-money (cheaper, lower delta — worst for this strategy)
DELTA_TARGET
Nearest strike to CONFIG options.target_delta (default 0.50)


Guidance the implementer MUST encode as a warning in the report: OTM strikes have low delta, meaning a 3× move in spot points translates to a much smaller-than-proportional premium move, while theta bleeds faster in percentage terms. A 1:3 spot RR does not produce a 1:3 premium RR on OTM options. The report MUST show realised premium-RR alongside spot-RR for every strike mode tested.
7.3 Expiry selection
CONFIG options.expiry_selection, default nearest_weekly.

Mode
Definition
nearest_weekly
Nearest Tuesday expiry ≥ today
next_weekly
The following week's expiry
monthly
Last Tuesday of the month


MUST apply the holiday rule: if the expiry Tuesday is an NSE holiday, expiry is the previous trading day.

CONFIG options.min_days_to_expiry (default 0) and options.avoid_expiry_day (default false).
7.4 Expiry-day handling (Nifty-specific hazard)
On expiry day, weekly options have near-zero extrinsic value. Consequences the model MUST honour:

ATM premium behaves almost binary; gamma is extreme; a 10-point spot move can double or halve an ATM premium.
Bid-ask spreads widen sharply in the final 60 minutes.
MUST apply an expiry-day slippage multiplier: CONFIG costs.expiry_day_slippage_mult (default 2.0).
MUST tag every trade with is_expiry_day: bool and MUST report expiry-day performance as a separate cohort in §9.3. If the strategy's entire edge lives on expiry days, that is a critical finding, not a footnote.
7.5 Exit pricing mechanics (index trigger → option fill)
When the spot SL or target level is touched at 1-minute bar m:

Identify m — the 1-minute spot bar where the level was touched.
Take the same-timestamp 1-minute option bar for the held contract.
Fill price: CONFIG execution.option_fill_method:
close (default): the option bar's close.
ohlc4: average of the option bar's O/H/L/C.
adverse: the worst price within the option bar (option low when exiting a long, option high when entering). Most conservative; SHOULD be run at least once as a stress test.
Apply slippage and costs per §8.

MUST NOT compute the option exit price from a Black-Scholes model when real quotes exist. MUST NOT assume the option moved by delta × spot_move — that ignores IV changes and is optimistic in exactly the fast conditions where this strategy trades.

MUST handle the case where the option 1-minute bar is missing at the exit timestamp: search forward up to CONFIG execution.max_fill_search_minutes (default 3); if still missing, mark the trade DATA_GAP_EXIT and exclude it from headline statistics while still reporting its count.
7.6 Gap-open setups
The source calls gap openings the highest-quality setups: a gap places price far from the carried-over 5 EMA, creating maximum stretch, and "the first candle that does not touch the EMA after the gap is the alert candle."

MUST implement this as a natural consequence of §4.2 (EMA carry-over) — no special-case code. If the EMA carries over correctly, gap-day alert candles form automatically.

MUST additionally tag each trade with:

gap_pct = (today_open − prev_close) / prev_close × 100
is_gap_day = abs(gap_pct) >=  CONFIG analysis.gap_threshold_pct (default 0.50)

and report gap-day trades as a separate cohort (§9.3). The source's claim that these are the cleanest setups is a testable hypothesis, and this backtester exists to test it.

Note on the source's "market crash / ATH reversal" section: it recommends favouring the sell side in crash conditions. MUST NOT hardcode any discretionary regime filter. Instead, tag each trade with a regime label (§9.3) and let the analysis show whether the claim holds. Discretionary overlays implemented as code are how backtests get fitted to remembered history.


8. COSTS AND SLIPPAGE
A backtest without costs is not a backtest. Costs MUST be on by default. CONFIG costs.enabled (default true). If ever disabled, every output artefact MUST be watermarked GROSS — NOT TRADEABLE.
8.1 Cost model
All values CONFIG, all VERIFY against the user's actual broker before any conclusion is drawn:

Component
Default
Basis
Brokerage per order
₹20
Flat, per leg
STT on option sell
0.10% of premium
Sell side only — VERIFY, this rate has changed
Exchange txn charge
0.035% of premium
VERIFY
SEBI turnover fee
₹10 per crore


Stamp duty on buy
0.003% of premium
Buy side only
GST
18% on (brokerage + txn + SEBI)




MUST implement as a function compute_costs(side, premium, lots, lot_size) -> float and apply on both entry and exit. MUST report total costs as a separate line and as a percentage of gross P&L. TRAP: applying costs only on exit understates them by roughly half.
8.2 Slippage
CONFIG costs.slippage_model:

fixed_pct (default): CONFIG costs.slippage_pct of premium, default 0.5%, applied adversely on both entry and exit.
fixed_points: CONFIG costs.slippage_points in premium terms.
bid_ask: if bid/ask data exists, buy at ask, sell at bid. SHOULD be preferred whenever the data supports it.

Multipliers that MUST be applied on top:

costs.expiry_day_slippage_mult (default 2.0)
costs.first_15min_slippage_mult (default 1.5) — for entries before 09:30
costs.last_15min_slippage_mult (default 1.5) — for exits after 15:15


9. OUTPUTS AND REPORTING
9.1 Trade log (one row per trade, CSV + Parquet)
MUST contain at minimum:

trade_id, date, direction (BUY/SELL), timeframe,

alert_candle_time, alert_open, alert_high, alert_low, alert_close,

ema_at_alert, stretch_points,

armed_bars_count, alert_replacements_count,

trigger_level, entry_time, entry_spot, entry_gapped (bool),

sl_spot, sl_source (ALERT_EXTREME / SWING / FLOOR),

sl_floor_applied (bool),

risk_points, target_spot, rr_planned,

option_symbol, expiry, strike, option_type, lots, lot_size,

entry_premium, entry_premium_after_costs,

exit_time, exit_spot, exit_premium, exit_premium_after_costs,

outcome (SL / TARGET_FULL / TRAIL / EOD / DATA_GAP_EXIT),

partial_booked (bool), partial_exit_premium, trail_exits (json),

gross_pnl, costs_total, slippage_total, net_pnl,

r_multiple_spot, r_multiple_premium,

mae_spot, mfe_spot, mae_premium, mfe_premium,

holding_minutes,

is_expiry_day, days_to_expiry, is_gap_day, gap_pct,

atr_at_entry, regime_label,

daily_sl_count_at_entry,

ambiguous_bar_flag (bool)

MUST also emit a separate skipped_trades.csv with the same identifying fields plus skip_reason ∈ {NO_DATA, RISK_TOO_WIDE, GAP_RISK, CONFLICT, DAILY_SL_LIMIT, AFTER_CUTOFF, ZERO_LOTS, ILLIQUID}. Skipped trades are evidence; do not discard them.
9.2 Headline metrics
Total trades · win rate · avg win (R) · avg loss (R) · expectancy (R) · profit factor · net P&L (₹) · gross P&L (₹) · total costs (₹) · costs as % of gross · max drawdown (₹ and %) · longest losing streak · Sharpe (daily, annualised) · Sortino · avg holding time · trades per day · % of days hitting the 3-SL limit.

MUST report every P&L metric both gross and net of costs, side by side. MUST report R-multiples in both spot terms and realised premium terms — the divergence between them is the single most useful number this system produces.
9.3 Required cohort breakdowns
MUST produce identical metric tables sliced by:

Direction (BUY / SELL) — tests the source's asymmetry claim
Expiry day vs. non-expiry day
Days to expiry (0 / 1 / 2 / 3+)
Gap days vs. normal days — tests the source's "gap setups are cleanest" claim
Regime: trending vs. range-bound. MUST define mechanically, e.g. ADX(14) on daily > 25 = trending. CONFIG analysis.regime_method. Mean-reversion should underperform in trends; if it does not, suspect a bug.
Volatility bucket: India VIX terciles (if VIX data available) or ATR terciles
Time of day (hourly buckets)
Stretch quintile — tests the core "more stretch = better reversion" thesis. This is the single most important cohort in the entire report. If performance does not improve monotonically with stretch, the strategy's stated mechanism is not what is producing the results.
Day of week
Month / year — checks for a single lucky period carrying the whole curve
9.4 Required diagnostic charts
Equity curve (net, with gross overlay) · drawdown underwater plot · R-multiple distribution histogram · MAE/MFE scatter · win rate by stretch quintile · rolling 60-trade expectancy · monthly returns heatmap · spot-R vs premium-R scatter (with the 45° line drawn, to show translation loss).
9.5 Robustness requirements (NON-NEGOTIABLE)
MUST implement and run all of the following before any result is presented as meaningful:

Parameter sweeps over ema_period {3,5,8,10}, rr_multiple {2,2.5,3,4}, min_sl_floor_points {6…40}, max_armed_bars {5,10,20,50}, and both timeframes {3,5,15,30 min}. Output a performance surface, not a single number. A result that survives only at exactly (5, 3.0) is overfit.
Walk-forward: split the period into rolling in-sample/out-of-sample windows (CONFIG, default 12 months IS / 3 months OOS). Report OOS performance separately. Headline results MUST be the out-of-sample numbers.
Cost sensitivity: rerun at 0×, 1×, 2×, 3× the default slippage. Report the slippage level at which expectancy crosses zero. This number is more decision-relevant than the headline P&L.
Randomised-entry control: run a variant that takes a trade at a random time with identical SL/target/sizing logic, matched for trade count and time-of-day distribution. If the real strategy does not clearly beat this control, the 5 EMA signal contributes nothing and the report MUST say so explicitly.
Monte Carlo: 1,000 bootstrap resamples of the trade sequence; report the 5th/50th/95th percentile of final equity and max drawdown.
9.6 Report tone requirement
The generated report MUST NOT editorialise in favour of the strategy. No "promising," no "strong potential." State measured numbers, state the confidence interval, state the sample size, state what would falsify the result. If the strategy is unprofitable after costs, the summary's first line MUST say so.


10. LOOK-AHEAD BIAS CHECKLIST
The implementer MUST verify each item and MUST include an automated test for each:

Bar timestamps are open-time and asserted (§3.3)
EMA at bar i uses only closes ≤ i
Alert-candle validity decided only at that candle's close
Entry never occurs on the alert candle itself
Swing pivots used only after their confirmation bar (§5.5)
Trailing stop updated only on closed candles
Same-bar ambiguity resolved pessimistically or by 1-min data, never optimistically
Option strike chosen using spot at entry time only — never the day's later prices
ATR / VIX / regime labels computed from data available at or before entry
No .shift(-n) anywhere in signal code — grep for it in CI
Resampling is left-closed, left-labelled, never forward-filled across gaps
Walk-forward OOS windows never touch IS parameter selection

MUST add a deliberate shuffle test: randomly shuffle the spot return series, rerun, confirm expectancy collapses to approximately zero minus costs. If a shuffled series still shows profit, there is a look-ahead bug. Run this in CI.


11. IMPLEMENTATION ARCHITECTURE
11.1 Suggested layout
nifty_5ema/

├── config/

│   └── default.yaml            # every CONFIG key in this spec, with defaults

├── data/

│   ├── loaders.py              # spot + option chain + holiday calendar

│   ├── validators.py           # §3.5 gates; hard-fail on violation

│   └── resample.py             # §3.4

├── indicators/

│   ├── ema.py                  # §4.1

│   ├── atr.py

│   └── swings.py               # §5.5 confirmed fractals

├── strategy/

│   ├── state_machine.py        # §5.1–5.4 — the core

│   ├── sell_setup.py

│   ├── buy_setup.py

│   └── risk_rules.py           # §5.6, §6

├── options/

│   ├── chain.py                # strike + expiry selection §7.2–7.3

│   ├── pricing.py              # fill mechanics §7.5

│   └── expiry_calendar.py      # Tuesday + holiday roll

├── execution/

│   ├── fills.py                # §5.8, §5.9

│   └── costs.py                # §8

├── backtest/

│   ├── engine.py               # bar-by-bar loop

│   └── portfolio.py

├── analysis/

│   ├── metrics.py              # §9.2

│   ├── cohorts.py              # §9.3

│   ├── charts.py               # §9.4

│   └── robustness.py           # §9.5

└── tests/

    ├── test_ema.py

    ├── test_alert_candle.py

    ├── test_state_machine.py

    ├── test_lookahead.py       # §10 — including the shuffle test

    └── fixtures/               # hand-built synthetic candle scenarios
11.2 Engine loop contract
The engine MUST be a strict forward-only loop. At each step it may read only data with timestamp ≤ the current bar's close. SHOULD enforce this structurally — e.g. pass a sliced view of the dataframe rather than the whole frame — so look-ahead is impossible by construction rather than by discipline.
11.3 Determinism
MUST be fully deterministic. Seed every RNG (Monte Carlo, randomised-entry control) from CONFIG backtest.random_seed. Same config + same data MUST produce byte-identical outputs.
11.4 Required unit tests (hand-built fixtures, not real data)
At minimum:

Candle closing above EMA with low exactly equal to EMA → not a valid alert (touch)
Candle closing above EMA with low 0.05 above EMA → valid alert
Three consecutive valid alert candles → only the third is active; alert_replacements_count == 2
Alert armed, next candle touches EMA → state returns to IDLE
Alert armed for max_armed_bars + 1 → invalidated
Trigger broken by a gap-down open → fill at open, risk recomputed, target recomputed
Recomputed risk exceeds max_sl_points → SKIPPED_GAP_RISK
Bar touching both SL and target → pessimistic mode returns SL
Structural risk of 4 points with floor 10 → final risk 10, target = entry ∓ 30
Trailing stop offered a looser level → ignored (monotonicity)
Third SL of the day → state FLAT_FOR_DAY, subsequent signals logged SKIPPED_DAILY_SL_LIMIT
Open position at 15:20 → forced EOD exit
Costs applied on both legs; a zero-move round trip yields a net loss
EMA continuity: last bar of day N and first bar of day N+1 form one continuous recursion


12. WHAT THIS SPEC DELIBERATELY DOES NOT AUTHORISE
To prevent scope drift, the implementation MUST NOT include, unless the user explicitly asks in a later instruction:

Live or paper order placement of any kind. This is a backtester.
Broker API integration (Zerodha/Kite, Angel, Dhan, etc.).
Any instrument other than Nifty 50 index options.
Short option positions (§7.1).
Any additional indicator — no RSI, no VWAP, no supertrend, no volume filter. The strategy is the 5 EMA alone. Adding confluence filters mid-implementation is the most common way a simple strategy becomes an unfalsifiable one.
Machine-learning entry filters.
Any discretionary "market condition" override not implemented as a measurable, logged tag.


13. OPEN QUESTIONS FOR THE USER
The implementer SHOULD surface these before or during the first run rather than assuming:

Data source and format for Nifty spot 1-min and historical option chain 1-min. These are the binding constraint — reliable Indian 1-min option chain history is the hardest input to obtain, and its absence forces the pessimistic fallback of §5.9.
Broker cost structure, to replace the defaults in §8.1.
Backtest date range and available history depth.
Capital and sizing mode (§6.2).
Whether the source's 1:3 target and 5/15-min asymmetry are fixed requirements or open to optimisation. This spec treats them as defaults to be tested, not constraints.


14. STRATEGY REFERENCE CARD (QUICK LOOKUP)
SELL / BUY PE — 5-minute chart

1. Candle closes ABOVE 5 EMA and its LOW does NOT touch the EMA   -> alert candle

2. A later candle trades BELOW the alert candle's LOW             -> enter short bias, BUY PE

3. SL  = min(alert candle HIGH, nearest confirmed swing HIGH)

4. Risk = max(structural risk, max(10 pts, 0.30 × ATR14))         [Nifty-adapted floor]

5. Target = entry − 3 × risk

6. At target: book partial, move remainder to breakeven, then trail SL to the HIGH of

   each new BEARISH candle (never loosen)

7. Exit all by 15:20. No new entries after 15:00.

8. Three SL hits in a day -> stop trading for the session.

BUY / BUY CE — 15-minute chart

1. Candle closes BELOW 5 EMA and its HIGH does NOT touch the EMA  -> alert candle

2. A later candle trades ABOVE the alert candle's HIGH            -> enter long bias, BUY CE

3. SL  = min(alert candle LOW, trigger candle LOW)                [whichever is LOWER]

4. Risk = max(structural risk, max(10 pts, 0.30 × ATR14))

5. Target = entry + 3 × risk

6. At target: book partial, move remainder to breakeven, then trail SL to the LOW of

   each new BULLISH candle (never loosen)

7. Exit all by 15:20. No new entries after 15:00.

8. Three SL hits in a day -> stop trading for the session.

Alert reset: if the trigger is not broken and the new candle is itself a valid alert candle, the new candle replaces the old one. If a candle touches the EMA, the setup is dead — back to IDLE.

Invariant that governs everything: the alert candle's near extreme MUST NOT touch the 5 EMA. If it touches, there is no setup.


15. DISCLAIMER (CARRY FORWARD INTO ALL OUTPUTS)
This specification describes a backtesting framework for educational and research purposes. It is not financial advice and not a recommendation to trade. Trading Nifty options involves substantial risk of loss, and buying options in particular carries a high probability of total loss of premium on any individual trade. The accuracy and risk-reward figures quoted in the source material are unverified claims; this framework exists to test them, not to endorse them. Backtested results are hypothetical, carry survivorship and selection biases even when carefully constructed, and do not predict future performance. Verify all contract specifications, lot sizes, expiry days, and tax/cost rates against current NSE and broker documentation before acting on anything produced by this system.

