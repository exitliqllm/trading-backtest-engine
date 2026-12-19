#!/usr/bin/env python3
"""Walk-forward / out-of-sample research pipeline. Paper only.

Pre-registered hypotheses (canonical published parameters, fixed before
running, no per-ticker tuning, no parameter fitting in any fold):

  H1 momentum rotation
     mom_top3_126          monthly top-3 by trailing 126d return, equal weight
     mom_top3_126_trend    same, but a name is held only if Close > SMA200;
                           unfilled slots stay in cash
     mom_top5_252          monthly top-5 by trailing 252d return, equal weight
  H2 trend + volatility targeting
     trend_vol10           equal-weight basket, exposure = 1 only when the
                           basket index is above its 200d SMA, scaled to a
                           10% annualised volatility target using trailing
                           60d realised volatility, capped at 1.0 (no leverage)
  H3 mean reversion with regime filter
     rsi2_regime           daily: equal weight in names with RSI14 < 30 AND
                           Close > SMA200; cash when none qualify

Benchmarks, always reported beside every strategy:
  buy_hold_ew   initial equal weight, never rebalanced (drift)
  cash          0% return

Method / no-lookahead rules:
  - Signals use data up to close of day t; target weights apply to the
    return of day t+1 onward. Monthly signals are formed at month-end
    close and apply from the next trading day.
  - Costs: charged on turnover = sum |target weight - drifted weight|
    (buys + sells), at a per-side rate. Sensitivity: 0/10/25/50 bps.
    Headline rate is 10 bps per side (0.10%, matching the earlier engines).
  - Walk-forward folds: rolling 3-year train / 1-year test, stepping
    1 year. Parameters are FIXED, so "train" fits nothing; folds exist to
    show year-by-year out-of-sample stability, not to select parameters.
    Selecting the best fold/strategy afterwards is multiple testing:
    5 strategies x 3 universes = 15 trials here, on top of every method
    already published in this repo. A winner among 15+ trials needs a
    much higher bar than a single pre-registered test.
  - Yahoo closes are not dividend-adjusted, understating buy-and-hold
    total return. Survivorship bias: universes are today's large caps.
  - Daily close-to-close returns; execution at close is an approximation.

Usage:
  python3 fetch_data.py --extensive
  python3 research/walkforward.py            # writes research/results/
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE, "extensive", "data")
RES_DIR = os.path.join(BASE, "research", "results")

UNIVERSES = {
    "INDIA": ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "SBIN.NS",
              "ITC.NS", "MARUTI.NS", "LT.NS", "HINDUNILVR.NS", "BAJFINANCE.NS"],
    "US": ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "JPM", "JNJ",
           "XOM", "PG"],
    "ETF": ["SPY", "QQQ", "DIA", "IWM", "VTI", "EFA", "GLD", "TLT"],
}
COST_BPS = [0, 10, 25, 50]
HEADLINE_BPS = 10
WARMUP = 252  # longest lookback (252d momentum / SMA200)


# ------------------------------------------------------------------ data
def load_prices(tickers: list[str]) -> pd.DataFrame:
    frames = {}
    for t in tickers:
        path = os.path.join(DATA_DIR, f"{t}.csv")
        if not os.path.exists(path):
            raise SystemExit(f"missing {path}; run: python3 fetch_data.py --extensive")
        df = pd.read_csv(path, parse_dates=["date"]).set_index("date")
        frames[t] = df["close"]
    prices = pd.DataFrame(frames).dropna()
    if len(prices) < WARMUP + 252:
        raise SystemExit(f"only {len(prices)} aligned rows, refusing")
    return prices


# ------------------------------------------------------- target weights
# Every function returns a DataFrame of target weights indexed by the
# SIGNAL date (close t). simulate() lags them one day, so weights earn
# returns from t+1. Cash weight = 1 - row sum.
def w_momentum(prices: pd.DataFrame, lookback: int, top_n: int,
               trend_filter: bool = False) -> pd.DataFrame:
    mom = prices / prices.shift(lookback) - 1
    sma200 = prices.rolling(200).mean()
    weights = pd.DataFrame(0.0, index=prices.index, columns=prices.columns)
    month_ends = prices.groupby([prices.index.year, prices.index.month]).tail(1).index
    current = pd.Series(0.0, index=prices.columns)
    for date in prices.index:
        if date in month_ends and mom.loc[date].notna().all():
            ranked = mom.loc[date].sort_values(ascending=False).index[:top_n]
            current = pd.Series(0.0, index=prices.columns)
            for t in ranked:
                if trend_filter and not prices.loc[date, t] > sma200.loc[date, t]:
                    continue  # slot stays in cash
                current[t] = 1.0 / top_n
        weights.loc[date] = current
    return weights


def w_trend_vol(prices: pd.DataFrame, vol_target: float = 0.10) -> pd.DataFrame:
    rets = prices.pct_change()
    basket_ret = rets.mean(axis=1)  # equal-weight, daily rebalanced proxy
    index = (1 + basket_ret.fillna(0)).cumprod()
    above = index > index.rolling(200).mean()
    realised = basket_ret.rolling(60).std() * np.sqrt(252)
    exposure = (vol_target / realised).clip(upper=1.0).where(above, 0.0)
    exposure = exposure.fillna(0.0)
    return pd.DataFrame(
        np.outer(exposure, np.ones(len(prices.columns)) / len(prices.columns)),
        index=prices.index, columns=prices.columns)


def w_rsi_regime(prices: pd.DataFrame) -> pd.DataFrame:
    delta = prices.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rsi = 100 - 100 / (1 + gain / loss.replace(0, np.nan))
    qualifies = (rsi < 30) & (prices > prices.rolling(200).mean())
    counts = qualifies.sum(axis=1).replace(0, np.nan)
    return qualifies.div(counts, axis=0).fillna(0.0)


STRATEGIES = {
    "mom_top3_126": lambda p: w_momentum(p, 126, 3),
    "mom_top3_126_trend": lambda p: w_momentum(p, 126, 3, trend_filter=True),
    "mom_top5_252": lambda p: w_momentum(p, 252, 5),
    "trend_vol10": w_trend_vol,
    "rsi2_regime": w_rsi_regime,
}


# ------------------------------------------------------------- simulate
def simulate(prices: pd.DataFrame, target: pd.DataFrame,
             cost_bps: float) -> tuple[pd.Series, pd.Series]:
    """Daily portfolio returns and turnover. Target weights are lagged
    one day (signal close t -> earns return t+1); weights drift with
    prices between rebalances; costs charged when target changes."""
    rets = prices.pct_change().fillna(0.0)
    lagged = target.shift(1).fillna(0.0)
    port_ret = pd.Series(0.0, index=prices.index)
    turnover = pd.Series(0.0, index=prices.index)
    held = np.zeros(len(prices.columns))  # drifted weights actually held
    for i, date in enumerate(prices.index):
        want = lagged.iloc[i].to_numpy(dtype=float)
        turn = np.abs(want - held).sum()
        cost = turn * cost_bps / 10_000.0
        r = rets.iloc[i].to_numpy(dtype=float)
        gross = float(want @ r)
        port_ret.iloc[i] = gross - cost
        turnover.iloc[i] = turn
        # drift held weights to end of day
        grown = want * (1 + r)
        total = grown.sum() + (1 - want.sum())
        held = grown / total if total > 0 else grown
    return port_ret, turnover


def buy_hold_ew(prices: pd.DataFrame) -> pd.Series:
    """Initial equal weight at first evaluated close, never rebalanced."""
    start = prices.iloc[WARMUP]
    shares = (1.0 / len(prices.columns)) / start
    equity = prices @ shares
    equity.iloc[:WARMUP] = equity.iloc[WARMUP]
    return equity.pct_change().fillna(0.0)


# -------------------------------------------------------------- metrics
def metrics(daily: pd.Series, turnover: pd.Series | None = None) -> dict:
    daily = daily.dropna()
    if len(daily) == 0:
        return {}
    equity = (1 + daily).cumprod()
    years = len(daily) / 252.0
    total = float(equity.iloc[-1] - 1)
    cagr = float(equity.iloc[-1] ** (1 / years) - 1) if years > 0 else 0.0
    vol = float(daily.std() * np.sqrt(252))
    sharpe = float(daily.mean() / daily.std() * np.sqrt(252)) if daily.std() > 0 else 0.0
    max_dd = float((equity / equity.cummax() - 1).min())
    try:  # pandas >= 2.2 renamed the month-end alias "M" -> "ME"
        monthly = (1 + daily).resample("ME").prod() - 1
    except ValueError:
        monthly = (1 + daily).resample("M").prod() - 1
    out = {
        "total_return_pct": round(total * 100, 2),
        "cagr_pct": round(cagr * 100, 2),
        "sharpe": round(sharpe, 3),
        "vol_pct": round(vol * 100, 2),
        "max_drawdown_pct": round(max_dd * 100, 2),
        "hit_rate_monthly_pct": round(float((monthly > 0).mean() * 100), 1),
        "days": int(len(daily)),
    }
    if turnover is not None:
        out["turnover_per_year"] = round(float(turnover.sum() / years), 2)
    return out


def folds(index: pd.DatetimeIndex) -> list[tuple[str, pd.Timestamp, pd.Timestamp]]:
    """Rolling 3y train / 1y test. Parameters fixed; test years are the
    out-of-sample record. First test year starts after warmup + 3y."""
    start_year = index[WARMUP].year + 3
    out = []
    for y in range(start_year, index[-1].year + 1):
        lo, hi = pd.Timestamp(y, 1, 1), pd.Timestamp(y, 12, 31)
        if index[(index >= lo) & (index <= hi)].size >= 100:
            out.append((f"{y}", lo, hi))
    return out


# ------------------------------------------------------------------ run
def run() -> dict:
    results: dict = {"cost_bps_headline": HEADLINE_BPS, "universes": {}}
    for uname, tickers in UNIVERSES.items():
        prices = load_prices(tickers)
        eval_idx = prices.index[WARMUP:]
        bench = buy_hold_ew(prices).loc[eval_idx]
        entry = {
            "tickers": tickers,
            "data_start": str(prices.index[0].date()),
            "data_end": str(prices.index[-1].date()),
            "eval_start": str(eval_idx[0].date()),
            "benchmarks": {
                "buy_hold_ew": metrics(bench),
                "cash": metrics(pd.Series(0.0, index=eval_idx)),
            },
            "strategies": {},
        }
        fold_list = folds(prices.index)
        entry["fold_years"] = [f[0] for f in fold_list]
        bench_folds = {name: metrics(bench.loc[lo:hi]) for name, lo, hi in fold_list}
        entry["benchmarks"]["buy_hold_ew_folds"] = bench_folds
        for sname, fn in STRATEGIES.items():
            target = fn(prices)
            daily, turn = simulate(prices, target, HEADLINE_BPS)
            daily, turn = daily.loc[eval_idx], turn.loc[eval_idx]
            sensitivity = {}
            for bps in COST_BPS:
                d, _ = simulate(prices, target, bps)
                sensitivity[str(bps)] = metrics(d.loc[eval_idx])["total_return_pct"]
            entry["strategies"][sname] = {
                "headline_10bps": metrics(daily, turn),
                "cost_sensitivity_total_return_pct": sensitivity,
                "folds": {name: metrics(daily.loc[lo:hi], turn.loc[lo:hi])
                          for name, lo, hi in fold_list},
                "beats_benchmark_total": bool(
                    metrics(daily)["total_return_pct"]
                    > entry["benchmarks"]["buy_hold_ew"]["total_return_pct"]),
                "folds_beating_benchmark": int(sum(
                    metrics(daily.loc[lo:hi])["total_return_pct"]
                    > bench_folds[name]["total_return_pct"]
                    for name, lo, hi in fold_list)),
            }
        results["universes"][uname] = entry
        print(f"{uname}: {entry['data_start']}..{entry['data_end']} "
              f"eval from {entry['eval_start']}, folds {entry['fold_years']}")
        print(f"  buy_hold_ew total {entry['benchmarks']['buy_hold_ew']['total_return_pct']}% "
              f"CAGR {entry['benchmarks']['buy_hold_ew']['cagr_pct']}% "
              f"Sharpe {entry['benchmarks']['buy_hold_ew']['sharpe']} "
              f"maxDD {entry['benchmarks']['buy_hold_ew']['max_drawdown_pct']}%")
        for sname, s in entry["strategies"].items():
            h = s["headline_10bps"]
            print(f"  {sname:22s} total {h['total_return_pct']:9.2f}% "
                  f"CAGR {h['cagr_pct']:6.2f}% Sharpe {h['sharpe']:.3f} "
                  f"maxDD {h['max_drawdown_pct']:7.2f}% turn/yr {h['turnover_per_year']:5.2f} "
                  f"folds>bench {s['folds_beating_benchmark']}/{len(fold_list)} "
                  f"costs {s['cost_sensitivity_total_return_pct']}")
    os.makedirs(RES_DIR, exist_ok=True)
    with open(os.path.join(RES_DIR, "walkforward_summary.json"), "w") as f:
        json.dump(results, f, indent=2)
    return results


if __name__ == "__main__":
    run()
    sys.exit(0)
