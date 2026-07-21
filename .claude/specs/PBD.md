Strategy Specification
Strategy: PBD Logic Market Profile Strategy — Nifty 50 Index Options Implementation Document version: 1.0 Date: 2026-07-21 Status: Implementation specification (pre-code)


⚠️ Provenance Notice — Read First
This specification was reverse-engineered from a conceptual methodology document (PBD Logic Market Profile Strategy.docx), not from a Python implementation. No source code was provided.

This has three consequences that apply to the entire document:

Marker
Meaning
[SOURCE]
The rule is stated explicitly in the PBD methodology document. It is authoritative.
[SPEC]
A design decision made by this specification to convert a discretionary rule into a deterministic, codeable rule. The source document does not specify it. It is a proposal, not a finding.
[NOT INFERABLE]
Cannot be determined from the provided material. Requires a decision, a backtest, or the actual code.


Nothing in this document is a backtested result. The source document contains no performance data, no parameter values, no thresholds, and no code. Every numeric default below is marked [SPEC] and exists only so the strategy is implementable and testable — each one must be validated by backtest before it means anything.
Implementation context (confirmed with the strategy owner)
Decision
Selection
Instrument
Buy ATM/ITM Nifty options (long CE / long PE)
Primary signal timeframe
15-minute, with daily profile as higher-timeframe context
Execution stack
Backtest only for now; live broker integration is future work
Holding period
Overnight holding permitted (not intraday-square-off)



1. Overview
1.1 Identity
Attribute
Value
Strategy name
PBD Logic Market Profile Strategy (Nifty Options Variant)
Category
Hybrid — combines Mean Reversion (D-phase and Breakin trades) with Breakout/Momentum (Continuation trades), gated by a market-structure classifier
Intended market
NSE India — Nifty 50 index and its listed options (NFO segment)
Signal instrument
Nifty 50 spot/futures index price series
Trade instrument
Nifty 50 index options — long calls (CE) and long puts (PE), ATM or slightly ITM
Primary timeframe
15-minute bars
Context timeframe
Daily bars
Trading style
Intraday-to-short-swing directional options buying; holding period typically hours to a few days
Direction
Long and short in market-direction terms. Implemented as long CE (bullish) / long PE (bearish). No option writing.
Asset classes
Equity index derivatives only, as scoped here. [SOURCE] notes the framework is asset- and timeframe-agnostic.

1.2 Core philosophy [SOURCE]
"Markets are not random noise. They cycle predictably between balance phases (where fair value is being found) and impulse phases (where institutional players force a directional move). The closing price is the technical instrument used to determine which state the market is in at any given moment."

The framework rests on three claims from the source document:

Markets spend ~70% of time in balance (D) and ~30% in trend (P/B). Therefore the default trade is mean reversion, and trend trades require positive confirmation.
Price is either "fair" or "unfair," and this is objectively measurable — fair = High Volume Node (where volume accumulated), unfair = Low Volume Node (where price passed through quickly).
Only closing prices carry information about acceptance. Wicks and opens are explicitly discarded.
1.3 The name
P, B, and D are the three profile shapes the strategy recognises:

P — bullish impulse: narrow single-print tail at the bottom, wide balance area at the top
B — bearish impulse: wide balance area at the bottom, narrow single-print tail at the top
D — balance: symmetrical bell curve, price rotating inside a Value Area
1.4 Expected market conditions
Regime
Suitability
Reason
Rangebound / rotational
Good
D-phase mean reversion is the highest-frequency setup
Clean trending
Good
Continuation trades capture the impulse leg
Choppy with false breakouts
Good in principle
Breakin trades are designed precisely for this
News-gap driven / event risk
Poor
Profile boundaries are invalidated by gaps; see §17
Very low realised volatility
Poor for options buying
Theta decay overwhelms small mean-reversion targets



2. Strategy Objective
2.1 The inefficiency being exploited [SOURCE]
The strategy claims to exploit a structural liquidity asymmetry in the order book, made visible by volume distribution:

At High Volume Nodes, large resting inventory exists on both sides. Price entering an HVN encounters two-sided liquidity and tends to stall and rotate.
At Low Volume Nodes, almost no inventory was built. Price entering an LVN encounters thin books and tends to accelerate through.

The tradeable edge is therefore not a price prediction — it is a conditional volatility/velocity prediction: given where price is relative to the volume distribution, the character of the next move (rotate vs accelerate) is more predictable than its direction.
2.2 Why the closing price is the trigger [SOURCE]
"Wicks and opening prices that penetrate unfair zones are irrelevant. Only CLOSING prices matter in PBD Logic. A candle can wick into an LVN without signifying acceptance. A close in that zone is what counts — it means the market ended the period at that price, which is the strongest form of acceptance."

Economic reading: a wick represents a rejected attempt at a price — a participant probed and was refused. A close represents a price at which participants were willing to carry inventory across the period boundary. Only the latter reveals genuine acceptance. This is a real distinction, and it is the source document's core technical claim.

The second [SOURCE] claim: closing prices cluster at the boundaries where the volume profile transitions from high to low volume ("breakoff edges"), which allows a trader to locate structural boundaries without volume-profile software.

[SPEC] caution: this clustering claim is presented in the source as an empirical observation by the framework's developer. It is unverified. This specification does not rely on it — §5 computes the Value Area directly from volume/TPO data rather than inferring it from close clustering. If you wish to use the clustering shortcut, it must be validated independently first.
2.3 Market psychology [SOURCE]
Single prints — price levels visited exactly once — are read as the fingerprint of institutional participation. The reasoning: a participant who accepts one-visit fills across a range of prices is prioritising speed of execution over price, which implies a mandate (hedging requirement, margin call, index rebalance, news reaction) rather than opportunism. Retail flow rarely behaves this way.
2.4 Statistical reasoning
The 70/30 balance/trend split [SOURCE] implies the base rate strongly favours mean reversion. This produces a specific expected performance shape:

Mean-reversion trades: high win rate, small average win
Continuation trades: low win rate, large average win
Blended expectancy depends on getting the classification right, not on either leg individually.

[NOT INFERABLE] The source provides no win rates, no payoff ratios, and no evidence for the 70/30 figure beyond assertion. Treat 70/30 as a heuristic framing, not a measured statistic.
2.5 The options overlay — a critical objective adjustment [SPEC]
The source methodology is written for linear instruments (futures, spot, FX). This implementation trades long options, which introduces three frictions the source document does not address at all:

Theta decay — a mean-reversion trade that takes 3 days to reach a small target may lose to time decay even when directionally correct.
IV crush — buying a CE immediately after a bullish impulse means buying elevated implied volatility. If the continuation is slow, vega losses offset delta gains.
Non-linear payoff — stop-losses defined in index points do not map linearly to premium. A 40-point adverse index move can cost far more than 40 × delta if IV drops simultaneously.

Consequence: the D-phase mean-reversion trade — the most frequent setup in the source framework — is the worst fit for long options, because its targets are small and its holding period is undefined. This spec addresses it in §6.1 and §21, and it should be the first thing tested.


3. Strategy Logic
3.1 High-level pipeline
flowchart TD

    A[Input Data<br/>15-min + Daily OHLCV] --> B[Profile Construction<br/>TPO + Volume Profile]

    B --> C[Level Extraction<br/>VAH / VAL / POC / LVN / HVN]

    C --> D[Structure Classification<br/>P / B / D]

    D --> E{Which structure?}

    E -->|D| F[D-Phase Signal<br/>Fade VAH / VAL]

    E -->|P or B| G[Impulse detected<br/>NO TRADE YET]

    G --> H[Closing Price Count<br/>CPC evaluation]

    H --> I{CPC verdict}

    I -->|Closes hold outside + volume| J[Continuation Signal]

    I -->|Closes return inside + weak volume| K[Breakin Signal]

    I -->|Undecided| G

    F --> L[Higher-Timeframe Filter<br/>Daily VA context]

    J --> L

    K --> L

    L --> M[Risk Validation<br/>limits, exposure, cooldown]

    M --> N[Option Contract Selection<br/>strike + expiry]

    N --> O[Position Sizing<br/>risk-based lots]

    O --> P[Order Placement]

    P --> Q[Trade Management<br/>stop / target / trail]

    Q --> R[Exit Logic]

    R --> S[Trade Logging]
3.2 Step 1 — Profile construction
Two profiles are layered [SOURCE] — the checklist explicitly requires both:

"I have layered both the Volume Profile (where volume concentrated) and the Market Profile (how long price stayed) to identify fair vs unfair zones."

Profile
Measures
Built from
Volume Profile
Where volume transacted
Volume traded at each price bin
Market Profile (TPO)
How long price stayed
Count of time brackets touching each price bin


[SPEC] Construction parameters:

Price bin width: PROFILE_BIN_SIZE = 5 index points (Nifty tick structure)
TPO bracket: one 15-minute bar = one TPO letter
Profile period: rolling session profile (daily) + rolling N-bar profile (intraday)
Volume source: Nifty futures volume. [SPEC] — the Nifty index itself has no native volume; the front-month future is the standard proxy. Options-chain volume is not suitable (it is fragmented across strikes).

[SOURCE] does not specify bin width, profile period, or volume source. All three are [SPEC] decisions and are high-sensitivity parameters (see §20).
3.3 Step 2 — Level extraction
From the composite profile, compute:

Level
Definition [SOURCE]
POC
Price level with the single highest volume concentration
Value Area
Price range containing ~70% of total volume/TPO
VAH
Upper boundary of the Value Area
VAL
Lower boundary of the Value Area
HVN
Price zone with high accumulated volume ("fair")
LVN
Price zone with minimal accumulated volume ("unfair")


[SPEC] Value Area algorithm (standard Steidlmayer method, since [SOURCE] does not specify one):

1. Set VA = {POC}

2. While volume(VA) < 0.70 × total_volume:

     a. Compare the two bins above VA against the two bins below VA

     b. Add whichever pair has greater combined volume

3. VAH = highest price in VA; VAL = lowest price in VA

[SPEC] LVN detection: a bin is an LVN if bin_volume < LVN_THRESHOLD × POC_volume (default 0.30) and it is a local minimum in the volume distribution.
3.4 Step 3 — Structure classification (P / B / D)
This is the step the source document describes qualitatively (by visual shape) and which must be made deterministic to be codeable. The classification rules below are [SPEC].

flowchart TD

    A[Compute profile skew:<br/>POC position within total range] --> B{POC in upper third<br/>AND single prints below?}

    B -->|Yes| C[P Profile<br/>bullish impulse]

    B -->|No| D{POC in lower third<br/>AND single prints above?}

    D -->|Yes| E[B Profile<br/>bearish impulse]

    D -->|No| F{Profile roughly symmetrical<br/>VA width / range > threshold?}

    F -->|Yes| G[D Profile<br/>balance]

    F -->|No| H[UNCLASSIFIED<br/>no trade]

[SPEC] Deterministic classification:

Let R = profile_high − profile_low, and poc_pos = (POC − profile_low) / R.

Structure
Condition
P
poc_pos ≥ 0.66 AND a contiguous single-print run of ≥ MIN_SINGLE_PRINTS bins exists below the VA
B
poc_pos ≤ 0.34 AND a contiguous single-print run of ≥ MIN_SINGLE_PRINTS bins exists above the VA
D
0.34 < poc_pos < 0.66 AND VA_width / R ≥ VA_WIDTH_MIN (default 0.45)
UNCLASSIFIED
Anything else — no trade taken


The UNCLASSIFIED state is a [SPEC] addition. The source document implies P/B/D are exhaustive; in practice profiles are frequently ambiguous, and forcing a classification on an ambiguous profile is a direct route to losses. Explicit abstention is safer.
3.5 Step 4 — The Closing Price Count (CPC)
[SOURCE] — this is described as "the single most important technical element of PBD Logic." It converts a structure observation into a trade decision.

Critically [SOURCE]:

"A P profile does NOT automatically mean 'go long.' It means a bullish impulse has occurred. The Closing Price Count then determines whether that impulse will continue or reverse back into the range."

"P and B profiles identify what HAS happened — an impulse out of balance. They are not trade signals by themselves. Both P and B profiles can produce either a continuation trade or a breakin trade — the structure only provides context."

