#!/usr/bin/env python3
"""Unit tests for research/walkforward.py on synthetic data.
Run: python3 tests/test_walkforward.py  (no market data needed)"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "research"))
import walkforward as wf  # noqa: E402

PASS = []


def check(name, cond):
    PASS.append(cond)
    print(("PASS " if cond else "FAIL ") + name)


def synthetic(n=800, seed=7):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2020-01-01", periods=n)
    cols = {}
    for k, drift in enumerate([0.001, 0.0005, 0.0, -0.0005]):
        cols[f"T{k}"] = 100 * np.cumprod(1 + rng.normal(drift, 0.01, n))
    return pd.DataFrame(cols, index=idx)


p = synthetic()

# metrics sanity: constant +0.1%/day
m = wf.metrics(pd.Series(0.001, index=p.index[:252]))
check("metrics total for +0.1%/day x252", abs(m["total_return_pct"] - 28.64) < 0.1)
check("metrics maxDD zero for monotonic gains", m["max_drawdown_pct"] == 0.0)

# no lookahead: weights formed at t must not earn return at t.
# Target = 100% in T0 only on the LAST day; simulated return that day = 0.
target = pd.DataFrame(0.0, index=p.index, columns=p.columns)
target.iloc[-1, 0] = 1.0
daily, _ = wf.simulate(p, target, 0)
check("no lookahead: last-day signal earns nothing", abs(daily.iloc[-1]) < 1e-12)

# cost drag is monotonic in cost rate
target = wf.w_momentum(p, 126, 2)
totals = []
for bps in [0, 10, 50, 200]:
    d, _ = wf.simulate(p, target, bps)
    totals.append((1 + d).prod())
check("higher costs never help", all(a >= b for a, b in zip(totals, totals[1:])))

# momentum picks the strongest trailing performer at a month end
mom = p / p.shift(126) - 1
weights = wf.w_momentum(p, 126, 1)
month_ends = p.groupby([p.index.year, p.index.month]).tail(1).index
date = [d for d in month_ends if mom.loc[d].notna().all()][-1]
check("momentum top-1 matches trailing-return argmax",
      weights.loc[date].idxmax() == mom.loc[date].idxmax()
      and abs(weights.loc[date].sum() - 1.0) < 1e-9)

# trend filter never increases exposure vs unfiltered
check("trend filter exposure <= unfiltered",
      (wf.w_momentum(p, 126, 3, trend_filter=True).sum(axis=1)
       <= wf.w_momentum(p, 126, 3).sum(axis=1) + 1e-9).all())

# vol targeting: exposure within [0, 1], zero before warmup
tv = wf.w_trend_vol(p)
check("trend_vol exposure in [0,1]",
      tv.sum(axis=1).between(-1e-9, 1 + 1e-9).all())
check("trend_vol flat during SMA200 warmup", tv.iloc[:199].sum().sum() == 0.0)

# RSI regime: weights sum to 0 or 1, only qualifiers held
rw = wf.w_rsi_regime(p)
check("rsi weights sum to 0 or 1",
      rw.sum(axis=1).isin([0.0, 1.0]).all() or
      np.allclose(rw.sum(axis=1).unique(), [0.0, 1.0], atol=1e-9))

# buy-hold equals manual drift calculation
bh = wf.buy_hold_ew(p)
start = p.iloc[wf.WARMUP]
manual = float((p.iloc[-1] / start).mean() - 1)
check("buy_hold_ew total matches manual",
      abs((1 + bh.loc[p.index[wf.WARMUP]:]).prod() - 1 - manual) < 1e-9)

# folds: test years are full calendar years after warmup+3y
fl = wf.folds(p.index)
check("folds are calendar years", all(lo.month == 1 and hi.month == 12
                                       for _, lo, hi in fl))

print(f"\n{sum(PASS)}/{len(PASS)} passed")
sys.exit(0 if all(PASS) else 1)
