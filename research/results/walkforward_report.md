# Walk-forward research report (Dec 2026 run)

Paper-only research. Not financial advice. No live orders, no real
money, no return promises. Past backtest performance does not predict
future returns.

## Setup

- Data: Yahoo Finance daily closes via `fetch_data.py --extensive`,
  2016-12-19 to 2026-12-18, 28 tickers. Evaluation from 2017-12-19
  (252-day warmup). Closes are not dividend-adjusted, which understates
  buy-and-hold total return and biases comparisons against the
  benchmark. Universes are today's large caps (survivorship bias).
- Hypotheses were fixed before running, canonical parameters, no
  per-ticker tuning, no parameter fitting in any fold:
  momentum rotation (top-3/126d, top-3/126d with SMA200 filter,
  top-5/252d), trend + 10% volatility targeting, RSI mean reversion
  with an SMA200 regime filter. See `research/walkforward.py`.
- Signals at close t apply from t+1. Costs charged on turnover at
  10 bps per side headline, sensitivity 0/10/25/50 bps.
- Benchmarks: equal-weight buy-and-hold (initial equal weight, never
  rebalanced) and cash at 0%.
- Walk-forward folds: rolling 3-year train / 1-year test; test years
  2020-2026 reported per strategy. Parameters are fixed, so folds show
  stability, they do not select anything.
- Multiple testing: 5 strategies x 3 universes = 15 trials in this run,
  on top of every method already published in this repo. The best of
  15+ trials is expected to look good by chance alone; treat any
  "winner" as a hypothesis for paper-forward tracking, not an edge.
- Verification: the pipeline was run twice; the summary JSON was
  byte-identical. Unit tests: `python3 tests/test_walkforward.py` (11/11).

## Scoreboard, full evaluation period, 10 bps/side

### INDIA (benchmark buy-and-hold +163.68%, CAGR 11.63%, Sharpe 0.713, maxDD -36.97%)

| Strategy | Total | CAGR | Sharpe | maxDD | Turnover/yr | Folds > bench |
|---|---:|---:|---:|---:|---:|---:|
| mom_top3_126 | +79.19% | 6.84% | 0.416 | -55.29% | 9.59 | 3/7 |
| mom_top3_126_trend | +67.10% | 6.00% | 0.396 | -46.78% | 9.11 | 3/7 |
| mom_top5_252 | +154.64% | 11.19% | 0.653 | -43.25% | 6.04 | 5/7 |
| trend_vol10 | +55.16% | 5.11% | 0.601 | -17.68% | 6.71 | 0/7 |
| rsi2_regime | +0.30% | 0.03% | 0.041 | -13.25% | 10.10 | 1/7 |

No strategy beats buy-and-hold in India. Momentum worked 2020-2023
(top-3 +110% vs +80%) and failed 2024-2026 (-6.7% vs +6.8%).

### US (benchmark +538.88%, CAGR 22.95%, Sharpe 0.886, maxDD -36.91%)

| Strategy | Total | CAGR | Sharpe | maxDD | Turnover/yr | Folds > bench |
|---|---:|---:|---:|---:|---:|---:|
| mom_top3_126 | +1,031.81% | 31.04% | 1.134 | -30.96% | 7.60 | 4/7 |
| mom_top3_126_trend | +963.19% | 30.13% | 1.116 | -30.25% | 7.61 | 4/7 |
| mom_top5_252 | +613.12% | 24.46% | 0.986 | -30.89% | 6.05 | 4/7 |
| trend_vol10 | +115.06% | 8.91% | 0.928 | -13.88% | 4.15 | 2/7 |
| rsi2_regime | +9.63% | 1.03% | 0.193 | -10.09% | 8.62 | 2/7 |

US momentum rotation replicates the earlier extensive-engine finding
(+1,001.8% there; different window, execution lag, and benchmark
weighting here). Caveats are severe: 10 survivorship-selected mega
caps in a historic bull market, one-third of the portfolio per name,
and in the most recent sub-period 2024-2026 top-3 momentum
underperformed buy-and-hold (+92.1% vs +102.7%). Top-5/252d roughly
matched it (+104.1%). This is a research finding to paper-track, not
a deployable strategy.

### ETF (benchmark +127.52%, CAGR 9.59%, Sharpe 0.673, maxDD -26.65%)

| Strategy | Total | CAGR | Sharpe | maxDD | Turnover/yr | Folds > bench |
|---|---:|---:|---:|---:|---:|---:|
| mom_top3_126 | +95.63% | 7.76% | 0.540 | -28.27% | 6.79 | 3/7 |
| mom_top3_126_trend | +100.98% | 8.09% | 0.637 | -22.28% | 6.43 | 5/7 |
| mom_top5_252 | +134.19% | 9.94% | 0.675 | -28.11% | 3.57 | 6/7 |
| trend_vol10 | +49.41% | 4.57% | 0.560 | -14.32% | 4.30 | 1/7 |
| rsi2_regime | +6.46% | 0.70% | 0.229 | -9.51% | 4.23 | 1/7 |

ETF top-5/252d momentum beats the benchmark modestly (+134% vs +128%)
with similar Sharpe and drawdown, and won 6 of 7 fold years. The
margin is small enough to be multiple-testing noise.

## Cost sensitivity (total return at 0 / 10 / 25 / 50 bps per side)

Momentum turnover is 3.6-9.6x per year, so costs matter but do not
flip the US result: US top-3 +1,112% / +1,032% / +922% / +761%.
They do erase marginal results: India top-5 +169% at 0 bps falls to
+106% at 50 bps, below the +164% benchmark at every cost level above
zero. RSI mean reversion is dead at any cost in every universe and
negative at 25 bps in India and the US. Taxes, spreads beyond the
bps proxy, and market impact are not modelled.

## Verdict

- Trend + volatility targeting cuts drawdown roughly in half
  everywhere (US -13.9% vs -36.9%) at the cost of most of the return.
  Risk control, not alpha.
- Mean reversion with a regime filter: no edge anywhere. Retired.
- Momentum rotation: the only hypothesis that ever beats buy-and-hold,
  only in the US (strongly, full period; not in 2024-2026) and
  marginally in ETFs. It fails in India out-of-sample.
- Nothing here justifies live money. The two momentum variants
  (US top-3/126d, ETF top-5/252d) go to paper-forward tracking under
  `research/paper_forward.md` kill criteria; everything else is
  published as a negative result.

Machine-readable evidence: `walkforward_summary.json` beside this file.