stateDiagram-v2

    [*] --> ImpulseDetected: P or B profile classified

    ImpulseDetected --> CountingCloses: reference VA locked

    CountingCloses --> CountingCloses: bar closes, count updated

    CountingCloses --> Continuation: N consecutive closes OUTSIDE VA<br/>AND volume confirms<br/>AND zero closes back inside

    CountingCloses --> Breakin: M closes back INSIDE VA<br/>AND volume declining

    CountingCloses --> Expired: bar budget exhausted, no verdict

    Continuation --> [*]

    Breakin --> [*]

    Expired --> [*]
3.5.1 Continuation — all conditions required [SOURCE]
An impulse (P or B) has moved price outside the previous Value Area.
Multiple consecutive candles are closing OUTSIDE the Value Area boundary in the direction of the impulse.
Volume on these closing candles is meaningful — not declining or thin.
No closes have occurred back inside the Value Area during this sequence.
→ Enter in the direction of the impulse. Target the next major resistance (P) or support (B).

[SPEC] quantification of the vague terms:

Source term
Deterministic rule
"multiple consecutive candles"
CPC_CONTINUATION_BARS = 3 consecutive closes beyond VAH (P) / VAL (B)
"meaningful volume"
mean volume of those bars ≥ CPC_VOLUME_MULT (1.2) × 20-bar average volume
"no closes back inside"
strict — a single close back inside resets the counter to zero

3.5.2 Breakin — recognition and execution [SOURCE]
An impulse moved price outside the Value Area, but subsequent closes are returning inside the VA.
Volume on the failing candles is typically declining — confirming the move lacks institutional support.
The market is rejecting the new price level and gravitating back toward fair value.
→ Enter counter-direction to the original impulse. Target the START of the impulse move.
P profile Breakin = short trade targeting the bottom of the P tail.
B profile Breakin = long trade targeting the top of the B tail.

[SOURCE] framing note:

"A Breakin is not a failure of the PBD system — it is a valid, high-probability trade in its own right. The market told you where it did NOT want to go. The start of the impulse becomes a high-probability target because that level represented the last point of balance before the failed move."

[SPEC] quantification:

Source term
Deterministic rule
"closes are returning inside"
CPC_BREAKIN_BARS = 2 consecutive closes back inside the VA
"volume declining"
mean volume of the failing bars < CPC_BREAKIN_VOL_MULT (0.8) × 20-bar average
"start of the impulse"
the price at the origin of the single-print run — i.e. the VA boundary the impulse departed from, or the low of the P tail / high of the B tail

3.5.3 CPC expiry [SPEC]
The source document does not bound how long the CPC may remain undecided. Without a bound, the state machine can hang indefinitely.

[SPEC]: if neither verdict is reached within CPC_MAX_BARS (default 12 bars = 3 hours on 15-min), the setup expires unresolved and the engine returns to scanning. No trade.
3.6 Step 5 — D-phase logic [SOURCE]
Rule
Detail
Short at VAH
Price at top of fair value. Target: POC or VAL.
Long at VAL
Price at bottom of fair value. Target: POC or VAH.
Mean reversion only
"Do NOT attempt to trade breakouts from a D phase until the Closing Price Count confirms one."
Confirmation
"If price reaches an extreme of the range and holds (confirmed by closing prices), the reversal back to the mean is a high-probability setup."
No mid-range entries
Checklist: "I am entering at VAH (short) or VAL (long) only — not in the middle of the range."


[SPEC] "reaches an extreme and holds" requires quantification:

Entry zone: price within VA_EDGE_TOLERANCE (default 0.15 × VA width) of VAH or VAL
"Holds": at least 1 bar closes inside the VA after touching the edge — consistent with the closes-only doctrine
Target selection: D_TARGET = POC (default) or OPPOSITE_EDGE. [SPEC] — POC is the conservative default; the source lists both.
3.7 Step 6 — Multi-timeframe filter [SOURCE]
"When using multiple timeframes, the higher timeframe profile provides context and the lower timeframe provides execution. A breakin trade on the 15-minute chart is more significant when the daily chart is also showing rejection from an unfair price zone above the daily VAH."

Checklist item [SOURCE]: "I have confirmed the same structure on a higher timeframe before committing to a lower-timeframe trade."

[SPEC] Implementation as a filter with three modes via HTF_FILTER_MODE:

Mode
Behaviour
strict
Trade only if daily structure agrees with the 15-min signal direction
soft (default)
Trade always, but size up by HTF_AGREE_MULT on agreement and down by HTF_CONFLICT_MULT on conflict
off
Ignore daily context (for isolating 15-min edge in backtest)

3.8 Full decision flow [SOURCE] — the cycle
The source presents the complete cycle as a five-phase loop:

Phase
Market condition
What you see
Trade action
1 — D
Balance / sideways
VAH, VAL, POC identifiable. Volume bell-shaped. ~70% of time.
Short VAH, Long VAL. Mean reversion only.
2 — Impulse
P or B forming
Sharp move out of VA. Single prints visible. New balance forming.
Do nothing yet. Identify P or B. Apply CPC.
3A — CPC: Continue
Closes hold outside VA + volume
Multiple closes above VAH (P) or below VAL (B) with volume.
Enter in impulse direction. Trail to next resistance/support.
3B — CPC: Breakin
Closes return inside VA
Candles close back inside VA. Volume declining. Impulse rejected.
Enter counter-direction. Target start of impulse.
Reset — back to D
New balance forming
Price finds equilibrium at new level or returns to old one.
Identify new VA. Apply D-phase rules. Cycle repeats.



4. Complete Parameter Reference
Every default in this table is [SPEC]. The source document specifies no numeric parameters whatsoever except the ~70% Value Area definition and the ~70/30 time split. Do not treat these defaults as tuned — they are starting points for a parameter sweep.
4.1 Profile construction
Parameter
Default
Allowed range
Description
Effect
Risk of changing
PROFILE_BIN_SIZE
5
1–25 pts
Price bin width for volume/TPO histogram
Controls profile resolution
Too small → noisy POC, unstable VA. Too large → levels too coarse to trade. High sensitivity.
VALUE_AREA_PCT
0.70
0.60–0.80
Fraction of volume defining the VA
Sets VAH/VAL width
[SOURCE]-anchored at 70%. Changing breaks alignment with standard Market Profile and with the source doctrine.
PROFILE_LOOKBACK_BARS
26
13–104
Bars in the rolling intraday profile (26 × 15min ≈ 1 session)
Defines what "current profile" means
Short → reacts fast, whipsaws. Long → stale levels. High sensitivity.
TPO_BRACKET_MIN
15
5–60
Minutes per TPO letter
Market Profile granularity
Must match signal timeframe or TPO and volume profiles desynchronise.
VOLUME_SOURCE
NIFTY_FUT_FRONT
fut / synthetic
Where volume comes from (index has none)
Underpins the entire volume profile
Switching to a thin series corrupts POC/VA. Front-month rollover must be handled (§17).

4.2 Structure classification
Parameter
Default
Allowed range
Description
Effect
Risk of changing
POC_SKEW_HIGH
0.66
0.55–0.80
POC position threshold for P classification
Gates bullish-impulse detection
Lower → more P classifications, more false impulses.
POC_SKEW_LOW
0.34
0.20–0.45
POC position threshold for B classification
Gates bearish-impulse detection
Mirror of above.
VA_WIDTH_MIN
0.45
0.30–0.70
Min VA/range ratio to call a profile "D"
Gates balance detection
Too low → trending profiles misread as balance → fading a trend. Dangerous.
MIN_SINGLE_PRINTS
3
1–10
Min contiguous single-print bins to confirm impulse
Filters weak impulses
Too low → noise labelled institutional. Too high → misses real impulses.
LVN_THRESHOLD
0.30
0.10–0.50
Bin volume / POC volume below which a bin is an LVN
Defines "unfair price"
Affects target placement, not entry. Moderate sensitivity.

4.3 Closing Price Count
Parameter
Default
Allowed range
Description
Effect
Risk of changing
CPC_CONTINUATION_BARS
3
2–6
Consecutive outside closes required
Confirmation strength for continuation
Lower → earlier entry, more false breakouts. Higher → better entries, worse fills. Core tradeoff.
CPC_BREAKIN_BARS
2
1–4
Consecutive inside closes required
Confirmation strength for breakin
Lower → catches reversion early but noisy.
CPC_VOLUME_MULT
1.2
1.0–2.0
Volume multiple vs 20-bar avg for "meaningful volume"
Enforces [SOURCE] volume requirement
Too high → almost no continuation signals fire.
CPC_BREAKIN_VOL_MULT
0.8
0.5–1.0
Volume multiple below which volume is "declining"
Enforces [SOURCE] breakin volume rule
Too permissive → breakin fires on strong-volume pullbacks (dangerous).
CPC_MAX_BARS
12
6–30
Bars before an undecided CPC expires
Prevents hung state
[SPEC] safety mechanism — not in source. Removing it risks indefinite pending state.
VOL_AVG_LOOKBACK
20
10–50
Bars in the volume moving average baseline
Reference for all volume tests
Short → baseline contaminated by the impulse itself.

4.4 D-phase
Parameter
Default
Allowed range
Description
Effect
Risk of changing
VA_EDGE_TOLERANCE
0.15
0.05–0.30
Fraction of VA width defining the "at the edge" zone
Entry proximity to VAH/VAL
Too wide → violates [SOURCE] "not in the middle of the range".
D_HOLD_BARS
1
1–3
Closes inside VA required to confirm the edge "held"
Reversion confirmation
Higher → later entry, less adverse excursion, more missed trades.
D_TARGET
POC
POC / OPPOSITE_EDGE
Profit target for D trades
Determines R:R
OPPOSITE_EDGE is higher R:R, lower hit rate. Both are [SOURCE]-sanctioned.

4.5 Multi-timeframe
Parameter
Default
Allowed range
Description
Effect
Risk of changing
HTF_FILTER_MODE
soft
strict / soft / off
How daily context gates 15-min signals
Trade frequency vs quality
strict may cut trade count dramatically. off removes a [SOURCE]-mandated checklist item.
HTF_AGREE_MULT
1.25
1.0–2.0
Size multiplier when daily agrees
Concentrates risk in aligned trades
>1.5 creates dangerous size clustering.
HTF_CONFLICT_MULT
0.5
0.0–1.0
Size multiplier when daily conflicts
Reduces counter-context risk
0.0 is equivalent to strict.

4.6 Options contract selection [SPEC — entirely absent from source]
Parameter
Default
Allowed range
Description
Effect
Risk of changing
STRIKE_SELECTION
ATM
ATM / ITM_1 / ITM_2
Which strike to buy
Delta and theta exposure
ATM ≈ 0.5 delta, max theta. ITM higher delta, lower theta, wider spread.
STRIKE_STEP
50
50 / 100
Nifty strike interval
Strike rounding
Must match live NSE strike ladder — verify (§13).
MIN_DTE
2
1–10
Minimum days to expiry at entry
Avoids expiry-day gamma cliff
MIN_DTE=0 exposes the position to catastrophic terminal theta. Do not set to 0 with overnight holding enabled.
EXPIRY_PREF
NEAREST_WEEKLY
weekly / monthly
Which expiry series
Theta vs cost
Weekly is cheaper but decays far faster. Monthly is the safer default for overnight holds.
MAX_SPREAD_PCT
0.02
0.005–0.05
Max bid-ask spread as fraction of mid; reject entry above
Liquidity guard
Too loose → severe slippage on illiquid strikes.
MIN_OPTION_OI
100000
—
Minimum open interest on the chosen strike
Liquidity guard
Prevents entering untradeable contracts.

