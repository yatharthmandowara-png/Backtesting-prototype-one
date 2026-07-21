Strategy Specification
Strategy: Blackbox Advance — Nifty 50 Weekly Options Adaptation Version: 1.0 Date: 2026-07-21 Underlying: NSE Nifty 50 Index (spot) Instrument Traded: Nifty 50 weekly index options (CE / PE), 100–200 points OUT of the money Signal Timeframe: 15-minute Document Status: Forward specification — implementation-ready design


0. Provenance Legend — Read This First
Critical context. The source material supplied for this specification was a conceptual trading document (Blackbox Advance Trading Strategy.docx), not Python source code. No implementation exists to reverse engineer. The original document describes a discretionary, chart-read methodology for Forex and indices — it contains no numeric thresholds, no indicator formulas, no position-sizing arithmetic, and no options logic whatsoever.

This document therefore does two jobs at once: it faithfully records the original strategy, and it supplies the deterministic definitions required to make it executable on Nifty options. Those two things must never be confused. Every material statement below carries one of three tags:

Tag
Meaning
[SOURCE]
Stated explicitly in the original Blackbox document. Authoritative.
[DERIVED]
A concept present in the source but qualitative ("a significant rally", "a sufficient distance"). Formalized here into a codeable rule. The concept is the author's; the numbers are this document's and are unvalidated.
[NEW]
Not present in the source at all. Added because Nifty options trading requires it (greeks, expiry, strike selection, Indian market microstructure). Entirely this document's recommendation.


Anywhere a fact cannot be established, this document states "Not inferable from the provided source" rather than inventing a value.

⚠️ No default parameter in this document has been backtested. Defaults are seeded from the structure of the Nifty 15-minute chart to give a calibration starting point. They are hypotheses, not settings. See §15.


1. Overview
1.1 Identity
Attribute
Specification
Strategy Name
Blackbox Advance — Nifty Options Adaptation
Origin Name
"Laxman Rekha Method" [SOURCE]
Core Sequence
Trap → Confirmation → Real Move [SOURCE]
Intended Market (original)
Forex & Indices [SOURCE]
Intended Market (this spec)
NSE Nifty 50 index options [NEW]
Signal Chart
Nifty 50 spot index, 15-minute candles [NEW]
Execution Instrument
Nifty weekly CE / PE, 100–200 pts OTM [NEW]
Trading Style
Intraday to 1–2 session swing [SOURCE] (15-min = "Intraday / Hours")
Directional Capability
Long and short — two distinct setups [SOURCE]

1.2 Strategy Category
The source document self-classifies as "Mean Reversion + Breakout" [SOURCE]. That label is imprecise and worth correcting, because misclassifying a strategy leads to testing it against the wrong benchmark.

Accurate classification: Hybrid — Liquidity-Driven False-Breakout Reversal, with a Momentum-Continuation exit.

The strategy decomposes into three mechanically distinct phases:

Phase
True Category
Reasoning
Trap identification
Breakout (inverted)
Detects a breakout, then deliberately refuses it. It is an anti-breakout filter.
Blackbox pullback
Mean Reversion
Expects price to revert below the broken level and hunt stops.
Re-cross entry & trail
Momentum / Trend Following
Once confirmed, the position is held and trailed for continuation to 1:5–1:6.


The strategy is not mean-reverting at the point of entry. Entry is a momentum trigger; the mean reversion is the setup condition that precedes it. This distinction matters for regime analysis (§15) — the strategy needs a mean-reverting setup phase followed by a trending payoff phase, which is a demanding and relatively uncommon combination.
1.3 Asset Classes Supported
Asset Class
Supported
Notes
Forex
✅
Original design target [SOURCE]
Equity Indices (cash/futures)
✅
Original design target [SOURCE]
Nifty 50 Index Options
⚠️ Conditionally
This specification. The pattern logic transfers cleanly; the risk-reward arithmetic does not. See §1.6 and §9.3.
Single Stocks
Not inferable from the provided source


Commodities / Crypto
Not inferable from the provided source
Source claims timeframe-agnosticism, not asset-agnosticism

1.4 Core Philosophy
[SOURCE] The market repeatedly manufactures a false breakout above a key level, traps breakout buyers, hunts the stop-loss cluster sitting just below that level, and then launches the genuine move in the original breakout direction. By declining the first breakout and demanding a re-cross of the same level as confirmation, the trader enters alongside institutional order flow instead of ahead of it.

The Laxman Rekha (from the Ramayana — a line that must not be crossed) is the operative level: the original breakout price. It must be violated downward during the trap, then reclaimed on a closing basis to trigger entry.
1.5 Expected Market Conditions
[DERIVED] — the source does not name favourable regimes; the following is inferred from the mechanics.

Condition
Suitability
Reasoning
Trending market with pullbacks
✅ Optimal
Supplies both the trap and the follow-through
Post-consolidation expansion
✅ Good
Clean levels, decisive re-cross
Choppy / rangebound
❌ Hostile
Generates repeated re-crosses in both directions; whipsaw
Low-volatility drift
❌ Poor
Re-cross triggers but no momentum to reach R1; on options, theta wins
Gap-driven / news-driven
❌ Poor
Levels are jumped rather than tested; no Blackbox forms

1.6 The Central Tension of This Adaptation
[NEW] — This must be understood before anything else in the document.

The Blackbox strategy's defining virtue is patience: it waits through the breakout, waits through the stop hunt, and enters only on confirmation. Waiting is the edge.

A long option position is a decaying asset. Waiting is the cost.

The strategy and the instrument are therefore in direct structural conflict. On a Nifty weekly option, every 15-minute candle spent waiting inside the Blackbox zone is premium surrendered to theta — and on a 100–200 point OTM strike near expiry, that decay is severe and non-linear. This specification manages the conflict through a hard time budget (max_bars_in_blackbox), a day-of-week entry cutoff (no_new_entry_after_dte), and index-triggered rather than premium-triggered stops. It does not eliminate the conflict. See §9.3, §20.1.


2. Strategy Objective
2.1 The Inefficiency Being Exploited
[SOURCE] The strategy targets a liquidity and behavioural inefficiency, not a statistical or valuation one. The claim is:

Retail breakout buyers cluster their entries immediately above obvious levels.
Their stop losses cluster immediately below those same levels — the structurally obvious location.
That stop cluster is a pool of resting sell liquidity at a known price.
Participants who need to accumulate size (institutions, market makers) benefit from pushing price into that pool, filling their buys against the forced retail exits.
Once the pool is consumed, the constraint on upward movement is removed and the real move proceeds.

The edge, if it exists, is positional: entering after the liquidity event rather than becoming its fuel.
2.2 Why This Should Work
[SOURCE] + [DERIVED] reasoning:

Order-flow logic. Large orders cannot be filled at a single price without adverse impact. Stop clusters are one of the few places a large buyer can source meaningful supply. This is a real, well-documented market-microstructure phenomenon.
Behavioural predictability. Breakout entry and sub-level stop placement are taught almost universally, making retail positioning unusually forecastable.
Asymmetric confirmation. Requiring a close back above the level filters the majority of genuine failed breakouts, which never reclaim the level. This trades signal frequency for signal quality.
2.3 Honest Counter-Argument
[NEW] — omitted entirely from the source document, and necessary for an accurate specification.

The "stop hunt" framing is narratively compelling but not strictly falsifiable. The identical price sequence — breakout, failure, pullback, reclaim — is fully explained without any intentional actor: breakouts fail at a high base rate, and some subset of failures mean-revert and resume. Whether price was hunted or simply fluctuated is unobservable from OHLC data.

This does not invalidate the strategy. The pattern can carry positive expectancy regardless of whether the causal story is true. But the specification should be clear that:

The mechanism is a narrative, not a verified cause.
Believing the narrative too firmly encourages overriding stops ("they're just hunting me again") — a documented path to large losses.
The pattern must be validated statistically on Nifty data (§15). The story is not evidence.
2.4 Market Psychology [SOURCE]
Retail Sequence
Blackbox Trader Response
Level breaks → buys on FOMO
Does nothing. Patience is the first edge.
Places SL just below the level
Marks the level as the Laxman Rekha.
Price pushed below → SL triggered
Watches calmly; this is the expected sequence.
Exits at a loss, believes setup failed
Waits for the re-cross.
Misses the real move
Enters on confirmed re-cross.


[SOURCE] "The Blackbox trap is most effective when it feels most wrong."
2.5 Statistical Reasoning
Not inferable from the provided source. The document offers no base rates, no sample sizes, no historical win rate, and no backtest of any kind. Its claims are entirely mechanical and illustrative. §15 specifies the validation required before capital is committed.


3. Strategy Logic
3.1 Canonical Pipeline
Nifty Spot 15-min OHLC

        ↓

Pivot / Level Detection  ──────→  Laxman Rekha (LR) candidate set

        ↓

Rally Qualification Filter       (was there a real move into the level?)

        ↓

[STAGE 1] Trap Breakout Detected  ──→  ⛔ NO ENTRY (by design)

        ↓

[STAGE 2] Failure back below LR   ──→  Blackbox Zone opens

        ↓

[STAGE 3] Fork ─────────────┬──────────────────────┐

        │                   │                      │

   Re-cross LR          Lower lows            Timeout

   (close above)        (no re-cross)         (no resolution)

        │                   │                      │

   BLACKBOX SETUP      FAKE BREAKOUT           SETUP EXPIRES

     → LONG CE           → SHORT via PE          → discard

        ↓

Risk Validation  (RR ≥ 2 to R1? blackbox depth sane? time-of-day OK?)

        ↓

Strike Selection  (100–200 pts OTM, liquidity-screened)

        ↓

Position Sizing  (risk-based, whole lots of 65)

        ↓

Order Placement  (limit @ LTP + slippage cap)

        ↓

Trade Management (index-triggered trail through R1/R2/R3)

        ↓

Exit  (target / stop / time / expiry / invalidation)

        ↓

Trade Logging
3.2 The Five Steps [SOURCE] — verbatim intent
Step
Rule
Critical Note
1 — Identify the Move
Locate a significant rally and the trendline/resistance/structure that triggered it. This becomes the reference zone.


2 — Avoid the First Breakout
Price breaks above the key level. DO NOT ENTER. This is the trap.
The single most-violated rule
3 — Watch the Trap Unfold
Price fails, pulls back through the level, enters the Blackbox zone. Retail stops trigger.
Do nothing here
4 — Mark the Laxman Rekha
The original breakout level is the primary reference (blue line). If broken downward and held, the setup fails.


5 — Confirmation Entry
Enter only when price re-crosses the LR from below and closes above it.
Close, not touch

3.3 Full Decision Flow
flowchart TD

    A[15-min candle closes] --> B{Qualified LR level<br/>identified?}

    B -->|No| A

    B -->|Yes| C{Close > LR + buffer?}

    C -->|No| A

    C -->|Yes| D[STAGE 1: Trap Breakout<br/>NO ENTRY - log only]

    D --> E{Close back below LR<br/>within max_bars_to_fail?}

    E -->|No - price ran away| F[Setup void:<br/>genuine breakout, missed]

    E -->|Yes| G[STAGE 2: Blackbox Zone Open<br/>track blackbox_low]

    G --> H{Blackbox depth<br/>within limit?}

    H -->|No - too deep| I[INVALIDATE:<br/>structural failure]

    H -->|Yes| J{Resolution?}

    J -->|Close > LR + recross_buffer| K[BLACKBOX CONFIRMED]

    J -->|N consecutive lower lows| L[FAKE BREAKOUT CONFIRMED]

    J -->|Bars elapsed > max_bars_in_blackbox| M[EXPIRE: no trade]

    J -->|None yet| G

    K --> N{Risk checks pass?}

    L --> O{Risk checks pass?}

    N -->|No| M

    O -->|No| M

    N -->|Yes| P[LONG: Buy OTM CE]

    O -->|Yes| Q[SHORT: Buy OTM PE]

    P --> R[Manage: trail through R1/R2/R3]

    Q --> R

    R --> S[Exit and log]
3.4 Blackbox vs Fake Breakout [SOURCE]
The most important discrimination in the entire strategy. Both setups begin identically.

Feature
Blackbox Setup
Fake Breakout
Initial breakout
Occurs — do not enter
Occurs — do not enter
Pullback after breakout
Yes — enters Blackbox zone
Yes — identical initial appearance
Price action after Blackbox
Recovers, re-crosses level
Continues lower — lower lows
Laxman Rekha re-crossed?
YES — trade triggered
NO — level acts as resistance
Trade action
Go LONG on re-cross
Consider SHORT
Outcome
Real rally follows
Continued downtrend


