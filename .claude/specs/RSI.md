Strategy Specification
Strategy Name: Filtered RSI(2) Pullback — NIFTY Weekly ATM Call Buying Document Version: 1.0 Date: 21 July 2026 Status: Design specification — not yet implemented, not yet backtested


⚠️ Provenance Notice — Read First
This document was requested as a reverse-engineering of a Python implementation. No source code was provided. The sole input was a 9-page educational PDF ("RSI Trading Strategy — Classic & Filtered Systems", Trading Education Series) describing the RSI indicator and two rule sets in prose.

Consequently this is a forward specification — a build document from which an implementation can be created — rather than documentation of existing behaviour. Every statement is tagged:

Tag
Meaning
[SRC]
Stated explicitly in the source PDF. Authoritative.
[ADAPT]
A design decision made to translate the source into NIFTY options. Not in the source. Not validated.
[N/I]
Not inferable from the provided material. Requires a decision or a backtest.


Nothing in Sections 15 (Performance) has been measured on NIFTY. The source PDF's backtest figures relate to US futures (Mini S&P 500, Crude Oil) on daily bars — a different instrument, market, timeframe, and payoff structure. They do not transfer.


Table of Contents
Overview
Strategy Objective
Strategy Logic
Complete Parameter Reference
Indicators Used
Entry Conditions
Exit Conditions
Position Sizing
Risk Management
Execution Logic
Trade Lifecycle
Strategy State Machine
Data Requirements
Dependencies
Performance Expectations
Failure Scenarios
Edge Cases
Code Architecture Review
Assumptions
Limitations
Improvement Opportunities
Configuration Checklist
Glossary
Strategy Summary


1. Overview
1.1 Identity
Attribute
Value
Strategy Name
Filtered RSI(2) Pullback — NIFTY Weekly ATM Call Buying
Derived From
"Advanced Filtered RSI Strategy", source PDF §3 [SRC]
Strategy Category
Hybrid — trend-following at the macro layer, mean-reversion at the entry layer
Sub-category
Pullback / buy-the-dip within an established uptrend
Signal Instrument
NIFTY 50 Index (spot or continuous futures) [ADAPT]
Traded Instrument
NIFTY weekly index options — ATM Call (CE) only [ADAPT]
Intended Market
NSE Futures & Options segment, India
Intended Timeframe
15-minute bars [ADAPT] (source used daily bars [SRC])
Trading Style
Intraday to short-swing; hours-to-days holding period
Direction Capability
Long-only (long the index via long CE). No short/PE leg in v1.
Asset Classes Supported
Index options only. Not specified for stock options, commodities, or currency.

1.2 Category Justification
The source system is not purely mean-reverting. It requires an uptrend (price above the 200-period MA) before it will consider a dip (price below the 5-period MA, RSI(2) oversold). It buys weakness inside strength. That composition — trend filter gating a reversion entry — is why it is classified Hybrid rather than Mean Reversion.
1.3 Core Philosophy [SRC]
The source document's central thesis, stated in §5.1:

As a trigger, RSI alone produces noisy, inconsistent signals — backtesting confirms random to negative performance. As a filter within a trend-following system, RSI becomes significantly more reliable.

The strategy therefore deliberately refuses to use RSI as an entry trigger. RSI(2) is the third and last condition checked, and it only refines the timing of an entry that the trend and pullback filters have already authorised.
1.4 Expected Market Conditions
Condition
Suitability
Reason
Steady uptrend with shallow pullbacks
Best
The exact regime the system is built for
Grinding low-volatility uptrend
Good
Frequent 5MA touches, cheap options
Sideways / range-bound
Poor [ADAPT]
200MA filter chops; option theta bleeds while flat
Sharp downtrend
Blocked
200MA filter suppresses all entries — by design
High-IV panic spikes
Dangerous
Filter says "oversold in uptrend", but IV crush can lose money on a correct directional call



2. Strategy Objective
2.1 The Inefficiency Being Exploited [SRC]
The system targets short-term overreaction within a longer-term trend. In an established uptrend, brief selling pressure — profit-taking, forced liquidation, news-driven fear — pushes price temporarily below its short-term mean. If the dominant trend is intact, that dislocation tends to revert.

The 2-period RSI is the measuring device for "how extreme is this dip". Source §5.2:

The 2-period RSI reacts almost immediately to price changes — it reaches extreme oversold levels (below 20) during short, sharp pullbacks in an ongoing uptrend. This is exactly the condition a trend-following system wants to exploit.
2.2 Market Psychology [SRC]
Trend layer (200MA): institutional positioning and capital flows are persistent. They do not reverse in a session.
Pullback layer (5MA): short-term traders take profits, creating supply that is not informed by any change in the underlying thesis.
RSI(2) layer: an extreme 2-bar oversold reading marks capitulation of the weakest holders — historically the point of maximum short-term pessimism inside an uptrend.
2.3 Statistical Reasoning
A 2-period RSI below 20 requires that essentially both of the last two bars closed down, with the down-moves dominating the Wilder-smoothed average. On a 15-minute NIFTY chart this is a common-but-not-constant event. The trend filter then conditions the sample: instead of "all oversold readings", the strategy trades "oversold readings that occurred while price was above its 200-bar mean" — a subset with a materially different forward-return distribution. [ADAPT] — this conditioning effect is asserted by the source for US futures on daily bars; it has not been measured on NIFTY 15-minute data and must be.
2.4 Why It Should Work on NIFTY Specifically [ADAPT]
NIFTY is a broad, heavily-arbitraged, mean-reverting index with deep option liquidity. Intraday dips inside an uptrend are frequently bought by systematic flows. However — see §20 — the options wrapper introduces theta and vega exposures that the source strategy never had. A directionally correct trade can still lose money. This is the single largest translation risk in this document.


3. Strategy Logic
3.1 Canonical Pipeline
Input Data (NIFTY 15-min OHLC + option chain)

        ↓

Indicator Calculation (MA200, MA5, RSI(2) on index)

        ↓

Signal Generation (3-condition AND gate at bar close)

        ↓

Trade Confirmation (synthetic limit — index must touch prior bar low)

        ↓

Risk Validation (daily loss, trade count, position cap, time window)

        ↓

Instrument Selection (weekly expiry → ATM strike → CE)

        ↓

Position Sizing (risk-based on premium at risk, lot-quantised)

        ↓

Order Placement (limit order on option premium)

        ↓

Trade Management (SL / trailing / time / session guards)

        ↓

Exit Logic (index closes above MA5 → exit, plus override exits)

        ↓

Trade Logging (persist full context for post-trade analysis)
3.2 Signal Generation Flow
flowchart TD

    A[15-min bar closes on NIFTY index] --> B{"Warmup complete? (250 bars)"}

    B -- No --> Z[Skip bar]

    B -- Yes --> C[Compute MA200, MA5, RSI2]

    C --> D{"Uptrend: close above MA200?"}

    D -- No --> Z

    D -- Yes --> E{"Pullback: close below MA5?"}

    E -- No --> Z

    E -- Yes --> F{"Oversold: RSI2 below 20?"}

    F -- No --> Z

    F -- Yes --> G[ARMED: store prior bar low as trigger]

    G --> H{Risk gates pass?}

    H -- No --> Z

    H -- Yes --> I[WAITING_TRIGGER]

    I --> J{Index trades at or below<br/>trigger level within N bars?}

    J -- Timeout --> K[Disarm - no trade]

    J -- Yes --> L[Select ATM CE, size, place limit order]

    L --> M[POSITION_OPEN]
3.3 Position Management Flow
flowchart TD

    A[POSITION_OPEN] --> B[Evaluate exit ladder]

    B --> C{"Emergency or risk breach?"}

    C -- Yes --> X1[EXIT: priority 1 risk]

    C -- No --> D{"Past square-off time?"}

    D -- Yes --> X2[EXIT: priority 2 session guard]

    D -- No --> E{"Days to expiry below roll limit?"}

    E -- Yes --> X3[EXIT: priority 3 expiry guard]

    E -- No --> F{"Premium at or below stop?"}

    F -- Yes --> X4[EXIT: priority 4 premium stop]

    F -- No --> G{"Index bar closed above MA5?"}

    G -- Yes --> X5[EXIT: priority 5 trend exit]

    G -- No --> H{"Trailing giveback breached?"}

    H -- Yes --> X6[EXIT: priority 6 trailing stop]

    H -- No --> I{"Max hold bars reached?"}

    I -- Yes --> X7[EXIT: priority 7 time stop]

    I -- No --> B
3.4 Layer-by-Layer Rationale
Layer
Component
Why It Exists
1
MA200 trend filter [SRC]
Prevents buying dips that are actually the start of a breakdown. Source §5.2: "Combining with price above 200MA ensures the oversold condition is a pullback, not a breakdown."
2
MA5 pullback filter [SRC]
Ensures we are buying below the short-term mean, not chasing extension. Defines the reversion target.
3
RSI(2) < 20 [SRC]
Distinguishes a genuine sharp dip from a drifting one. Source §5.2: "rare enough to filter out low-quality trades and common enough to provide meaningful trade frequency."
4
Synthetic limit at prior bar low [SRC] logic, [ADAPT] mechanism
Improves fill price. Source §5.3: "no fill is better than a poor fill."
5
Risk gates [ADAPT]
Absent from the source entirely. Mandatory for live options trading.
6
ATM CE selection [ADAPT]
Highest delta-per-rupee among liquid strikes; closest linear proxy to the index signal.
7
Premium stop [ADAPT]
The source has no stop on the filtered system. Options require one — see §7.3.
8
MA5 close exit [SRC]
Lets winners run to the mean without capping upside.



