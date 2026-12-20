# Trading Backtest Engine


**Paper-only research. Not financial advice. No live orders, no real
money, and nothing here is a recommendation to trade any security or
strategy.**

## The problem

Trading rules are usually sold on a single equity curve: no benchmark,
no costs, parameters fitted to the same data that "proves" them. This
repo does the opposite. It takes published/canonical rules, fixes their
parameters *before* running, charges costs, benchmarks everything
against buy-and-hold on the same tickers and dates, reports
out-of-sample folds separately, and publishes the scoreboard even when
(it usually does) the rule loses.

## The honest verdict, up front

- **US momentum rotation** is the only hypothesis that ever beats
  buy-and-hold, and only over the full period: top-3/126d **+1,032% vs
  +539%** at 10 bps/side in the walk-forward run, but it **lagged in
  2024-2026** (+92.1% vs +102.7%), holds roughly one-third of the
  portfolio per name, and rides 10 survivorship-selected mega caps in a
  historic bull market.
- **India: nothing beats buy-and-hold.** Every strategy, every variant.
- **Mean reversion is dead**: RSI(2) with a regime filter has no edge
  in any universe, at any cost level.
- **Trend + volatility targeting** roughly halves drawdown everywhere
  at the cost of most of the return. Risk control, not alpha.
- The original risk-overlay system (`bnf/`) lost **−6.63% vs +18.37%
  buy-and-hold** over 232 trades, and lost before fees too. Risk rules
  cap losses; they did not create an edge under the tested entry.

Nothing here justifies live money. Two momentum variants are
paper-forward tracked under pre-declared kill criteria
([`research/paper_forward.md`](research/paper_forward.md)); everything
else is published as a negative result.

## 30-second quickstart (offline, no installs)

The included sample is synthetic, so this only proves the plumbing
runs, it is not a market result:

```bash
# clone this repository, then:
cd trading-backtest-engine
python3 examples/offline_demo.py
```

Real output:

```text
rows: 60 (2026-01-05 to 2026-03-27, synthetic)
buy-and-hold on sample: +0.39%
SMA10 trend, lagged, 10 bps/switch: +3.39% (4 switches)
Synthetic data: plumbing check only, not a market result.
```