4.7 Risk and sizing
Parameter
Default
Allowed range
Description
Effect
Risk of changing
RISK_PER_TRADE_PCT
0.01
0.0025–0.02
Fraction of equity risked per trade
Primary size driver
>2% with options buying risks rapid drawdown.
MAX_CONCURRENT_POSITIONS
1
1–3
Simultaneous open trades
Exposure
>1 requires correlation handling — all Nifty options are ~perfectly correlated.
MAX_TRADES_PER_DAY
3
1–10
Daily trade cap
Overtrading guard
Higher → cost drag dominates.
DAILY_LOSS_LIMIT_PCT
0.03
0.01–0.05
Halt trading for the day past this loss
Circuit breaker
Removing it permits unbounded daily loss.
MAX_DRAWDOWN_HALT_PCT
0.15
0.10–0.25
Halt strategy entirely past this peak-to-trough DD
Capital preservation
—
CONSEC_LOSS_HALT
4
3–10
Consecutive losses before pause
Regime-break detector
—
COOLDOWN_BARS
4
0–20
Bars after an exit before re-entry allowed
Prevents revenge re-entry
0 permits immediate re-entry into the same failing setup.

4.8 Exits
Parameter
Default
Allowed range
Description
Effect
Risk of changing
STOP_MODE
STRUCTURE
STRUCTURE / ATR / PREMIUM_PCT
How the stop is defined
Risk definition
STRUCTURE is [SOURCE]-aligned; PREMIUM_PCT is options-native.
STOP_BUFFER_PTS
15
5–50
Buffer beyond the structural level
Avoids stop-hunt wicks
Too tight → stopped by noise. Too wide → risk per trade balloons.
PREMIUM_STOP_PCT
0.35
0.20–0.60
Max premium loss before hard exit
Options-native backstop
[SPEC] — protects against IV-crush losses a structural stop cannot see.
TRAIL_ENABLE
true (continuation only)
bool
Trail stop on continuation trades
[SOURCE]: "Trail to next resistance/support"
Trailing on mean-reversion trades cuts winners prematurely.
MAX_HOLD_BARS
26
6–130
Force exit after N bars
Theta protection
[SPEC] — essential for long options. Absent from source.
SESSION_EXIT_TIME
15:20 IST
—
Forced flatten time (if intraday mode enabled)
—
Currently disabled (overnight holding selected).



5. Indicators Used
The PBD framework is structure-based, not indicator-based. The source document names no conventional indicators — no EMA, RSI, MACD, ADX, Bollinger Bands, or Supertrend. Documenting any of those here would be inventing features.

The "indicators" are the profile constructs themselves, plus [SPEC] support measures.
5.1 Volume Profile — [SOURCE]
Formula: V(p) = Σ volume traded in price bin p, over the profile window.
Purpose: identify where volume accumulated — the definition of "fair price."
Interpretation: tall bars = HVN = fair = price stalls. Short bars = LVN = unfair = price accelerates.
Why chosen: it measures actual transacted interest, not a transformation of price.
Advantages: grounded in real order flow; levels are objective; timeframe-fractal.
Limitations: requires reliable volume data (Nifty index has none — see §13); sensitive to bin width; profile shape is unstable in the first hour of a session.
Parameters: PROFILE_BIN_SIZE, PROFILE_LOOKBACK_BARS, VALUE_AREA_PCT, VOLUME_SOURCE.
5.2 Market Profile / TPO — [SOURCE]
Formula: T(p) = count of distinct time brackets in which price traded in bin p.
Purpose: measure how long price stayed at each level — time-based acceptance, complementary to volume-based acceptance.
Interpretation: wide TPO rows = accepted price. Single-letter rows = single prints = rejected/rushed price.
Why chosen: [SOURCE] requires both profiles layered; volume alone cannot detect single prints, which are a time phenomenon.
Advantages: works even where volume data is unreliable; the single-print concept has no volume-profile equivalent.
Limitations: insensitive to trade size — a level touched briefly with huge volume looks the same as one touched briefly with none.
Parameters: TPO_BRACKET_MIN, PROFILE_BIN_SIZE.
5.3 Derived levels — POC, VAH, VAL — [SOURCE]
POC: argmax_p V(p) — the market's centre of gravity.
VAH / VAL: boundaries of the ~70% Value Area, computed by the expansion algorithm in §3.3.
Purpose: POC is the mean-reversion magnet and default D-phase target; VAH/VAL are the entry zones in D and the reference boundaries for the CPC.
Limitations: POC can jump discontinuously between bins when two peaks are near-equal — a known instability. [SPEC] mitigation: smooth V(p) with a 3-bin kernel before taking the argmax.
5.4 Single Prints — [SOURCE]
Definition: price levels appearing only once (or very briefly) in the Market Profile.
Formula (SPEC): bin p is a single print if T(p) ≤ SINGLE_PRINT_MAX_TPO (default 1).
Purpose — [SOURCE]:
Aggressive participants were active; price was pushed through, not allowed to dwell.
Single prints below a P profile = aggressive buying forced the market up.
Single prints above a B profile = aggressive selling forced the market down.
Single prints in a D tail = the range extreme was tested aggressively and rejected.
"In a Breakin trade, the start of the single print area often marks the target — it is where the imbalance originated."
Why chosen: the framework's proxy for institutional footprint.
Advantages: directly locates the Breakin target; no parameters beyond the TPO threshold.
Limitations: overnight gaps produce single prints that reflect no trading at all rather than aggression — a false positive the source does not address (§17).
5.5 Closing Price Count — [SOURCE]
Formula (SPEC): a stateful counter over close[t] relative to the locked VA boundary:

if close[t] beyond VA boundary in impulse direction: outside_count += 1

elif close[t] inside VA:                             outside_count = 0; inside_count += 1

Purpose: the strategy's sole trade trigger. Converts structure into decision.
Interpretation: sustained outside closes = acceptance = continuation. Return inside = rejection = breakin.
Why chosen — [SOURCE]: closes represent willingness to carry inventory across a period boundary; wicks represent rejected probes.
Advantages: removes subjectivity; trivially computable; no lookahead.
Limitations: inherently lagging by CPC_CONTINUATION_BARS; on a 15-min chart, 3 bars = 45 minutes of move already gone.
Parameters: all of §4.3.
5.6 Volume moving average — [SPEC]
Formula: SMA(volume, VOL_AVG_LOOKBACK).
Purpose: the source repeatedly requires "meaningful volume" and "declining volume" but supplies no baseline. This provides one.
Limitations: Indian session volume has a pronounced U-shape (heavy at open and close). A flat SMA over-flags midday bars as "thin." [SPEC] improvement: use a time-of-day-normalised volume baseline (§21).
5.7 Explicitly NOT used
EMA, SMA (on price), RSI, MACD, ADX, Supertrend, Bollinger Bands, VWAP, Open Interest as a signal. None appear in the source document. VWAP and OI are noted in §21 only as candidate future additions, clearly separated from current logic.


6. Entry Conditions
Three mutually exclusive entry paths exist. All three share the common gates in §6.4.
6.1 Path A — D-Phase Mean Reversion [SOURCE]
Direction: Short at VAH → buy PE. Long at VAL → buy CE.

#
Condition
Type
Source
A1
Current profile classified as D
Primary
[SOURCE]
A2
Price within VA_EDGE_TOLERANCE of VAH (short) or VAL (long)
Primary
[SPEC] quantification of "at the extreme"
A3
At least D_HOLD_BARS bar(s) close back inside the VA after touching the edge
Confirmation
[SOURCE] ("holds, confirmed by closing prices")
A4
No open position; MAX_TRADES_PER_DAY not hit; cooldown elapsed
Risk
[SPEC]
A5
Daily HTF context per HTF_FILTER_MODE
Trend filter
[SOURCE] checklist
A6
Entry is not in the middle of the range
Structure
[SOURCE] — explicit prohibition


Target: POC (default) or opposite VA edge. Stop: beyond the VA edge by STOP_BUFFER_PTS.

⚠️ Options-specific warning [SPEC]: this is the highest-frequency path and the worst fit for long options. A VAH→POC move on Nifty may be only 40–80 index points; on an ATM weekly option that is a modest premium gain, easily erased by theta and IV contraction if the reversion takes more than a few hours. Test this path separately and consider (a) restricting it to ITM strikes with higher delta, (b) requiring a minimum VA width so the target is worth taking, or (c) disabling it entirely for options and reserving it for futures. See §21.

[SPEC] guard: require (target − entry) ≥ MIN_TARGET_PTS (default 60) before taking a D-phase options trade.
6.2 Path B — Continuation [SOURCE]
Direction: P profile → long → buy CE. B profile → short → buy PE.

#
Condition
Type
Source
B1
Profile classified as P or B
Primary
[SOURCE]
B2
Impulse has moved price outside the previous Value Area
Primary
[SOURCE]
B3
CPC_CONTINUATION_BARS consecutive closes outside the VA boundary in the impulse direction
Trigger
[SOURCE] ("multiple consecutive candles closing OUTSIDE")
B4
Mean volume on those bars ≥ CPC_VOLUME_MULT × baseline
Volume filter
[SOURCE] ("volume is meaningful — not declining or thin")
B5
Zero closes back inside the VA during the sequence
Structure filter
[SOURCE] (explicitly required)
B6
Single-print run of ≥ MIN_SINGLE_PRINTS present
Confirmation
[SOURCE] ("single prints confirm aggressive institutional activity and increase the significance of the setup")
B7
Daily HTF context per HTF_FILTER_MODE
Trend filter
[SOURCE] checklist
B8
Risk gates pass
Risk
[SPEC]


Target: next major resistance (P) / support (B) — [SPEC] operationalised as the nearest higher-timeframe HVN or prior swing extreme beyond entry. Stop: back inside the VA by STOP_BUFFER_PTS — [SOURCE] "stop below/above the re-entry level."

Options note [SPEC]: this path buys CE after a bullish impulse, i.e. into elevated IV. Expect adverse vega. Prefer slightly ITM strikes (lower vega sensitivity relative to premium) and monthly expiry when DTE < 3.
6.3 Path C — Breakin [SOURCE]
Direction: failed P → short → buy PE. Failed B → long → buy CE.

#
Condition
Type
Source
C1
An impulse (P or B) moved price outside the VA
Primary
[SOURCE]
C2
CPC_BREAKIN_BARS consecutive closes back inside the VA
Trigger
[SOURCE]
C3
Volume on the failing candles declining — mean < CPC_BREAKIN_VOL_MULT × baseline
Volume filter
[SOURCE] ("volume on the failing candles is typically declining")
C4
Single-print origin identifiable (defines the target)
Structure
[SOURCE]
C5
Daily HTF context — strongest when the daily also shows rejection
Trend filter
[SOURCE]
C6
Risk gates pass
Risk
[SPEC]


Target — [SOURCE]: the START of the impulse move.

P Breakin → short, target the bottom of the P tail.
B Breakin → long, target the top of the B tail.

Stop — [SOURCE]: "above/below the failed breakout level" — i.e. beyond the impulse extreme, plus STOP_BUFFER_PTS.

This is typically the highest reward:risk path, because the target (impulse origin) is often far from the entry (VA re-entry point) while the stop (impulse extreme) is near. It is the best structural fit for long options.
6.4 Common gates (all paths) [SPEC]
Gate
Rule
Time filter
No entries before 09:30 IST (first 15-min bar excluded — opening auction distorts profile) or after 15:00 IST
Warmup
Profile must contain ≥ PROFILE_LOOKBACK_BARS valid bars
Classification
Structure must not be UNCLASSIFIED
Liquidity
Chosen option must satisfy MAX_SPREAD_PCT and MIN_OPTION_OI
Expiry
DTE ≥ MIN_DTE
Event blackout
No new entries on RBI policy / Union Budget / major-event days (EVENT_BLACKOUT_DATES) — [SPEC], gaps invalidate profile structure
Volatility sanity
Reject entry if India VIX > MAX_VIX_ENTRY (default 30) — [SPEC], premium too expensive and profile structure unreliable



7. Exit Conditions
7.1 Exit types
Exit
Trigger
Applies to
Source
Profit target
Index reaches the path-specific target (POC / next S-R / impulse origin)
All
[SOURCE]
Structural stop
Index closes beyond the invalidation level + STOP_BUFFER_PTS
All
[SOURCE]
Premium stop
Option premium falls PREMIUM_STOP_PCT from entry
All
[SPEC] — options-native backstop
Trailing stop
After continuation confirms, trail to successive S/R levels
Path B only
[SOURCE] ("Trail to next resistance/support")
Reverse signal
An opposing PBD signal fires while in position
All
[SPEC]
Structure invalidation
Profile reclassifies such that the thesis no longer holds (e.g. long CE on a P continuation, profile reverts to D)
All
[SPEC]
Time exit
MAX_HOLD_BARS elapsed
All
[SPEC] — theta protection
Expiry guard
DTE falls below MIN_DTE while holding
All
[SPEC]
Session exit
Flatten at SESSION_EXIT_TIME
Disabled (overnight holding selected)
[SPEC]
Risk exit
Daily loss limit / max drawdown / consecutive-loss halt breached
All
[SPEC]
Emergency exit
Data feed loss, VIX spike > EMERGENCY_VIX, circuit breaker
All
[SPEC]