4. Complete Parameter Reference
4.1 Signal Parameters
Parameter
Default
Allowed Range
Description
Effect on Strategy
Risk of Changing
signal_timeframe
15min [ADAPT]
5min–1D
Bar size for all indicators
Governs trade frequency and holding period
Lower ⇒ more noise, more brokerage drag; higher ⇒ more theta paid per trade
ma_slow_period
200 [SRC]
100–400
Long-term trend filter length
Larger ⇒ stricter trend definition, fewer trades
Too small ⇒ filter stops filtering; too large ⇒ needs excessive warmup, slow to recognise regime change
ma_fast_period
5 [SRC]
3–20
Short-term mean; pullback + exit reference
Larger ⇒ deeper pullbacks required, longer holds
Directly changes exit timing — most sensitive parameter for P&L
ma_type
SMA [ADAPT]
SMA, EMA
Moving average calculation
EMA reacts faster
Source says "moving average" without specifying [N/I]. SMA chosen as the conventional default.
rsi_period
2 [SRC]
2–5
RSI lookback
Larger ⇒ smoother, fewer extreme readings
Above ~5 the filter stops firing at the 20 threshold; must re-tune threshold jointly
rsi_threshold
20 [SRC]
10–30
Oversold level for entry
Higher ⇒ looser filter, more trades
Source explicitly offers 30 as a looser alternative [SRC]. Raising it materially increases trade count and lowers per-trade quality
rsi_smoothing
wilder [SRC]
wilder, simple
Averaging method for RS
Wilder is the standard
Non-Wilder produces different values at the same period — thresholds no longer comparable
price_source
close [SRC]
close, hlc3
Price input to indicators
Close is Wilder's original
Changing breaks comparability with all published RSI research

4.2 Entry Execution Parameters [ADAPT]
Parameter
Default
Allowed Range
Description
Effect
Risk of Changing
entry_trigger_ref
prior_bar_low [SRC]
prior_bar_low, signal_close
Index level that must be touched to fire the order
Trigger at prior low improves entry, costs fill rate
Using signal_close = market entry ⇒ worse average price, higher fill rate
trigger_validity_bars
3 [ADAPT]
1–8
Bars the armed trigger stays live
Longer ⇒ more fills, staler signals
[N/I] — the source's daily system implicitly used 1 session. Must be backtested
entry_order_type
LIMIT
LIMIT, MARKET
Order type on the option leg
Limit protects against spread slippage
MARKET on an illiquid strike can cost several percent of premium instantly
entry_limit_buffer_pct
0.5
0–2
% above computed fair premium to allow fill
Larger ⇒ higher fill rate, worse price
Zero buffer ⇒ frequent no-fills on fast moves
entry_cutoff_time
14:30 IST
09:30–15:00
Latest time a new entry may be initiated
Prevents late entries with no time to work
Later ⇒ more trades forced into the session-close exit at a loss
entry_warmup_time
09:30 IST
09:15–10:00
Earliest entry time
Avoids the opening auction distortion
Earlier ⇒ indicators contaminated by opening gap noise

4.3 Instrument Selection Parameters [ADAPT]
Parameter
Default
Allowed Range
Description
Effect
Risk of Changing
underlying
NIFTY
NIFTY
Index traded
—
Bank Nifty has different lot size, volatility and expiry day
option_type
CE
CE
Call options only (long-only system)
—
PE requires the mirrored short-side logic — not specified in v1
strike_selection
ATM
ATM, ATM±1, ATM±2
Strike relative to spot
OTM ⇒ cheaper, lower delta, higher gamma risk
OTM strikes decay faster and may expire worthless despite a correct call
strike_step
50
50, 100
Strike interval for rounding to ATM
—
VERIFY against current NSE contract spec
expiry_selection
current_weekly
current_weekly, next_weekly, monthly
Which expiry to trade
—
See expiry_roll_days
expiry_roll_days
2
1–4
Roll to next weekly when DTE < this
Larger ⇒ less theta, wider spreads
Below 2 ⇒ severe terminal theta decay
lot_size
MUST VERIFY
—
Contract multiplier
Directly scales all P&L and margin
See §22.1 — this is revised periodically by NSE and must never be hardcoded
min_option_price
20
5–100
Reject strikes cheaper than this
Avoids near-worthless lottery tickets
Too low ⇒ trades in options with terrible percentage spreads
max_spread_pct
1.5
0.5–5
Reject if bid-ask spread exceeds % of mid
Liquidity guard
Too tight ⇒ many rejected signals; too loose ⇒ heavy hidden cost

4.4 Position Sizing & Risk Parameters [ADAPT]
Parameter
Default
Allowed Range
Description
Effect
Risk of Changing
capital
user-set
> 0
Trading capital allocated
Base for all sizing
—
risk_per_trade_pct
1.0
0.25–2.0
% of capital risked per trade
Scales position size linearly
Above 2% ⇒ a normal losing streak becomes account-threatening
premium_stop_pct
30
15–50
Stop loss as % of entry premium
Defines risk per lot
Tighter ⇒ more stop-outs on noise; wider ⇒ larger losses
max_lots
10
1–∞
Hard cap on lots per trade
Concentration guard
—
max_concurrent_positions
1 [ADAPT]
1–3
Simultaneous open positions
Source implies single position [N/I]
>1 requires portfolio-level risk logic not specified here
max_trades_per_day
3
1–10
Daily trade cap
Overtrading guard
Higher ⇒ brokerage and slippage compound
daily_loss_limit_pct
3.0
1–5
Halt trading for the day at this loss
Circuit breaker
Absent ⇒ a bad day can become a catastrophic one
max_drawdown_halt_pct
15
10–25
Halt strategy entirely at this peak-to-trough DD
Kill switch
—
consecutive_loss_halt
4
3–10
Pause after N consecutive losses
Regime-change detector
Too low ⇒ pauses during normal variance

4.5 Exit Parameters [ADAPT unless noted]
Parameter
Default
Allowed Range
Description
Effect
Risk of Changing
exit_on_ma5_cross
true [SRC]
bool
Primary exit: index close > MA5
The source's defining exit
Disabling removes the strategy's only source-specified exit
use_premium_stop
true
bool
Enable hard premium stop
Caps loss per trade
Source has no stop on the filtered system — this is an addition
max_hold_bars
12
4–21
Time stop in bars (12 bars = 3 hours)
Limits theta exposure
Too short ⇒ cuts winners before reversion completes. Must be below 21 — the maximum possible intraday hold (09:30 entry cutoff to 15:10 square-off) is ~21 bars, so any higher value is dead code that never binds
trail_activate_pct
40
20–100
Profit % at which trailing begins
Locks in gains
Too early ⇒ trails out of runners
trail_giveback_pct
25
10–50
% of peak profit surrendered before exit
—
—
square_off_time
15:10 IST
15:00–15:25
Forced intraday flat time
Avoids closing-auction illiquidity
Later ⇒ worse fills
carry_overnight
false
bool
Permit overnight positions
—
true exposes the position to gap risk and overnight IV changes — see §9.9



5. Indicators Used
Only three indicators are used. ATR appears in the source's Classic system, which this specification does not implement (per selection); it is therefore excluded.
5.1 Relative Strength Index — RSI(2)
Formula [SRC]:

For each bar, classify the close move relative to the prior close. Up and down closes are mutually exclusive [SRC]:

change_t  = close_t − close_(t−1)

up_t      = max(change_t, 0)

down_t    = max(−change_t, 0)

Wilder-smoothed averages over period n:

avg_up_t   = ((n − 1) × avg_up_(t−1)   + up_t)   / n

avg_down_t = ((n − 1) × avg_down_(t−1) + down_t) / n

Relative Strength and the normalisation [SRC]:

RS  = avg_up / avg_down

RSI = 100 − (100 / (1 + RS))

Seeding: the first avg_up / avg_down are simple averages of the first n up/down values, after which Wilder recursion applies.

Aspect
Detail
Purpose
Confirm the pullback is extreme, not merely a drift [SRC]
Interpretation
0 = zero up closes (max weakness); 50 = balanced; 100 = zero down closes [SRC]
Why chosen
Period 2 reacts almost immediately; a 14-period RSI "would be too slow and miss most of the high-probability pullback entries" [SRC §5.2]
Advantages
Bounded 0–100 scale makes thresholds portable across instruments [SRC]; extremely responsive at n=2
Limitations
At n=2 it is very noisy in isolation — this is precisely why the source uses it only as a filter; can pin near 0 during sustained declines
Parameters
rsi_period=2, rsi_threshold=20, rsi_smoothing=wilder, price_source=close
Applied to
NIFTY index, not option premium — see §5.4


Division-by-zero: when avg_down = 0, RS is undefined. Implementation must return RSI = 100 in that case (zero down closes = maximum strength [SRC]). Symmetrically avg_up = 0 ⇒ RSI = 0. This is a mandatory guard — see §16.6.

Implementation summary [ADAPT]: compute incrementally on bar close, carrying avg_up/avg_down as state. Do not recompute from a rolling window each bar — Wilder smoothing is path-dependent and a truncated window produces drifting values.
5.2 Slow Moving Average — MA(200)
Aspect
Detail
Formula
SMA_200 = Σ(close, 200) / 200
Purpose
Define the dominant long-term trend direction [SRC]
Interpretation
Close above ⇒ bullish regime, longs permitted. Close below ⇒ no longs taken [SRC]
Why chosen
The 200-period MA is the conventional institutional trend reference; the source names it directly [SRC]
Advantages
Simple, robust, widely observed (partially self-fulfilling)
Limitations
Lags badly at regime turns; whipsaws when price oscillates around it; on 15-min bars = ~8 trading days, which is a medium-term not long-term horizon [ADAPT]
Parameters
ma_slow_period=200, ma_type=SMA


