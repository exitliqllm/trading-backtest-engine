# Paper-forward tracker

Paper only. No live orders, no real money, not financial advice.
Purpose: test whether backtest findings survive contact with data that
did not exist when the hypothesis was written down. A strategy earns
consideration for anything beyond paper only by beating its benchmark
here, after costs, over a pre-declared window.

## Tracked hypotheses (from the Dec 2026 walk-forward run)

| ID | Strategy | Universe | Benchmark | Why tracked |
|---|---|---|---|---|
| PF1 | mom_top3_126 | US 10 | equal-weight buy-and-hold | beat benchmark full-period, lagged 2024-2026 |
| PF2 | mom_top5_252 | ETF 8 | equal-weight buy-and-hold | modest beat, 6/7 fold years |

Everything else from that run is retired as a negative result and is
not tracked. Adding a hypothesis requires writing it here, with
parameters and kill criteria, BEFORE its first signal date.

## Weekly log

One row per strategy per week in `paper_forward_log.csv`:

```
week_ending,strategy,universe,signal_date,holdings,weights,
paper_equity,benchmark_equity,weekly_return_pct,
benchmark_weekly_return_pct,turnover,cost_bps,notes
```

Rules:
- Signals are computed from data available at the signal date close;
  holdings/weights are written before the next trading day, never
  edited afterwards. Corrections are new rows with a note.
- Paper equity starts at 100,000 (currency units of the universe) for
  both strategy and benchmark on the same date.
- Costs: 10 bps per side on turnover, same as the backtest headline.
  Record actual turnover; do not assume it.
- Monthly strategies only change holdings at month-end signals; weekly
  rows still mark equity to market so drawdowns are visible.
- Scoreboard each week: cumulative return vs benchmark, rolling
  26-week return vs benchmark, max drawdown since start, turnover
  year-to-date.

## Kill criteria (pre-declared, not negotiable after the fact)

A tracked strategy is killed and published as a negative result if
any of these happen:

1. It trails its benchmark by 15 percentage points cumulative over
   any rolling 52-week paper-forward window.
2. Its paper max drawdown exceeds the benchmark's by 10 percentage
   points, or exceeds 35% absolute.
3. It trails the benchmark in 3 consecutive calendar quarters.
4. Turnover exceeds 12x per year annualised (cost model no longer
   credible), or a signal cannot be reproduced from logged data.

Survival is not proof of edge: 52 weeks is one regime. A strategy
that survives 104 weeks and beats its benchmark after costs may be
re-examined; live money remains a separate decision requiring its own
risk review, position limits, and tax/regulatory check.

## Weekly runbook

1. Refresh data: `python3 fetch_data.py --extensive`
2. Re-run verification: `python3 tests/test_walkforward.py` and
   `python3 research/walkforward.py`; confirm the summary JSON only
   changes because new data arrived.
3. Compute current target weights for PF1/PF2 from the latest close.
4. Append weekly rows to `paper_forward_log.csv`; update the
   scoreboard; check kill criteria.
5. Publish the scoreboard whether it is winning or losing.
