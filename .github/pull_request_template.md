## What this changes

<!-- One change per PR. Link the issue it addresses, if any. -->

## Reproduce / verify

<!-- Exact commands you ran and the output you got, e.g.
     python3 tests/test_walkforward.py
     python3 examples/offline_demo.py
-->

## Research honesty checklist

- [ ] Paper only: no live-order code, no broker integration, no
      financial advice or return promises.
- [ ] No raw market data, `trades.csv`, or `equity.csv` in the diff.
- [ ] If a method changed: parameters were stated before running,
      in-sample and out-of-sample are reported separately, and the
      result is benchmarked against buy-and-hold on the same tickers
      and dates — even if it loses.
- [ ] If a published number changed: the matching `results/report.md`
      is updated in this PR and the reason is explained above.
- [ ] No lookahead: signals use data up to today's close; entries
      happen at the next open or later. Execution assumption is stated.