7.2 Exit priority [SPEC]
The source document does not address simultaneous exit triggers. When multiple fire on the same bar, evaluate strictly in this order and act on the first match:

flowchart TD

    A[Bar close / tick] --> B{1. Emergency<br/>feed loss, circuit, VIX spike}

    B -->|Yes| Z[EXIT MARKET]

    B -->|No| C{2. Risk halt<br/>daily loss / DD / consec loss}

    C -->|Yes| Z

    C -->|No| D{3. Expiry guard<br/>DTE below MIN_DTE}

    D -->|Yes| Z

    D -->|No| E{4. Premium stop hit}

    E -->|Yes| Z

    E -->|No| F{5. Structural stop hit}

    F -->|Yes| Z

    F -->|No| G{6. Profit target hit}

    G -->|Yes| Y[EXIT LIMIT/MARKET]

    G -->|No| H{7. Reverse signal}

    H -->|Yes| Y

    H -->|No| I{8. Structure invalidation}

    I -->|Yes| Y

    I -->|No| J{9. Time exit MAX_HOLD_BARS}

    J -->|Yes| Y

    J -->|No| K{10. Trailing stop update}

    K --> L[Hold]

Rationale: capital-protection exits outrank profit-taking exits; premium stop outranks structural stop because it can trigger without the index reaching the structural level (the IV-crush scenario the source framework cannot see).
7.3 Stop-loss mapping to options [SPEC — critical]
The source defines stops in index points. The position is in premium. These do not map linearly.

structural_stop_premium ≈ entry_premium − (stop_distance_pts × delta_at_entry)

This estimate degrades as delta changes and ignores vega entirely. Therefore both stops run concurrently:

Structural stop — evaluated on the index close, honours the PBD thesis.
Premium stop — evaluated on option price, catches IV/theta losses the index-based stop is blind to.

Whichever triggers first exits the position. This is a deliberate departure from the source framework and is required for options viability.


8. Position Sizing
8.1 What the source specifies
Nothing. The source document contains no position sizing guidance whatsoever — no fixed quantity, no percentage, no ATR sizing, no Kelly. This entire section is [SPEC].
8.2 Selected approach: risk-based, structure-anchored
1. risk_capital      = account_equity × RISK_PER_TRADE_PCT

2. stop_distance_pts = |entry_index − structural_stop_index| + STOP_BUFFER_PTS

3. premium_at_risk   = min(

                         stop_distance_pts × delta_at_entry,

                         entry_premium × PREMIUM_STOP_PCT

                       )

4. contracts         = floor(risk_capital / (premium_at_risk × LOT_SIZE))

5. contracts        *= HTF multiplier (HTF_AGREE_MULT / HTF_CONFLICT_MULT)

6. cap: total_premium_outlay ≤ account_equity × MAX_PREMIUM_ALLOC_PCT (default 0.10)

7. if contracts < 1 → SKIP TRADE (do not round up)

Why this shape:

Risk-based, not fixed-lot — a wide-VA setup and a narrow-VA setup carry different risk per lot; fixed lots would make risk arbitrary.
Anchored to the structural stop — the PBD framework defines invalidation structurally, so sizing should follow it.
Uses min() at step 3 — takes the tighter of the two stops, so realised loss cannot exceed the intended risk regardless of which stop fires.
Premium outlay cap at step 6 — because long options can go to zero, total capital deployed must be bounded independently of the stop-based calculation. A 1% risk budget with a very tight stop could otherwise justify buying an enormous premium position.
Never round up (step 7) — a setup that cannot be sized within budget is a setup to skip.
8.3 Approaches deliberately NOT used
Approach
Why not
Fixed quantity
Ignores varying stop distance; makes risk non-constant
Fixed capital per trade
Same problem; also ignores option price level
Full Kelly
Requires a reliable edge estimate that does not exist pre-backtest; catastrophically aggressive with fat-tailed options returns
ATR-based
Reasonable alternative, but redundant — the profile already supplies a structural stop, which is more information-rich than ATR


[SPEC] If a backtest later shows structural stops are unstable, fractional-Kelly (≤ 0.25×) or ATR sizing may be revisited. Not before.


9. Risk Management
The source document contains zero risk-management content beyond stop placement and a general disclaimer. All of §9 is [SPEC].
9.1 Limits
Control
Default
Behaviour on breach
Max concurrent positions
1
Reject new entries
Max trades per day
3
Reject new entries for the session
Daily loss limit
3% of equity
Flatten and halt for the session
Max drawdown halt
15% peak-to-trough
Flatten and halt strategy; requires manual re-enable
Consecutive losses
4
Pause for CONSEC_LOSS_PAUSE_DAYS (default 1); log for review
Max premium allocation
10% of equity
Cap size at entry
Cooldown after exit
4 bars
Reject re-entry

9.2 Exposure
Because every position is a Nifty option, positions are near-perfectly correlated. MAX_CONCURRENT_POSITIONS > 1 does not diversify — it concentrates. If raised above 1, positions must be netted at the delta level, not counted as independent.

[SPEC] rule: total_portfolio_delta must remain within ±MAX_NET_DELTA (default: delta equivalent of 2 lots).
9.3 Cost assumptions for backtest [SPEC]
The backtest is meaningless without realistic costs. Indian options costs are substantial relative to the small targets in Path A.

Cost component
Modelled as
Note
Brokerage
₹20 per order or 0.03%, whichever lower
Typical discount-broker rate — verify current
STT
On premium, sell side; higher on exercised ITM options
Must verify current rate — this is the single largest cost asymmetry in Indian options and materially affects expiry-day P&L
Exchange txn charges
% of premium turnover
Verify current NSE rate
GST
18% on (brokerage + txn charges)
—
SEBI turnover fee + stamp duty
Small, but include
—
Slippage
SLIPPAGE_TICKS = 2 ticks entry + 2 exit, or half the bid-ask spread, whichever larger
Options slippage is spread-driven, not tick-driven
Spread
Modelled explicitly via MAX_SPREAD_PCT gate
Do not assume mid-price fills


⚠️ All rates above must be verified against current NSE/SEBI schedules at implementation time. They change. Hard-coding stale rates produces optimistic backtests.
9.4 Margin
Long options require full premium paid upfront, no margin, no MTM margin calls. This is a meaningful advantage of the options-buying choice over futures or option writing. Capital requirement = total premium outlay.
9.5 Gap and overnight risk [SPEC — elevated, because overnight holding is enabled]
Overnight holding was selected, which introduces the framework's largest unaddressed risk:

Risk
Impact
Mitigation
Gap through stop
Structural stop is a close-based rule; a gap opens beyond it with no fill at the stop price
Size assuming stop can be exceeded; consider GAP_RISK_MULT reducing size for overnight holds
Overnight theta
One full day of decay charged at every session boundary; weekends charge ~2–3 days
Prefer monthly expiry for overnight holds; enforce MIN_DTE
Weekend/holiday decay
Worst case Friday→Monday
[SPEC] NO_WEEKEND_HOLD flag (default true for weekly options)
Overnight news / global cues
SGX/GIFT Nifty, US close, geopolitical events move Nifty independently of profile structure
Event blackout; reduced overnight size
Profile invalidation
A large gap makes the prior session's VA structurally irrelevant
[SPEC] on gap > GAP_INVALIDATE_PTS (default 100), exit at open and rebuild the profile


This is the highest-risk configuration choice made. The PBD framework contains no overnight logic at all. If backtests show gap losses dominate, switching to intraday-only is the obvious first remedy.


10. Execution Logic
10.1 Signal evaluation
Aspect
Rule
Source
Evaluation frequency
Once per completed 15-minute bar
[SPEC], mandated by the closes-only doctrine [SOURCE]
Candle close vs intrabar
Strictly on close. No intrabar entries.
[SOURCE] — "Only CLOSING prices matter"; wicks are explicitly irrelevant
Execution timing
Entry at the open of the bar following the signal bar
[SPEC] — prevents lookahead bias in backtest
Daily profile update
At session close; daily VA is fixed for the next session
[SPEC]


Lookahead discipline: a signal computed from bar t's close may only be filled at bar t+1's open. Filling at bar t's close is a subtle but severe backtest bias. The backtest engine must enforce this structurally, not by convention.
10.2 Order types [SPEC]
Purpose
Order type
Reason
Entry
Limit at mid + ENTRY_SLIP_TICKS, converting to market after ENTRY_TIMEOUT_BARS (default 1)
Options spreads make pure market orders expensive
Profit target
Limit at computed premium
—
Structural stop
Monitored in software, fired as market order on bar close
A resting stop order on the option cannot express an index-level condition
Premium stop
Stop-loss-market on the option, resting at the broker
Survives strategy-process failure — a deliberate redundancy
Emergency
Market
Speed over price

10.3 State and duplicate prevention [SPEC]
Mechanism
Rule
Idempotency
Every signal carries signal_id = hash(timestamp, structure, path, direction). Duplicate IDs are dropped.
One-shot per setup
A given P/B impulse may generate at most one trade — either continuation or breakin, never both, never twice. The impulse is marked consumed.
Cooldown
No new entry within COOLDOWN_BARS of any exit.
Re-entry
Permitted only after a new structure classification, not a re-trigger of the same one.
Position reconciliation
Before every entry, verify internal state against broker positions. On mismatch, halt and alert. (Live only; N/A in backtest.)
Persistence
State machine serialised after every transition so a restart resumes correctly rather than re-entering.

10.4 Order cancellation [SPEC]
Unfilled entry limit orders cancel after ENTRY_TIMEOUT_BARS; the signal is then abandoned, not chased.
On exit, all resting orders for that position are cancelled before the exit order is sent (avoids orphaned stops).
At session end, all unfilled orders are cancelled (NSE cancels day orders anyway; explicit cancellation keeps internal state clean).


11. Trade Lifecycle
11.1 Worked example — Breakin trade (Path C)
sequenceDiagram

    participant M as Market

    participant E as Strategy Engine

    participant R as Risk Manager

    participant B as Broker/Backtest

    M->>E: Session opens 09:15, bars stream

    E->>E: Build 15-min volume + TPO profile

    E->>E: Classify: D phase, VAH=24,150 VAL=24,010 POC=24,080

    M->>E: 11:00 bar - sharp move to 24,290

    E->>E: Reclassify: P profile, single prints 24,160-24,240

    E->>E: State: IMPULSE_DETECTED. Lock reference VA. NO TRADE.

    M->>E: 11:15, 11:30 closes at 24,270 / 24,265 (outside VAH)

    E->>E: CPC outside_count = 2. Volume 0.7x avg - weak.

    M->>E: 11:45 close 24,120 (INSIDE VA)

    E->>E: outside_count reset to 0, inside_count = 1

    M->>E: 12:00 close 24,095 (INSIDE VA)

    E->>E: inside_count = 2 = CPC_BREAKIN_BARS. Volume 0.6x avg - declining.

    E->>E: BREAKIN CONFIRMED. Failed P -> SHORT -> buy PE.

    E->>E: Target = start of impulse = 24,010 (bottom of P tail / VAL)

    E->>E: Stop = above impulse high 24,290 + 15 = 24,305

    E->>R: Validate: 1st trade today, no position, DTE=4, VIX=14

    R->>R: risk = 1% of 10,00,000 = Rs 10,000

    R->>R: stop_dist = 24,120-24,305 = 185 pts, delta = 0.5

    R->>R: premium_at_risk = min(92.5, 0.35 x entry_prem)

    R-->>E: APPROVED: 1 lot 24,100 PE

    E->>B: 12:15 bar open - LIMIT BUY 1 lot NIFTY 24100 PE

    B-->>E: FILLED at 118.50

    E->>B: Place resting premium stop at 77.00

    Note over E,M: MONITORING - re-evaluate every bar close

    M->>E: 14:30 index touches 24,015

    E->>E: Target reached

    E->>B: LIMIT SELL 1 lot

    B-->>E: FILLED at 172.00

    E->>E: Gross P&L = (172.00 - 118.50) x LOT_SIZE

    E->>E: Net after costs, log trade record