⚠ Rescaling caveat [ADAPT]: on daily bars, MA200 ≈ 10 months of context. On 15-minute NIFTY bars (25 bars/session), MA200 ≈ 8 trading days. These are not equivalent filters. The economic meaning of "long-term trend" has changed substantially. Validate whether 200 is still the right value at this timeframe, or whether a longer period (e.g. 375 bars ≈ 15 sessions) better preserves the source's intent.
5.3 Fast Moving Average — MA(5)
Aspect
Detail
Formula
SMA_5 = Σ(close, 5) / 5
Purpose
Dual role — identify the pullback (entry) and define the exit [SRC]
Interpretation
Close below ⇒ short-term momentum has dipped. Close crossing back above ⇒ reversion complete, exit [SRC]
Why chosen
Short enough to track the immediate mean that the pullback is deviating from
Advantages
Provides a dynamic, non-arbitrary profit exit — "allows winning trades to run until momentum fades" [SRC §3.3]
Limitations
Very sensitive; a single sharp bar can trigger exit. On 15-min bars, MA5 = 75 minutes
Parameters
ma_fast_period=5, ma_type=SMA

5.4 Critical Design Decision — Indicators on Index, Not Premium [ADAPT]
All three indicators are computed on the NIFTY index series. None are computed on option premium.

Rationale:

Option premium is a function of spot, time, and implied volatility. An RSI computed on premium conflates directional movement with theta decay and IV changes — the oscillator would read "oversold" simply because time passed.
Theta imparts a persistent downward drift to premium, permanently biasing RSI low and MA relationships bearish.
The source strategy's logic is entirely about price structure. Preserving that requires a clean price series.

Consequence: the signal and the traded instrument are decoupled. The strategy can be directionally right and still lose money via IV crush or theta. This is the defining structural risk of the adaptation — see §20.2.


6. Entry Conditions
6.1 Primary Conditions — All Three Required [SRC]
The source is unambiguous: "All three conditions must be satisfied simultaneously before a trade is placed." Evaluated on the close of each completed 15-minute bar on the NIFTY index.

#
Condition
Expression
Role [SRC]
1
Uptrend
close > MA200
"Confirms a long-term bullish bias. No longs are taken if price is below the 200MA."
2
Pullback
close < MA5
"Short-term momentum has dipped — the market is pulling back within the uptrend."
3
Oversold
RSI(2) < 20
"Confirms the pullback is at an extreme short-term oversold level — not just any minor dip."


Combined gate:

signal = (close > MA200) AND (close < MA5) AND (RSI2 < rsi_threshold)

There is exactly one entry path. No alternative or secondary entry routes exist in the source, and none are added.
6.2 Confirmation Rule — The Synthetic Limit [SRC] logic, [ADAPT] mechanism
The source instructs: "place a LIMIT ORDER to buy at the LOW of the previous session." [SRC]

This cannot be executed literally. The trigger level is an index level, and the index is not tradable. The adaptation:

On signal bar close, record trigger_level = low[signal_bar − 1] (the low of the bar preceding the signal bar).
Enter WAITING_TRIGGER state.
Monitor the index in real time. When the index trades at or below trigger_level, the trigger fires.
On firing, immediately price the ATM CE and place a LIMIT order on the option premium.
If the trigger does not fire within trigger_validity_bars (default 3), disarm and take no trade.

Source §5.3 endorses the missed-trade outcome explicitly: "If price gaps up and never hits the limit, the trade is missed — which is acceptable; no fill is better than a poor fill." [SRC]

Open question [N/I]: the source's daily system had a natural one-session validity. The 3-bar default here is unvalidated and requires a backtest sweep.
6.3 Filters and Guards [ADAPT]
None of the following are in the source. All are additions required for live NIFTY options trading.

Filter
Rule
Why
Time — early
No entry before 09:30 IST
Opening 15 minutes carry gap distortion and unstable IV
Time — late
No entry after 14:30 IST
Insufficient time for reversion before square-off
Expiry guard
No new entry if DTE < expiry_roll_days on the selected expiry
Terminal theta decay dominates directional edge
Liquidity
Reject if option bid-ask spread > max_spread_pct of mid
Spread cost can exceed expected edge
Premium floor
Reject if ATM CE premium < min_option_price
Percentage spreads become punitive on cheap options
Risk gates
All of §9 must pass
Daily loss, trade count, position cap, drawdown halt
Duplicate guard
No new entry while any position is open (max_concurrent_positions=1)
Prevents stacking correlated exposure
Data integrity
Reject if the last bar is stale, has zero volume, or any indicator is NaN
See §16

6.4 Explicitly Absent Filters
The source contains no volume filter, no volatility filter, no market-structure filter, and no news filter for the filtered system. The Classic system's checklist mentions avoiding "a major news event that could spike volatility abnormally" [SRC] but provides no programmatic rule. [N/I] — implementing a news filter requires an external calendar feed; see §21.
6.5 Worked Example [ADAPT — illustrative only]
Bar t−1 (11:15): high 24,180  low 24,142  close 24,150

Bar t   (11:30): close 24,138

                 MA200 = 24,010  → 24,138 > 24,010   ✓ Condition 1 (uptrend)

                 MA5   = 24,171  → 24,138 < 24,171   ✓ Condition 2 (pullback)

                 RSI2  = 12.4    → 12.4  < 20        ✓ Condition 3 (oversold)

                 ⇒ SIGNAL. trigger_level = low[t−1] = 24,142

Wait. Bar t+1 (11:45): index prints 24,140 → trigger fired (24,140 ≤ 24,142)

                 ATM strike = round(24,140 / 50) × 50 = 24,150

                 Instrument = NIFTY <weekly expiry> 24150 CE

                 Ask 96.00, Bid 95.20 → spread 0.83% ✓ under 1.5% limit

                 Limit order placed at 96.50 (0.5% buffer)


7. Exit Conditions
7.1 Primary Exit — MA5 Close Cross [SRC]
"The position is closed when the daily closing price crosses above the 5-period moving average. There is no fixed take profit target — the exit is trend-based, allowing winning trades to run until momentum fades." — Source §3.3

Adapted: exit when a 15-minute index bar closes above MA5. Evaluated on bar close only.

exit_signal = (close > MA5)

Order sent: MARKET order to sell the held CE (see §10.4 for order-type rationale on exit).

This is the only exit specified by the source. Everything below is an addition.
7.2 Exit Priority Ladder [ADAPT]
When multiple exits qualify on the same evaluation, they are checked in this strict order. The first match wins; evaluation stops.

Priority
Exit
Trigger
Order Type
1
Emergency / Risk exit
Drawdown halt breached, daily loss limit breached, broker connectivity lost and recovered with unknown state
MARKET
2
Session close guard
now >= square_off_time (15:10 IST)
MARKET
3
Expiry guard
DTE < expiry_roll_days on the held contract
MARKET
4
Premium stop loss
premium <= entry_premium × (1 − premium_stop_pct/100)
MARKET
5
Primary trend exit [SRC]
Index bar closes above MA5
MARKET
6
Trailing stop
Profit peaked ≥ trail_activate_pct, then gave back trail_giveback_pct
MARKET
7
Time stop
bars_held >= max_hold_bars
MARKET


Rationale for the ordering: capital-preservation and mechanical-necessity exits (1–3) outrank strategy exits (5–7). The premium stop sits above the trend exit because a 30% premium loss can occur intrabar, before any MA5 close cross could be evaluated.
7.3 Why a Premium Stop Was Added [ADAPT]
The source's filtered system has no stop loss. On futures that is survivable — the position is linear and the trend filter limits exposure. On long options it is not:

A long option's maximum loss is 100% of premium, which can be reached within a session on an adverse move plus IV crush.
The MA5 exit is evaluated only on bar close; between closes the premium is unprotected.
Without a stop, risk_per_trade_pct cannot be computed at all — position sizing (§8) mathematically requires a defined risk per lot.

This is a deliberate deviation from the source and must be documented as such in any comparison against the source's claimed results.
7.4 Exits Not Implemented
Exit Type
Status
Fixed take profit
Deliberately absent [SRC] — the source rejects it: "without capping the upside prematurely"
ATR-based target/stop
Not applicable — belongs to the Classic system, not implemented
Reverse signal exit
[N/I] — long-only system has no opposing signal. Undefined
Indicator exit other than MA5
None specified



8. Position Sizing
8.1 Source Position [SRC]
The source PDF specifies no position sizing whatsoever. Neither system defines quantity, capital allocation, or risk-per-trade. Everything in this section is [ADAPT].
8.2 Chosen Approach — Risk-Based Sizing on Premium at Risk
Selected over fixed-quantity, fixed-capital, percentage-allocation, ATR, volatility, and Kelly sizing, because:

It produces a constant rupee risk per trade regardless of option price, which varies enormously with IV and DTE.
Fixed-lot sizing would risk wildly different amounts on a ₹40 option versus a ₹180 option.
Kelly requires a reliable win-rate and payoff estimate that does not exist for this strategy on NIFTY (§15).
8.3 Formula
risk_capital       = capital × (risk_per_trade_pct / 100)

risk_per_unit      = entry_premium × (premium_stop_pct / 100)

risk_per_lot       = risk_per_unit × lot_size

lots_by_risk       = floor(risk_capital / risk_per_lot)

lots_by_margin     = floor(available_margin / (entry_premium × lot_size))