⚠️ [SOURCE] The distinguishing moment is whether price re-crosses and holds above the Laxman Rekha.

[NEW] Implementation warning. The two setups are only separable in hindsight. In real time, a system sitting in Stage 2 does not know which branch it is in — it is in a genuine superposition until one of three mutually exclusive events fires. The state machine (§12) must therefore treat BLACKBOX_ZONE_OPEN as a single state with three exits, and must never pre-position for either outcome. Pre-positioning converts a confirmation strategy into a prediction strategy and destroys the entire edge.
3.5 The 30-30-40 Variation [SOURCE]
Allocation
Entry Point
Risk Level
Condition
30%
First Breakout (scalp)
High
Only if price rallies directly with no pullback. Optional.
30%
Laxman Rekha Re-cross
Medium
Standard Blackbox confirmation. Core entry.
40%
Breakout above R1
Lowest
Largest add once R1 cleared and momentum confirmed.


[SOURCE] Sizing is inversely proportional to risk: smallest allocation at the highest-risk entry, largest at the lowest-risk entry. The full Blackbox strategy ignores the 30% scalp and enters entirely at the re-cross.

[NEW] Recommendation for Nifty options: disable the 30% scalp leg (enable_scalp_leg = False).

Rationale — three independent reasons:

It contradicts the core thesis. The first breakout is defined by the strategy itself as the trap. Taking 30% into the trap is taking 30% into a position the strategy exists to avoid.
Its trigger is not codeable as stated. "Only if price rallies directly with no pullback" can only be evaluated after the fact. There is no real-time test.
Options make it disproportionately expensive. Three legs on a 65-lot instrument means three round-trip spreads plus three sets of STT and brokerage on a position whose first leg is expected to lose.

The 40% R1 add is retained and is genuinely valuable on options, because by R1 the position is delta-favourable and the add is made into confirmed momentum.
3.6 Trailing Stop Protocol [SOURCE]
Trigger
Stop Moves To
Effect
Initial
Sufficient distance below LR
Full risk on
At R1
Entry level (breakeven)
Risk eliminated
At R2
R1
Profit locked at R1
At R3
R2
Profit locked at R2, upside open
At R4+
Continue trailing
Hold while momentum persists


📈 [SOURCE] The trailing protocol converts a 1:2 minimum into a potential 1:5–1:6 without adding risk.

[NEW] Options caveat — this claim does not survive translation intact. "Risk eliminated" at breakeven is true for a futures position. It is false for a long option, because:

The index returning to entry does not return the option to entry premium — time has passed and theta has been paid.
A breakeven index stop on a decayed option is a guaranteed loss on the premium, not a scratch.

This specification therefore defines the trail in index points for trigger purposes, but requires the breakeven stop to be set at the index level that recovers entry premium, not the index entry level. See §7.4.


4. Complete Parameter Reference
[DERIVED] / [NEW] throughout. The source document specifies no numeric parameters of any kind — its only quantitative statements are the RR ratios (1:2 to 1:6) and the 30-30-40 split. Every default below is an engineering starting point requiring calibration. Treat this table as a configuration schema, not a tuned configuration.
4.1 Level Detection
Parameter
Default
Allowed Range
Description
Effect
Risk of Changing
pivot_lookback
3
2–10
Bars each side required to confirm a swing high/low (fractal).
Defines what counts as a "level".
Low → noisy levels, many false setups. High → few levels, missed setups and lagged confirmation.
level_cluster_tol_pts
20
5–50
Pivots within this distance merge into one level.
Prevents duplicate near-identical LRs.
Too wide → merges genuinely distinct levels. Too narrow → duplicate signals on one zone.
min_level_touches
1
1–4
Touches required before a pivot qualifies as an LR.
Higher = more significant levels.
>2 sharply reduces setup count on 15-min.
level_max_age_bars
160
40–500
Bars after which an untested level is retired (~4 sessions).
Bounds level memory.
Too high → stale, irrelevant levels.

4.2 Rally Qualification (Step 1)
Parameter
Default
Allowed Range
Description
Effect
Risk of Changing
min_rally_atr
3.0
1.5–6.0
Move into the level must span ≥ N × ATR(14). Formalizes "a significant rally". [SOURCE] concept, [DERIVED] number.
Filters levels reached by drift rather than momentum.
Low → drifting levels qualify, weak setups. High → very few setups.
max_rally_bars
40
10–120
Rally must complete within N bars to count as impulsive.
Enforces impulsiveness.
Too low → rejects valid multi-session rallies.

4.3 Trap Breakout (Stage 1)
Parameter
Default
Allowed Range
Description
Effect
Risk of Changing
breakout_buffer_atr
0.15
0.0–0.5
Close must exceed LR by N × ATR to register a breakout.
Rejects marginal pokes.
0 → every tick-through counts, noise floods the state machine.
max_bars_to_fail
8
3–20
Bars after breakout within which price must close back below LR.
Defines "the breakout failed".
High → unrelated later pullbacks misread as the same trap.