11.2 Lifecycle stages
Stage
Description
Duration
1. Warmup
Accumulate PROFILE_LOOKBACK_BARS; no signals
Start of data / session
2. Scanning
Classify structure each bar close
Continuous
3. Setup detected
P/B impulse or D-edge touch identified
Instant
4. Awaiting confirmation
CPC counting, or D-phase hold confirmation
1–CPC_MAX_BARS bars
5. Signal fired
Path + direction determined
Instant
6. Risk validation
All §9 gates checked
Instant
7. Contract selection
Strike, expiry, liquidity checks
Instant
8. Sizing
§8 calculation
Instant
9. Order placement
Limit → market fallback
≤ ENTRY_TIMEOUT_BARS
10. Position open
Stops placed, position registered
Instant
11. Monitoring
Exit ladder (§7.2) evaluated each bar
Hours to days
12. Exit triggered
First matching exit condition
Instant
13. Position closed
Fill confirmed, resting orders cancelled
Instant
14. Trade recorded
Full record persisted (§11.3)
Instant
15. Cooldown
Re-entry blocked
COOLDOWN_BARS

11.3 Trade record schema [SPEC]
Every trade must persist enough to reconstruct the decision:

trade_id, signal_id, path (A/B/C), structure (P/B/D),

entry_bar_ts, entry_index_price, entry_premium, entry_iv, entry_delta,

strike, option_type, expiry, dte_at_entry, lots,

profile_snapshot: {vah, val, poc, profile_high, profile_low,

                   single_print_range, va_width, bin_size},

cpc_state: {outside_count, inside_count, volume_ratio, bars_to_verdict},

htf_context: {daily_structure, daily_vah, daily_val, agreement_flag},

target_index, stop_index, stop_premium, size_calc_inputs,

exit_bar_ts, exit_index_price, exit_premium, exit_iv, exit_reason,

gross_pnl, costs_breakdown, net_pnl, mae_pts, mfe_pts, bars_held,

equity_after, notes

mae_pts / mfe_pts (maximum adverse/favourable excursion) are essential for later stop and target tuning.


12. Strategy State Machine
stateDiagram-v2

    [*] --> INIT

    INIT --> WARMUP: engine started

    WARMUP --> SCANNING: enough bars for profile

    WARMUP --> ERROR: data invalid

    SCANNING --> D_EDGE_TOUCH: D profile AND price at VA edge

    SCANNING --> IMPULSE_DETECTED: P or B classified

    SCANNING --> SCANNING: UNCLASSIFIED or mid-range

    SCANNING --> HALTED: risk limit breached

    D_EDGE_TOUCH --> SIGNAL_READY: hold confirmed by close

    D_EDGE_TOUCH --> SCANNING: edge broken, no hold

    IMPULSE_DETECTED --> CPC_COUNTING: reference VA locked

    CPC_COUNTING --> CPC_COUNTING: counting, no verdict

    CPC_COUNTING --> SIGNAL_READY: continuation OR breakin confirmed

    CPC_COUNTING --> SCANNING: CPC_MAX_BARS expired

    SIGNAL_READY --> RISK_CHECK

    RISK_CHECK --> CONTRACT_SELECT: approved

    RISK_CHECK --> REJECTED: limit hit / sizing < 1 lot

    CONTRACT_SELECT --> ORDER_PENDING: liquid contract found

    CONTRACT_SELECT --> REJECTED: no liquid contract

    ORDER_PENDING --> POSITION_OPEN: filled

    ORDER_PENDING --> PARTIAL_FILL: partially filled

    ORDER_PENDING --> CANCELLED: timeout, unfilled

    PARTIAL_FILL --> POSITION_OPEN: treat filled qty as position

    PARTIAL_FILL --> CANCELLED: cancel remainder

    POSITION_OPEN --> MANAGING

    MANAGING --> MANAGING: no exit condition

    MANAGING --> EXIT_PENDING: exit condition met

    MANAGING --> EMERGENCY_EXIT: feed loss / circuit / VIX spike

    EXIT_PENDING --> COMPLETED: exit filled

    EMERGENCY_EXIT --> COMPLETED: flattened

    EXIT_PENDING --> ERROR: exit failed

    COMPLETED --> COOLDOWN

    COOLDOWN --> SCANNING: cooldown elapsed

    COOLDOWN --> HALTED: daily/DD limit now breached

    REJECTED --> SCANNING

    CANCELLED --> SCANNING

    HALTED --> SCANNING: next session / manual reset

    ERROR --> RECOVERY

    RECOVERY --> SCANNING: state reconciled, flat

    RECOVERY --> HALTED: reconciliation failed
12.1 State descriptions
State
Meaning
Exit condition
INIT
Loading config, connecting data
Config valid
WARMUP
Accumulating bars; profile not yet valid
≥ PROFILE_LOOKBACK_BARS
SCANNING
Idle, classifying each bar close
Setup appears
D_EDGE_TOUCH
Price at VA extreme in a D phase, awaiting hold confirmation
Hold confirmed / edge broken
IMPULSE_DETECTED
P or B seen. [SOURCE]: "Do nothing yet." Reference VA locked.
CPC begins
CPC_COUNTING
Counting closes for continuation vs breakin verdict
Verdict or expiry
SIGNAL_READY
Direction and path determined
Risk check
RISK_CHECK
Applying §9 gates
Approve / reject
CONTRACT_SELECT
Choosing strike + expiry, liquidity validation
Contract found / none
ORDER_PENDING
Entry order live
Fill / timeout
PARTIAL_FILL
Partial fill received
Accept or cancel remainder
POSITION_OPEN
Position established, stops placed
→ MANAGING
MANAGING
Evaluating exit ladder each bar
Exit triggers
EXIT_PENDING
Exit order live
Fill
EMERGENCY_EXIT
Abnormal condition, flattening at market
Flat
COMPLETED
Trade closed and logged
→ COOLDOWN
COOLDOWN
Re-entry blocked
Bars elapsed
REJECTED
Signal declined by risk or contract selection
→ SCANNING
CANCELLED
Entry never filled
→ SCANNING
HALTED
Trading suspended by a risk limit
Session reset / manual
ERROR
Unexpected failure
→ RECOVERY
RECOVERY
Reconciling internal state vs broker
Flat and consistent

12.2 Invariants [SPEC]
These must hold at all times and should be asserted in code:

At most MAX_CONCURRENT_POSITIONS positions exist in any state.
POSITION_OPEN and MANAGING always have a non-null stop.
No transition into ORDER_PENDING without passing RISK_CHECK.
A consumed impulse can never re-enter CPC_COUNTING.
HALTED cannot transition directly to ORDER_PENDING.
State is persisted after every transition.


13. Data Requirements
13.1 Required series
Data
Timeframe
Purpose
Notes
Nifty 50 index OHLC
15-min
Signal generation, structure classification
Index has no volume
Nifty 50 index OHLC
Daily
Higher-timeframe context profile
—
Nifty futures OHLCV
15-min
Volume source for the volume profile
Front-month; rollover handling required
Option chain — OHLC per strike
15-min
Entry/exit pricing, backtest fills
The hardest dataset to source cleanly
Option bid/ask or spread proxy
15-min
Slippage and liquidity gating
If unavailable, model spread as a function of moneyness and DTE
Open Interest per strike
15-min or EOD
MIN_OPTION_OI liquidity gate
Not used as a signal
India VIX
15-min or daily
Volatility gate, IV context
—
NSE trading calendar
—
Holidays, expiry dates, session times
Must be authoritative, not inferred

13.2 Timeframe and lookback
Requirement
Value
Primary bar
15-minute
Context bar
Daily
Warmup
PROFILE_LOOKBACK_BARS (26) bars minimum; [SPEC] recommend 2 sessions before first signal
Backtest history
Minimum 3 years of 15-min data; [SPEC] — must span at least one high-volatility regime and one low-volatility regime to be meaningful
Option chain history
Same period, all strikes within ±10% of spot, all expiries

13.3 Session and calendar
Item
Value
Verification status
Equity/F&O session
09:15 – 15:30 IST
Stable
Pre-open
09:00 – 09:15 IST
Excluded from profile
First tradeable bar
09:30 IST ([SPEC] — first bar excluded)
—
Last entry
15:00 IST [SPEC]
—
Timezone
Asia/Kolkata (IST, UTC+5:30) — all timestamps
Must be explicit; never rely on system locale


⚠️ MUST VERIFY BEFORE IMPLEMENTATION — contract specifications change.

Item
Current understanding
Action
Nifty lot size
Reported as 65, effective January 2026 (revised from 75)
Verify against the current NSE circular. Lot size directly scales every P&L figure — a wrong value invalidates the entire backtest.
Weekly expiry day
Reported as Tuesday since 1 Sep 2025 (previously Thursday), following SEBI's direction to spread expiries across the week
Verify. Sources conflict; some still list Thursday. This determines DTE calculation and theta modelling.
Monthly expiry
Last Tuesday of the month
Verify
Weekly expiry availability
Nifty 50 is NSE's only weekly index option; Bank Nifty / FinNifty / MidcpNifty are monthly-only
Verify
Strike interval
50 points near ATM
Verify
Holiday rule
If expiry day is a holiday, expiry moves to the previous trading day
Verify
STT, exchange charges, stamp duty
See §9.3
Verify all current rates


Treat all of the above as configuration, not constants. Hard-coding them guarantees silent breakage when the exchange changes specifications again.
13.4 Symbol format
Index: NIFTY 50 / NIFTY (vendor-dependent)
Futures: NIFTY<YY><MMM>FUT
Options: NIFTY<DDMMMYY><STRIKE><CE|PE> — [SPEC] exact format is vendor-specific; abstract behind a symbol-builder function rather than string-formatting inline.
13.5 Corporate actions
Nifty 50 is a capitalisation-weighted index; it is not adjusted for constituent corporate actions in a way that creates price discontinuities in the index series itself (the index divisor absorbs them). No corporate-action adjustment is required for the index series.

However, index reconstitution (semi-annual constituent changes) can produce unusual volume and single prints around the rebalance date. [SPEC]: flag reconstitution dates in the calendar and treat them as event-blackout days.
13.6 Missing data handling [SPEC]
Situation
Handling
Missing bar mid-session
Do not forward-fill into the profile — a synthetic bar creates fake TPO and fake volume. Mark the profile degraded; suppress new entries until the next clean profile window.
Missing volume, price present
Volume profile invalid for that bar. If > MAX_MISSING_VOL_PCT (10%) of window bars, suppress signals.
Zero-volume bar
Legitimate in thin periods. Include in TPO, exclude from volume profile. Do not treat as missing.
Missing option quote
Cannot price the trade. Reject entry. If in position, hold and re-check next bar; escalate to emergency exit if missing for > QUOTE_GAP_BARS (default 4).
Duplicate timestamps
Deduplicate keeping last; log.
Out-of-order bars
Reject and halt — indicates a feed problem.



14. Dependencies
No code exists, so no dependency list can be observed. The following is the [SPEC] minimum viable stack for the backtest-only scope selected.
14.1 Python libraries
Library
Purpose
Why needed
python >= 3.11
Runtime
Pattern matching and typing improvements aid state-machine code
pandas
Time-series handling, resampling, joins
Core data manipulation
numpy
Profile histogram arithmetic, vectorised VA computation
Performance
pydantic
Config schema validation
Prevents the entire class of "bad parameter silently accepted" bugs
pyyaml
Config file parsing
Human-editable parameters
python-dateutil / pytz (or zoneinfo)
IST timezone, expiry-date arithmetic
Timezone bugs are a leading cause of Indian-market backtest errors
pandas_market_calendars or a custom NSE calendar
Trading days, holidays
NSE holidays are irregular; do not derive them from weekday logic
scipy
Local-minima detection for LVN identification, smoothing kernel for POC
Optional but convenient
matplotlib / plotly
Profile visualisation, equity curves
Essential — profile logic must be visually verified, not trusted blind
pytest + hypothesis
Unit and property-based tests
See §21
structlog or stdlib logging
Structured trade and decision logging
—