lots               = min(lots_by_risk, lots_by_margin, max_lots)

if lots < 1 → REJECT TRADE (insufficient capital for one lot at defined risk)
8.4 Worked Example [ADAPT — lot_size placeholder]
capital              = ₹10,00,000

risk_per_trade_pct   = 1.0        → risk_capital  = ₹10,000

entry_premium        = ₹96.00

premium_stop_pct     = 30         → risk_per_unit = ₹28.80

lot_size             = L          (MUST VERIFY — see §22.1)

                                    risk_per_lot  = ₹28.80 × L

lots_by_risk = floor(10,000 / (28.80 × L))

For L = 75  →  risk_per_lot = ₹2,160  →  4 lots  (risk ₹8,640)

For L = 65  →  risk_per_lot = ₹1,872  →  5 lots  (risk ₹9,360)

For L = 25  →  risk_per_lot =   ₹720  → 10 lots  (capped by max_lots)

The example deliberately shows three lot sizes because the correct current value could not be established reliably — see §22.1. Sizing output changes materially with it. This must be resolved before any live use.
8.5 Quantisation and Constraints
All quantities are integer multiples of lot_size. Fractional lots do not exist in NSE F&O.
Long options require full premium paid upfront; there is no leverage benefit and no SPAN/exposure margin on a naked long. available_margin is therefore simply free cash.
Sizing is computed at fill time using the actual fill premium, not the pre-trade estimate, so that realised risk matches intended risk.


9. Risk Management
Every control in this section is [ADAPT]. The source document contains no risk management framework of any kind — a significant gap for an educational document and the largest area requiring original design.
9.1 Trade Limits
Control
Default
Behaviour on Breach
max_trades_per_day
3
Block new entries for the remainder of the session
max_concurrent_positions
1
Block new entries while any position is open
Cooldown after exit
2 bars
Prevents immediate re-entry on the same dislocation

9.2 Daily Loss Limit
if realised_pnl_today <= −(capital × daily_loss_limit_pct / 100):

    → close any open position (Priority 1 exit)

    → block all entries until next session
9.3 Maximum Drawdown Protection
drawdown = (peak_equity − current_equity) / peak_equity

if drawdown >= max_drawdown_halt_pct / 100:

    → HALT strategy entirely

    → require manual re-enable

A drawdown halt is not self-clearing. Reaching it implies either a regime change or a specification error; both need human review.
9.4 Consecutive Loss Handling
After consecutive_loss_halt (default 4) consecutive losing trades, pause for the remainder of the session and emit an alert. Counter resets on any winning trade.
9.5 Exposure Limits
Maximum notional exposure: lots × lot_size × spot. Should be capped at a configured multiple of capital.
Long-only, single-instrument, single-direction ⇒ no diversification whatsoever. Total capital is exposed to one directional bet at a time.
9.6 Capital Allocation
Single strategy, single account assumed. [N/I] — no multi-strategy allocation framework is specified.
9.7 Margin Assumptions
Long options: premium paid in full, debited at execution. No margin call risk.
No short legs in v1 ⇒ no SPAN margin, no MTM margin calls, no assignment risk.
If the strategy is later extended to spreads or short options (§21), this entire subsection must be rewritten.
9.8 Cost Assumptions [ADAPT — must be configured to actual broker]
Costs must be modelled explicitly in any backtest. Ignoring them will materially overstate results for a strategy with this trade frequency.

Cost
Treatment
Brokerage
Per-order flat or percentage, per broker schedule
STT
Applies on the sell side of options at the prevailing rate
Exchange transaction charges
On premium turnover
GST
On (brokerage + transaction charges)
SEBI turnover fee
On premium turnover
Stamp duty
On the buy side
Slippage
Model at minimum half the bid-ask spread per side


Do not assume mid-price fills. For ATM NIFTY weekly options the spread is usually tight, but during volatility spikes — exactly when this strategy fires — it widens.
9.9 Gap and Overnight Risk
With carry_overnight = false (default), overnight gap risk is eliminated. This is a deliberate deviation from the source, whose daily system inherently held overnight [SRC].

If carry_overnight = true:

Full exposure to overnight index gaps, global cues, and event risk.
Exposure to overnight IV changes — a gap-up can still lose money if IV collapses.
The premium stop cannot protect against a gap; the position opens at whatever the market offers.
9.10 Event Risk [ADAPT]
No programmatic event calendar is specified [N/I]. At minimum, manual suspension is recommended around RBI policy announcements, Union Budget day, major index rebalancing, and general election results. IV behaviour around these events breaks the strategy's implicit assumption of stable volatility.


10. Execution Logic
10.1 Signal Evaluation Frequency
Task
Frequency
Indicator update & signal evaluation
On completed 15-min bar close only
Trigger monitoring (WAITING_TRIGGER)
Continuous / tick or 1-second poll
Premium stop monitoring
Continuous while position open
MA5 exit evaluation
On completed 15-min bar close only [SRC]
Session and expiry guards
Every minute

10.2 Candle Close vs Intrabar
The source is explicit that both entry signal and exit are evaluated on a closing basis [SRC] ("cross back above the 30 level on a closing basis", "the daily closing price crosses above"). This is preserved.

Never evaluate signals on a forming bar. Doing so introduces repainting — a condition true mid-bar may be false at close, producing backtest results that cannot be reproduced live. This is the single most common source of false backtest edge in intraday systems.

The only intrabar evaluations permitted are: the entry trigger (§6.2), the premium stop, and the time/session guards.
10.3 Order Types
Stage
Type
Reason
Entry
LIMIT on option premium
Source mandates limit entry [SRC]; protects against spread slippage
Exit — all types
MARKET
Exit certainty outranks price improvement. A limit exit that does not fill during an adverse move is a catastrophic failure mode
Stop
Synthetic (monitored in code)
A broker stop-loss order on an illiquid option can trigger on a single wide print. Code-side monitoring against the mid or the bid is more robust [ADAPT]

10.4 Order Cancellation Logic
Unfilled entry limit orders are cancelled when trigger_validity_bars expires.
Any working order is cancelled immediately if a risk gate trips.
All working orders are cancelled at square_off_time.
Partial fills: the filled quantity is treated as the position; the unfilled remainder is cancelled. Position sizing and stop levels recompute against the actual filled quantity. See §17.
10.5 Duplicate Signal Prevention
max_concurrent_positions = 1 blocks entry while a position is open.
A signal already armed cannot re-arm until it disarms or fills.
Each order carries a unique idempotency key so that a retry after a network timeout cannot double-submit.
Bar-close signal evaluation is guarded so that a given bar timestamp is processed exactly once.
10.6 Re-entry and Cooldown
After any exit, a 2-bar cooldown blocks re-entry.
Re-entry after the cooldown requires the full three-condition signal to form again. A position is never re-established on the basis of a stale prior signal.
10.7 State Management
State must be persisted to durable storage (not held only in memory) so that a process restart can recover. Minimum persisted state:

strategy_state, position (instrument, qty, entry_premium, entry_time,

entry_spot, stop_level, peak_premium, bars_held),

armed_trigger_level, trigger_expiry_bar,

trades_today, realised_pnl_today, consecutive_losses,

peak_equity, halt_flags, last_processed_bar_ts,

indicator_state (avg_up, avg_down, ma buffers)

On restart: reload state, reconcile the position against the broker's actual positions (broker is the source of truth), and only then resume. Never assume in-memory state survived.


11. Trade Lifecycle
sequenceDiagram

    participant M as Market Data

    participant S as Strategy

    participant R as Risk Manager

    participant B as Broker

    participant L as Trade Log

    M->>S: 15-min NIFTY bar closes

    S->>S: Update MA200, MA5, RSI(2)

    S->>S: Evaluate 3-condition gate

    Note over S: All three true → ARMED

    S->>S: trigger = prior bar low

    M->>S: Index ticks down to trigger level

    S->>R: Request entry authorisation

    R->>R: Check daily loss, trade count,<br/>drawdown, time window, position cap

    R-->>S: APPROVED

    S->>B: Query option chain

    B-->>S: ATM CE quote (bid/ask)

    S->>S: Liquidity + premium floor check

    S->>S: Compute lots from risk formula

    S->>B: LIMIT BUY n lots ATM CE

    B-->>S: FILLED @ premium P

    S->>S: stop = P × (1 − 30%)

    S->>L: Log entry (full context)

    loop While position open

        M->>S: Tick / bar close

        S->>S: Evaluate exit ladder (§7.2)

    end

    Note over S: Exit condition met

    S->>B: MARKET SELL n lots

    B-->>S: FILLED @ premium X

    S->>S: Update P&L, counters, peak equity

    S->>L: Log exit + attribution

    S->>S: Enter cooldown → IDLE
11.1 Narrative Walkthrough
Session start (09:15). Strategy loads persisted state, reconciles positions with broker, verifies data feed health, confirms indicator warmup is satisfied from historical bars.
Warmup window (09:15–09:30). Bars are consumed and indicators updated, but no entries are permitted.
Scanning. On each bar close the three-condition gate is evaluated. Most bars fail at condition 1 or 3.
Armed. All three conditions align. trigger_level is stored. Countdown of trigger_validity_bars begins.
Trigger. The index trades at or below trigger_level. If it never does within the window, the setup is abandoned — an explicitly acceptable outcome [SRC].
Risk validation. All §9 gates checked. Any failure aborts silently with a log entry.
Instrument resolution. Weekly expiry selected (rolled if DTE < 2), ATM strike computed, CE quote fetched, liquidity and premium-floor checks applied.
Sizing and order. Lots computed from realised risk. Limit order placed with buffer.
Position open. Stop level fixed from the actual fill. Peak premium tracking begins.
Monitoring. Exit ladder evaluated per §7.2 — continuously for the stop and guards, on bar close for MA5.
Exit. Market sell. Fill recorded.
Bookkeeping. Realised P&L, daily counters, consecutive-loss counter, peak equity all updated. Trade written to the log with full entry/exit context, including spot at entry and exit, IV if available, and the exit reason.
Cooldown → Idle. Ready for the next setup.


