# Contributing

Thanks for looking. This is paper-only backtest research, and the
contribution rules exist to keep the evidence honest.

## Ground rules

- **Paper only.** No live-order code, no broker integration, no
  real-money instructions. Nothing here is financial advice, and
  contributions must not present it as such.
- **Publish the scoreboard.** New methods state their parameters before
  running, report in-sample and out-of-sample separately, benchmark
  against buy-and-hold on the same tickers and dates, and keep the
  result in the report even when it loses. Negative results are results.
- **No fitted parameters.** Canonical, pre-chosen values only. If you
  tune a parameter, say so, and show the untuned result beside it.
- **No raw market data in commits.** Downloaded Yahoo CSVs, `trades.csv`,
  and `equity.csv` are gitignored. Commit code, reports, and JSON
  summaries, not data dumps.
- **No secrets.** Never commit API keys, tokens, or a `.env` file.
- **No lookahead.** Signals use data up to today's close; entries happen
  at the next open or later. State your execution assumption explicitly.

## Getting set up

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python fetch_data.py
.venv/bin/python bnf/backtest.py
```

Run the unit tests and the offline example before opening a PR (CI runs
the same on Python 3.11 and 3.12):

```bash
.venv/bin/python tests/test_walkforward.py
python3 examples/offline_demo.py
```

If you changed an engine, also re-run it end to end and paste the
headline line (system vs buy-and-hold, trades) into the PR description,
noting that a fresh data window shifts the numbers.

## Refreshing the README tables

From the repository root, print the benchmark headings and strategy
tables from `research/results/walkforward_summary.json` (standard library
only, no downloads):

```bash
python3 scripts/readme_tables.py
```

Replace each heading and table separately so the commentary between
tables stays intact. The script does not edit the README.

## Good first issues

Issues labelled `good first issue` are small and scoped, for example:
a fetch option for a new ticker universe, an IS-vs-OOS table generated
from the committed results JSON, or extra unit tests for the
walk-forward weight constructors.

## Pull requests

One change per PR, with the reproduce command you ran and the output
you got. If your change alters a published number, update the relevant
`results/report.md` in the same PR and explain why.