14.2 Data and storage
Component
Purpose
Historical data vendor
15-min index, futures, and option chain history. Option chain history is the binding constraint — index data is easy, clean historical option data is not.
Local store (Parquet or DuckDB)
Fast repeated backtest reads. Avoid CSV at this data volume.
SQLite / Postgres
Trade records, run metadata, parameter-sweep results

14.3 Not yet required (deferred — backtest-only scope)
Broker SDK, WebSocket tick handler, order-management system, live monitoring/alerting, secrets management, deployment infrastructure. All are future work (§21) and none should be stubbed prematurely — but the architecture should isolate them behind interfaces (§18) so they can be added without rewriting the signal engine.
14.4 Configuration and environment
Item
Purpose
config/strategy.yaml
All §4 parameters
config/costs.yaml
Brokerage, STT, GST, exchange rates (change frequently — keep separate)
config/contract_specs.yaml
Lot size, strike step, expiry rules (see §13.3 warning)
config/calendar.yaml
Holidays, event blackouts, reconstitution dates
.env
Data vendor API key, DB connection string


Separating cost and contract specs from strategy parameters is deliberate: the former change by exchange decree, the latter change by research decision. Mixing them causes stale-constant bugs.


15. Performance Expectations
15.1 What can be stated
Almost nothing quantitative. The source document contains no backtest results, no win rates, no expectancy figures, no drawdown data, and no trade statistics. It repeatedly uses the phrase "high-probability setup" without supplying a probability.

[NOT INFERABLE] — win rate, profit factor, expectancy, Sharpe, maximum drawdown, CAGR, average win/loss. These require backtesting. Any number quoted here would be fabrication.
15.2 Structural expectations (reasoning, not results)
The following follow logically from the strategy's construction and can guide what to look for in a backtest — they are hypotheses to test, not predictions.

Path
Expected shape
Reasoning
A — D-phase reversion
Highest frequency, high win rate, small wins, occasional large loss when balance breaks
Fading range extremes; the tail risk is a genuine breakout
B — Continuation
Lowest frequency, low-to-moderate win rate, largest wins
Momentum payoff profile; CPC_CONTINUATION_BARS lag means entering late
C — Breakin
Moderate frequency, moderate win rate, best R:R
Stop near (impulse extreme), target far (impulse origin)

15.3 Trade frequency estimate [SPEC — arithmetic, not measurement]
If [SOURCE]'s 70/30 split holds and the filters in §6.4 apply:

~26 bars per session on 15-min
D-edge touches: several per session, but D_HOLD_BARS confirmation plus MIN_TARGET_PTS will reject most
P/B impulses: perhaps 2–5 per week that classify cleanly
After HTF filter, liquidity gates, and MAX_TRADES_PER_DAY: plausibly 3–8 trades per week

This is an order-of-magnitude sanity estimate for capacity planning only. It is not a forecast. If your backtest produces 50 trades a week, your filters are too loose; if it produces 2 a month, they are too tight.
15.4 Holding period [SPEC]
Bounded by MAX_HOLD_BARS (26 bars ≈ 1 session) and MIN_DTE. Expect: Path A hours, Path C hours to 1 day, Path B up to several days.
15.5 Regime suitability
Regime
Path A
Path B
Path C
Rangebound, moderate vol
Best
Poor
Moderate
Clean trend
Poor (fading a trend)
Best
Poor
Choppy / false breakouts
Moderate
Worst
Best
Very low vol
Poor (theta)
Poor (no impulses)
Poor
Gap-driven / event
Avoid all paths
Avoid
Avoid

15.6 The benchmark question
An options-buying strategy must clear a high bar: costs, spread, and theta all work against it continuously. [SPEC] minimum acceptance criteria before considering live deployment:

Positive net expectancy after the full cost model in §9.3 — not gross.
Edge survives a ±30% perturbation of every parameter in §4 (§20).
Edge is present in out-of-sample data, not just the tuning period.
Performance is not concentrated in a handful of outlier trades (check the top-5-trades-removed equity curve).
Each path (A/B/C) is profitable independently — a blended positive result masking one losing path means the losing path should be removed, not carried.


16. Failure Scenarios
The source document is a methodology paper and addresses no failure modes. Everything below is [SPEC]: the required handling for an implementation.

#
Failure
Impact
Required handling
Priority
1
Missing bar / data gap
Profile silently corrupted; VA computed from partial data; false levels
Detect gaps against the expected bar grid. Mark profile degraded. Suppress entries. Never forward-fill into a profile.
Critical
2
Missing volume data
Volume profile invalid → POC/VA wrong → every downstream decision wrong
Fall back to TPO-only profile with a flag, or suppress. Never treat missing volume as zero volume.
Critical
3
Option chain unavailable
Cannot price entry/exit
Reject entry. If in position, hold and retry; escalate to emergency exit after QUOTE_GAP_BARS.
Critical
4
NaN in profile computation
Silent propagation into VAH/VAL
Assert non-NaN at every profile output. Fail loudly, do not coerce.
Critical
5
Division by zero — R = profile_high − profile_low = 0 (flat bar range), or zero total volume
poc_pos undefined → classification crash or garbage
Guard: if R < MIN_PROFILE_RANGE or total_volume == 0, return UNCLASSIFIED.
High
6
POC instability
Two near-equal peaks make POC oscillate bar-to-bar; D-target flips
Smooth V(p) with a 3-bin kernel before argmax; require POC to move ≥ POC_HYSTERESIS bins to update.
High
7
Overnight gap through stop
Realised loss far exceeds intended risk
Cannot be prevented with long options — but is bounded by premium paid. Size for it. Consider GAP_RISK_MULT.
High
8
Gap invalidates profile
Prior VA structurally meaningless; strategy trades stale levels
On gap > GAP_INVALIDATE_PTS, discard the profile, exit open positions at open, rebuild.
High
9
Futures rollover discontinuity
Volume and price jump at rollover; profile corrupted
Use a properly continuous back-adjusted series, or rebuild the profile at rollover. Never splice raw contracts.
High
10
Expiry-day gamma/theta cliff
Position value collapses non-linearly
MIN_DTE gate; expiry guard exit in §7.2.
High
11
IV crush after event
Correct directional call still loses money
Premium stop (§7.3); VIX entry gate; event blackout.
High
12
Illiquid strike selected
Severe slippage; may be unable to exit
MAX_SPREAD_PCT + MIN_OPTION_OI gates at entry.
High
13
Duplicate trade
Double exposure, double risk
signal_id idempotency; one-shot-per-impulse; pre-entry position reconciliation.
High
14
Lookahead bias in backtest
Fictitious profits; strategy fails live
Structurally enforce t+1 open fills. Add a regression test that deliberately corrupts future bars and asserts results are unchanged.
Critical (backtest)
15
Timezone / DST error
Bars misaligned; expiry computed wrong
All timestamps tz-aware Asia/Kolkata. India observes no DST, but the data vendor may deliver UTC — never assume.
High
16
Stale contract specs (lot size, expiry day)
Every P&L figure wrong by a constant factor
Load from config; assert against a known-good reference at startup; version the spec file.
Critical
17
Circuit breaker / trading halt
No exit possible
Emergency-exit state; accept that exit may be impossible until resumption. Long options bound the loss to premium.
Medium
18
Config error (e.g. VALUE_AREA_PCT = 7.0)
Nonsense levels, no error raised
Pydantic schema with explicit ranges per §4. Reject at load.
High
19
State corruption after crash
Restart re-enters an existing position
Persist state after every transition; reconcile against broker/positions on startup; RECOVERY state.
High (live)
20
API failure / network loss
Orders unsent or unconfirmed
Deferred — live-trading concern. Design the broker interface with idempotent order IDs and retries from day one so this is addressable later.
Deferred



17. Edge Cases
Edge case
Behaviour required
Source
First bar of session (09:15–09:30)
Excluded from profile and from entry eligibility. Opening auction volume distorts the volume profile and creates false single prints.
[SPEC]
Last bar of session
No new entries after 15:00. Overnight holding permitted, so no forced flatten — but reassess gap risk.
[SPEC]
Warmup period
No signals until PROFILE_LOOKBACK_BARS clean bars available. First 2 sessions of any dataset produce no trades.
[SPEC]
Overnight gap creating false single prints
A gap produces price levels with zero TPO — these look identical to aggressive single prints but mean the opposite (no trading occurred, versus trading occurred fast). Must be excluded from single-print detection.
[SPEC] — a genuine blind spot in the source framework
Market holiday
Skip; do not treat as a zero-volume session; do not decay DTE incorrectly. Use the authoritative NSE calendar.
[SPEC]
Muhurat / special sessions
Excluded entirely — abnormal volume, ~1 hour session.
[SPEC]
Expiry day
MIN_DTE normally prevents entry. If holding into expiry day, expiry guard exits.
[SPEC]
Expiry day is a holiday
Expiry shifts to the previous trading day — DTE calculation must use the calendar, never expiry_date − today naively.
[SPEC]
Flat profile (profile_high == profile_low)
Division by zero in poc_pos. Return UNCLASSIFIED.
[SPEC]
VA spans the entire range (VA_width / R ≈ 1.0)
Degenerate D profile with no meaningful edges. Reject — no tradeable structure.
[SPEC]
VA is a single bin
Extremely concentrated volume; VAH ≈ VAL. Reject as untradeable.
[SPEC]
Zero-volume bar
Legitimate. Include in TPO, exclude from volume profile. Distinct from missing data.
[SPEC]
Price exactly at VAH or VAL
Define boundary inclusion explicitly: VA is inclusive of VAH and VAL. A close at VAH is inside the VA, not outside. This single ambiguity flips CPC verdicts.
[SPEC]
Impulse both up and down within one profile window
Neither P nor B is clean. UNCLASSIFIED.
[SPEC]
CPC never resolves
CPC_MAX_BARS expiry.
[SPEC]
New impulse while CPC counting on a prior impulse
Abandon the old setup, mark consumed, restart with the new reference VA.
[SPEC]
Opposing signal while in position
Reverse-signal exit (§7.2 priority 7). Exit only — do not reverse into a new position on the same bar. Wait for cooldown.
[SPEC]
Partial fill
Treat the filled quantity as the position; cancel the remainder; recompute stops for actual size. Do not chase.
[SPEC]
Sizing yields 0 lots
Skip the trade. Never round up to 1.
[SPEC]
Circuit breaker (±10%/15%/20%)
Trading halts; no exit possible. Loss bounded by premium. Post-resumption, treat the profile as invalid and rebuild.
[SPEC]
Very high VIX (> MAX_VIX_ENTRY)
No new entries. Premium expensive, profile structure unreliable.
[SPEC]
Index reconstitution date
Event blackout.
[SPEC]
Futures rollover day
Volume profile spans two contracts. Rebuild profile; suppress signals for that session.
[SPEC]



18. Code Architecture Review
No code exists to review. This section specifies the recommended architecture rather than reviewing an existing one. Marked entirely [SPEC].
18.1 Module structure
pbd_nifty/

├── config/

│   ├── schema.py            # Pydantic models, range validation for every §4 param

│   └── loader.py            # YAML → validated config objects

├── data/

│   ├── feed.py              # DataFeed interface (backtest + future live impls)

│   ├── calendar.py          # NSE trading calendar, expiry resolution, holidays

│   ├── validators.py        # Gap detection, NaN checks, ordering, dedup

│   └── contracts.py         # Symbol construction, lot size, strike ladder

├── profile/

│   ├── volume_profile.py    # V(p) histogram

│   ├── tpo_profile.py       # T(p) TPO/Market Profile

│   ├── levels.py            # POC, VA expansion algorithm, VAH/VAL, HVN/LVN

│   └── single_prints.py     # Single-print detection (with gap exclusion)

├── signals/

│   ├── classifier.py        # P / B / D / UNCLASSIFIED

│   ├── cpc.py               # Closing Price Count state machine

│   ├── d_phase.py           # Path A