12. Strategy State Machine
This entire section is [ADAPT]. The source PDF describes rules in prose and defines no state model, no lifecycle, and no error handling. Every state and transition below is original design work required to make the rules executable.

stateDiagram-v2

    [*] --> INITIALISING

    INITIALISING --> WARMUP: state loaded,<br/>broker reconciled

    INITIALISING --> ERROR: reconciliation failed

    WARMUP --> IDLE: 250 bars ready, after 09:30

    IDLE --> SCANNING: new bar closed

    SCANNING --> IDLE: conditions not met

    SCANNING --> ARMED: all 3 conditions true

    ARMED --> IDLE: risk gate rejected

    ARMED --> WAITING_TRIGGER: risk approved

    WAITING_TRIGGER --> IDLE: trigger expired<br/>(no fill)

    WAITING_TRIGGER --> ENTRY_PENDING: index touched trigger,<br/>order sent

    ENTRY_PENDING --> POSITION_OPEN: filled

    ENTRY_PENDING --> POSITION_OPEN: partially filled

    ENTRY_PENDING --> IDLE: cancelled / rejected

    POSITION_OPEN --> MANAGING: monitoring active

    MANAGING --> EXIT_PENDING: exit condition met

    EXIT_PENDING --> COMPLETED: exit filled

    EXIT_PENDING --> ERROR: exit rejected

    COMPLETED --> COOLDOWN: logged

    COOLDOWN --> IDLE: cooldown elapsed

    IDLE --> HALTED: daily loss / drawdown /<br/>consecutive losses

    MANAGING --> HALTED: risk breach<br/>(after forced exit)

    HALTED --> [*]: manual re-enable required

    ERROR --> INITIALISING: recovery attempt

    ERROR --> HALTED: recovery failed

    IDLE --> SESSION_END: 15:10 square-off

    MANAGING --> SESSION_END: 15:10 forced exit

    SESSION_END --> [*]
12.1 State Definitions
State
Meaning
Permitted Exits
INITIALISING
Loading state, connecting, reconciling with broker
→ WARMUP, ERROR
WARMUP
Consuming bars; indicators not yet valid
→ IDLE
IDLE
Ready, no signal, no position
→ SCANNING, HALTED, SESSION_END
SCANNING
Evaluating the three-condition gate on a closed bar
→ IDLE, ARMED
ARMED
Signal confirmed; awaiting risk approval
→ WAITING_TRIGGER, IDLE
WAITING_TRIGGER
Risk approved; monitoring index for the limit touch
→ ENTRY_PENDING, IDLE
ENTRY_PENDING
Order working at the broker
→ POSITION_OPEN, IDLE
POSITION_OPEN
Filled; stop and tracking initialised
→ MANAGING
MANAGING
Active exit-ladder evaluation
→ EXIT_PENDING, HALTED, SESSION_END
EXIT_PENDING
Exit order working
→ COMPLETED, ERROR
COMPLETED
Flat; trade logged and accounted
→ COOLDOWN
COOLDOWN
Deliberate pause before re-entry
→ IDLE
HALTED
Risk breach. No automatic recovery.
Manual only
ERROR
Unexpected fault; attempting recovery
→ INITIALISING, HALTED
SESSION_END
Flat and closed for the day
Terminal for the session

12.2 Invariants
These must hold at all times and should be asserted in code:

A position may exist only in POSITION_OPEN, MANAGING, EXIT_PENDING, or during HALTED/SESSION_END forced-exit handling.
ENTRY_PENDING and EXIT_PENDING are mutually exclusive.
HALTED is never entered while a position is open — the forced exit must complete first.
armed_trigger_level is non-null only in WAITING_TRIGGER and ENTRY_PENDING.
The strategy's position must equal the broker's reported position after every reconciliation.


13. Data Requirements
13.1 Signal Data — NIFTY Index
Requirement
Specification
Instrument
NIFTY 50 index. Spot preferred for indicator purity; continuous futures acceptable [ADAPT]
Fields
OHLC required. Volume optional — no rule in this strategy uses volume
Timeframe
15-minute bars, aligned to session start (09:15, 09:30, …)
Bars per session
25 (09:15–15:30 IST = 375 minutes)
Warmup minimum
200 bars (MA200) = 8 sessions
Warmup recommended
250 bars (10 sessions) — provides buffer for Wilder RSI convergence and guards against holiday-shortened history
Historical lookback for backtest
Minimum 2 years; ideally spanning at least one bull, one bear, and one range regime


Warmup is not optional. Wilder's smoothing is recursive: the RSI value at bar t depends on every prior bar. Starting computation with insufficient history produces values that converge only gradually toward correct ones. Trading on a partially-converged RSI(2) — where a single bar carries 50% weight — is particularly hazardous.
13.2 Execution Data — Option Chain
Requirement
Specification
Chain snapshot
Strikes within ±5 of ATM, current and next weekly expiry
Fields required
Bid, ask, LTP, strike, expiry, lot size, tradingsymbol
Fields desirable
Open interest, volume, implied volatility — for logging and post-trade attribution
Refresh
On demand at trigger time; must be < 2 seconds stale
Symbol format
Broker-specific. Typically NIFTY<YY><M><DD><STRIKE>CE. Must be constructed from broker instrument master, never hardcoded

13.3 Trading Calendar and Sessions
Item
Value
Exchange
NSE
Timezone
Asia/Kolkata (IST, UTC+05:30). No DST.
Regular session
09:15 – 15:30 IST
Strategy entry window
09:30 – 14:30 IST [ADAPT]
Square-off
15:10 IST [ADAPT]
Weekly expiry day
Tuesday — NSE shifted weekly expiry from Thursday to Tuesday effective 1 September 2025
Monthly expiry
Last Tuesday of the month
Holiday shift
If expiry Tuesday is a holiday, expiry moves to the previous working day
Holiday calendar
Must be loaded from the official NSE holiday list annually. Do not infer from data gaps


⚠ Expiry-day verification [ADAPT]: the Tuesday expiry rule reflects the SEBI-directed change to spread weekly expiries across the week. Exchanges have revised this more than once. Re-verify against the current NSE circular before go-live and re-check annually. A wrong expiry-day assumption causes the strategy to hold a contract through expiry unaware.
13.4 Missing Data Handling [ADAPT]
Situation
Required Behaviour
Missing bar in history
Do not forward-fill. Forward-filling creates artificial zero-change bars that corrupt RSI (they count as neither up nor down and distort Wilder averages). Log the gap; if gaps exceed a threshold in the warmup window, refuse to trade
Late/delayed live bar
Wait up to a configured tolerance; if exceeded, mark data stale and suspend entries
Stale quote at trigger
Abort the entry. Never trade on a quote older than the staleness limit
Zero-volume bar
Valid for an index (index is computed, not traded). For option quotes, zero volume + wide spread ⇒ reject on the liquidity filter
Duplicate bar timestamp
Idempotent processing — a bar timestamp already processed is discarded

13.5 Corporate Actions
NIFTY is a computed index; individual constituent corporate actions are handled by the index provider and require no adjustment in this strategy [ADAPT]. This is a meaningful simplification versus running the same logic on single stocks, where split/bonus adjustment of the price series would be mandatory.


14. Dependencies
[N/I] — no code was provided, so no actual dependency list could be extracted. The following is the recommended minimum stack for an implementation of this specification.
14.1 Python Libraries
Library
Purpose
Why Needed
pandas
Bar series handling, resampling
Timestamp-indexed OHLC manipulation
numpy
Numeric computation
Vectorised indicator maths in backtest
pandas_ta or hand-rolled
RSI / MA computation
Recommendation: hand-roll RSI. Library RSI implementations differ in seeding and smoothing; at period 2 those differences are large. Owning the implementation guarantees backtest/live parity
Broker SDK
Order placement, market data
See §14.3
pytz / zoneinfo
IST timezone handling
Session boundaries and expiry logic must be timezone-correct
SQLAlchemy or sqlite3
State and trade persistence
§10.7 requires durable state
pydantic
Config validation
Catches invalid parameter combinations before capital is at risk
structlog / logging
Structured logging
Post-trade forensics
pytest
Testing
§21.6

14.2 Broker / Data
[N/I] — no broker specified. The implementation requires a broker offering: NSE F&O order placement, live index tick or 15-min bar data, an option chain / instrument master API, and position and order status queries. Indian retail options commonly used for this include Zerodha Kite Connect, Angel One SmartAPI, Upstox, Fyers, and Dhan. The choice materially affects rate limits, WebSocket behaviour, and order-type support and must be settled before implementation.
14.3 Configuration and Secrets
Item
Storage
API key / secret
Environment variable or secrets manager. Never in source control
Access token
Encrypted store; most Indian brokers require daily re-authentication
Strategy parameters
Version-controlled config file (YAML/TOML), separate from secrets
Holiday calendar
Data file, refreshed annually

14.4 External Services
Service
Purpose
Required?
NTP time sync
Bar alignment and expiry logic correctness
Yes — see §16.10
Alerting (Telegram/email/Slack)
Halt and error notification
Strongly recommended
Monitoring / heartbeat
Detect a silently dead process
Strongly recommended



