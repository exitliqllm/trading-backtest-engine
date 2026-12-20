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

# Enter 50/50 one day after the signal. A gains 25% and B loses 25%,
# so restoring 50/50 from 62.5/37.5 trades 12.5% on each side.
# Switching entirely to B then trades 50% each way, followed by a hold.
pair = pd.DataFrame({"A": [100, 125, 125, 125, 125],
                     "B": [100, 75, 75, 75, 75]}, index=p.index[:5])
alloc = pd.DataFrame({"A": [0.5, 0.5, 0, 0, 0],
                      "B": [0.5, 0.5, 1, 1, 1]}, index=pair.index)
net, turnover = wf.simulate(pair, alloc, 20)
check("two-ticker turnover includes drift and both sides of a switch",
      np.array_equal(turnover, [0, 1, 0.25, 1, 0]))
# Gross return is zero every day, so only the 20 bps cost remains.
check("two-ticker daily cost drag at 20 bps",
      np.array_equal(net, [0, -0.002, -0.0005, -0.002, 0]))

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

# A rising series keeps the trend filter on from the first full SMA.
# One extra 10% return raises the 60-day sample std to 0.10 / sqrt(60)
# until the spike leaves the window. Otherwise exposure should be 100%.
returns = np.full(300, 0.001)
returns[220] += 0.10
rising = pd.DataFrame({"A": 100 * np.cumprod(1 + returns)}, index=p.index[:300])
exposure = wf.w_trend_vol(rising, vol_target=0.08)["A"]
check("trend_vol stays flat until the 200th price on a rising series",
      exposure.iloc[:199].eq(0).all() and exposure.iloc[199] == 1.0)
cap = np.ones(len(rising))
cap[220:280] = 0.08 / (0.10 * np.sqrt(252 / 60))
check("trend_vol tracks the cap through the spike and recovery",
      np.allclose(exposure.iloc[199:], cap[199:], rtol=0, atol=1e-12))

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