│   ├── continuation.py      # Path B

│   ├── breakin.py           # Path C

│   └── htf_filter.py        # Daily-context agreement

├── options/

│   ├── selector.py          # Strike + expiry choice, liquidity gates

│   ├── pricing.py           # Greeks estimation, IV, premium↔index mapping

│   └── chain.py             # Option chain access and caching

├── risk/

│   ├── limits.py            # Daily loss, DD, consecutive loss, trade count

│   ├── sizing.py            # §8 algorithm

│   └── exposure.py          # Net delta tracking

├── execution/

│   ├── broker.py            # ABSTRACT BrokerAdapter interface

│   ├── backtest_broker.py   # Simulated fills, costs, slippage

│   └── orders.py            # Order construction, idempotency, cancellation

├── engine/

│   ├── state_machine.py     # §12 states and transitions

│   ├── runner.py            # Bar loop orchestration

│   └── persistence.py       # State serialisation and recovery

├── analytics/

│   ├── metrics.py           # Expectancy, DD, per-path attribution

│   ├── costs.py             # Full Indian cost model (§9.3)

│   └── plots.py             # Profile visualisation, equity curves

└── tests/
18.2 Design principles
Principle
Application
Why it matters here
Strategy/execution separation
signals/ knows nothing about options or brokers; it emits Signal(direction, target_index, stop_index, path)
Lets you test the PBD logic on futures first, where it is uncontaminated by options frictions — the single most valuable diagnostic available
Broker abstraction
BrokerAdapter ABC; backtest is one implementation
Live trading becomes an additive change, not a rewrite
Explicit state machine
engine/state_machine.py implements §12 with enforced transitions
Trading bugs are overwhelmingly state bugs. An implicit state machine spread across if-statements is how double-entries happen.
Pure profile functions
Profile computation is stateless: bars in, levels out
Makes profile logic trivially unit-testable and cacheable
Config as validated data
Pydantic, not dicts
Catches the "silently wrong parameter" class of bug at load time
Fail loudly
Assert invariants; never coerce NaN
A strategy that silently trades on corrupt levels is worse than one that stops
Composition over inheritance
Signal paths are independent modules behind a common protocol
Paths must be individually enableable and individually measurable (§15.6)

18.3 Data flow
flowchart LR

    A[DataFeed] --> B[Validators]

    B --> C[Profile builders]

    C --> D[Levels]

    D --> E[Classifier]

    E --> F[Signal paths A/B/C]

    F --> G[HTF filter]

    G --> H[Risk limits]

    H --> I[Sizing]

    I --> J[Option selector]

    J --> K[BrokerAdapter]

    K --> L[State machine]

    L --> M[Persistence + Analytics]

    L -.-> E
18.4 Coupling and cohesion targets
Low coupling between signals/ and options/ — the signal layer emits index-level decisions only.
High cohesion within profile/ — everything about profile construction lives together.
The state machine is the only stateful component; everything else should be pure or explicitly cached. This makes the system reasoning-tractable.
18.5 Maintainability risks to design against
Parameter sprawl — §4 already has ~40 parameters. Keep them in one validated schema; never introduce a magic number inline.
The classifier becoming a dumping ground — resist adding special cases to classifier.py. New conditions belong in filters.
Cost model drift — isolate in analytics/costs.py with dated rate tables.
Backtest/live divergence — the same signals/ code must run in both. Any if backtest: branch inside signal logic is a defect.


19. Assumptions
19.1 Assumptions inherited from the source methodology [SOURCE]
#
Assumption
Risk if false
1
Markets cycle between balance and impulse in a recognisable, repeating way
The entire framework has no basis
2
~70% of time is balance, ~30% trend
Path allocation and expectations are miscalibrated
3
Volume distribution reveals genuine "fair value," not just historical accident
Levels have no predictive content
4
Closing prices are meaningfully more informative than wicks/opens
The core trigger is arbitrary
5
Closing prices cluster at volume breakoff edges
Only affects the shortcut method — this spec does not rely on it
6
Single prints indicate institutional aggression
Impulse confirmation is noise
7
The framework is fractal across timeframes
Multi-timeframe filter adds nothing
8
LVNs produce fast moves; HVNs produce stalling
Target and stop placement lose their rationale


None of these are demonstrated in the source document. They are asserted, with reasoning but without evidence. They are testable — and testing assumption 8 in isolation (do LVN traversals actually show higher velocity?) is a cheap, high-value first experiment before building anything else.
19.2 Assumptions introduced by this specification [SPEC]
#
Assumption
Risk if false
9
Nifty futures volume is a valid proxy for index volume
Volume profile systematically distorted
10
15-min bars are granular enough for profile construction
Profiles too coarse to locate real edges
11
A 26-bar rolling window captures "the current profile"
Levels are stale or hypersensitive
12
Deterministic thresholds (§3.4) faithfully capture what a discretionary trader "sees"
The implemented strategy is not the strategy described
13
Structural stops map usefully to option premium via delta
Risk is mis-sized
14
Historical option data is accurate and reflects tradeable prices
Backtest fills are fiction
15
Slippage of 2 ticks / half-spread is realistic
Live results materially worse
16
Delta is stable enough over a trade to use entry delta for sizing
Sizing error grows with move size

19.3 Execution assumptions [SPEC]
Immediate fills at t+1 open in the backtest — optimistic; real limit orders may not fill.
No latency modelled — acceptable for 15-min bars, invalid for any lower timeframe.
Single account, single strategy — no cross-strategy margin or position interaction.
Constant transaction costs — actual brokerage tiers and STT rates change.
No partial-fill modelling in backtest — real options fills on larger size will be partial.
Full premium available as capital — no margin, correct for long options.
No dividend/carry effects — appropriate for index options.
19.4 The most dangerous assumption
#12. The source document describes a discretionary visual framework. A human looking at a chart integrates context this specification's thresholds cannot capture. The deterministic rules in §3.4 are a reasonable formalisation — they are not the formalisation, and a different developer would produce different rules from the same document.

Implication: if the backtest fails, the correct first conclusion is "my formalisation may be wrong," not "PBD Logic does not work." Conversely, if it succeeds, the credit may belong to the specific thresholds rather than to the framework. Both directions warrant humility.


20. Limitations
20.1 Framework limitations
Limitation
Detail
Discretionary origin
Built from visual pattern recognition; formalisation is inherently lossy (§19.4)
No empirical support in source
Zero backtests, statistics, or samples provided
Classification is the single point of failure
Every downstream decision depends on getting P/B/D right; the source gives no objective classification rule at all
Lagging trigger
3 confirming closes on 15-min = 45 minutes of the move already elapsed before entry
"High probability" is unquantified
The source uses the phrase repeatedly without a single number
Levels are self-referential
Many traders watch VAH/VAL/POC. This can be self-fulfilling (helpful) or crowded (harmful). Which dominates is untested.

20.2 Options-specific limitations [SPEC]
Limitation
Detail
The source ignores options entirely
Theta, vega, gamma, and IV appear nowhere in the methodology
Path A is structurally mismatched
Small mean-reversion targets vs continuous theta drag; the most frequent setup is the worst options fit
Buying into IV expansion
Continuation entries occur after an impulse, i.e. at elevated IV — systematically adverse vega
Non-linear stop mapping
Index-point stops do not translate cleanly to premium (§7.3)
Expiry cliff
Gamma and theta both explode near expiry; MIN_DTE is a blunt guard
Weekly options decay brutally
With overnight holding enabled, weekend decay is a recurring, structural cost

20.3 Overfitting risk
~40 parameters, none empirically grounded. This is a high-dimensional search space over a limited history — near-ideal conditions for curve-fitting.

[SPEC] required discipline:

Walk-forward analysis, not a single in-sample optimisation.
Parameter stability testing — the edge must survive ±30% perturbation of every parameter. A parameter with a narrow optimum is a fitted artefact, not an edge.
Out-of-sample holdout reserved and touched once.
Reduce the parameter count wherever possible — every parameter you can fix by reasoning rather than fitting is a parameter that cannot overfit.
Test paths independently — a blended positive result can hide a losing path.
20.4 Sensitivity ranking [SPEC]
Highest to lowest expected sensitivity — prioritise stability testing accordingly:

PROFILE_BIN_SIZE and PROFILE_LOOKBACK_BARS — determine every level
VA_WIDTH_MIN, POC_SKEW_HIGH/LOW — determine classification
CPC_CONTINUATION_BARS / CPC_BREAKIN_BARS — determine entry timing
STOP_BUFFER_PTS and PREMIUM_STOP_PCT — determine loss distribution
STRIKE_SELECTION and EXPIRY_PREF — determine the Greeks profile
Volume multipliers — moderate
Risk limits — affect the equity path, not the edge itself
20.5 Practical limitations
Limitation
Detail
Data dependency
Clean historical Nifty option chain data at 15-min granularity is expensive and often flawed. This is the most likely practical blocker.
Liquidity
Confined to near-ATM strikes of the nearest expiries; away from those, spreads make the strategy untradeable
Capacity
Fine at retail size; the MAX_SPREAD_PCT gate will bind well before institutional size
Single instrument
No diversification whatsoever — one index, one regime exposure
Computational cost
Profile rebuilding per bar over multi-year option-chain data is the bottleneck; cache aggressively
Regime dependency
Nifty's character shifts markedly across volatility regimes; a 3-year backtest may cover only one



21. Improvement Opportunities
Explicitly suggestions, not current design. Nothing here is in the source document or the spec above.
21.1 Strategy logic
Test the core assumption first. Before building the full engine, run a single experiment: do LVN traversals show measurably higher velocity than HVN traversals on Nifty? If not, the framework's foundation is absent and everything else is wasted effort.
Validate on futures before options. Run the PBD signal engine on Nifty futures where there is no theta/vega contamination. This cleanly separates "is the signal good?" from "do options ruin it?"
Volume-weighted single prints. Current detection is TPO-only. A level touched once with enormous volume is meaningfully different from one touched once with none.
Composite/anchored profiles. Add multi-day composite profiles anchored to significant swing points, not just rolling windows.
Naked POC tracking. Untested POCs from prior sessions act as magnets — a well-known Market Profile concept absent from the source.
Initial Balance. The first hour's range is a standard Market Profile construct with useful predictive content; the source omits it.
Open type classification. Open-drive vs open-auction days behave very differently; classifying the open would improve path selection.
Replace hard thresholds with a probabilistic classifier. §3.4's cliff-edge rules could become a confidence score, letting size scale with classification certainty rather than trading a marginal P profile at full size.
21.2 Risk management
Volatility-regime-adaptive parameters. Scale STOP_BUFFER_PTS and MIN_TARGET_PTS by ATR or VIX rather than fixing them in points.
Correlation-aware exposure if MAX_CONCURRENT_POSITIONS is ever raised — net delta, not position count.
Kill switch on live/backtest divergence — halt automatically if live win rate deviates beyond a confidence band.
Explicit event calendar integration — RBI policy, Budget, US Fed, monthly expiry — as first-class blackout data.
21.3 Position sizing
Fractional Kelly (≤ 0.25×) once a genuine expectancy estimate exists from walk-forward results — not before.
Path-specific risk budgets. Paths A/B/C have different payoff shapes; a single RISK_PER_TRADE_PCT is crude.
Volatility-scaled sizing — reduce size as VIX rises rather than gating binary at MAX_VIX_ENTRY.
21.4 Options handling
Spread structures for Path A. Debit spreads cap the theta bleed that makes small mean-reversion targets unviable for naked long options.
Delta-target strike selection — select by delta (e.g. 0.55–0.65) rather than by ATM/ITM label; more stable across volatility regimes.
IV percentile filter — avoid buying premium when IV rank is in the top quintile.
Roll logic for positions approaching MIN_DTE with the thesis still intact.
21.5 Performance and reliability
Vectorise profile construction; cache profiles keyed by (window_start, window_end, bin_size).
Incremental profile updates rather than full rebuilds per bar.
Circuit breaker on data quality — halt on any validator failure rather than degrading silently.
21.6 Testing [highest priority of this entire section]
Golden-dataset tests — hand-label 20–30 profiles as P/B/D and assert the classifier agrees. This is the only way to know whether the formalisation matches the intent (§19.4).
Property-based tests (Hypothesis) on profile construction: VA always contains POC; VAL ≤ POC ≤ VAH; VA volume ≥ 70% of total.
Lookahead regression test — corrupt all future bars and assert historical signals are unchanged. Catches the most damaging backtest bug class.
Cost model unit tests against known broker contract notes.
State machine exhaustive transition tests — every invalid transition must raise.
Deterministic replay — same input, same seed, same output, always.
21.7 Monitoring and logging
Log the decision, not just the trade — every bar should record classification, CPC state, and rejection reason. Rejected signals are as informative as taken ones.
Profile visualisation dashboard — profile logic must be inspected visually; bugs here are invisible in numbers.
Per-path attribution in all reporting.
MAE/MFE distribution analysis to tune stops and targets empirically rather than by assumption.
21.8 Configuration and maintainability
Version the config and store the config hash with every backtest run — otherwise results are irreproducible.
Dated contract-spec tables so historical backtests use the lot size and expiry rules that were actually in force at the time, not today's.
Parameter provenance comments — record why each default was chosen, so future tuning is informed rather than random.