15. Performance Expectations
15.1 Statement of Non-Inference
No performance metric in this section can be inferred from the provided material. The strategy has not been backtested on NIFTY. Any number presented as an expectation would be fabrication.

The source PDF cites figures — average profit per trade rising from ~$75 to $250+, a "3x improvement", smoother equity curves [SRC] — but these describe daily-bar futures trading on the Mini S&P 500 and Crude Oil. They differ from this specification in instrument, market, timeframe, payoff structure (linear vs convex), cost structure, and currency. They provide no predictive value for NIFTY 15-minute option buying. The source itself labels its results "for illustrative purposes only".
15.2 What Can Be Stated Structurally
These follow from the rules themselves, not from any performance claim:

Property
Structural Expectation
Basis
Trade frequency
Low relative to signal count — all three conditions must align, then the limit must fill
Source describes the filtered system as "Low (only when all 3 align)" [SRC]
Holding period
Bounded above by max_hold_bars (12 bars = 3 hours) and square_off_time
Direct from parameters
Win/loss shape
Asymmetric — no profit cap (MA5 exit lets winners run [SRC]) but a hard 30% premium stop. Suggests a lower win rate with larger average wins
Direct from exit design
Directional bias
100% long. Equity curve will correlate strongly with NIFTY's own uptrends
Long-only design
Fill rate < 100%
Some valid signals will never fill — accepted by design [SRC]
§6.2

15.3 Regime Suitability
Regime
Assessment
Reasoning
Steady uptrend, shallow dips
Best
Target regime — frequent qualifying setups, reliable reversion
Strong low-volatility trend
Good
Cheap options, clean MA5 reversion
Choppy range
Poor
Price oscillating around MA200 produces marginal signals; theta accumulates
Downtrend
Inactive
MA200 filter blocks entries — capital idle, which is correct behaviour
Volatility spike / crash
Worst
Conditions fire (deeply oversold above a lagging MA200) precisely as IV peaks. Buying calls into peak IV then suffering IV crush is a structural loss mode

15.4 Mandatory Validation Before Capital
Step
Requirement
1. Backtest
≥ 2 years NIFTY 15-min data with realistic option pricing, full cost model (§9.8), and modelled slippage
2. Parameter sensitivity
Sweep ma_fast_period, rsi_threshold, trigger_validity_bars, premium_stop_pct. A result that survives only at one parameter combination is overfit
3. Walk-forward
Optimise in-sample, validate out-of-sample. Never report in-sample results
4. Regime segmentation
Report performance separately by regime (§15.3), not just in aggregate
5. Forward paper trade
≥ 1 month live-data paper trading to expose data, latency, and fill assumptions
6. Micro live
Minimum size, real capital, ≥ 1 month before scaling


Backtesting option strategies requires option price history, not just index history. Reconstructing premiums from a Black-Scholes model with assumed IV will systematically misrepresent results — the very IV dynamics that dominate this strategy's P&L are what the model would be assuming away.


16. Failure Scenarios
Column 3 reflects what a correct implementation must do. There is no existing code, so nothing is "currently handled".

#
Scenario
Required Handling
Severity
16.1
Missing / gapped bars
Detect gaps; do not forward-fill (§13.4); suspend entries if warmup integrity is compromised
High
16.2
Market data feed disconnect
Auto-reconnect with backoff; suspend new entries while disconnected; if a position is open and the feed is down beyond tolerance, exit at market rather than fly blind
Critical
16.3
Broker API failure on entry
Fail safe — abandon the entry. A missed trade is acceptable [SRC]
Low
16.4
Broker API failure on exit
Retry with backoff; escalate to alert; never silently abandon an exit. Manual intervention path must exist
Critical
16.5
Order rejection (margin, freeze quantity, price band, illiquid strike)
Parse the rejection reason; do not blind-retry. Margin rejection ⇒ recompute size. Freeze-quantity rejection ⇒ split into multiple orders
High
16.6
Division by zero in RSI
Explicit guard: avg_down == 0 ⇒ RSI = 100; avg_up == 0 ⇒ RSI = 0 [SRC-consistent]
Medium
16.7
NaN in indicators
Treat any NaN as "no signal". Never compare against NaN — NaN < 20 is False in Python, which silently suppresses signals rather than erroring. Assert explicitly
High
16.8
Market gap through the stop
Accepted, unavoidable loss. The stop is a monitoring level, not a guarantee. Sizing must assume the stop may be exceeded
Medium
16.9
Network interruption mid-order
Idempotency keys (§10.5) plus order-status reconciliation before any retry. Never resubmit without first querying status
Critical
16.10
Clock drift
NTP sync mandatory. Drift causes bar misalignment, wrong expiry-day decisions, and missed square-off
High
16.11
Duplicate trade
Prevented by §10.5. Detected by post-trade reconciliation against broker positions
Critical
16.12
Process crash with position open
Durable state (§10.7) plus broker reconciliation on restart. Broker is authoritative
Critical
16.13
Stale option chain
Reject entry if the quote exceeds the staleness limit
Medium
16.14
Expiry-day surprise
Expiry guard (§7.2 priority 3). Contract must never be held into expiry unintentionally
High
16.15
Lot size changed by exchange
Read lot size from the broker instrument master at runtime. Never hardcode — see §22.1
High



17. Edge Cases
#
Edge Case
Required Behaviour
17.1
First bar of the dataset
No prior close ⇒ no RSI change value. Skip; begin RSI accumulation from bar 2
17.2
First bars of a session
Overnight gap creates a large synthetic "change" between the prior session's 15:30 close and 09:15 open. Decide explicitly whether the gap bar counts toward RSI. Recommendation: include it (it is real price change) but block entries until 09:30 [ADAPT]
17.3
Warmup incomplete
Refuse to trade. Never trade on a partially converged indicator
17.4
Last bar of the session
Never enter. Square-off already forced at 15:10
17.5
Market holiday
Calendar-driven; no evaluation. Do not treat the gap as missing data
17.6
Holiday-shifted expiry
Expiry moves to the previous working day. The expiry guard must use the calendar, not a naive weekday calculation
17.7
Expiry day itself
Weekly expiry is Tuesday. On expiry day the current weekly has DTE 0 ⇒ roll rule forces the next weekly for new entries
17.8
Signal on the final bar before square-off
Reject — insufficient time to work
17.9
Trigger and exit condition on the same bar
The exit ladder is evaluated only against an open position. A signal that arms and a stale exit cannot conflict. If a fill occurs and the same bar's close is already above MA5, exit on the next evaluation — do not exit on the entry bar without a completed close evaluation
17.10
Partial fill
Treat the filled quantity as the position; cancel the remainder; recompute the stop against the actual average fill price
17.11
Zero fill (limit never touched)
Cancel, log as a missed signal, return to IDLE. Explicitly acceptable [SRC]
17.12
Spot exactly between strikes
Deterministic tie-break rule required (e.g. round half up). Must be fixed, not implementation-dependent
17.13
ATM premium below min_option_price
Reject the trade
17.14
Bid-ask spread blowout during a volatility spike
Liquidity filter rejects entry. Exits are exempt — an exit must always execute regardless of spread
17.15
lots computes to 0
Reject — capital insufficient for one lot at the defined risk. Do not silently take one lot anyway; that would breach the risk limit
17.16
Index touches trigger by exactly 0.00
Define comparison as <= (inclusive). Fix in code; do not leave to floating-point chance
17.17
Circuit breaker / trading halt
Detect via feed; suspend. On resume, treat as a data gap and re-validate before acting
17.18
Freeze quantity exceeded
NSE caps single-order quantity. Split into multiple orders or cap max_lots below the freeze limit
17.19
RSI(2) pinned near 0 across many bars
Condition 3 stays true for a long run. The MA200 filter is the only thing preventing repeated entries into a decline — reinforces why condition 1 is non-negotiable
17.20
Two signals in consecutive bars
Cooldown plus max_concurrent_positions=1 prevents stacking



18. Code Architecture Review
[N/I] — No source code was provided. There is no existing architecture to review.

This section is therefore a recommended target architecture rather than a review of an implementation. It must not be read as a description of anything that currently exists.
18.1 Recommended Module Structure
strategy/

├── config.py            # Pydantic models; validation of all §4 parameters

├── indicators.py        # RSI (Wilder), SMA. Pure functions + incremental state

├── signals.py           # Three-condition gate; trigger arming

├── instruments.py       # Expiry selection, ATM resolution, symbol construction

├── sizing.py            # Risk-based position sizing (§8)

├── risk.py              # All §9 gates; halt logic

├── execution.py         # Order placement, cancellation, fill handling

├── position.py          # Position state, stop tracking, peak premium

├── exits.py             # Exit ladder (§7.2), strictly ordered

├── state.py             # Durable state persistence and broker reconciliation

├── engine.py            # State machine orchestration (§12)

├── broker/

│   ├── base.py          # Abstract interface

│   └── <vendor>.py      # Concrete adapter

├── backtest/

│   ├── engine.py        # Bar replay

│   └── costs.py         # Full cost model (§9.8)

└── logging_.py          # Structured trade and event logging
18.2 Design Principles
Principle
Application
Broker abstraction
All broker calls behind broker/base.py. Enables backtesting and broker migration without touching strategy logic
Pure indicators
indicators.py has no I/O and no broker awareness — trivially unit-testable against known RSI values
Single source of exit truth
The exit ladder lives in exactly one ordered function. Scattering exit checks across modules is how priority bugs arise
Explicit state machine
engine.py owns all transitions. No module mutates state directly
Backtest/live parity
The same signals.py and exits.py code paths serve both. Divergence here is the most common cause of backtests that do not reproduce live
Fail-safe defaults
Any uncertainty resolves to "no trade" on entry and "exit" on exit