Unit tests (synthetic data, need numpy/pandas):

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python tests/test_walkforward.py   # 11/11 passed
```

## Results: walk-forward headline numbers

Dec 2026 run ([full report](research/results/walkforward_report.md),
[machine-readable JSON](research/results/walkforward_summary.json)).
Evaluation from 2017-12-19 after a 252-day warmup, data to 2026-12-18,
costs 10 bps/side, signals at close *t* applied from *t+1*. Benchmark
is equal-weight buy-and-hold, never rebalanced. "Folds > bench" counts
calendar test years 2020-2026 beating the benchmark.

### India: benchmark buy-and-hold +163.68% (CAGR 11.63%, Sharpe 0.713, maxDD −36.97%)

| Strategy | Total | CAGR | Sharpe | maxDD | Folds > bench |
|---|---:|---:|---:|---:|---:|
| mom_top3_126 | +79.19% | 6.84% | 0.416 | −55.29% | 3/7 |
| mom_top3_126_trend | +67.10% | 6.00% | 0.396 | −46.78% | 3/7 |
| mom_top5_252 | +154.64% | 11.19% | 0.653 | −43.25% | 5/7 |
| trend_vol10 | +55.16% | 5.11% | 0.601 | −17.68% | 0/7 |
| rsi2_regime | +0.30% | 0.03% | 0.041 | −13.25% | 1/7 |

Momentum worked 2020-2023 and failed 2024-2026 (−6.7% vs +6.8%).

### US: benchmark buy-and-hold +538.88% (CAGR 22.95%, Sharpe 0.886, maxDD −36.91%)

| Strategy | Total | CAGR | Sharpe | maxDD | Folds > bench |
|---|---:|---:|---:|---:|---:|
| mom_top3_126 | +1,031.81% | 31.04% | 1.134 | −30.96% | 4/7 |
| mom_top3_126_trend | +963.19% | 30.13% | 1.116 | −30.25% | 4/7 |
| mom_top5_252 | +613.12% | 24.46% | 0.986 | −30.89% | 4/7 |
| trend_vol10 | +115.06% | 8.91% | 0.928 | −13.88% | 2/7 |
| rsi2_regime | +9.63% | 1.03% | 0.193 | −10.09% | 2/7 |

Full-period win, recent-period lag: in 2024-2026 top-3 momentum
returned +92.1% vs +102.7% for buy-and-hold.

### ETF: benchmark buy-and-hold +127.52% (CAGR 9.59%, Sharpe 0.673, maxDD −26.65%)

| Strategy | Total | CAGR | Sharpe | maxDD | Folds > bench |
|---|---:|---:|---:|---:|---:|
| mom_top3_126 | +95.63% | 7.76% | 0.540 | −28.27% | 3/7 |
| mom_top3_126_trend | +100.98% | 8.09% | 0.637 | −22.28% | 5/7 |
| mom_top5_252 | +134.19% | 9.94% | 0.675 | −28.11% | 6/7 |
| trend_vol10 | +49.41% | 4.57% | 0.560 | −14.32% | 1/7 |
| rsi2_regime | +6.46% | 0.70% | 0.229 | −9.51% | 1/7 |

ETF top-5/252d beats the benchmark modestly (+134% vs +128%); the
margin is small enough to be multiple-testing noise.

Earlier engines, same discipline: the extensive engine
([report](extensive/results/report.md)) ran 10 canonical methods over
28 tickers / 10 years / 13,881 single-ticker trades and found **no
single-ticker timing method beats buy-and-hold anywhere**; the
risk-overlay engine ([report](bnf/results/report.md)) is summarized in
the verdict above.

## Methodology

- **No lookahead.** Signals use data up to close *t* and are applied
  from *t+1* (unit-tested: a last-day signal earns nothing). The older
  extensive engine rebalances at the close, an academic approximation,
  flagged in its report; real execution would be the next open.
- **Fixed parameters.** Hypotheses and canonical parameter values were
  chosen before running. No per-ticker tuning, no fitting inside any
  fold. If you tune a parameter, the contribution rules require showing
  the untuned result beside it.
- **Costs.** Charged on turnover at 10 bps/side headline, with
  sensitivity at 0/10/25/50 bps. Momentum turnover is 3.6-9.6×/year, so
  costs matter but do not flip the US result (+1,112% / +1,032% /
  +922% / +761%); they do erase marginal ones (India top-5 falls below
  its benchmark at every cost level above zero).
- **Folds.** Rolling 3-year train / 1-year test; test years 2020-2026
  reported per strategy. Parameters are fixed, so folds measure
  stability, they select nothing.
- **Benchmarks.** Equal-weight buy-and-hold (initial equal weight,
  never rebalanced) and cash at 0%, same tickers and dates.
- **Verification.** The walk-forward pipeline was run twice and the
  summary JSON was byte-identical. Unit tests cover metrics, no
  lookahead, cost monotonicity, and weight construction on synthetic
  data.

## Reproduce the published runs

Raw Yahoo OHLC CSVs are **not** in this repo (large, and redistributing
them is unnecessary). Fetch them, then run the engines:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python fetch_data.py            # both datasets
# .venv/bin/python fetch_data.py --bnf        # 5 NSE tickers, 5y
# .venv/bin/python fetch_data.py --extensive  # 28 tickers, 10y

.venv/bin/python bnf/backtest.py          # risk-overlay system
.venv/bin/python bnf/engine.py            # 7 entries + 2 no-stop controls
.venv/bin/python bnf/mean_reversion.py    # mean-reversion follow-up
.venv/bin/python extensive/engine.py      # 10 methods, 28 tickers
.venv/bin/python research/walkforward.py  # walk-forward pipeline
```

