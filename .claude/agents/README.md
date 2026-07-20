# Strategy Development Pipeline (Subagents)

Four cooperating subagents take a trading idea from natural-language spec to
installed, validated strategy code, and finally to a backtest run.

```
[strategy spec]
     │
     ▼
strategy-planner ──▶ strategies/_plans/<slug>.plan.md        (plan only, no code)
     │
     ▼
strategy-coder   ──▶ strategies/_proposals/<slug>/           (code, NOT installed)
     │
     ▼
strategy-reviewer ─▶ VERDICT: REVISE  ──▶ back to coder with feedback
     │  VERDICT: PASS
     ▼
   installs into live strategies/  +  validates (import, ruff, mypy, pytest)
     │
     ▼
strategy-backtester ─▶ results/<slug>/                       (invoked explicitly)
```

## The agents

| Agent | Responsibility | Writes to | Runs code? |
|-------|----------------|-----------|------------|
| `strategy-planner` | Spec → detailed plan | `strategies/_plans/` | no |
| `strategy-coder` | Plan → proposed code | `strategies/_proposals/<slug>/` | no |
| `strategy-reviewer` | Gate → install + validate | live tree (on PASS) | yes |
| `strategy-backtester` | Run backtest → results | `results/<slug>/` | yes |

## How the REVISE loop is driven

A subagent **cannot** spawn another subagent. So the `strategy-reviewer` does not
call the coder itself — it ends with a machine-readable verdict:

- `VERDICT: PASS` — reviewer installs the code and validates it.
- `VERDICT: REVISE` — followed by a numbered feedback list.
- `VERDICT: BLOCKED` — a required framework prerequisite is missing.

The **main assistant orchestrates**: on `REVISE`, it re-invokes `strategy-coder`
with the feedback, then re-runs `strategy-reviewer`, looping until `PASS` (or
`BLOCKED`).

## Directory conventions

| Purpose | Location |
|---------|----------|
| Plans | `strategies/_plans/<slug>.plan.md` |
| Proposals (staging, un-installed) | `strategies/_proposals/<slug>/` |
| Installed strategy | `strategies/<slug>.py` |
| Backtest results | `results/<slug>/` |

`slug` is a `snake_case` strategy identifier (e.g. `ema_crossover`).

## Prerequisites (current status)

These agents are ready, but the framework they operate on is still being built:

- `BaseStrategy` interface → **Milestone 4** (pending)
- Backtest engine (loader, simulator, analytics, runner) → **Milestones 5–8** (pending)

Until those exist, the reviewer returns `BLOCKED` on install-time prerequisite
checks and the backtester refuses to run (by design — it never fabricates
results).

## Typical usage

> "Build a strategy from this spec: buy when EMA(20) crosses above EMA(50),
> exit on the reverse cross, 1% risk per trade."

The main assistant then runs: planner → coder → reviewer (loop) → (later) you
invoke `strategy-backtester` for the slug.