18.3 Coupling and Cohesion Targets
Low coupling: strategy logic must not import the broker SDK directly.
High cohesion: each module owns one concern. Risk logic does not live in execution; sizing does not live in signals.
Critical boundary: signal generation (index domain) must be cleanly separated from instrument selection (option domain). These are different problems and conflating them is the main maintainability hazard in options adaptations of index strategies.


19. Assumptions
19.1 Assumptions Inherited From the Source [SRC]
#
Assumption
A1
Continuous, clean price data is available
A2
Signals evaluated on the close are actionable at or near that close
A3
A limit order at the prior bar's low is realistically fillable when touched
A4
Transaction costs are immaterial — the source models none
A5
Position size is irrelevant to the logic — none is specified
A6
The 200MA meaningfully separates uptrend from downtrend
A7
Mean reversion to the 5MA occurs reliably enough to be profitable
A8
RSI thresholds calibrated on US futures transfer to other instruments

19.2 Assumptions Introduced by This Adaptation [ADAPT]
#
Assumption
Risk if Wrong
B1
Index-derived signals are valid predictors of ATM CE premium movement
High — delta is ~0.5, not 1.0, and IV/theta act independently
B2
Daily-bar parameters (200/5/2) remain meaningful on 15-min bars
High — no evidence supports this. Requires re-tuning
B3
ATM weekly NIFTY options are liquid enough for the modelled sizes
Medium — usually true; degrades in stress, exactly when the strategy fires
B4
IV is roughly stable over the holding period
High — false around events and volatility spikes
B5
A synthetic index-level trigger is an adequate substitute for a true limit order
Medium — introduces latency between trigger and fill
B6
Intraday-only operation removes overnight risk
True while carry_overnight=false
B7
Broker fills approximate the modelled price
Medium — depends on latency and order routing
B8
Lot size and expiry day are stable within a trading period
High — both have changed recently; both must be read at runtime
B9
One position at a time is sufficient use of capital
Low — conservative by design
B10
Wilder RSI seeding matches between backtest and live
Medium — a real and frequently overlooked parity bug

19.3 Explicitly Not Assumed
Not assumed: zero slippage (§9.8 models it).
Not assumed: guaranteed stop execution (§16.8).
Not assumed: in-memory state survives a restart (§10.7).
Not assumed: the source's performance figures apply (§15.1).


20. Limitations
20.1 Inherited From the Source
#
Limitation
L1
No risk management at all. No stop, no sizing, no daily limits, no drawdown control. Everything in §8–§9 is original work
L2
Single-market validation. Tested only on Mini S&P 500 [SRC]
L3
Long-only. Half the opportunity set is structurally unavailable
L4
Lagging trend filter. MA200 confirms an uptrend only well after it starts, and keeps confirming it after it ends
L5
No regime detection. The system cannot distinguish a pullback from the first leg of a reversal — it only knows where price sits relative to a moving average
L6
Unstated parameter provenance. The source never explains why 200/5/2/20 rather than any neighbouring values — a classic overfitting warning sign

20.2 Introduced by the Options Wrapper [ADAPT] — the most important subsection in this document
#
Limitation
Detail
M1
Theta decay
The source's futures position had no time cost. A long weekly ATM CE loses value every hour held. A flat index over the holding period is a losing trade here, not a scratch
M2
IV crush
The strategy fires on sharp oversold dips — moments of elevated IV. Buying calls into elevated IV and exiting after the panic subsides means paying high IV and selling low IV. The strategy can be directionally correct and still lose. This is the single most serious structural flaw of the adaptation
M3
Non-linear payoff
Delta ≈ 0.5 at ATM. A 1% index move does not produce a 1% premium move, and the relationship changes as price moves (gamma)
M4
Signal/instrument decoupling
Exits are decided on index behaviour while P&L accrues on premium. The exit rule is blind to the actual position value
M5
Cost drag
Round-trip costs on options — spread, brokerage, STT, GST, stamp duty — are a meaningful percentage of a small premium. High-frequency variants may be unprofitable on costs alone
M6
Weekly expiry cliff
Theta acceleration near expiry is non-linear. The roll rule mitigates but does not eliminate this

20.3 Overfitting and Sensitivity Risk
Four interacting parameters (200, 5, 2, 20) chosen without stated justification.
The timeframe rescaling to 15-min bars means the source parameters have no empirical support at this timeframe at all — they are inherited by convention only.
ma_fast_period is the dominant P&L parameter (it sets both entry and exit). Small changes will produce large result differences — a signature of fragility.
Sensitivity analysis is mandatory (§15.4), not optional.
20.4 Scalability and Computational Limits
Capacity: constrained by ATM weekly option liquidity and NSE freeze quantity. Fine at retail size; degrades at scale.
Computation: trivial. Three indicators on 25 bars/session. Not a bottleneck.
Latency: the binding constraint is the trigger-to-fill path (§19.2 B5). Sub-second responsiveness is desirable; co-location is not.


21. Improvement Opportunities
All items below are recommendations, not part of the current specification. Nothing here is implemented or endorsed without testing.
21.1 Strategy Logic
Re-tune all periods for 15-min bars. Do not inherit 200/5/2 by assumption (§19.2 B2).
Add the mirrored short side — price below MA200, above MA5, RSI(2) > 80 ⇒ buy ATM PE. Doubles the opportunity set and reduces the pure long bias. Explicitly an extension beyond the source.
Regime overlay — suppress entries when ADX indicates no trend, or when the MA200 slope is flat.
Dynamic RSI threshold — the source itself offers 30 as a looser alternative [SRC]; make it volatility-adaptive.
Confirmation delay — require the index to close above the entry bar before committing, trading fill rate for signal quality.
21.2 Options-Specific (Highest Value)
IV percentile filter — block entries when IV rank is in the top decile. Directly targets §20.2 M2, the most serious flaw.
Debit spread variant — buy ATM, sell OTM. Cuts theta and IV exposure at the cost of capped upside. Worth testing against the naked long.
Delta-based strike selection — target a delta band (e.g. 0.45–0.55) rather than nearest strike, keeping the signal-to-instrument relationship stable across volatility regimes.
Premium-based rather than index-based exits — or a hybrid, so that exit logic is aware of actual position value (targets §20.2 M4).
Theta budget — abandon a position once cumulative decay exceeds a fraction of expected move.
21.3 Risk Management
Volatility-scaled risk_per_trade_pct — smaller size in high-IV conditions.
Correlation-aware limits if multiple concurrent positions are ever enabled.
Automated event-calendar suspension (RBI policy, Budget, election results).
Equity-curve trading — reduce size after a drawdown threshold, restore after recovery.
21.4 Position Sizing
Half-Kelly sizing — only after ≥ 200 real trades establish a reliable edge estimate. Not before.
Volatility-normalised sizing using index ATR rather than a fixed premium stop percentage.
21.5 Reliability
Full broker-state reconciliation on every heartbeat, not only at startup.
Dead-man switch — if the process misses N heartbeats, an independent watchdog flattens positions.
Redundant data feed with automatic failover.
Circuit breaker on anomalous fills (fill more than X% from expected ⇒ halt and alert).
21.6 Testing
Unit tests for RSI against hand-computed Wilder values — including the avg_down = 0 boundary.
Property tests — RSI must always be within [0, 100]; position must never exceed max_lots.
State machine tests — assert every §12.2 invariant across every transition.
Replay tests — deterministic historical replay; identical inputs must produce identical trades.
Chaos tests — inject API failures, disconnects, partial fills, rejections.
Backtest/live parity harness — run both against the same bars and assert identical signals.
21.7 Observability
Structured JSON logging of every signal evaluation — including rejections and their reason. Knowing why a trade did not happen is as valuable as knowing why one did.
Per-trade attribution: split P&L into delta, theta, and vega contributions. Without this it is impossible to know whether the strategy has a directional edge or is merely trading volatility.
Live dashboard: state, position, daily P&L, gate status.
Alerting on every halt, error, and rejection.
21.8 Maintainability and Configuration
Externalise all parameters to a version-controlled config with schema validation.
Load lot size, strike step, and expiry dates from the broker instrument master at runtime — never hardcode (§16.15).
Config versioning stamped into every trade log so historical trades are traceable to the parameters that produced them.
A documented dry-run mode that logs orders without sending them.


22. Configuration Checklist
This entire section is [ADAPT]. The source PDF contains two pre-trade checklists [SRC] covering only the signal conditions themselves (price vs 200MA, price vs 5MA, RSI(2) level, limit placement, exit rule). It specifies nothing about credentials, infrastructure, cost modelling, or validation. Everything below is original.
22.1 ⚠️ Must-Verify Before Anything Else
Item
Status
Action
NIFTY lot size
UNRESOLVED — sources conflict
Public sources consulted gave contradictory values for the current NIFTY lot size. Do not trust any figure in this document. Read it from the broker instrument master at runtime and cross-check against the current NSE circular. A wrong lot size silently mis-sizes every position and invalidates all risk limits
Weekly expiry day
Tuesday (effective 1 Sep 2025)
Re-verify against the current NSE circular; re-check annually
Strike step
Assumed 50
Verify against current contract specification
Freeze quantity
Not established
Look up the current NSE freeze limit for NIFTY options; cap max_lots below it
STT / transaction charge rates
Not established
Obtain current rates; these change with budgets