4.4 Blackbox Zone (Stage 2)
Parameter
Default
Allowed Range
Description
Effect
Risk of Changing
max_blackbox_depth_atr
2.5
1.0–5.0
blackbox_low must stay above LR − N × ATR. Deeper = structural break, not a stop hunt.
The primary Blackbox/Fake discriminator available in real time.
Too high → deep collapses accepted as setups; stop distance balloons, RR collapses. Too low → normal hunts rejected.
max_bars_in_blackbox
12
4–30
Bars allowed in the zone before expiry (12 = 3 hrs).
Theta budget. Bounds decay while waiting.
High → dead premium on options. Low → rejects slow but valid traps.
min_blackbox_depth_atr
0.3
0.1–1.0
Minimum depth required. A zero-depth "zone" is not a stop hunt and degenerates the stop calculation.
Rejects trivial pullbacks.
Too high → rejects shallow but valid hunts. Too low → R collapses toward zero (§17 #9).
lower_low_count
2
2–4
Consecutive lower lows below LR that confirm Fake Breakout. [SOURCE] concept, [DERIVED] count.
Triggers the short branch.
1 → constant false invalidation. 4 → short signal arrives too late.

4.5 Entry (Stage 4)
Parameter
Default
Allowed Range
Description
Effect
Risk of Changing
recross_buffer_atr
0.10
0.0–0.4
Close must exceed LR by N × ATR to confirm re-cross.
Prevents entry on a marginal reclaim.
0 → whipsaw entries. High → worse fill, reduced RR.
require_close_confirm
True
bool
Entry evaluated on candle close only. [SOURCE]
Core to the strategy.
False breaks the strategy — intrabar entries reintroduce the exact trap the method avoids.
min_rr_to_r1
2.0
1.5–3.0
Required index RR to R1 or trade is skipped. [SOURCE] ("Minimum 1:2 RR is achievable to R1 before I take the trade").
Enforces the minimum payoff.
Lowering degrades edge; raising cuts trade count sharply.

4.6 Risk & Stops
Parameter
Default
Allowed Range
Description
Effect
Risk of Changing
sl_buffer_atr
0.5
0.2–1.5
Stop placed blackbox_low − N × ATR. Formalizes "a sufficient distance... enough to allow for normal market noise". [SOURCE] concept, [DERIVED] number.
Sets R.
Tight → stopped by noise. Wide → R grows, RR to R1 fails min_rr_to_r1.
sl_reference
blackbox_low
blackbox_low | LR
Anchor for the stop.
blackbox_low is safer (below the hunt); LR is tighter but sits inside the noise band.
LR anchoring will be stopped by a second hunt at high frequency.
risk_per_trade_pct
1.0
0.25–2.0
Account % risked per trade. [NEW] — source specifies no sizing.
Primary capital control.
>2% with option gap risk is a ruin path.
max_premium_loss_pct
50
25–100
Hard premium stop as backstop to the index stop. [NEW]
Caps gap/IV-crush damage.
100 → total loss accepted on every trade.

4.7 Options-Specific [NEW] — none of this exists in the source
Parameter
Default
Allowed Range
Description
Effect
Risk of Changing
otm_offset_pts
150
100–200
Distance OTM for strike selection. User-specified.
Sets delta/gamma/theta profile.
Higher → cheaper, lower delta, index move may not convert to premium gain.
strike_rounding
50
fixed
Nifty strike interval. Verified NSE spec.
Strike grid.
Not user-modifiable.
lot_size
65
fixed
Nifty lot size, effective Jan 2026. Verified NSE spec.
Position granularity.
Exchange-set; must be reconfirmed each revision.
min_delta
0.25
0.15–0.45
Reject strikes below this delta.
Ensures index moves actually convert to premium.
Low → option barely responds to a winning index move.
max_iv_percentile
80
50–100
Skip entries when IV rank exceeds this.
Avoids buying peak premium into IV crush.
High → systematic overpaying.
min_oi
500000
—
Minimum open interest on the strike.
Liquidity screen.
Low → wide spreads, poor fills.
max_spread_pct
1.5
0.5–5.0
Max bid-ask spread as % of mid.
Execution quality gate.
High → spread silently consumes the edge.
no_new_entry_after_dte
1
0–3
No fresh entries when days-to-expiry ≤ N.
Theta protection.
0 → entering on expiry Tuesday, extreme decay.
expiry_type
weekly
weekly | monthly
Contract series. User-specified: weekly.
Theta/cost profile.
Monthly = slower decay, wider spreads.

4.8 Session & Execution [NEW]
Parameter
Default
Allowed Range
Description
Effect
Risk of Changing
session_start
09:15
fixed
NSE open (IST). Verified.
—
—
session_end
15:30
fixed
NSE close (IST). Verified.
—
—
no_entry_before
09:45
09:15–10:30
Skip the opening auction distortion.
Avoids unstable opening levels and wide spreads.
Earlier → first-candle gap artefacts, unreliable ATR.
no_entry_after
14:45
13:00–15:15
Latest new entry.
Leaves runway for the move.
Later → entry with no time to reach R1.
square_off_time
15:15
15:00–15:25
Forced intraday flat time (if intraday-only mode).
Avoids closing illiquidity.
Later → poor exit fills.
allow_overnight
False
bool
Carry positions overnight.
Gap exposure.
True → uncapped gap risk on long options (§9.4).
cooldown_bars
4
0–20
Bars after an exit before the same level can re-arm.
Prevents re-entry churn.
0 → rapid repeated losses on one whipsawing level.
max_trades_per_day
3
1–10
Daily trade cap.
Bounds overtrading and cost drag.
High → cost drag dominates edge.
daily_loss_limit_pct
3.0
1.0–6.0
Halt trading for the day at this loss.
Circuit breaker.
High → single bad day compounds.
max_concurrent_positions
1
1–3
Simultaneous open positions.
Exposure control.
>1 on correlated Nifty strikes is concentrated, not diversified.

4.9 Trade Management, Operational & Feature-Flag Parameters [NEW]
Parameter
Default
Allowed Range
Description
Effect
Risk of Changing
atr_period
14
7–30
ATR lookback (Wilder).
Volatility responsiveness.
Short → jumpy thresholds. Long → slow to adapt to regime shifts.
max_bars_in_trade
16
6–40
Bars held without touching R1 before a time exit (16 = 4 hrs).
Theta protection on stalled trades.
High → decay accumulates on a thesis already falsified. Low → cuts slow winners.
max_atr_pts
null
null or 40–200
Optional hard ATR ceiling; skip entries above it.
Excludes extreme-volatility sessions.
Set too low → sits out the most productive trending days.
expiry_square_off
15:00
14:00–15:20
Mandatory flat time on expiry Tuesday.
Avoids terminal decay and expiry illiquidity.
Later → liquidity collapses and spreads widen sharply.
event_blackout_min
60
0–240
Minutes around scheduled high-impact events with no entry.
Avoids IV crush and gap risk.
0 → entries directly into announcements.
Feature flags










enable_scalp_leg
False
bool
30% first-breakout scalp leg.
Recommended off — contradicts the core thesis (§3.5).
True → takes a position into the trap the strategy exists to avoid.
enable_short_path
False
bool
Path B (Fake Breakout short).
Recommended off / log-only until validated separately (§6.2).
True before validation → trades the weakest-specified branch with real capital.
enable_scaling
auto
bool
43/57 split; auto-disabled when total_lots < 3.
Prevents degenerate splits.
Forcing True at 1–2 lots adds cost with no sizing benefit (§8.6).
allow_cross_session_setups
False
bool
Permit a Blackbox opened yesterday to trigger today.
Overnight gap can invalidate the structure (§17 #4).
True → trades structure the gap may have destroyed.
Execution timing










max_signal_latency_sec
5
1–30
Max delay from bar close to order placement.
Fill quality.
High → material slippage versus the validated entry price.
entry_timeout_sec
30
10–120
Cancel an unfilled entry limit after this.
Prevents chasing.
High → fills at prices that break the validated RR.
slippage_cap
2 ticks
1–10 ticks
Limit-price offset from LTP.
Fill probability vs. price.
High → overpays. Low → misses fills on valid setups.
stop_escalate_sec
15
5–60
Time before a stop limit escalates to market.
Guarantees risk exits complete.
High → stop may go unfilled while the loss grows.
min_fill_pct
50
25–100
Minimum fill share to keep a partial entry.
Below this, exit and abandon.
Low → holds unrepresentative fragments of the intended position.
Reliability guards










max_feed_gap_sec
30
10–120
Data-feed gap triggering ERROR_RECOVERY.
Stale-data protection.
High → trading on stale prices.
max_chain_age_sec
5
1–30
Max option-chain age permitted at entry.
Sizing depends on live delta.
High → sizing computed from stale greeks.
max_clock_drift_sec
2
1–10
Clock drift tolerance before abort.
Bar alignment and expiry correctness.
High → misaligned candles corrupt every signal.
max_retries
3
1–10
Broker API retry attempts before ERROR_RECOVERY.
Transient-failure tolerance.
High → prolonged unmanaged state during an outage.
max_capital_per_trade
10%
2–25%
Capital cap per trade regardless of the risk calc.
Concentration limit.
High → a single gap can dominate the account.
exchange_freeze_qty
read live
—
NSE single-order quantity cap.
Order splitting.
⚠️ Never hard-code — read from the NSE contract file (§13.2).



5. Indicators Used
[SOURCE] position: the original strategy uses NO technical indicators. It is purely price-structure based — levels, breakouts, closes, and highs/lows. This is a genuine strength: nothing to curve-fit, nothing to lag.

ATR is introduced by this specification [DERIVED] solely to convert the source's qualitative phrases ("significant", "sufficient distance", "normal market noise") into scale-adaptive numbers. It generates no signals.
5.1 ATR — Average True Range (14) [DERIVED]
Formula

TR_t   = max( High_t − Low_t,

              |High_t − Close_{t−1}|,

              |Low_t  − Close_{t−1}| )

ATR_t  = Wilder RMA of TR over 14 periods

       = ( ATR_{t−1} × 13 + TR_t ) / 14

Aspect
Detail
Purpose
Volatility unit for buffers, stop distance, rally qualification, and Blackbox depth.
Interpretation
Average per-bar range. Nifty 15-min ATR typically runs tens of index points; it expands materially around events and expiry.
Why chosen
The source's language is explicitly volatility-relative ("enough to allow for normal market noise"). A fixed point buffer would be wrong at two different volatility regimes; ATR self-scales.
Advantages
Adapts to regime; standard and well-understood; no directional bias.
Limitations
Lags regime shifts by design; inflated by gaps (relevant for Nifty's frequent open gaps); says nothing about direction.
Parameters
atr_period = 14, Wilder smoothing, computed on Nifty spot 15-min.
Implementation
Rolling; requires ≥ 14 bars warm-up (≥ 30 recommended, §13.3). Must not be computed on option premium — premium volatility is contaminated by IV and theta.

5.2 Swing Pivot Detection [DERIVED]
Formula

PivotHigh(i) = High_i > High_j  ∀ j ∈ [i−k, i+k], j ≠ i

PivotLow(i)  = Low_i  < Low_j   ∀ j ∈ [i−k, i+k], j ≠ i

where k = pivot_lookback (default 3)

Aspect
Detail
Purpose
Generates Laxman Rekha candidates and the R1/R2/R3 target ladder.
Interpretation
A local extreme that held for k bars on both sides.
Why chosen
The source's "trendline, resistance level, or structure" is discretionary. Fractal pivots are the standard objective proxy.
Advantages
Fully deterministic; no fitting; directly mirrors what a chart reader marks.
Limitations
Confirmation lags by exactly k bars — a pivot is only known 3 bars (45 min) after it forms. Captures horizontal levels only; cannot represent diagonal trendlines, which the source explicitly permits.
Parameters
pivot_lookback = 3, level_cluster_tol_pts = 20
Implementation
Confirmed pivots pushed to an active-levels store with age and touch count; retired at level_max_age_bars.

5.3 Explicitly NOT Used
[SOURCE] — the source strategy references none of the following, and this specification adds none of them. Recorded to prevent well-meaning future additions from silently changing the strategy:

EMA · SMA · RSI · MACD · Supertrend · Bollinger Bands · ADX · VWAP · Stochastic · Volume (see below) · Open Interest (used only as a liquidity screen in §4.7, never as a signal)
5.4 Note on Volume
[NEW] The user selected Nifty spot as the signal chart. Nifty spot has no true traded volume — it is a computed index. Therefore:

No volume filter is possible on the signal chart, and none is specified.
The pre-trade checklist's spirit of "confirmation" is served by the close-based re-cross alone.
If volume confirmation is later desired, the signal chart must be switched to Nifty futures (§13.1), which changes level positions by the basis and is a material specification change — not a drop-in filter.


6. Entry Conditions
Two mutually exclusive entry paths exist. Both originate from the same Stage 1/Stage 2 sequence and diverge only at the Stage 3 fork.
6.1 Entry Path A — Blackbox Long (Buy CE)
All conditions must hold simultaneously at the close of the trigger candle.
Primary Conditions [SOURCE]
#
Condition
Formalization [DERIVED]
A1
A significant rally occurred into a key level
(level_price − rally_start_low) ≥ min_rally_atr × ATR within max_rally_bars
A2
A qualified Laxman Rekha exists
Confirmed pivot high, clustered, age ≤ level_max_age_bars
A3
Trap breakout occurred and was not traded
close > LR + breakout_buffer_atr × ATR at bar t_BO
A4
Price failed back into the Blackbox zone
close < LR within max_bars_to_fail bars of t_BO
A5
Re-cross confirmed on close
close > LR + recross_buffer_atr × ATR


A5 is the trigger. It is a closing condition, never an intrabar touch. [SOURCE]
Secondary / Structural Filters [DERIVED]
#
Filter
Rule
Purpose
A6
Blackbox depth sane
blackbox_low ≥ LR − max_blackbox_depth_atr × ATR
Distinguishes a stop hunt from a structural breakdown
A7
No Fake-Breakout signature
Fewer than lower_low_count consecutive lower lows formed below LR
[SOURCE] — checklist item
A8
Zone not stale
bars_in_blackbox ≤ max_bars_in_blackbox
Theta budget
A9
Targets exist
≥ 1 confirmed pivot high above entry (R1)
Required for RR test
A10
Minimum RR
(R1 − entry) / (entry − SL) ≥ min_rr_to_r1
[SOURCE] — 1:2 minimum

Time Filters [NEW]
#
Filter
Rule
A11
Session window
no_entry_before (09:45) ≤ t ≤ no_entry_after (14:45) IST
A12
Expiry proximity
days_to_expiry > no_new_entry_after_dte
A13
Not an event bar
No scheduled high-impact event (RBI policy, Union Budget, US CPI/FOMC spillover) within event_blackout_min

Volatility & Options Filters [NEW]
#
Filter
Rule
Purpose
A14
IV not extreme
iv_percentile ≤ max_iv_percentile
Avoid buying peak premium into crush
A15
Strike delta adequate
delta ≥ min_delta
Ensure the index move converts to premium
A16
Strike liquid
OI ≥ min_oi and spread ≤ max_spread_pct
Execution quality

Portfolio Filters [NEW]
#
Filter
Rule
A17
Trade budget
trades_today < max_trades_per_day
A18
Loss circuit breaker
daily_pnl_pct > −daily_loss_limit_pct
A19
Exposure
open_positions < max_concurrent_positions
A20
Cooldown
bars_since_last_exit_on_this_level ≥ cooldown_bars

6.2 Entry Path B — Fake Breakout Short (Buy PE)
[SOURCE] treats this as advisory rather than fully specified: "Consider a short if the pattern confirms." The word consider is doing significant work — the source gives the short branch none of the structural definition it gives the long branch.

[DERIVED] formalization:

#
Condition
B1–B4
Identical to A1–A4 (same trap sequence)
B5
lower_low_count consecutive lower lows form below LR
B6
No close above LR + recross_buffer_atr × ATR has occurred at any point
B7
Entry on the close of the bar completing the lower-low sequence
B8
Stop above LR: SL = LR + sl_buffer_atr × ATR (the level now acts as resistance)
B9
Target T1 = nearest confirmed pivot low below entry; require min_rr_to_r1
B10–B20
All time, volatility, options, and portfolio filters from A11–A20 apply identically (with PE strike selection)


⚠️ [NEW] Recommendation: run Path B in log-only mode initially (enable_short_path = False).

Path B is materially weaker than Path A as specified, for three reasons:

It is defined negatively. Path A triggers on a positive confirmation event (a close above a level). Path B triggers on the absence of that event plus a lower-low count — a weaker, later, and more arbitrary signal.
The source does not commit to it. "Consider" is not a rule. Everything numeric in Path B is this document's invention.
Entry timing is poor. By the time two consecutive lower lows have printed, a meaningful portion of the down-move has already occurred, compressing RR to T1.

Validate Path A and Path B separately in backtesting. Do not report blended statistics — a profitable Path A can easily mask a loss-making Path B.
6.3 What Is Explicitly NOT an Entry
[SOURCE] — recorded because these are the strategy's defining prohibitions:

❌ The first breakout (Stage 1). This is the trap. The strategy exists to decline it.
❌ An intrabar wick above the LR without a close above it.
❌ Any entry while price is inside the Blackbox zone, in anticipation of a re-cross.
❌ Any entry after Fake Breakout invalidation, on the theory that it "should still bounce".


7. Exit Conditions
7.1 Exit Priority Ladder [NEW]
The source does not address simultaneous exit triggers. This ordering is mandatory for deterministic behaviour. Evaluate strictly top-down; first match wins and terminates evaluation.

Priority
Exit
Trigger
Rationale
1
Emergency / Broker
Position rejected, connectivity lost, margin breach, exchange halt
Safety overrides all
2
Expiry Hard Exit
time ≥ expiry_square_off on expiry Tuesday
Prevents worthless expiry / assignment path
3
Premium Hard Stop
premium ≤ entry_premium × (1 − max_premium_loss_pct/100)
Gap and IV-crush backstop
4
Index Stop Loss
close < SL_index (long) / close > SL_index (short)
Primary risk exit
5
Trailing Stop
Index closes below the current trail level
Locks realized gains
6
Session Square-Off
time ≥ square_off_time and allow_overnight = False
Avoids close illiquidity and gaps
7
Setup Invalidation
Structural reversal signature against the position
Thesis is broken
8
Final Target
Terminal R-level reached with no further target
Objective met
9
Time-Based Exit
bars_in_trade > max_bars_in_trade with no R1 touch
Theta protection on a stalled trade


Rule: exits 3 and 4 are checked before any profit-taking logic. When in doubt, risk exits precede reward exits.
7.2 Stop Loss [SOURCE] concept, [DERIVED] arithmetic
[SOURCE]: "A sufficient distance below the Laxman Rekha entry level — not a fixed number, but enough to allow for normal market noise below the level."

Long:   SL_index = blackbox_low − (sl_buffer_atr × ATR)

Short:  SL_index = LR          + (sl_buffer_atr × ATR)

R (risk, index points) = |entry_index − SL_index|

[NEW] Anchoring rationale. blackbox_low is chosen over LR because the Blackbox low is the observed extent of the stop hunt on this specific setup. Anchoring to LR places the stop inside the zone the strategy explicitly predicts price will visit — a self-defeating construction.

[NEW] Execution note. The stop is evaluated on index close, not on option premium, and not intrabar. A premium-based stop on a low-delta OTM option triggers on IV noise unrelated to the thesis. The premium hard stop (priority 3) exists only as a catastrophic backstop.
7.3 Profit Targets [SOURCE]
Target
Definition
Action
R1
Nearest confirmed pivot high above entry
Trail SL → breakeven-equivalent; optional 40% add (§3.5)
R2
Next pivot high above R1
Trail SL → R1
R3
Next pivot high above R2
Trail SL → R2
R4+
Successive pivot highs
Continue trailing while momentum holds


[SOURCE] Minimum 1:2 RR; maximum 1:5–1:6 achieved by trailing.

[NEW] "Momentum holds" formalization (the source leaves this discretionary):

momentum_intact = close > previous_bar_low  AND  no lower_low_count consecutive lower lows since entry
7.4 Trailing Stop — Options-Corrected [NEW]
This is the most important correction in the specification.

The source's trail is stated in index terms. On a long option, the "breakeven" rung is not breakeven:

Naive (source, index-native):

    at R1 → SL_index = entry_index          ← WRONG for options

Corrected (premium-aware):

    at R1 → SL_index = index level at which

            current_premium ≥ entry_premium

    where the required index level must account for theta paid

    since entry, at prevailing IV.

Practical implementation — two acceptable approaches:

Premium floor (simplest, recommended for v1). On reaching R1, set a hard premium stop at entry_premium × 1.0. The trade cannot become a premium loss thereafter, subject to gap risk.
Re-priced index stop (more precise). Re-solve the option pricing model each bar for the index level giving premium = entry_premium, and use that as the trail rung. Requires a live IV surface.

[SOURCE] claim requiring correction: "Risk is now eliminated" at R1. On options this is accurate only under approach 1 or 2, and even then remains subject to overnight gap risk, which cannot be stopped out of. See §9.4.
7.5 Other Exits
Exit
Specification
Tag
Time exit
Close if bars_in_trade > max_bars_in_trade (default 16) and R1 never touched. Rationale: the thesis is that the real move begins immediately on re-cross. A stalled trade has falsified its own premise while paying theta.
[NEW]
Session close
Flat by square_off_time (15:15 IST) when allow_overnight = False.
[NEW]
Expiry exit
Mandatory flat by expiry_square_off (default 15:00 IST) on expiry Tuesday, regardless of P&L.
[NEW]
Reverse signal
If a valid opposite-direction setup confirms while in a position: exit first, then evaluate the new entry on the next bar. Never reverse in a single action — that skips the risk-validation gate.
[NEW]
Invalidation exit
Long: close below blackbox_low before R1. Short: close above LR.
[DERIVED]
Emergency exit
Broker rejection, feed loss > max_feed_gap_sec, or exchange halt → flatten at market and enter ERROR_RECOVERY.
[NEW]



8. Position Sizing
8.1 What the Source Specifies
[SOURCE] provides only the 30-30-40 allocation split (§3.5). It contains no method for determining total position size — no risk percentage, no capital allocation rule, no lot arithmetic. The absolute sizing method is not inferable from the provided source.
8.2 Specified Method — Risk-Based Sizing [NEW]
This specification adopts fixed-fractional risk-based sizing, the only method compatible with the strategy's variable stop distance (R changes with every setup's Blackbox depth and ATR).

Step 1 — Capital at risk

    risk_amount = account_equity × (risk_per_trade_pct / 100)

Step 2 — Index risk

    R_index = |entry_index − SL_index|          [index points]

Step 3 — Convert to premium risk via delta

    R_premium ≈ R_index × delta                 [premium points per unit]

    (first-order; ignores gamma and theta — see §8.4)

Step 4 — Contracts

    risk_per_lot = R_premium × lot_size         (lot_size = 65)

    raw_lots     = risk_amount / risk_per_lot

    lots         = floor(raw_lots)

Step 5 — Guards

    if lots < 1                        → SKIP TRADE (cannot size within risk budget)

    if lots × premium × 65 > max_capital_per_trade

                                       → cap lots

    if lots × 65 > exchange_freeze_qty → split order or cap
8.3 Worked Example [NEW] — illustrative only
Input
Value
Account equity
₹10,00,000
risk_per_trade_pct
1.0% → ₹10,000
Entry (Nifty spot)
26,000
blackbox_low
25,930
ATR(14)
45
SL_index = 25,930 − (0.5 × 45)
25,907.5
R_index
92.5 pts
Strike (150 OTM, rounded to 50)
26,150 CE
Delta (assumed)
0.32
R_premium ≈ 92.5 × 0.32
≈ 29.6 pts
Risk per lot = 29.6 × 65
₹1,924
raw_lots = 10,000 / 1,924
5.20
Position
5 lots (325 units)


These figures are arithmetic illustration, not a recommendation, and the delta value is assumed rather than observed.
8.4 Why Delta-Based Sizing Is Approximate [NEW]
The Step 3 conversion is a first-order approximation and will understate risk. Three effects break it:

Effect
Impact on the estimate
Gamma
Delta falls as the index moves against a long OTM option. The loss is smaller than linear — this makes the estimate conservative, the one favourable error.
Theta
Premium decays regardless of index movement. Actual loss at the stop exceeds the delta estimate. Estimate is optimistic.
Vega / IV crush
A drop in IV reduces premium independently of the index. Estimate is optimistic, sometimes severely.


Net effect: real premium loss at the index stop is typically worse than R_index × delta. Position sizing should therefore be treated as an upper bound, and the max_premium_loss_pct hard stop (§4.6) is not optional — it is the only true cap on per-trade loss.
8.5 Methods Considered and Rejected
Method
Verdict
Reasoning
Fixed quantity (n lots)
❌
Ignores variable stop distance; risk swings wildly setup to setup
Fixed capital per trade
❌
Same defect; ties size to premium rather than to risk
Percentage allocation
❌
Sizes by cost, not by distance to stop
ATR-based sizing
⚠️
Partially subsumed — ATR already enters via the stop calculation
Kelly / fractional Kelly
❌ Not applicable
Kelly requires a validated win rate and payoff distribution. Neither exists (§15). Applying Kelly to guessed inputs is dangerous, not sophisticated.
Risk-based (fixed fractional)
✅ Selected
Only method that holds monetary risk constant across variable stop distances

8.6 30-30-40 Applied to Lots [SOURCE] + [NEW]
With the scalp leg disabled (§3.5), the effective split becomes 43% / 57% of the intended full position, renormalized from 30/40:

core_lots = round(total_lots × 0.43)   # at re-cross

add_lots  = total_lots − core_lots      # at R1 breakout, if triggered

[NEW] Rounding hazard. With lot_size = 65 and small accounts, total_lots is frequently 1–3. Splitting 1 lot is impossible; splitting 2 gives a degenerate 1/1. Enforce enable_scaling = (total_lots ≥ 3). Below that threshold, take the full position at the re-cross — the split adds transaction cost without meaningful sizing benefit.


9. Risk Management
9.1 Source-Specified Rules [SOURCE]
Parameter
Specification
Stop Loss Location
Sufficient distance below the Laxman Rekha — enough for normal market noise
Minimum Target
1:2 RR baseline before trailing
Maximum Target
1:5 to 1:6 via trailing through R1, R2, R3+
Take Profit Levels
Next major resistance levels above entry
Exit — Blackbox
Trail stop through resistance if momentum holds
Exit — Fake Breakout
No long entry; consider short if lower lows confirm
Re-entry Rule
If the LR is not re-crossed, there is no trade. Wait for a clean setup rather than forcing entry.
Trade Invalidation
Close significantly below LR with lower lows and no re-cross → treat as Fake Breakout

9.2 Portfolio-Level Controls [NEW]
The source contains no portfolio-level risk management — no daily limits, no drawdown protection, no consecutive-loss handling. All of the following is added.

Control
Default
Behaviour on Breach
Max trades per day
3
Block new entries; manage open positions normally
Daily loss limit
3% of equity
Halt all new entries for the session; existing positions continue under normal exit rules
Max drawdown halt
10% peak-to-trough
Halt strategy; require manual review and re-enable
Consecutive losses
4
Halt for the session; log for parameter review
Max concurrent positions
1
Reject new signals while a position is open
Max capital per trade
10% of equity
Cap lots regardless of the risk calculation
Weekly loss limit
6% of equity
Halt for the remainder of the week


[NEW] Note on consecutive-loss handling. Four consecutive losses is not by itself statistical evidence that the strategy is broken — at a 45% win rate it occurs roughly 9% of the time in any given 4-trade window. The halt exists to protect against execution or regime problems, and against the operator's own tilt, not because the sample is informative. Do not re-optimize parameters on a 4-trade sample.
9.3 Options-Specific Risks [NEW] — none addressed by the source
Risk
Description
Mitigation in This Spec
Theta decay
Long OTM weekly options decay continuously and accelerate into expiry. The strategy's mandatory waiting period is pure decay cost.
max_bars_in_blackbox, max_bars_in_trade, no_new_entry_after_dte, expiry hard exit
IV crush
Post-event IV collapse can produce a premium loss on a correct directional call.
max_iv_percentile filter; max_premium_loss_pct
Delta insufficiency
A 150-point OTM option at delta 0.30 captures only ~30% of an index move initially. A 1:2 index RR does not mean a 1:2 premium RR.
min_delta filter; delta-aware sizing (§8.2)
Bid-ask spread
On less liquid strikes, spread alone can consume a meaningful fraction of expected gain per round trip.
max_spread_pct, min_oi
Liquidity cliff
OTM weekly liquidity concentrates near ATM and thins rapidly; it evaporates fastest in the final hour on expiry day.
Expiry square-off at 15:00; OI screen
Pin risk / expiry
Holding to expiry risks worthless settlement.
Mandatory expiry exit
Freeze quantity
NSE caps single-order quantity on index options.
Order splitter; ⚠️ the current freeze limit must be read from the live NSE contract file — it was not verified for this document and must not be assumed

9.4 Gap and Overnight Risk [NEW]
This is the most severe uncovered risk in the strategy and warrants explicit attention.

Nifty gaps at the open with meaningful frequency, driven by overnight US moves, Asian sessions, and domestic news. Critically:

A stop loss does not protect a long option across a gap. The position reopens at the gapped price. On a low-delta OTM option, an adverse gap combined with the accompanying IV shift can destroy the majority of the premium before any stop can act.

Control
Specification
Default policy
allow_overnight = False — strongly recommended
If overnight is enabled
Halve risk_per_trade_pct; treat the entire premium as at risk, not R_premium
Event blackout
No overnight carry into RBI policy, Union Budget, major domestic elections, or US FOMC/CPI
Weekend
Never carry a weekly option across a weekend into a Tuesday expiry — two days of decay against three trading days of life


Consequence of allow_overnight = False: the strategy becomes strictly intraday. This conflicts with the source's 15-minute guidance of "Hold Duration: Hours" [SOURCE], which permits spanning sessions. This is an accepted, deliberate deviation: unhedgeable gap risk on long options outweighs the small number of setups that would have resolved on the following day. Setups still open at square_off_time are abandoned, not carried.
9.5 Cost Assumptions [NEW]
All transaction costs are absent from the source document. They must be modelled explicitly, because on a strategy targeting 1:2 RR with a 15-minute cadence, costs are a first-order determinant of profitability, not a rounding error.

Cost Component
Treatment
Brokerage
Per-order flat fee, both legs — use the actual broker's published rate
STT
Charged on the sell side of options; higher on exercised/settled options — model the settlement case separately
Exchange transaction charges
Per-turnover basis on premium
GST
Applied on (brokerage + transaction charges)
SEBI turnover fees
Per-turnover basis
Stamp duty
On the buy side
Slippage
Model ≥ 1 tick (0.05) plus half the spread per leg — do not assume mid-price fills
Spread
The dominant cost on OTM weeklies; enforce max_spread_pct


⚠️ Do not populate these with assumed rates. Indian derivatives charges are revised periodically. Read current rates from the broker's contract note schedule and the exchange circulars at implementation time, and re-verify before each live deployment.

Mandatory backtest requirement: report results gross and net of all costs, side by side. A 1:2 RR strategy at moderate frequency can be gross-profitable and net-negative. Gross-only results are not evidence of an edge.
9.6 Margin Assumptions [NEW]
Long options require no SPAN/exposure margin — the full premium is paid upfront and is the maximum theoretical loss per contract.

capital_required = premium × lot_size × lots

max_theoretical_loss = capital_required   (100% of premium)

This is a genuine structural advantage of the long-option expression versus futures: ruin per trade is bounded and known at entry. It is also the reason the max_premium_loss_pct stop matters — without it, the position's natural stop is total loss.


10. Execution Logic
10.1 Signal Evaluation Frequency [SOURCE] + [DERIVED]
Aspect
Specification
Evaluation trigger
On 15-minute candle close only
Intrabar evaluation
❌ Prohibited for entries — require_close_confirm = True
Intrabar monitoring
✅ Permitted for the premium hard stop and emergency exits only
Candle boundaries (IST)
09:15, 09:30, 09:45 … 15:15. Note: the final candle 15:15–15:30 is a full 15 minutes; NSE's 6h15m session divides evenly into 25 candles.
Evaluation latency budget
Signal computed and order placed within max_signal_latency_sec (default 5) of close


[SOURCE] rationale for close-only: the entire method rests on distinguishing a wick through a level from a close beyond it. Intrabar entry reintroduces precisely the false-breakout exposure the strategy was designed to avoid. This is not a tunable preference; it is load-bearing.
10.2 Order Types [NEW] — the source specifies none
Purpose
Order Type
Detail
Entry
Limit at LTP + slippage_cap
Never market — OTM option spreads make market orders costly and unpredictable
Entry fallback
Cancel and abandon
If unfilled within entry_timeout_sec (default 30), cancel and skip the trade. Do not chase — a chased fill degrades the RR that was validated at entry.
Stop loss
Synthetic, monitored
Index-triggered stops cannot be resting exchange orders on an option. Monitor the index; fire a limit exit on trigger.
Stop execution
Limit at LTP − slippage_cap, escalating to market after stop_escalate_sec
Risk exits must complete; a small amount of slippage is preferable to an unfilled stop
Target
Limit
Post at the target level
Emergency
Market
Speed is the priority


⚠️ [NEW] Synthetic stop hazard. Because the stop is monitored by the strategy process rather than resting at the exchange, a process crash leaves the position completely unprotected. This is a serious operational risk. Mandatory mitigations: a broker-side GTT/SL-M order at the max_premium_loss_pct level as a dead-man's backstop, plus a heartbeat/watchdog (§16).
10.3 Duplicate Signal Prevention [NEW]
Mechanism
Rule
Setup identity
Hash of (level_price, t_BO, direction) — a unique setup ID
One trade per setup
A given setup ID may generate at most one entry, ever
Level lockout
After exit, the level is locked for cooldown_bars
Bar deduplication
Only one entry evaluation per closed bar, keyed by bar timestamp
Idempotent orders
Every order carries a client-generated unique ID; retries reuse the same ID
Restart safety
On startup, reconcile broker positions before evaluating any signal

10.4 Re-entry Rules
[SOURCE]: "If the Laxman Rekha is not re-crossed, there is no trade. Wait for a clean setup rather than forcing entry."

[DERIVED] formalization:

Scenario
Rule
Stopped out, price re-crosses again
Re-entry permitted only after cooldown_bars and only if a new trap-breakout sequence occurs. A second re-cross of the same LR without a fresh Stage 1 is not a valid setup.
Target hit, price continues
No re-entry on the same LR. A new level must form above.
Setup expired on timeout
Level remains eligible, but requires an entirely new Stage 1 breakout
Fake Breakout confirmed
The long path on this level is permanently dead. Only Path B applies.

10.5 State Persistence [NEW]
The strategy is inherently stateful — a setup spans many bars, and mid-sequence state (LR, t_BO, blackbox_low, bars_in_blackbox) is not reconstructible from the current bar alone.

Requirement
Specification
Persistence
State written to durable storage on every transition, not periodically
Recovery
On restart, reload state, reconcile against broker positions, resume
Divergence handling
If persisted state and broker positions disagree → do not guess. Enter ERROR_RECOVERY, alert, halt new entries.
State TTL
Setups older than max_bars_in_blackbox are purged on load
Audit
Every transition appended to an immutable log with timestamp and triggering bar



11. Trade Lifecycle
11.1 Narrative Walkthrough — Blackbox Long [SOURCE] sequence, [NEW] options overlay
09:15  Market opens. Warm-up: ATR and pivots computed from prior sessions.

       ↓

09:45  Entry window opens. Level store active; Nifty rallied 180 pts into

       a prior pivot high at 26,000 → LR = 26,000 qualified (min_rally_atr passed).

       ↓

11:00  ⚡ STAGE 1 — TRAP BREAKOUT

       15-min candle closes at 26,012 (> LR + buffer).

       ❌ NO ENTRY. State → TRAP_BREAKOUT_DETECTED. Logged only.

       ↓

11:30  ⚡ STAGE 2 — FAILURE

       Candle closes at 25,988, back below LR.

       State → BLACKBOX_ZONE_OPEN. blackbox_low tracking begins.

       ↓

11:30–12:30  🕳️ THE BLACKBOX

       Price grinds down to 25,930. Retail stops triggered.

       Depth check: 26,000 − 25,930 = 70 pts ≤ 2.5 × ATR(45) = 112.5 ✓

       Lower-low count: 1 (< lower_low_count = 2) ✓

       bars_in_blackbox = 4 (≤ 12) ✓

       Still ambiguous — could resolve either way. NO POSITION.

       ↓

12:45  ⚡ STAGE 4 — RE-CROSS CONFIRMED

       Candle CLOSES at 26,008 > 26,000 + (0.10 × 45) = 26,004.5 ✓

       ↓

       RISK VALIDATION

       SL_index = 25,930 − (0.5 × 45) = 25,907.5 ;  R = 100.5 pts

       R1 = 26,220 (next pivot high) ;  RR = 212/100.5 = 2.11 ≥ 2.0 ✓

       Time 12:45 within window ✓ | DTE = 3 > 1 ✓ | IV pct 62 ≤ 80 ✓

       ↓

       STRIKE SELECTION

       26,008 + 150 = 26,158 → round to 26,150 CE (weekly, Tuesday expiry)

       Delta 0.32 ≥ 0.25 ✓ | OI 1.2M ≥ 500k ✓ | spread 0.9% ≤ 1.5% ✓

       ↓

       SIZING

       R_premium ≈ 100.5 × 0.32 = 32.16 → ₹2,090/lot → 4 lots (260 units)

       total_lots = 4 ≥ 3 → scaling enabled: 2 lots now, 2 reserved for R1

       ↓

12:45  📈 ORDER — Limit buy 2 lots 26,150 CE. Filled @ ₹118.

       State → POSITION_OPEN

       ↓

13:00–14:00  MONITORING (each 15-min close)

       Index stop 25,907.5 | premium hard stop ₹59 | trailing armed at R1

       ↓

14:00  🎯 R1 TOUCHED — index 26,220

       Add 2 lots @ ₹171 (40% leg). Avg premium ₹144.5, 4 lots.

       Trail: premium floor set at ₹144.5 (options-corrected breakeven, §7.4)

       ↓

14:45  🎯 R2 TOUCHED — index 26,340. Trail premium floor → R1-equivalent.

       ↓

15:05  📉 EXIT — index closes below trail level.

       Sell 4 lots @ ₹198. State → CLOSED.

       ↓

       LOGGING — full record persisted (§11.3)

Every number above is illustrative arithmetic, not an expectation or a claim about real Nifty behaviour.
11.2 Lifecycle Diagram
sequenceDiagram

    participant M as Market Data

    participant S as Strategy Engine

    participant R as Risk Manager

    participant B as Broker API

    participant L as Trade Log

    M->>S: 15-min candle close

    S->>S: Update ATR, pivots, level store

    S->>S: Detect trap breakout (NO ENTRY)

    M->>S: Subsequent closes

    S->>S: Failure below LR → Blackbox opens

    S->>S: Track blackbox_low, depth, lower lows

    M->>S: Close above LR + buffer

    S->>R: Validate: RR, time, IV, exposure, limits

    R-->>S: APPROVED + lot count

    S->>B: Fetch option chain, select strike

    B-->>S: Strike, premium, delta, OI, spread

    S->>B: Limit BUY (idempotent client order ID)

    B-->>S: Fill confirmation

    S->>L: Record entry snapshot

    loop Each 15-min close

        M->>S: New candle

        S->>R: Check exit ladder (priority 1→9)

        alt Exit triggered

            S->>B: Limit SELL (escalate to market if needed)

            B-->>S: Fill

            S->>L: Record exit + full attribution

        else Trail advance

            S->>S: Raise trail rung, update premium floor

        end

    end
11.3 Trade Record Schema [NEW]
Minimum fields required for meaningful post-hoc analysis. Log the setup context, not just the fill — without it, no diagnosis of why the strategy performed as it did is possible.

Field
Purpose
setup_id, direction, path (A/B)
Identity; enables separate Path A / Path B statistics
lr_price, t_breakout, blackbox_low, blackbox_depth_atr, bars_in_blackbox
Setup morphology — the key research dimension
atr_at_entry, iv_percentile_at_entry, dte
Regime context
entry_index, sl_index, r1/r2/r3, planned_rr
The plan as validated
strike, option_type, expiry, delta_at_entry, oi, spread_pct
Instrument context
entry_premium, exit_premium, lots, slippage_entry, slippage_exit
Execution quality
exit_reason (from the §7.1 ladder), bars_in_trade, max_favourable_excursion, max_adverse_excursion
Exit attribution and stop-placement research
gross_pnl, total_costs, net_pnl
Both required (§9.5)



12. Strategy State Machine
12.1 States
State
Meaning
Position
IDLE
Outside session, or halted by a risk limit
None
SCANNING
In session, maintaining the level store, no active setup
None
TRAP_BREAKOUT_DETECTED
Stage 1 fired. Deliberately not trading.
None
BLACKBOX_ZONE_OPEN
Stage 2. Outcome genuinely undetermined.
None
ENTRY_PENDING
Re-cross confirmed, risk approved, order working
None (unfilled)
POSITION_OPEN
Filled, before R1
Open, full risk
MANAGING_POSITION
R1+ reached, trailing active
Open, reduced risk
EXIT_PENDING
Exit order working
Open (closing)
COOLDOWN
Post-exit lockout on this level
None
CANCELLED
Setup invalidated pre-entry (timeout, depth, Fake Breakout)
None
REJECTED
Broker rejected the order
None
ERROR_RECOVERY
State/broker divergence, feed loss, unknown condition
Unknown — must be reconciled
HALTED
Daily/weekly/drawdown limit breached
Existing positions managed to exit only

12.2 Transition Diagram
stateDiagram-v2

    [*] --> IDLE

    IDLE --> SCANNING: session opens & entry window

    SCANNING --> TRAP_BREAKOUT_DETECTED: close > LR + buffer

    TRAP_BREAKOUT_DETECTED --> BLACKBOX_ZONE_OPEN: close < LR within max_bars_to_fail

    TRAP_BREAKOUT_DETECTED --> SCANNING: no failure - genuine breakout

    BLACKBOX_ZONE_OPEN --> ENTRY_PENDING: re-cross close + risk OK

    BLACKBOX_ZONE_OPEN --> CANCELLED: depth exceeded

    BLACKBOX_ZONE_OPEN --> CANCELLED: timeout

    BLACKBOX_ZONE_OPEN --> ENTRY_PENDING: fake breakout & short enabled

    BLACKBOX_ZONE_OPEN --> CANCELLED: fake breakout & short disabled

    ENTRY_PENDING --> POSITION_OPEN: filled

    ENTRY_PENDING --> CANCELLED: entry_timeout

    ENTRY_PENDING --> REJECTED: broker rejection

    POSITION_OPEN --> MANAGING_POSITION: R1 reached

    POSITION_OPEN --> EXIT_PENDING: stop / time / session exit

    MANAGING_POSITION --> EXIT_PENDING: trail hit / target / session exit

    EXIT_PENDING --> COOLDOWN: filled

    EXIT_PENDING --> ERROR_RECOVERY: exit failed

    COOLDOWN --> SCANNING: cooldown_bars elapsed

    CANCELLED --> SCANNING: reset

    REJECTED --> SCANNING: logged

    SCANNING --> HALTED: daily loss / drawdown limit

    POSITION_OPEN --> HALTED: limit breached mid-trade

    HALTED --> IDLE: session end

    ERROR_RECOVERY --> IDLE: manual reconciliation

    SCANNING --> IDLE: session ends
12.3 Critical Transition Rules [NEW]
TRAP_BREAKOUT_DETECTED can never transition directly to ENTRY_PENDING. This transition's absence is the strategy. If a future modification introduces it, the strategy has become an ordinary breakout system.
BLACKBOX_ZONE_OPEN has exactly one entry-producing exit (the re-cross), and it requires a closed bar.
ERROR_RECOVERY is terminal without human action. It must never auto-resolve into a trading state.
HALTED blocks new entries but never blocks exits. Risk reduction must always be permitted.
Every transition is persisted before the resulting action is taken, never after — a crash between action and persistence produces the divergence class this design exists to prevent.


13. Data Requirements
13.1 Market Data [NEW] for Nifty specifics
Requirement
Specification
Signal instrument
Nifty 50 spot index (user-selected)
Signal data
OHLC, 15-minute. No volume — spot is computed, not traded (§5.4)
Execution instrument
Nifty 50 weekly index options (CE/PE)
Execution data
Live option chain: LTP, bid, ask, OI, volume, IV, delta
Reference (optional)
Nifty futures — required only if volume confirmation is later added
Exchange
NSE
Timezone
Asia/Kolkata (IST, UTC+5:30) — all timestamps. Never store naive datetimes.

13.2 Contract Specifications — Verified
Specification
Value
Status
Lot size
65
✅ Verified — revised from 75, effective with the weekly contract expiring 6 Jan 2026
Weekly expiry
Tuesday
✅ Verified — in force since 1 Sep 2025, per SEBI's directive spreading expiries across the week
Monthly expiry
Last Tuesday of the month
✅ Verified
Holiday rule
If Tuesday is an exchange holiday, expiry shifts to the previous working day
✅ Verified
Strike interval
50 points
✅ Verified
Tick size
₹0.05
✅ Verified
Trading hours
09:15 – 15:30 IST
✅ Verified
Settlement
Cash-settled, European exercise
Standard NSE index option spec
Freeze quantity
⚠️ NOT VERIFIED
Must be read from the current NSE contract file (NSE_FO_contract_ddmmyyyy.csv.gz). Do not assume a value.


⚠️ Lot size and expiry day have both changed within the past ~18 months. NSE revises lot sizes periodically and SEBI has actively restructured expiry scheduling. Re-verify both against NSE circulars before deployment and on a recurring schedule. Hard-coding either value is a known failure mode.
13.3 Historical Lookback & Warm-up [DERIVED]
Purpose
Requirement
ATR(14) warm-up
≥ 14 bars; ≥ 30 recommended for Wilder smoothing to stabilize
Pivot detection
≥ 2 × pivot_lookback + 1 = 7 bars minimum
Level store population
≥ 160 bars (level_max_age_bars) ≈ 4 trading sessions
Minimum warm-up before first signal
≥ 200 bars (~8 sessions)
Backtest history
≥ 3 years of 15-min data, to span multiple volatility regimes
Options history
Strike-level premium/IV history — the practical bottleneck (§20.4)


[NEW] Warm-up must span prior sessions, not just the current one. Levels formed yesterday are frequently the most significant ones today. A strategy that begins each session with an empty level store will systematically miss its best setups in the first two hours.
13.4 Trading Calendar [NEW]
Item
Requirement
Holiday calendar
NSE trading holidays, loaded from the official annual list — never inferred from data gaps
Expiry calendar
Weekly Tuesdays with holiday shifts applied
Special sessions
Muhurat trading (Diwali) — recommend excluding; abnormal liquidity and hours
Event calendar
RBI policy, Union Budget, quarterly results season, US FOMC/CPI (spillover)

13.5 Missing Data Handling [NEW]
Scenario
Handling
Missing candle mid-session
Do not forward-fill OHLC. Mark the bar invalid; suspend signal evaluation until a clean bar arrives. Fabricated bars produce fabricated levels.
Zero-range candle
Valid (rare on Nifty 15-min). Contributes near-zero TR. No special handling.
Feed disconnect
If gap > max_feed_gap_sec → ERROR_RECOVERY; flatten if a position is open
Late/out-of-order tick
Discard ticks older than the current bar
Stale option chain
If chain age > max_chain_age_sec (default 5), refuse entry — sizing depends on live delta
Corporate actions
Not applicable to Nifty index options — index adjustments are handled by index maintenance. Relevant only if extended to single stocks.



14. Dependencies
[NEW] — the source is a conceptual document with no software stack. The following is a recommended reference architecture, not a description of existing code.
14.1 Python Libraries
Dependency
Purpose
Justification
pandas
OHLC handling, resampling, rolling windows
Standard for time-series bar data
numpy
Vectorized ATR/pivot computation
Performance in backtesting loops
pandas-market-calendars or equivalent
NSE holiday/session calendar
Do not hand-maintain holidays
pytz / zoneinfo
IST timezone correctness
Naive datetimes are a recurring source of expiry bugs
py_vollib / mibian (optional)
Black-Scholes greeks
Only if broker-supplied delta/IV is unavailable
pydantic
Config schema validation
Prevents malformed parameters reaching live trading
structlog / logging
Structured audit logging
Required for §11.3 trade records
SQLAlchemy / sqlite3
State and trade persistence
§10.5 durable state
pytest
Test suite
§21.9
APScheduler (optional)
Bar-close scheduling
Precise 15-min triggers

14.2 External Services
Dependency
Purpose
Notes
Broker SDK
Order placement, positions, option chain
Zerodha Kite / Angel One SmartAPI / Fyers / Dhan — specific broker not inferable from the provided source
Market data feed
Nifty spot 15-min, live option chain
Broker-provided or a dedicated vendor
Historical data vendor
Backtest data incl. option premiums
The hard dependency (§20.4)
Time sync (NTP)
Bar-boundary and expiry accuracy
Clock drift corrupts bar alignment
Alerting
Halts, errors, reconciliation failures
Telegram/email/PagerDuty

14.3 Configuration & Secrets
Item
Storage
Rule
config.yaml
Version-controlled
All §4 parameters; schema-validated on load
.env
Never committed
BROKER_API_KEY, BROKER_API_SECRET, BROKER_ACCESS_TOKEN, ACCOUNT_ID
holidays.json
Version-controlled
NSE calendar, refreshed annually
state.db
Runtime, backed up
Active setups, positions, trade log


⚠️ Never commit credentials, and never log the full access token. Log a truncated fingerprint if traceability is needed.


15. Performance Expectations
⛔ Nothing in this section is a projection.
The source document contains no backtest, no win rate, no sample size, no historical results, and no evidence of any kind. Its performance claims are mechanical descriptions of the pattern's payoff structure — what the trade pays if it works — not statements about how often it works.

The distinction is critical. "1:2 to 1:6 RR" describes the reward leg only. Expectancy requires the win rate, and the win rate is unknown. A 1:3 RR strategy at a 20% hit rate loses money. Any figure below marked "requires backtesting" must be measured, not estimated.
15.1 What Can Be Stated
Metric
Status
Win rate
❌ Not inferable. Requires backtesting.
Expectancy
❌ Not inferable. Requires win rate × RR distribution, net of costs
Profit factor
❌ Not inferable. Requires backtesting.
Max drawdown
❌ Not inferable. Requires backtesting.
Sharpe / Sortino
❌ Not inferable. Requires backtesting.
RR per winning trade
✅ 1:2 minimum, 1:5–1:6 maximum via trailing [SOURCE] — index-native; see §15.3
Holding period
⚠️ Source states "Hours" for 15-min [SOURCE]. Bounded here by max_bars_in_trade (16 bars = 4 hrs) and intraday square-off
Trade frequency
❌ Not inferable. A function of pivot_lookback, min_rally_atr, and volatility. Measure it before assuming the strategy is viable at scale.

15.2 Regime Suitability [DERIVED]
Regime
Expectation
Reasoning
Trending with pullbacks
✅ Best
Supplies trap and follow-through; trailing reaches R2/R3
Volatility expansion after compression
✅ Good
Clean levels, decisive re-cross, momentum for targets
Rangebound / choppy
❌ Worst
Repeated re-crosses in both directions; costs compound
Low-volatility drift
❌ Poor
min_rally_atr rejects most setups; those taken stall and theta wins
Gap-driven / news-driven
❌ Poor
Levels jumped rather than tested; no Blackbox forms
Expiry-day (Tuesday)
❌ Avoid
Extreme theta and pin behaviour dominate the technical pattern

15.3 Why Index RR ≠ Options RR [NEW]
The 1:2–1:6 ladder is stated in index points. It does not transfer to premium. For a ~150-point OTM weekly option:

Effect
Direction
Delta < 1
Only a fraction of the index move is captured initially — reduces realized RR
Positive gamma
Delta rises as the move goes favourable — increases RR on large winners
Theta
Constant drag — reduces RR, worst on stalled trades and near expiry
Vega
Cuts either way; adverse on IV crush


Net: the premium RR distribution is fatter-tailed than the index RR distribution. Small index winners may be premium losers (theta consumed the gain); large index winners are amplified by gamma. The strategy's payoff profile on options is therefore more skewed and more lottery-like than the source's clean 1:2 framing implies.

Mandatory: backtest and report RR in premium terms, not index terms. Index-based RR statistics will materially overstate performance and are not an acceptable proxy.
15.4 Required Validation Before Live Capital
#
Step
Acceptance Criterion
1
Backtest ≥ 3 years of 15-min Nifty data, with real option premiums
Positive expectancy net of all §9.5 costs
2
Report Path A and Path B separately
Each independently positive, or disable the loser
3
Walk-forward / out-of-sample test
Out-of-sample performance not materially below in-sample
4
Parameter sensitivity sweep (§20.2)
Performance is a plateau, not a spike
5
Regime segmentation
Identify which regimes to sit out
6
Monte Carlo trade-order reshuffle
Drawdown tolerable across resamplings
7
Forward paper trade ≥ 1 month
Live signals match backtest; slippage within model
8
Live micro-sizing ≥ 1 month
Fills, costs, and latency behave as modelled



16. Failure Scenarios
#
Failure
Current Handling in Source
Specified Handling [NEW]
1
Missing / gapped candle
None
Mark bar invalid; suspend evaluation; never forward-fill
2
Market data feed loss
None
Gap > max_feed_gap_sec → ERROR_RECOVERY; flatten open positions
3
Broker API failure
None
Retry with exponential backoff and idempotent order IDs; ERROR_RECOVERY after max_retries
4
Order rejection
None
Log reason; → REJECTED; never blindly re-submit — rejection reasons are usually structural (margin, freeze qty, illiquid strike)
5
Partial fill
None
Recompute risk on the actual filled quantity; if fill < min_fill_pct (50%), exit the partial and abandon
6
NaN in indicators
None
Assert non-NaN before every signal evaluation; block trading during warm-up
7
Division by zero
None
Guard R == 0 (entry == SL), ATR == 0, delta == 0, mid == 0 — all → skip trade
8
Market gap through stop
None
Unavoidable on long options. Mitigate via allow_overnight = False and max_premium_loss_pct
9
Network interruption mid-order
None
Idempotent client order ID; reconcile against broker on reconnect before any new action
10
Duplicate trade
None
Setup-ID deduplication + bar-keyed evaluation + idempotent IDs (§10.3)
11
Clock drift
None
NTP sync; abort if drift > max_clock_drift_sec (default 2) — bar alignment and expiry depend on it
12
Strategy process crash
None
⚠️ Highest-severity risk. Synthetic stops die with the process. Mandatory: broker-side GTT/SL-M backstop + watchdog + auto-reconcile on restart
13
Stale option chain
None
Refuse entry if chain age > max_chain_age_sec
14
Lot size / expiry changed by exchange
None
⚠️ Both changed recently. Validate against the live contract master at startup; halt on mismatch rather than trading a stale assumption
15
IV crush after event
None
max_iv_percentile filter; event blackout window
16
Illiquid strike at exit
None
min_oi / max_spread_pct at entry; escalate to market on stop; avoid the final 15 minutes on expiry day



17. Edge Cases
#
Edge Case
Specified Behaviour [NEW] unless noted
1
First candle of session (09:15)
Excluded — no_entry_before = 09:45. Opening candle range is distorted by the pre-open auction and inflates ATR
2
Last candle (15:15–15:30)
No new entries; square-off executes at 15:15
3
Warm-up incomplete
No trading until ≥ 200 bars; block on any NaN
4
Setup spans a session boundary
Blackbox opened yesterday, re-cross today → bars_in_blackbox counts trading bars, not wall-clock. The overnight gap risks invalidating the structure; recommend allow_cross_session_setups = False for v1
5
Expiry Tuesday
No new entries (no_new_entry_after_dte = 1); mandatory exit by 15:00
6
Exchange holiday shifts expiry to Monday
Calendar-driven; never assume Tuesday — the holiday rule is verified and real
7
Muhurat / special session
Excluded by calendar
8
Gap opens directly above LR
No trap formed → no setup. The strategy requires the failure sequence, not merely a level
9
Blackbox low = LR exactly
Zero-depth zone → R degenerates. Enforce min_blackbox_depth_atr (default 0.3) or skip
10
R == 0
Skip trade — division guard
11
Multiple LRs re-crossed in one candle
Trade the nearest level only; enforce max_concurrent_positions = 1
12
Circuit breaker / exchange halt
Halt trading; on resume, invalidate all open setups (structure is no longer meaningful)
13
Extreme volatility (ATR spike)
Wider stops shrink RR; min_rr_to_r1 filters naturally. Optional max_atr_pts hard ceiling
14
Very low volatility
min_rally_atr rejects most setups. Correct behaviour — no trade is a position
15
Zero-volume option strike
Rejected by min_oi
16
No pivot high above entry (R1 undefined)
Skip the trade. Without R1 there is no RR validation and no trail structure — this is a hard requirement, not a preference
17
Nifty at all-time high
Common case of #16. Optionally substitute a measured-move target (entry + k × R), but flag such trades separately in analysis — they use a different target logic
18
Partial fill on the 40% R1 add
Acceptable — the core position is already established. Log actual size
19
Trail rung above current premium after IV crush
Premium floor may be unreachable; the premium hard stop governs
20
Two setups on the same level, opposite directions
The second is rejected — Fake Breakout permanently kills the long path on that LR (§10.4)



18. Code Architecture Review
[NEW] — no code was provided. This is a recommended target architecture, not a review of an existing implementation. No statement below describes actual code.
18.1 Proposed Module Structure
blackbox_nifty/

├── config/

│   ├── schema.py            # Pydantic models for all §4 parameters

│   └── config.yaml

├── data/

│   ├── feed.py              # Live spot + option chain

│   ├── historical.py        # Backtest loader

│   └── calendar.py          # NSE sessions, holidays, expiry resolution

├── indicators/

│   ├── atr.py               # Wilder ATR

│   └── pivots.py            # Fractal pivots, level store

├── strategy/

│   ├── levels.py            # LR qualification, clustering, ageing

│   ├── state_machine.py     # §12 states and transitions

│   ├── signals.py           # Stage 1-4 detection

│   └── validation.py        # §6 entry filters

├── options/

│   ├── chain.py             # Chain retrieval, liquidity screening

│   ├── selector.py          # Strike selection, delta/OI/spread gates

│   └── greeks.py            # Delta/IV, premium-equivalent index levels

├── risk/

│   ├── sizing.py            # §8 risk-based sizing

│   ├── limits.py            # §9.2 portfolio controls

│   └── exits.py             # §7.1 priority ladder

├── execution/

│   ├── broker.py            # Broker SDK adapter (interface-bound)

│   ├── orders.py            # Idempotent order lifecycle

│   └── reconcile.py         # Startup and post-error reconciliation

├── persistence/

│   ├── state.py             # §10.5 durable state

│   └── tradelog.py          # §11.3 records

├── backtest/

│   ├── engine.py

│   └── metrics.py

└── main.py
18.2 Design Principles
Principle
Application
Single Responsibility
Signal detection never places orders; risk never reads candles
Explicit state machine
All transitions in one module; no state logic scattered across handlers
Broker abstraction
An IBroker interface; concrete adapters per broker. Prevents SDK lock-in
Pure signal functions
f(bars, params) → signal, no I/O. Makes the core trivially testable
Config as data
No magic numbers in code; everything schema-validated at load
Fail closed
Any uncertainty → no trade. The default action is inaction

18.3 Coupling & Cohesion Targets
Concern
Target
Signal ↔ Execution
Loose — signals emit intents; execution interprets them
Signal ↔ Options
Loose — the pattern is index-native and must not know about strikes
State ↔ Persistence
Tight by necessity — every transition persists (§12.3 rule 5)
Risk ↔ everything
Central chokepoint — no order bypasses risk validation, ever

18.4 Maintainability Note
The highest-risk coupling in this design is strategy logic ↔ options mechanics. Keeping the Blackbox pattern engine strictly index-native — emitting (direction, entry_index, sl_index, targets) and nothing more — allows the options layer to be replaced (different offset, spreads, futures) without touching validated signal logic. This separation should be treated as architecturally non-negotiable.


19. Assumptions
19.1 Inherited from the Source [SOURCE] — implicit, never stated
#
Assumption
Risk if False
1
Support/resistance levels are meaningful and repeatable
The entire premise fails
2
The stop-hunt mechanism is real and recurring
The pattern is coincidence; expectancy ≈ 0 minus costs
3
A close beyond a level is materially more informative than a wick
The confirmation filter adds nothing
4
The pattern is timeframe-agnostic [SOURCE]
15-min specifically may not work even if the concept does
5
The pattern transfers from Forex/indices to Nifty
Untested; different microstructure and participants
6
Post-re-cross momentum reaches R1 often enough
The 1:2 minimum is never realized
7
Levels remain valid across sessions
Overnight gaps invalidate structure

19.2 Introduced by This Specification [NEW]
#
Assumption
Risk if False
8
Fractal pivots adequately proxy discretionary level-reading
Significant. Human chart readers use trendlines, diagonals, volume profile, and context that pivots cannot represent (§20.5)
9
ATR multiples adequately proxy "significant" and "sufficient"
Thresholds mis-scale across regimes
10
Delta-linear premium approximation is adequate for sizing
Understates risk (§8.4) — mitigated but not removed by the premium hard stop
11
100–200 pt OTM strikes stay liquid enough for reliable fills
Slippage exceeds the model; edge erodes
12
Broker delta/IV are accurate and timely
Sizing errors
13
Index-triggered stops execute at acceptable premium slippage
Realized loss exceeds planned risk
14
Intraday-only operation does not remove the majority of the edge
The strategy may need multi-session holds to work at all

19.3 Standard Operational Assumptions [NEW]
Single broker · single account · single strategy instance · sufficient capital for ≥ 1 lot · no manual intervention during a trade · a stable network with sub-second broker latency · NSE operating normally.


20. Limitations
20.1 The Instrument Conflict
Restated because it is the single most important limitation. The strategy's edge is patience; the instrument's cost is time. Every parameter that improves signal quality (higher min_rally_atr, longer max_bars_in_blackbox, stricter confirmation) increases theta cost. Every parameter that reduces theta cost degrades signal quality. This is a genuine, unresolvable trade-off, not a tuning problem.

Consider seriously: if backtesting shows theta dominating, the correct response is to change the instrument (Nifty futures, or ATM options at higher delta), not to keep tuning parameters. The pattern may be sound while the 150-point OTM weekly expression is not.
20.2 Parameter Sensitivity & Overfitting Risk
The source strategy has zero parameters. This specification introduces roughly 35. Every one is an overfitting surface that did not exist in the original method.

Parameter
Sensitivity
Note
pivot_lookback
🔴 Very high
Redefines every level in the system — changes the entire trade population
max_blackbox_depth_atr
🔴 Very high
The primary Blackbox/Fake discriminator
min_rally_atr
🟠 High
Gates setup count directly
sl_buffer_atr
🟠 High
Sets R; propagates into RR and sizing
otm_offset_pts
🟠 High
Determines the entire greeks profile
max_bars_in_blackbox
🟡 Medium
Theta budget vs. setup capture
Buffer parameters
🟢 Low
Marginal filtering effects


Required practice: optimize on a coarse grid, then confirm that good results occupy a broad plateau rather than an isolated spike. A parameter set that is excellent at 3 and poor at 2 and 4 is overfitted and will not survive out-of-sample.
20.3 The Discretion Gap
The most fundamental limitation of this document. The source describes what an experienced trader sees: "a significant rally", "a key level", "structure", "momentum holds". These encode contextual pattern recognition that this specification approximates with pivots and ATR multiples.

That approximation may not be faithful. It is entirely possible for the discretionary strategy to be profitable while this algorithmic rendering of it is not — not because the concept is wrong, but because the codeable proxies miss what the human eye is actually selecting for. Backtest results validate this specification, not the Blackbox method. The two are separate claims and should never be conflated.
20.4 Data Availability
Historical option premium and IV data at strike level for Nifty weeklies is expensive and often incomplete for older periods. Without it:

Backtesting must fall back to modelled premiums (Black-Scholes with assumed IV), which understates real spreads and liquidity effects.
Modelled-premium results are optimistic by construction and must be labelled as such.
20.5 Structural Limitations
Limitation
Impact
No diagonal trendlines
The source explicitly permits trendline-triggered levels [SOURCE]; fractal pivots capture horizontal levels only. A meaningful class of valid setups is structurally invisible to this implementation.
No volume confirmation
Nifty spot has no volume (§5.4)
Pivot confirmation lag
Levels known only pivot_lookback bars (45 min) after formation
Single-position limit
Cannot exploit concurrent setups
Intraday-only
Deviates from the source's permitted hold duration (§9.4)
Long-options-only
No spread expression; no way to structurally hedge theta

20.6 Scalability
Constraint
Impact
Freeze quantity
Large orders must be split — limit must be read live
OTM liquidity
Size is capped well below ATM capacity
Market impact
Meaningful size on weekly OTM strikes moves the price against the entry
Practical ceiling
Not inferable from the provided source. Determine empirically from observed depth at the target strikes


Computational complexity is trivial — O(n) per bar. Compute is not a constraint; liquidity is.


21. Improvement Opportunities
All items below are [NEW] recommendations, not part of the current strategy. Nothing here should be implemented before §15.4 validation confirms the base strategy has an edge — adding features to an unvalidated strategy compounds overfitting.
21.1 Strategy Logic
Add a higher-timeframe trend filter (1-hr) and take Blackbox longs only in an established uptrend
Support diagonal trendlines as LR candidates (closes the §20.5 gap)
Grade setups by Blackbox depth, duration, and re-cross strength; size proportionally to grade
Test whether re-cross candle body size predicts follow-through
Evaluate whether the Fake Breakout short (Path B) has standalone merit — or should be deleted
21.2 Risk Management
Regime detection to sit out choppy conditions (the identified worst regime)
Volatility-scaled risk_per_trade_pct
Correlation guard if extended beyond a single index
Explicit event-driven de-risking around scheduled announcements
21.3 Position Sizing
Replace delta-linear with a full re-pricing risk estimate (delta + gamma + theta to the stop)
Volatility-targeted sizing to stabilize portfolio risk across regimes
Do not implement Kelly until a stable, out-of-sample-validated win rate exists
21.4 Options Expression
Test ATM (delta ~0.5) against the specified 150 OTM. Higher delta translates the index RR far more faithfully and may materially outperform despite higher premium
Test Nifty futures as a control — isolates whether options add or subtract value
Evaluate debit spreads when iv_percentile is high, accepting capped upside in exchange for reduced vega
Consider rolling to the next weekly rather than exiting on expiry day
21.5 Performance & Reliability
Vectorize pivot/ATR computation for backtest speed
Broker-side GTT backstop for every position (§16 #12) — highest-priority reliability item
Watchdog process with heartbeat and auto-flatten on strategy death
Redundant market data feed
Automatic reconciliation on every restart
21.6 Monitoring & Alerting
Live dashboard: state machine position, active setups, open risk, daily P&L versus limit
Alerts on: ERROR_RECOVERY, HALTED, reconciliation mismatch, slippage exceeding model, contract-spec mismatch
Daily automated report: trades, exit-reason distribution, slippage versus model, costs as a share of gross P&L
Live-versus-backtest drift monitor — the earliest reliable warning that an edge has decayed
21.7 Configuration & Maintainability
Schema-validated config with explicit ranges (§4 ranges are already specified)
Config versioning, with the version stamped on every trade record
Separate dev/paper/live profiles with distinct credentials
Automated startup check of lot size and expiry day against the NSE contract master — both have changed recently
21.8 Logging
Structured JSON logs, one record per bar evaluation including rejected setups
Log rejections with their reason. Knowing why trades were skipped is often more informative than the trades taken
Immutable state-transition audit trail
21.9 Testing
Unit tests: ATR against a reference implementation; pivots on hand-built fixtures
Golden-path integration test: synthetic bar series producing exactly one Blackbox setup, asserting every state transition
Negative tests: Fake Breakout, timeout, excess depth — assert no trade
Property test: no entry ever fires from TRAP_BREAKOUT_DETECTED (§12.3 rule 1)
Chaos tests: kill the process mid-position; assert clean recovery and reconciliation
Expiry-boundary tests including the holiday-shift rule


22. Configuration Checklist
Complete every item before live capital.
22.1 Broker & Access
Broker account F&O-enabled
API subscription active; BROKER_API_KEY / SECRET in .env (not in version control)
Access-token refresh automated and tested
Order placement verified in the broker's sandbox
Rate limits documented and respected
22.2 Market Data
Nifty spot 15-min feed verified against an independent source
Option chain feed live, with delta/IV/OI/spread fields present
≥ 200 bars of warm-up history loadable at startup
Feed-disconnect detection tested by simulated disconnect
22.3 Contract Specifications — Re-verify Every Deployment
Lot size confirmed = 65 against the live NSE contract master (was 75 before Jan 2026)
Weekly expiry confirmed = Tuesday (changed from Thursday, Sep 2025)
Freeze quantity read from the live NSE contract file — ⚠️ not verified in this document
Strike interval = 50, tick = ₹0.05 confirmed
Startup assertion halts the strategy on any mismatch
22.4 Calendar & Time
NSE holiday calendar loaded for the current year
Expiry calendar with holiday-shift rule tested
All timestamps Asia/Kolkata; no naive datetimes anywhere
NTP sync active; drift alarm configured
22.5 Strategy Parameters
Every §4 parameter set explicitly — no implicit defaults
Parameters justified by backtest, not by the defaults in this document
enable_scalp_leg = False confirmed (§3.5)
enable_short_path decision made and documented (§6.2)
allow_overnight = False confirmed (§9.4)
22.6 Risk Configuration
risk_per_trade_pct set against actual deployable capital
Daily / weekly / drawdown limits configured and unit-tested
max_premium_loss_pct hard stop active
Broker-side GTT/SL-M backstop configured for every position
Circuit-breaker halt tested by simulated breach
22.7 Costs
Brokerage, STT, exchange charges, GST, SEBI fees, stamp duty read from current schedules
Slippage model calibrated on observed fills, not assumed
Backtest reports gross and net side by side (§9.5)
22.8 Infrastructure
State persistence tested through a forced crash and restart
Reconciliation verified against a real broker position
Watchdog / heartbeat running
Alerting delivers to a channel that is actually monitored
Log rotation and retention configured
22.9 Validation Gates
All eight §15.4 steps completed and documented
Path A and Path B results reported separately
Parameter plateau confirmed (not a spike)
≥ 1 month paper trading with signals matching backtest
≥ 1 month live micro-sizing with acceptable slippage
Kill-switch procedure written and rehearsed


23. Glossary
Term
Definition
ATR
Average True Range. Volatility measure; average per-bar range including gaps. Used here for all scale-adaptive thresholds.
Alpha
Return in excess of a benchmark, attributable to skill rather than market exposure.
Backwardation / Basis
Difference between futures and spot price. Relevant if the signal chart is switched to futures.
Beta
Sensitivity of returns to a benchmark.
Blackbox Zone
[SOURCE] The price zone below the initial breakout level where price pulls back, hunts retail stops, and traps breakout traders before the real move.
Blackbox Setup
[SOURCE] The full pattern: breakout → failure into the Blackbox → re-cross of the Laxman Rekha → entry. Produces a long trade.
CAGR
Compound Annual Growth Rate.
CE / PE
Call European / Put European — NSE index option notation.
Delta
Rate of change of option premium per unit change in the underlying. ~0.30 for a 150-pt OTM Nifty weekly (varies with time and IV).
DTE
Days To Expiry.
Drawdown
Peak-to-trough decline in equity.
Exposure
Capital or risk currently committed to open positions.
Fake Breakout
[SOURCE] A breakout that fails and does not re-cross the Laxman Rekha, making lower lows instead. Negates the long setup; may indicate a short.
Freeze Quantity
NSE's maximum permitted single-order quantity. Larger orders must be split.
Gamma
Rate of change of delta. Positive for long options — accelerates gains, decelerates losses.
IV / IV Percentile
Implied Volatility; its rank versus its own recent history.
IV Crush
Sharp IV decline (typically post-event) that reduces premium independently of direction.
Laxman Rekha
[SOURCE] The primary reference level — the original breakout price. Must be re-crossed from below to confirm entry. Named for the uncrossable line in the Ramayana.
Lot Size
Contract multiplier. Nifty = 65 (effective Jan 2026).
MAE / MFE
Maximum Adverse / Favourable Excursion — the worst and best unrealized levels reached during a trade.
OI
Open Interest — outstanding contracts. Used here purely as a liquidity screen.
OTM
Out of the money. A call is OTM when strike > spot.
Pivot High / Low
A local extreme confirmed by k bars on each side.
Position Sizing
Determining trade size. Here: risk-based fixed-fractional (§8).
R / RR
R = risk in index points (entry − stop). RR = reward ÷ risk. Source targets 1:2 minimum, 1:5–1:6 trailed.
Re-cross
[SOURCE] The moment price closes back above the Laxman Rekha after the Blackbox pullback. The entry trigger.
R1 / R2 / R3
[SOURCE] Successive resistance levels above entry, used as targets and trailing reference points.
Slippage
Difference between expected and realized fill price.
Smart Money
[SOURCE] Institutional participants whose order flow drives the real move after the retail trap clears.
Spread (bid-ask)
Difference between best bid and best ask. A primary cost on OTM weeklies.
STT
Securities Transaction Tax. Charged on the sell side of options; higher on settled contracts.
Stop Hunt
[SOURCE] Movement of price into a known stop cluster to trigger exits and source liquidity.
Theta
Time decay — premium lost per day, all else equal. Accelerates into expiry. The primary structural cost of this adaptation.
Timeframe Agnostic
[SOURCE] The claim that the Blackbox pattern applies across all chart timeframes.
Trailing Stop
[SOURCE] Moving the stop to successive resistance levels as price advances.
Vega
Sensitivity of premium to a change in implied volatility.
30-30-40 Variation
[SOURCE] Staggered sizing: 30% at first breakout (optional scalp), 30% at re-cross, 40% above R1.



24. Strategy Summary
24.1 Core Idea
Refuse the first breakout. Let the market trap the breakout buyers and hunt their stops below the level. Enter only when price closes back above that same level — the Laxman Rekha — confirming the trap is complete. Risk sits below the stop-hunt low; reward is harvested by trailing through successive resistance levels for 1:2 up to 1:6.

Adapted here to Nifty 50: the pattern is detected on the 15-minute spot index chart, and expressed by buying weekly options 100–200 points out of the money (Tuesday expiry, 65-unit lots).
24.2 Strengths
Strength
Why It Matters
Confirmation-based entry
Requires the market to prove the thesis before capital is committed. Structurally superior to prediction.
Sound microstructure logic
Liquidity pooling at obvious stop clusters is a real, documented phenomenon.
Indicator-free core
Zero fitted indicators in the original. Minimal curve-fitting surface.
Defined, structural risk
The stop has a logical anchor (the Blackbox low), not an arbitrary distance.
Favourable payoff structure
1:2 floor with genuine trailing upside; a modest hit rate can suffice.
Bounded per-trade loss
Long options cap maximum loss at premium paid — ruin per trade is known at entry.
Clear invalidation
The Fake Breakout branch tells the trader precisely when to stand down.

24.3 Weaknesses
Weakness
Severity
Zero performance evidence
🔴 Critical. No backtest, win rate, or sample of any kind exists. Expectancy is entirely unknown.
Strategy/instrument conflict
🔴 Critical. The edge is patience; the instrument charges rent for time (§20.1).
Discretion gap
🔴 Critical. ~35 invented parameters approximate what was originally chart-reading judgment (§20.3).
Index RR ≠ premium RR
🟠 High. The headline 1:2–1:6 does not survive translation to OTM options intact (§15.3).
Unverifiable mechanism
🟠 High. The stop-hunt narrative is compelling but not falsifiable from OHLC data (§2.3).
Weak short branch
🟠 High. Path B is defined negatively and barely specified in the source (§6.2).
Synthetic stop fragility
🟠 High. Process death leaves positions unprotected absent a broker-side backstop (§16 #12).
Choppy-market vulnerability
🟡 Medium. Repeated re-crosses generate compounding losses.
No diagonal trendlines
🟡 Medium. A valid setup class the source permits is invisible to this implementation.

24.4 Best and Worst Conditions
✅ Best
❌ Worst
Trending market with clean pullbacks
Choppy, rangebound conditions
Volatility expansion after compression
Low-volatility drift
Well-defined horizontal levels with prior tests
Gap-driven, news-dominated sessions
Mid-week, 2–4 DTE, moderate IV
Expiry Tuesday, or IV at extremes
Mid-session (10:00–14:00)
First and last 30 minutes

24.5 Overall Assessment
The underlying concept is genuinely sound. The false-breakout-and-reclaim pattern rests on real market microstructure, and demanding a confirmed re-cross before entry is a structurally better design than the breakout entry it replaces. The risk framework is coherent, the invalidation criteria are explicit, and the payoff asymmetry is real. As a discretionary framework, it is well-constructed.

Three things must be said plainly about this adaptation:

First — it is entirely unvalidated. The source document contains no evidence whatsoever that this pattern is profitable, on any market, in any period. Its RR figures describe the payoff if the trade works, and say nothing about how often it does. The strategy is a well-reasoned hypothesis, and hypotheses require testing before they receive capital.

Second — the discretion gap is the real risk. Translating "a significant rally into a key level" into min_rally_atr = 3.0 and pivot_lookback = 3 is a substantial, unverified leap. This document introduces roughly 35 parameters into a method that originally had none. A backtest validates this specification, not the Blackbox method — and if it fails, that failure does not necessarily indict the original strategy.

Third — the instrument choice deserves genuine reconsideration. The strategy's defining behaviour is waiting: through the breakout, through the stop hunt, through the ambiguity. A 150-point OTM weekly option charges for every minute of that waiting and converts only ~30% of a favourable index move into premium. The pattern and the expression are working against each other. Backtesting should explicitly compare 150 OTM against ATM options and against Nifty futures. If theta proves dominant, the right response is to change the instrument, not to keep tuning the parameters.

Verdict: a well-reasoned, structurally coherent strategy specification with a defensible logical foundation and no empirical support whatsoever. It is ready to be tested — thoroughly, honestly, net of costs, with Path A and Path B measured separately and premium RR reported rather than index RR. It is not ready to be traded.

Complete the §15.4 validation sequence and the §22 checklist first. If the edge is real, it will survive that process. If it is not, discovering so in a backtest is considerably cheaper than discovering it in the market.


Appendix A — Source Document Fidelity Record
Preserved from the source without modification: the five-step execution sequence · the Laxman Rekha concept and its role as entry trigger · the Blackbox vs Fake Breakout discrimination · the close-based re-cross requirement · the 30-30-40 allocation ratios · the trailing-stop rung structure · the 1:2 minimum and 1:5–1:6 maximum RR · the re-entry rule ("if not re-crossed, there is no trade") · the trade-invalidation definition · the psychology framework · the pre-trade checklist logic.

Deliberately deviated from, with rationale:

Deviation
Source Position
This Spec
Rationale
Scalp leg disabled
30% at first breakout (optional)
enable_scalp_leg = False
Contradicts the core thesis; not codeable as stated; triple transaction cost (§3.5)
Intraday-only
15-min hold = "Hours", may span sessions
allow_overnight = False
Unhedgeable gap risk on long options (§9.4)
Breakeven redefined
"Risk is now eliminated" at R1
Premium-equivalent breakeven
An index breakeven on a decayed option is a guaranteed loss (§7.4)
Category corrected
"Mean Reversion + Breakout"
Hybrid false-breakout reversal with momentum exit
Entry is a momentum trigger, not a reversion trade (§1.2)
Short path gated
"Consider a short"
enable_short_path default off, log-only
Underspecified in the source; negatively defined (§6.2)


Present in the source but NOT implementable here: diagonal trendlines as LR candidates (§20.5) · volume-based confirmation (§5.4) · the discretionary reading of "structure" beyond horizontal pivots (§20.3).



End of specification. Version 1.0 — 2026-07-21.

