# Trading Backtest Engine

**Paper-only research. Not financial advice. No live orders, no real money,
and nothing here is a recommendation to trade any security or strategy.**

## The honest verdict, up front

These backtests were built to test claims, not to sell a system. The
scoreboard is mostly negative, and it is published that way on purpose:

- **Risk-overlay system (`bnf/`)** — a published 4-rule risk overlay
  (50% deploy cap, 2% daily loss budget, position sizing from the daily
  budget, 1:3 stop/target), tested with a disclosed trend entry
  (Close > SMA20 > SMA50; the overlay itself specifies no entry signal)
  on 5 NSE large caps, 2021-12-01 to 2026-11-30, 1,235 rows
  each: **−6.63% vs +18.37% buy-and-hold, 232 trades**, 44.4% wins,
  expectancy −0.073R, only 3 of 232 trades hit the 1:3 target. The system
  also loses before fees (−2.06% with no fees). Risk rules cap losses; they
  did not create an edge under this entry.
- **Extensive engine (`extensive/`)** — 10 canonical methods (S1–S10),
  28 tickers across India / US / ETF universes, 10 years
  (2016-12-01 to 2026-11-30), **13,881 single-ticker trades**:
  **no single-ticker timing method beats buy-and-hold anywhere.**
  The only method that beat buy-and-hold was monthly top-3 momentum
  rotation in the US universe: **+1,001.8% vs +629% buy-and-hold** —
  concentrated at roughly one-third of the portfolio per name, rebalanced
  monthly at the close (an academic approximation; real execution is the
  next open), paper-only, with a −29.4% monthly max drawdown. The same
  rotation failed out-of-sample in India (−8.9% OOS). Treat the US result
  as a concentrated, survivorship- and bull-market-exposed research
  finding, not a deployable strategy.

Full evidence: [`bnf/results/report.md`](bnf/results/report.md) and
[`extensive/results/report.md`](extensive/results/report.md), with the
machine-readable summaries beside them (`results/*.json`).

## What is in here

| Path | What it is |
|---|---|
| `bnf/backtest.py` | BNF 4-rule system: 50% deploy cap, 2% daily loss budget, qty = daily loss / per-share risk, 1:3 stop/target (4% / 12%), 10-day max hold, 0.20% round-trip fees |
| `bnf/engine.py` | Controlled follow-up: 7 entries + 2 no-stop controls, in-sample 2022–24 vs out-of-sample 2025–26 |
| `bnf/mean_reversion.py` | Mean-reversion follow-up on the same 5-stock data |
| `extensive/engine.py` | 10 methods (BNF trend, ATR trend, golden cross, momentum, BNF dip, RSI mean reversion, Bollinger, Donchian, MACD, monthly rotation) + buy-and-hold benchmark |
| `research/walkforward.py` | Walk-forward pipeline: 5 fixed-parameter hypotheses (momentum rotation, trend + vol targeting, RSI mean reversion) x 3 universes, rolling 3y/1y folds, cost sensitivity 0-50 bps, buy-and-hold + cash benchmarks |
| `research/results/` | Walk-forward report + JSON summary (Dec 2026 run) |
| `research/paper_forward.md` | Paper-forward tracker design, weekly log format, pre-declared kill criteria |
| `tests/test_walkforward.py` | Unit tests for the walk-forward pipeline (synthetic data, no market data needed) |
| `fetch_data.py` | Downloads the Yahoo Finance daily OHLC the engines expect (see Data below) |
| `data/sample.csv` | Tiny **synthetic** format sample — not market data, not usable for results |
| `bnf/results/`, `extensive/results/` | Published reports and JSON summaries from the original Dec 2026 runs |

This is a research backtest, not a tested library. The walk-forward
pipeline has unit tests (`tests/test_walkforward.py`); the reports and
JSON summaries are the evidence, and the reproduce steps below are how
you check them. Parameters were canonical textbook values chosen before
running, not fitted per ticker. Yahoo closes are not dividend-adjusted,
which understates buy-and-hold total return and so biases the comparison
*against* buy-and-hold — stated, not hidden.

Walk-forward verdict (Dec 2026, details in
`research/results/walkforward_report.md`): no strategy beats
buy-and-hold in India; RSI mean reversion has no edge anywhere; trend +
volatility targeting halves drawdown at the cost of most of the return;
momentum rotation beats buy-and-hold only in the US full period
(+1,032% vs +539% at 10 bps/side, but lagged in 2024-2026) and
marginally in ETFs. Two momentum variants are paper-forward tracked
under pre-declared kill criteria; nothing here justifies live money.

## Data

Raw Yahoo OHLC CSVs are **not** in this repo. They are large, and
redistributing them is not necessary to reproduce the work. Instead:

```bash
python3 fetch_data.py            # both datasets
python3 fetch_data.py --bnf      # 5 NSE tickers, 5y -> bnf/data/
python3 fetch_data.py --extensive  # 28 tickers, 10y -> extensive/data/
```

`fetch_data.py` uses the same Yahoo Finance v8 chart endpoint the
original code used, writes `date,open,high,low,close,volume` CSVs, and
fails loudly if Yahoo returns too few rows — there is no synthetic-data
fallback. Downloaded CSVs are gitignored; please do not commit them.
Note that re-running today fetches a shifted window, so your numbers
will differ slightly from the published Dec 2026 reports. That is
expected, and it is why the original reports are kept as evidence.

## Reproduce

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python fetch_data.py

# BNF system (writes bnf/results/summary.json + trades.csv)
.venv/bin/python bnf/backtest.py
.venv/bin/python bnf/engine.py          # reads bnf/data/, writes engine_results.json
.venv/bin/python bnf/mean_reversion.py  # reads bnf/data/, writes mean_reversion.json

# Extensive engine (reads extensive/data/, writes extensive/results/)
.venv/bin/python extensive/engine.py

# Walk-forward pipeline (reads extensive/data/, writes research/results/)
.venv/bin/python tests/test_walkforward.py
.venv/bin/python research/walkforward.py
```

Running an engine overwrites its `results/` summaries and writes
`trades.csv` (and `equity.csv` for the extensive engine) locally. Those
large CSVs are gitignored and are not part of the published evidence.

## Limitations, plainly

- Daily bars only; intraday exits are approximated from OHLC, stop first
  if both stop and target are hit the same day.
- No dividends, no slippage beyond stop-at-stop / gap-at-open, no taxes,
  a flat 0.10%-per-side fee proxy.
- Single-ticker runs are 50%-invested and out of the market most days, so
  in a bull market they miss most of the upside in exchange for much
  lower drawdown. Both sides of that trade are in the reports.
- Past backtest performance, paper or otherwise, does not predict future
  returns. The one winning method is concentrated and regime-dependent.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Good first issues are labelled
`good first issue` — for example, a fetch script for a new ticker
universe, or an in-sample vs out-of-sample summary table in this README.
Any new method must state its parameters before running, report
in-sample and out-of-sample separately, and publish the result even if
it loses to buy-and-hold.

## License

MIT — see [LICENSE](LICENSE). Market data remains subject to its
provider's terms; this license covers the code and reports in this repo.