22.2 Pre-Implementation
Broker selected and API access provisioned
Historical NIFTY 15-min data sourced (≥ 2 years)
Historical option premium data sourced — index data alone is insufficient (§15.4)
Backtest engine built with full cost model
All §22.1 items resolved
22.3 Credentials and Environment
API key / secret in environment or secrets manager, not in source control
Daily token refresh automated
Timezone set to Asia/Kolkata and verified
NTP sync active and monitored
.gitignore covers all credential and state files
22.4 Strategy Parameters
signal_timeframe = 15min
ma_slow_period, ma_fast_period, rsi_period, rsi_threshold set and re-tuned for 15-min bars
trigger_validity_bars backtested rather than left at default
Entry window (09:30 / 14:30) and square_off_time (15:10) confirmed
expiry_roll_days set
Liquidity filters (max_spread_pct, min_option_price) calibrated to observed chain data
22.5 Risk Parameters
capital set to genuinely risk-capital only
risk_per_trade_pct ≤ 1% for initial deployment
premium_stop_pct set and its interaction with sizing verified
daily_loss_limit_pct, max_drawdown_halt_pct, consecutive_loss_halt all set
max_lots below NSE freeze quantity
carry_overnight = false confirmed
22.6 Infrastructure
Durable state store configured and restart-tested
Broker reconciliation on startup tested with a real open position
Structured logging writing to persistent storage
Alerting configured and verified end-to-end (send a test alert)
Heartbeat / watchdog running
Kill switch tested — confirm it flattens positions
22.7 Validation Gates — All Mandatory
Unit tests pass, including RSI boundary cases
State machine invariants asserted
Backtest complete with full costs and slippage
Parameter sensitivity analysis performed and reviewed
Walk-forward validation on out-of-sample data
Performance segmented by market regime
≥ 1 month paper trading on live data
≥ 1 month micro-size live trading
Post-trade attribution confirms a directional edge rather than incidental volatility exposure


23. Glossary
Term
Definition
ATM (At The Money)
The option strike nearest the current underlying price. Delta ≈ 0.5; highest time value and greatest theta sensitivity
ATR (Average True Range)
Volatility measure used for proportionate stops [SRC]. Used in the source's Classic system; not used in this specification
Backtest
Simulation of a strategy over historical data. Reliable only with realistic costs, slippage, and no look-ahead
CE (Call European)
NSE designation for a call option. Gains value as the underlying rises
Delta
Rate of change of option premium per unit change in underlying. ~0.5 at ATM
Drawdown
Peak-to-trough decline in equity, usually as a percentage
DTE (Days To Expiry)
Calendar or trading days until contract expiry
Equity Curve
Running chart of cumulative P&L. A smoother upward slope indicates a more consistent system [SRC]
Expiry
Date a contract ceases to exist. NIFTY weekly: Tuesday
Freeze Quantity
Exchange-imposed maximum quantity per single order
Gamma
Rate of change of delta. High for short-dated ATM options — makes risk change quickly
Implied Volatility (IV)
Market-expected future volatility embedded in option price. Rises in panic, falls in calm
IV Crush
Sharp decline in implied volatility, reducing option premium even when direction is correct. A primary loss mode for this strategy (§20.2 M2)
Limit Order
An order to buy at a specified price or lower [SRC]. May not fill
Lot Size
Exchange-defined contract multiplier. Revised periodically — must be read at runtime
MA5 / MA200
5-period and 200-period moving averages. Short-term momentum reference and long-term trend reference respectively [SRC]
Market Order
Immediate execution at the best available price. Certain fill, uncertain price
Mean Reversion
The tendency of price to return toward an average after deviation
Overbought
RSI at or above 70 [SRC]. Not used as a trigger in this specification
Oversold
RSI at or below 30 [SRC]; this strategy uses a stricter threshold of 20 on RSI(2)
PE (Put European)
NSE designation for a put option. Not traded in v1
Premium
The price of an option; the maximum loss for a buyer
Repainting
A signal that changes after the fact, typically from evaluating a forming bar. Invalidates backtests (§10.2)
RS (Relative Strength)
Ratio of average up closes to average down closes; the raw input to RSI [SRC]
RSI (Relative Strength Index)
Wilder's 0–100 bounded momentum oscillator [SRC]
RSI as Filter
Using RSI as one condition inside a larger system — the approach adopted here [SRC]
RSI as Trigger
Using an RSI threshold crossover as the sole entry signal — explicitly rejected by the source [SRC]
Slippage
Difference between expected and actual fill price
Spread (bid-ask)
Gap between best buy and best sell price; a direct round-trip cost
STT
Securities Transaction Tax. Applies on the sell side of options in India
Theta
Rate of premium decay per unit time. Always adverse to an option buyer (§20.2 M1)
Up Close / Down Close
Classification of each bar relative to the prior close; mutually exclusive [SRC]
Vega
Sensitivity of premium to changes in implied volatility
Walk-Forward Analysis
Optimising on one period and validating on the subsequent unseen period
Warmup
Bars consumed before indicators are valid. Mandatory here due to recursive Wilder smoothing
Wilder Smoothing
Wilder's recursive averaging: avg_t = ((n−1)×avg_(t−1) + value_t) / n [SRC]



24. Strategy Summary
24.1 Core Idea
Trade pullbacks inside an uptrend, expressed through NIFTY weekly ATM call options. A trade requires three simultaneous conditions on the NIFTY index at the close of a 15-minute bar — price above the 200-bar MA (uptrend), price below the 5-bar MA (pullback), and RSI(2) below 20 (extreme short-term oversold). Entry is then delayed until the index trades down to the prior bar's low, and the position is exited when the index closes back above the 5-bar MA.

The design's defining conviction, taken directly from the source: RSI is a filter, not a trigger.
24.2 Strengths
#
Strength
1
Multi-layer confirmation. Three independent conditions substantially reduce false signals versus a bare RSI crossover
2
Trades with the trend, not against it. The MA200 gate prevents the classic mean-reversion failure of catching falling knives
3
Uncapped upside. The MA5 close exit lets winners run rather than truncating them at a fixed target [SRC]
4
Disciplined entry. The limit mechanism improves average fill and accepts missed trades as a legitimate outcome [SRC]
5
Defined risk. Long options cap loss at premium paid; no margin calls, no assignment
6
Objective and fully mechanical. Every rule is unambiguous — no discretion required
7
Structurally simple. Three indicators, one entry path. Easy to test, audit, and reason about

24.3 Weaknesses
#
Weakness
Severity
1
IV crush risk. Fires during elevated-IV dips; can lose money while directionally correct
Critical
2
Theta decay. Flat index over the hold is a loss, not a scratch
Critical
3
Zero validation on NIFTY. No backtest exists. Source figures relate to US futures on daily bars
Critical
4
Unvalidated parameter rescaling. 200/5/2 carry no empirical support at 15-minute resolution
High
5
Source has no risk framework. All of §8–§9 is original and untested design
High
6
Long-only. Idle through all downtrends; correlated to NIFTY's own direction
Medium
7
Exit is blind to position value. Decided on index behaviour, P&L accrues on premium
Medium
8
Lagging trend filter. MA200 turns late in both directions
Medium
9
Cost sensitivity. Round-trip option costs are material relative to premium
Medium

24.4 Best and Worst Conditions


Condition
Best
Steady, moderately-trending NIFTY uptrend with shallow orderly pullbacks, stable-to-falling IV, and mid-week timing well clear of expiry
Worst
Volatility spike or crash — the filters fire into peak IV, calls are bought expensive, and IV crush erodes premium even if the bounce arrives. Second-worst: a choppy range around the MA200, where marginal signals generate cost and theta drag with no sustained move

24.5 Overall Assessment
The underlying logic is sound and well-reasoned. The source's central insight — that RSI performs far better as a filter inside a trend system than as a standalone trigger — is a genuine and well-argued point, and the three-layer construction is a defensible way to implement it.

The translation to NIFTY options is where the risk concentrates. The source strategy was designed for a linear instrument with no time cost. Long options are neither. Two specific issues dominate:

Theta converts every flat or slow trade into a loss.
IV crush can defeat a directionally correct trade, and does so precisely in the conditions that generate the strongest signals.

Neither problem existed in the original. Neither is solved by this specification — they are documented, partially mitigated (expiry roll, time stop, premium stop), and flagged for the mitigations in §21.2, of which the IV percentile filter is the highest-value single addition.

Readiness: specification stage only. This document is complete enough to implement from, but the strategy has never been tested on NIFTY data in any form. The validation sequence in §15.4 and the checklist in §22 are not best-practice suggestions — for a system with this much untested adaptation between source and target, they are the minimum required before any capital is committed.

Recommended first step: build the backtest with genuine historical option premiums and a full cost model, then test whether a directional edge survives theta and IV. If post-trade attribution (§21.7) shows P&L driven by vega rather than delta, the strategy is trading volatility by accident and should be redesigned rather than tuned.


Document Control
Field
Value
Version
1.0
Date
21 July 2026
Source Material
RSI Trading Strategy — Classic & Filtered Systems (9pp, Trading Education Series)
Source Code Analysed
None provided
Variant Implemented
Filtered RSI(2), long-only (source §3)
Classic RSI(14) system
Documented in source; not implemented here
Implementation Status
Not built
Backtest Status
Not performed
Live Status
Not deployed


Disclaimer. This specification is for educational and informational purposes. Trading in derivatives involves substantial risk of loss and is not suitable for all investors. Nothing here constitutes financial advice or a recommendation to trade. The strategy described has not been backtested on the target instrument, and no performance claim is made. Past performance is not indicative of future results. Conduct your own due diligence and consult a qualified financial adviser before trading.