22. Configuration Checklist
22.1 Before backtesting
Historical 15-min Nifty index OHLC acquired, validated for gaps
Historical 15-min Nifty futures OHLCV acquired (volume source)
Futures continuous-series construction / rollover handling implemented
Historical option chain data acquired — all relevant strikes and expiries, 15-min
Option bid/ask or a documented spread proxy available
India VIX series acquired
NSE trading calendar loaded from an authoritative source (holidays, expiry dates)
Lot size verified against the current NSE circular and recorded with effective dates (§13.3)
Expiry day verified (Tuesday vs Thursday — sources conflict; confirm before use)
Strike interval verified
All timestamps confirmed tz-aware Asia/Kolkata
config/strategy.yaml populated with all §4 parameters
config/costs.yaml populated with current brokerage, STT, exchange, GST, stamp duty rates
config/contract_specs.yaml created with dated entries
config/calendar.yaml with holidays, event blackouts, reconstitution dates
Pydantic schema validates every parameter range
Data validators (gap, NaN, ordering, duplicates) implemented and tested
Lookahead-bias regression test written and passing
Golden-dataset classifier tests written (20–30 hand-labelled profiles)
Profile visualisation working — levels visually verified against charts
In-sample / out-of-sample split defined and the holdout quarantined
22.2 Before parameter tuning
Walk-forward framework implemented
Per-path (A/B/C) attribution reporting in place
Parameter stability testing harness (±30% perturbation) ready
Full cost model verified against real contract notes
MAE/MFE captured in every trade record
Config hash recorded with each run for reproducibility
22.3 Before considering live deployment (all deferred — out of current scope)
All §15.6 acceptance criteria met on out-of-sample data
Broker account, API credentials, and secrets management configured
BrokerAdapter live implementation written and tested against a paper account
Order idempotency and reconciliation verified
State persistence and crash recovery tested by deliberately killing the process mid-trade
Kill switch and manual override accessible
Monitoring, alerting, and heartbeat in place
Forward-tested on paper for a minimum agreed period
Position limits configured at the broker level as a backstop, not only in code
Capital allocated is genuinely risk capital
Tax treatment of F&O income understood (business income; audit thresholds)


23. Glossary
Term
Definition
ATM / ITM / OTM
At / In / Out of The Money — the strike's relationship to spot. ATM ≈ spot; ITM has intrinsic value; OTM is pure time value.
B Profile
[SOURCE] Bearish impulse profile: sharp downward move (single-print tail at top) followed by a balance area at the bottom. Indicates aggressive selling.
Breakin
[SOURCE] A failed impulse: price moved outside the Value Area but closes returned inside. Traded counter to the impulse, targeting the impulse's origin.
Breakoff Edge
[SOURCE] The boundary where the volume profile transitions sharply from high to low volume — the border between fair and unfair price.
CE / PE
Call European / Put European — Indian market notation for index call and put options.
Closing Price Count (CPC)
[SOURCE] The strategy's core trigger: counting consecutive closes outside vs inside the Value Area to determine continuation or breakin.
Continuation
[SOURCE] Confirmed impulse: closes hold outside the VA with meaningful volume. Traded in the impulse direction.
D Profile
[SOURCE] Balance profile: price rotates within a well-defined range containing ~70% of volume/TPO. The default market state (~70% of time).
Delta
Rate of change of option premium per unit change in the underlying. Used here to map index-point stops to premium.
DTE
Days To Expiry.
Drawdown
Peak-to-trough decline in equity, usually expressed as a percentage of the peak.
Expectancy
Average P&L per trade: (win_rate × avg_win) − (loss_rate × avg_loss).
Gamma
Rate of change of delta. Explodes near expiry for ATM options — the reason MIN_DTE exists.
HVN
[SOURCE] High Volume Node — a price zone with high accumulated volume. "Fair" price; institutions can fill size; price tends to stall.
Implied Volatility (IV)
Market-implied expectation of future volatility, embedded in option prices. Rising IV inflates premium; falling IV ("IV crush") deflates it.
Initial Balance
The first hour's range in Market Profile theory. Not used in this spec; noted in §21.
LVN
[SOURCE] Low Volume Node — a price zone with minimal historical volume. "Unfair" price; price passes through quickly, creating fast moves.
Lookahead bias
A backtest error where information unavailable at decision time influences the decision. Produces fictitious profits.
Lot size
The fixed number of index units per Nifty options contract. Must be verified against current NSE specifications.
MAE / MFE
Maximum Adverse / Favourable Excursion — the worst and best unrealised P&L reached during a trade. Used to tune stops and targets.
Market Profile
[SOURCE] A time-based distribution showing how long price stayed at each level, built from TPO counts.
Mean reversion
Trading on the expectation that price returns toward a central value (here, the POC).
PBD Logic
[SOURCE] The framework: layering Volume Profile and Market Profile to identify fair/unfair price zones, then using the Closing Price Count to decide whether an impulse continues or reverses.
P Profile
[SOURCE] Bullish impulse profile: sharp upward move (single-print tail at bottom) followed by a balance area at the top. Indicates aggressive buying.
POC
[SOURCE] Point of Control — the single price level with the highest volume concentration. The market's centre of gravity.
Premium
The price paid for an option. In a long-options strategy, the maximum possible loss.
Single Print
[SOURCE] A price level appearing only once (or very briefly) in the Market Profile. Read as the fingerprint of aggressive institutional activity.
Slippage
The difference between expected and actual fill price. For options, driven primarily by bid-ask spread.
Spread (bid-ask)
The gap between best bid and best ask. A direct, recurring cost in options trading.
STT
Securities Transaction Tax — an Indian levy; asymmetric between sell-side and exercised-ITM options, with material P&L impact.
Theta
Rate of premium decay per day. The structural headwind of any long-options strategy.
TPO
Time Price Opportunity — one unit of the Market Profile: one time bracket during which price traded at a given level.
VAH / VAL
[SOURCE] Value Area High / Low — the upper and lower boundaries of the Value Area.
Value Area (VA)
[SOURCE] The price range containing ~70% of volume/TPO activity for the profile period. Represents "fair" pricing.
Vega
Sensitivity of option premium to a change in implied volatility.
Walk-forward analysis
Repeatedly optimising on one window and testing on the next, unseen window. The standard defence against overfitting.



24. Strategy Summary
24.1 Core idea
Classify the market into one of three structures — P (bullish impulse), B (bearish impulse), or D (balance) — using layered Volume and Market Profiles. In balance, fade the Value Area edges toward the POC. After an impulse, take no trade until the Closing Price Count resolves: sustained closes outside the Value Area with volume confirm a continuation trade in the impulse direction; closes returning inside the Value Area on declining volume confirm a Breakin trade counter to the impulse, targeting the impulse's origin. Only closing prices are consulted; wicks are discarded. Signals are generated on 15-minute bars with daily profile context, and expressed as long Nifty calls or puts.
24.2 Strengths
Structurally coherent. Every action is defined by where price sits relative to measured volume distribution — not by an indicator crossover with no economic story.
Anti-FOMO by design. The explicit "do nothing yet" rule after an impulse prevents the most common retail error: chasing breakouts.
Symmetric treatment of failure. The Breakin trade turns a failed breakout — normally a losing trade — into a defined setup with an unusually favourable reward:risk profile.
Objective trigger. The Closing Price Count is countable and unambiguous once thresholds are set, which is precisely what makes an otherwise discretionary framework codeable.
Bounded loss. Buying options caps downside at premium paid — no margin calls, no gap-driven blowups beyond the premium, which pairs well with the framework's unaddressed gap risk.
Timeframe-fractal. The same logic applies at every scale, enabling genuine multi-timeframe confirmation rather than bolted-on filters.
24.3 Weaknesses
No empirical support. The source document provides no backtests, no statistics, and no parameter values. Every number in this spec is a proposal awaiting validation.
Classification is the single point of failure. All three trade paths depend on correctly identifying P, B, or D — and the source supplies no objective rule for doing so. §3.4 is this spec's best formalisation, not a finding.
Lagging by construction. Three confirming closes on 15-minute bars means 45 minutes of the move is gone before entry.
Options frictions are entirely unaddressed by the source. Theta, vega, IV crush, and expiry effects appear nowhere in the methodology, yet they dominate the P&L of a long-options implementation.
Path A is structurally mismatched to long options. The most frequent setup has the smallest targets and the worst theta economics.
Overfitting risk is high. ~40 ungrounded parameters over limited history.
Overnight holding compounds gap risk in a framework with no gap logic at all.
24.4 Best conditions
Moderately volatile, rangebound-to-rotational markets with clean, well-defined Value Areas and periodic failed breakouts — the environment where Path A supplies frequency and Path C supplies reward:risk. Sufficient volatility for option targets to be worth taking, but not so much that premium becomes prohibitive.
24.5 Worst conditions
Gap-driven, event-heavy markets where overnight moves invalidate profile structure before it can be traded; and very low-volatility drift, where mean-reversion targets are too small to overcome theta and spread. Persistent one-directional trends are also poor: Path A fades them repeatedly, and Path B enters each leg late.
24.6 Overall assessment
As a market framework, PBD Logic is sound in its reasoning. The fair/unfair price distinction rests on real order-book mechanics; the closes-over-wicks doctrine reflects a genuine informational difference; and the refusal to trade an impulse before confirmation is disciplined thinking that most retail frameworks lack. The Breakin concept in particular is a well-constructed trade with a natural reward:risk edge.

As a trading system, it does not yet exist. The source document is a methodology paper, not a specification — it contains no parameters, no risk management, no position sizing, no failure handling, and no evidence. This document supplies all of those, but every one of them is a proposal, and the gap between "coherent framework" and "profitable system" is exactly the gap that backtesting exists to measure.

The options overlay is the largest open question. The framework was designed for linear instruments. Long options introduce theta, vega, and non-linear stop mapping that the methodology never contemplated — and these frictions bear hardest on Path A, the highest-frequency setup. It is entirely possible that the signal is sound and the options expression is not.

Recommended sequence:

Test the foundation — verify that LVN traversals actually exhibit higher velocity than HVN traversals on Nifty. If not, stop here.
Build the classifier and validate it against hand-labelled profiles — confirm the formalisation matches the intent.
Backtest on Nifty futures — measure the signal cleanly, without options frictions.
Only then add the options layer — and measure exactly how much of the futures edge survives costs, spread, theta, and vega.
Walk-forward and stability-test before any capital is committed.

Step 4 is where most of the informational value lies, and it is unanswerable from the source material alone.


Disclaimer
This specification is produced for educational, research, and software-engineering purposes only. It documents a conceptual trading methodology and proposes an implementation approach; it is not financial advice, not a recommendation to trade, and not a representation that this strategy is or will be profitable.

No performance figures in this document are backtested results. Every numeric value marked [SPEC] is an untested proposal.

Trading in financial markets — and options in particular — involves substantial risk of loss and is not suitable for all investors. Long options can and frequently do expire worthless, resulting in total loss of premium paid. Conduct your own due diligence, backtest thoroughly on out-of-sample data, and consult a qualified financial adviser before committing capital.



End of specification.