To preview any selection without network access or file writes, add
`--dry-run`. For example, `python3 fetch_data.py --etf --dry-run` lists
the eight ETFs used in the walk-forward study. Omit `--dry-run` to
refresh just those 10-year CSVs in `extensive/data/`. For a full run
from scratch use `--extensive`, which already includes the ETFs.

`fetch_data.py` uses the Yahoo Finance v8 chart endpoint, writes
`date,open,high,low,close,volume` CSVs, and fails loudly if Yahoo
returns too few rows, there is no synthetic-data fallback. Downloaded
CSVs are gitignored; please do not commit them. Re-running today
fetches a shifted window, so your numbers will differ slightly from the
published Dec 2026 reports. That is expected, and it is why the
original reports and JSON summaries are kept as evidence. Running an
engine overwrites its `results/` summaries and writes large
`trades.csv`/`equity.csv` dumps locally (gitignored).

## What's in here

| Path | What it is |
|---|---|
| `examples/offline_demo.py` | Stdlib-only smoke demo on the synthetic sample |
| `research/walkforward.py` | Walk-forward pipeline: 5 fixed-parameter hypotheses × 3 universes, rolling folds, cost sensitivity, buy-and-hold + cash benchmarks |
| `research/results/` | Walk-forward report + JSON summary (Dec 2026 run) |
| `research/paper_forward.md` | Paper-forward tracker design, weekly log format, pre-declared kill criteria |
| `extensive/engine.py` | 10 methods (trend, golden cross, momentum, dip-buy, RSI, Bollinger, Donchian, MACD, monthly rotation, …) + buy-and-hold benchmark |
| `bnf/backtest.py` | 4-rule risk overlay: 50% deploy cap, 2% daily loss budget, sizing from the daily budget, 1:3 stop/target |
| `bnf/engine.py`, `bnf/mean_reversion.py` | Controlled follow-ups with in-sample vs out-of-sample splits |
| `tests/test_walkforward.py` | Unit tests on synthetic data (no market data needed) |
| `fetch_data.py` | Downloads the Yahoo Finance daily OHLC the engines expect |
| `data/sample.csv` | Tiny **synthetic** format sample, not market data, not usable for results |

## Limitations, plainly

- **Survivorship bias.** Universes are today's large caps. Companies
  that died or shrank out are missing, which flatters every strategy,
  especially concentrated US momentum.
- **Dividends excluded.** Yahoo closes here are not dividend-adjusted,
  which understates buy-and-hold total return and biases comparisons
  *against* the benchmark. Stated, not hidden.
- **Multiple testing.** 5 strategies × 3 universes = 15 trials in the
  walk-forward run alone, on top of every method already published in
  this repo. The best of 15+ trials is expected to look good by chance;
  treat any "winner" as a hypothesis for paper-forward tracking.
- **Daily bars only.** Intraday exits are approximated from OHLC (stop
  first if both stop and target hit the same day). No slippage beyond
  the bps proxy, no spreads beyond it, no market impact, no taxes.
- **Regime dependence.** The one winning method is concentrated and
  bull-market-exposed, and it already lagged in 2024-2026. Past
  backtest performance, paper or otherwise, does not predict future
  returns.

## Roadmap

- Keep the paper-forward log current for the two surviving momentum
  variants, and publish the kill-criteria verdict either way.
- Dividend-adjusted closes so the benchmark stops being understated.
- A point-in-time universe (or at least a delisted-names sensitivity
  check) to bound survivorship bias.
- IS/OOS summary table generated from the committed JSON, so the README
  can never drift from the evidence.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and the
[Code of Conduct](CODE_OF_CONDUCT.md). Good first issues are labelled
`good first issue`. The ground rules: paper only, parameters stated
before running, in-sample and out-of-sample reported separately,
benchmarked against buy-and-hold, and the result published even if it
loses.

## License

MIT, see [LICENSE](LICENSE). Market data remains subject to its
provider's terms; this license covers the code and reports in this repo.
