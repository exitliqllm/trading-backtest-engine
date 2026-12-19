"""Multi-strategy trading engine — extensive backtest on real Yahoo OHLC.

Scope: Pat asked 2026-12-01, after the single-method BNF backtest
(-6.63% vs +18.37% buy-and-hold), to "use all the best methods
available" and backtest extensively. This is that engine.

What "best methods" means here — a curated set of canonical,
published, reproducible methods, NOT a secret edge, NOT optimised
to fit this dataset:
  S1 bnf_trend_4_12   BNF risk rules + SMA20>50 trend (baseline, prev build)
  S2 trend_atr        SMA20>50 trend, 1% risk, 2xATR stop, 2R target, 20d max
  S3 golden_cross     SMA50>SMA200, hold until cross down, 2xATR stop, trail 3xATR
  S4 momentum_126     126d return >10% and Close>SMA200, 1% risk, 2xATR stop, 2R, 20d
  S5 bnf_dip          BNF's reported style: Close <= 0.80 x SMA25 (20% below),
                      exit +8% / SMA25 reclaim / 10d, 1% risk, 2xATR stop
  S6 rsi_meanrev      RSI14 < 30, exit RSI>55 / +5% / 10d, 1.5xATR stop, 1% risk
  S7 bollinger        Close < lower Bollinger(20,2), exit Close>SMA20 / 10d,
                      2xATR stop, 1% risk
  S8 donchian         Close > prior 20d high (Turtle breakout), 2xATR stop,
                      3R target, 20d max, 1% risk
  S9 macd_trend       MACD > signal and Close>SMA50, 2xATR stop, 2R, 20d, 1% risk
  S10 rotation        Monthly: top-3 by 126d return in universe, equal weight,
                      rebalance monthly (portfolio-level, separate engine)
  BENCH buy_hold      Buy at first evaluated close, hold to end, no fees

Risk sizing, all single-ticker runs:
  - Per-trade position cap 50% of starting capital (BNF Rule 1, applied
    to every strategy so results are comparable).
  - Risk budget per trade: BNF 2% (S1 only), all others 1% of starting
    capital. qty = risk_budget / per-share risk, capped by 50% / entry.
  - Daily-loss halt (BNF Rule 2): a full-budget stop-out blocks new
    entries the next trading day. Applied to S1-S9.
  - Fees 0.10% per side (0.20% round trip). No dividends, no slippage
    beyond stop-at-stop / gap-at-open. Yahoo closes are NOT dividend
    adjusted, so buy-and-hold total return is understated for
    dividend payers — that biases AGAINST buy-and-hold, in the
    strategies' favour, and is stated, not hidden.
  - Entries: signal at close day t, enter next day open t+1. No lookahead.
  - Exits: intraday from daily OHLC, stop first if stop and target
    both hit the same day; gap below stop exits at open.

Universes (real Yahoo 10y, 2016-12-01 to 2026-11-30, dropped incomplete
last row):
  INDIA (INR, Rs 100,000 per ticker): RELIANCE.NS TCS.NS HDFCBANK.NS
    INFY.NS SBIN.NS ITC.NS TATAMOTORS.NS LT.NS HINDUNILVR.NS BAJFINANCE.NS
  US (USD, $100,000 per ticker): AAPL MSFT NVDA AMZN GOOGL META JPM JNJ XOM PG
  ETF (USD, $100,000 per ticker): SPY QQQ DIA IWM VTI EFA GLD TLT
Warm-up 200 trading days (SMA200). Evaluated from ~Sep 2017.
In-sample / out-of-sample split: 2024-01-01. IS = trades exiting
before 2024-01-01, OOS = on/after. Parameters were chosen BEFORE
running (canonical textbook values), not fitted to IS — the split is
still reported so a strategy that only works IS is visible.

Metrics per run: total return, CAGR, Sharpe (rf=0, daily), Sortino,
max drawdown, Calmar, win rate, profit factor, expectancy (R),
avg win / avg loss, trades, fees. Combined per strategy+universe
is the equal-capital sum across tickers in that universe.

If Yahoo fails for a ticker, the run FAILS for that ticker — no
synthetic/demo data anywhere.
"""
from __future__ import annotations

import csv
import json
import math
import os
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")
RES_DIR = os.path.join(BASE, "results")

UNIVERSES = {
    "INDIA": (["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "SBIN.NS",
               "ITC.NS", "MARUTI.NS", "LT.NS", "HINDUNILVR.NS", "BAJFINANCE.NS"], 100_000.0, "INR"),
    "US": (["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "JPM", "JNJ", "XOM", "PG"], 100_000.0, "USD"),
    "ETF": (["SPY", "QQQ", "DIA", "IWM", "VTI", "EFA", "GLD", "TLT"], 100_000.0, "USD"),
}
FEE = 0.001
WARMUP = 200
SPLIT = "2024-01-01"


# ---------------------------------------------------------------- data
def fetch_ohlc(ticker: str) -> pd.DataFrame:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=10y&interval=1d"
    r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    df = pd.DataFrame({
        "date": [datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat() for ts in res["timestamp"]],
        "open": q["open"], "high": q["high"], "low": q["low"],
        "close": q["close"], "volume": q["volume"]})
    df = df.dropna(subset=["open", "high", "low", "close"]).reset_index(drop=True)
    if len(df) < 500:
        raise RuntimeError(f"{ticker}: only {len(df)} Yahoo rows")
    return df


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    c = df["close"]
    df["sma20"] = c.rolling(20).mean()
    df["sma25"] = c.rolling(25).mean()
    df["sma50"] = c.rolling(50).mean()
    df["sma200"] = c.rolling(200).mean()
    df["ema12"] = c.ewm(span=12, adjust=False).mean()
    df["ema26"] = c.ewm(span=26, adjust=False).mean()
    df["macd"] = df["ema12"] - df["ema26"]
    df["macd_sig"] = df["macd"].ewm(span=9, adjust=False).mean()
    # RSI14 Wilder
    d = c.diff()
    gain = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    df["rsi14"] = 100 - 100 / (1 + gain / loss.replace(0, np.nan))
    # ATR14
    tr = pd.concat([(df["high"] - df["low"]), (df["high"] - c.shift(1)).abs(),
                    (df["low"] - c.shift(1)).abs()], axis=1).max(axis=1)
    df["atr14"] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    # Bollinger 20,2
    df["bb_mid"] = df["sma20"]
    sd = c.rolling(20).std()
    df["bb_low"] = df["sma20"] - 2 * sd
    df["bb_up"] = df["sma20"] + 2 * sd
    df["donch20"] = df["high"].shift(1).rolling(20).max()
    df["mom126"] = c / c.shift(126) - 1
    df["dip25"] = c / df["sma25"]
    return df


# ---------------------------------------------------------------- strategies
# Each strategy is a dict: entry(i, df) -> bool, plus exit params.
# stop/target are functions of entry price and ATR at entry.
STRATEGIES = {
    "S1_bnf_trend_4_12": dict(risk_pct=0.02, stop_pct=0.04, target_r=3.0, max_hold=10,
                              kind="trend_sma20_50"),
    "S2_trend_atr": dict(risk_pct=0.01, atr_stop=2.0, target_r=2.0, max_hold=20,
                         kind="trend_sma20_50"),
    "S3_golden_cross": dict(risk_pct=0.01, atr_stop=2.0, target_r=None, max_hold=250,
                            kind="golden_cross", trail_atr=3.0),
    "S4_momentum_126": dict(risk_pct=0.01, atr_stop=2.0, target_r=2.0, max_hold=20,
                            kind="momentum_126"),
    "S5_bnf_dip": dict(risk_pct=0.01, atr_stop=2.0, target_r=None, max_hold=10,
                       kind="bnf_dip", target_pct=0.08),
    "S6_rsi_meanrev": dict(risk_pct=0.01, atr_stop=1.5, target_r=None, max_hold=10,
                           kind="rsi_meanrev", target_pct=0.05),
    "S7_bollinger": dict(risk_pct=0.01, atr_stop=2.0, target_r=None, max_hold=10,
                         kind="bollinger"),
    "S8_donchian": dict(risk_pct=0.01, atr_stop=2.0, target_r=3.0, max_hold=20,
                        kind="donchian"),
    "S9_macd_trend": dict(risk_pct=0.01, atr_stop=2.0, target_r=2.0, max_hold=20,
                          kind="macd_trend"),
}


def entry_signal(kind: str, df: pd.DataFrame, i: int) -> bool:
    r = df.iloc[i]
    if kind == "trend_sma20_50":
        return bool(r["close"] > r["sma20"] > r["sma50"])
    if kind == "golden_cross":
        return bool(r["sma50"] > r["sma200"] and df.iloc[i - 1]["sma50"] <= df.iloc[i - 1]["sma200"])
    if kind == "momentum_126":
        return bool(r["mom126"] > 0.10 and r["close"] > r["sma200"])
    if kind == "bnf_dip":
        return bool(r["dip25"] <= 0.80)
    if kind == "rsi_meanrev":
        return bool(r["rsi14"] < 30)
    if kind == "bollinger":
        return bool(r["close"] < r["bb_low"])
    if kind == "donchian":
        return bool(r["close"] > r["donch20"])
    if kind == "macd_trend":
        return bool(r["macd"] > r["macd_sig"] and r["close"] > r["sma50"])
    return False


def close_exit(kind: str, df: pd.DataFrame, i: int, pos: dict) -> bool:
    """Close-based exits (checked after intraday stop/target)."""
    r = df.iloc[i]
    if kind == "golden_cross":
        return bool(r["sma50"] < r["sma200"])
    if kind == "bnf_dip":
        return bool(r["close"] >= r["sma25"] or r["close"] >= pos["entry"] * 1.08)
    if kind == "rsi_meanrev":
        return bool(r["rsi14"] > 55 or r["close"] >= pos["entry"] * 1.05)
    if kind == "bollinger":
        return bool(r["close"] > r["bb_mid"])
    return False


# ---------------------------------------------------------------- backtest one ticker
def run_single(df: pd.DataFrame, ticker: str, sname: str, spec: dict, capital: float):
    cols = {k: df[k].to_numpy() for k in
            ["open", "high", "low", "close", "atr14"]}
    dates = df["date"].to_numpy()
    cash = capital
    pos = None
    trades = []
    equity = []  # (date, value)
    halt_until = -1
    risk_budget = spec["risk_pct"] * capital
    for i in range(WARMUP, len(df)):
        # exits
        if pos is not None:
            o, h, l, cl = cols["open"][i], cols["high"][i], cols["low"][i], cols["close"][i]
            atr = cols["atr14"][i]
            # trailing stop for golden cross
            if spec.get("trail_atr") and not np.isnan(atr):
                pos["stop"] = max(pos["stop"], cl - spec["trail_atr"] * atr)
            exit_price, reason = None, None
            if o <= pos["stop"]:
                exit_price, reason = o, "gap-stop"
            elif l <= pos["stop"]:
                exit_price, reason = pos["stop"], "stop"
            elif pos["target"] is not None and h >= pos["target"]:
                exit_price, reason = pos["target"], "target"
            elif close_exit(spec["kind"], df, i, pos):
                exit_price, reason = cl, "signal-exit"
            elif i - pos["entry_idx"] >= spec["max_hold"]:
                exit_price, reason = cl, "time"
            elif i == len(df) - 1:
                exit_price, reason = cl, "end"
            if exit_price is not None:
                gross = pos["shares"] * (exit_price - pos["entry"])
                fee = pos["shares"] * (pos["entry"] + exit_price) * FEE
                pnl = gross - fee
                cash += pos["shares"] * exit_price * (1 - FEE)
                trades.append({**pos, "exit_date": dates[i], "exit_price": round(float(exit_price), 2),
                               "exit_reason": reason, "gross_pnl": round(float(gross), 2),
                               "fees": round(float(fee), 2), "pnl": round(float(pnl), 2),
                               "hold_days": int(i - pos["entry_idx"])})
                if pnl <= -risk_budget * 0.95:
                    halt_until = i + 1
                pos = None
            # fall through to equity recording (no entry same day as exit)
            equity.append((dates[i], cash + (pos["shares"] * cl if pos else 0.0)))
            continue
        # entries
        if i >= len(df) - 1 or i <= halt_until:
            equity.append((dates[i], cash))
            continue
        if not entry_signal(spec["kind"], df, i):
            equity.append((dates[i], cash))
            continue
        entry = float(cols["open"][i + 1])
        atr_e = float(cols["atr14"][i])
        if np.isnan(atr_e) or atr_e <= 0:
            equity.append((dates[i], cash))
            continue
        if "stop_pct" in spec:
            risk_share = entry * spec["stop_pct"]
            stop = entry * (1 - spec["stop_pct"])
        else:
            risk_share = spec["atr_stop"] * atr_e
            stop = entry - risk_share
        if risk_share <= 0:
            equity.append((dates[i], cash))
            continue
        target = None
        if spec.get("target_r") is not None:
            target = entry + spec["target_r"] * risk_share
        qty = int(risk_budget // risk_share)
        qty = min(qty, int((0.50 * capital) // entry))
        if qty <= 0:
            equity.append((dates[i], cash))
            continue
        cost = qty * entry
        buy_fee = cost * FEE
        if cost + buy_fee > cash:
            equity.append((dates[i], cash))
            continue
        cash -= cost + buy_fee
        pos = {"ticker": ticker, "strategy": sname, "shares": qty, "entry": entry,
               "stop": round(float(stop), 2), "target": round(float(target), 2) if target else None,
               "entry_date": dates[i + 1], "entry_idx": i + 1,
               "position_value": round(cost, 2), "risk_planned": round(qty * risk_share, 2),
               "buy_fee": round(float(buy_fee), 2)}
        equity.append((dates[i], cash + pos["shares"] * float(cols["close"][i])))
    if pos is not None:  # safety
        cl = float(cols["close"][-1])
        gross = pos["shares"] * (cl - pos["entry"])
        fee = pos["shares"] * (pos["entry"] + cl) * FEE
        cash += pos["shares"] * cl * (1 - FEE)
        trades.append({**pos, "exit_date": dates[-1], "exit_price": round(cl, 2),
                       "exit_reason": "end", "gross_pnl": round(float(gross), 2),
                       "fees": round(float(fee), 2), "pnl": round(float(gross - fee), 2),
                       "hold_days": int(len(df) - 1 - pos["entry_idx"])})
    return trades, equity, cash


def run_buy_hold(df: pd.DataFrame, ticker: str, capital: float):
    entry_idx = WARMUP
    entry = float(df["close"].iloc[entry_idx])
    shares = int((0.50 * capital) // entry)  # same 50% cap, for comparability? No:
    # Benchmark should be fully invested for a fair B&H: use 100% capital.
    shares = int(capital // entry)
    final = shares * float(df["close"].iloc[-1]) + (capital - shares * entry)
    eq = [(d, capital * float(c) / entry) for d, c in zip(df["date"].iloc[WARMUP:], df["close"].iloc[WARMUP:])]
    return {"ticker": ticker, "strategy": "BENCH_buy_hold", "trade_count": 1,
            "final_cash": round(final, 2),
            "return_pct": round((final / capital - 1) * 100, 2)}, eq


def metrics(equity, capital, trades, freq="daily"):
    """freq='daily': annualise with sqrt(252), years=len/252.
    freq='monthly': annualise with sqrt(12), years from actual dates.
    Monthly Sharpe/CAGR were previously inflated by treating monthly
    points as daily — fixed 2026-12-01."""
    vals = np.array([v for _, v in equity], dtype=float)
    if len(vals) < 2:
        return {}
    rets = np.diff(vals) / vals[:-1]
    rets = rets[np.isfinite(rets)]
    if freq == "monthly":
        per_year = 12
        # years from actual first/last dates
        from datetime import date as _date
        d0 = _date.fromisoformat(str(equity[0][0])); d1 = _date.fromisoformat(str(equity[-1][0]))
        years = max((d1 - d0).days / 365.25, 0.1)
    else:
        per_year = 252
        years = len(vals) / 252
    total = vals[-1] / capital - 1
    cagr = (vals[-1] / capital) ** (1 / years) - 1 if years > 0 else 0.0
    vol = float(np.std(rets) * math.sqrt(per_year)) if len(rets) > 1 else 0.0
    sharpe = float(np.mean(rets) / np.std(rets) * math.sqrt(per_year)) if len(rets) > 1 and np.std(rets) > 0 else 0.0
    downside = rets[rets < 0]
    sortino = float(np.mean(rets) / np.std(downside) * math.sqrt(per_year)) if len(downside) > 1 and np.std(downside) > 0 else 0.0
    peak = np.maximum.accumulate(vals)
    dd = (vals - peak) / peak
    maxdd = float(np.min(dd))
    wins = [t for t in trades if t["pnl"] > 0]
    losses = [t for t in trades if t["pnl"] <= 0]
    gross_w = sum(t["pnl"] for t in wins)
    gross_l = abs(sum(t["pnl"] for t in losses))
    pf = round(gross_w / gross_l, 2) if gross_l > 0 else None
    r_mults = [t["pnl"] / t["risk_planned"] for t in trades if t.get("risk_planned", 0) > 0]
    return {"total_return_pct": round(float(total * 100), 2),
            "cagr_pct": round(float(cagr * 100), 2),
            "sharpe": round(sharpe, 2), "sortino": round(sortino, 2),
            "max_drawdown_pct": round(float(maxdd * 100), 2),
            "calmar": round(float(cagr / abs(maxdd)), 2) if maxdd != 0 else None,
            "vol_pct": round(vol * 100, 2),
            "trade_count": len(trades), "wins": len(wins),
            "win_rate_pct": round(100 * len(wins) / len(trades), 1) if trades else 0.0,
            "profit_factor": pf,
            "expectancy_R": round(float(np.mean(r_mults)), 3) if r_mults else 0.0,
            "avg_win": round(float(np.mean([t["pnl"] for t in wins])), 2) if wins else 0.0,
            "avg_loss": round(float(np.mean([t["pnl"] for t in losses])), 2) if losses else 0.0,
            "total_fees": round(float(sum(t["fees"] for t in trades)), 2),
            "final_cash": round(float(vals[-1]), 2)}


def split_stats(trades, capital):
    out = {}
    for label, cond in [("IS_pre2024", lambda d: d < SPLIT), ("OOS_2024plus", lambda d: d >= SPLIT)]:
        sub = [t for t in trades if cond(t["exit_date"])]
        wins = [t for t in sub if t["pnl"] > 0]
        out[label] = {"trades": len(sub), "wins": len(wins),
                      "win_rate_pct": round(100 * len(wins) / len(sub), 1) if sub else 0.0,
                      "pnl": round(float(sum(t["pnl"] for t in sub)), 2),
                      "return_on_capital_pct": round(float(sum(t["pnl"] for t in sub) / capital * 100), 2)}
    return out


# ---------------------------------------------------------------- rotation (portfolio-level)
def run_rotation(universe_df: dict, capital: float):
    """Monthly top-3 by 126d return, equal weight, rebalance at month-end close.
    Returns (trades, equity). One 'trade' per ticker per month held."""
    # Build monthly calendar from first ticker
    tickers = list(universe_df.keys())
    dates = universe_df[tickers[0]]["date"].to_numpy()
    closes = {t: universe_df[t]["close"].to_numpy() for t in tickers}
    # month-end indices: last trading day of each calendar month
    months = {}
    for i, d in enumerate(dates):
        months[d[:7]] = i
    month_ends = sorted(months.values())
    cash = capital
    holdings = {}  # ticker -> shares
    equity = []
    trades = []
    prev_month_end = None
    for idx_pos, me in enumerate(month_ends):
        if me < WARMUP:
            continue
        # value holdings at this month-end close, then rebalance
        value = cash + sum(sh * closes[t][me] for t, sh in holdings.items())
        equity.append((dates[me], value))
        # rank by 126d return at me
        ranked = []
        for t in tickers:
            if me >= 126:
                r = closes[t][me] / closes[t][me - 126] - 1
                ranked.append((r, t))
        ranked.sort(reverse=True)
        top3 = [t for _, t in ranked[:3]]
        # Sell all at month-end close, net of 0.10% sell fee, then buy
        # top-3 at the SAME month-end close (academic month-end execution;
        # in real life you would trade at the next open — this is a
        # stated approximation, not a live fill). Buy fee 0.10% per side.
        sell_value = sum(sh * closes[t][me] for t, sh in holdings.items())
        cash = cash + sell_value * (1 - FEE)
        total_fees = sell_value * FEE
        holdings = {}
        per = cash / 3
        for t in top3:
            price = float(closes[t][me])
            sh = int(per * (1 - FEE) // price)
            if sh <= 0:
                continue
            cost = sh * price
            buy_fee = cost * FEE
            total_fees += buy_fee
            cash -= cost + buy_fee
            holdings[t] = sh
            trades.append({"ticker": t, "strategy": "S10_rotation", "shares": sh,
                           "entry": price, "entry_date": dates[me], "exit_date": dates[me],
                           "exit_price": price, "exit_reason": "rotation-month",
                           "pnl": 0.0, "fees": round(float(buy_fee), 2), "risk_planned": 0.0,
                           "position_value": round(cost, 2), "hold_days": 21})
        # deduct the sell-side fee already accounted above from cash once:
        # (sell_value*(1-FEE) already netted it, so do not subtract again)
    # final value
    if holdings:
        last = len(dates) - 1
        value = cash + sum(sh * closes[t][last] for t, sh in holdings.items())
        equity.append((dates[last], value))
    return trades, equity, (equity[-1][1] if equity else capital)


# ---------------------------------------------------------------- main
def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(RES_DIR, exist_ok=True)
    summary = {"run_at": datetime.now().isoformat(timespec="seconds"),
               "fee_per_side": FEE, "warmup_days": WARMUP, "split": SPLIT,
               "method": "See engine.py header. Canonical pre-chosen parameters, no fitting.",
               "universes": {}}
    all_trades = []
    agg_equity_rows = []  # strategy, universe, date, mean_equity_pct
    for uname, (tickers, capital, ccy) in UNIVERSES.items():
        print(f"\n== {uname} ({ccy}) ==", flush=True)
        dfs = {}
        for t in tickers:
            path = os.path.join(DATA_DIR, f"{t}.csv")
            if os.path.exists(path):
                df = pd.read_csv(path)
            else:
                df = fetch_ohlc(t)
                df.to_csv(path, index=False)
            df = add_indicators(df)
            dfs[t] = df
            print(f" {t}: {len(df)} rows {df['date'].iloc[0]} to {df['date'].iloc[-1]}", flush=True)
        uni = {"currency": ccy, "capital_per_ticker": capital, "strategies": {}}
        # single-ticker strategies
        for sname, spec in STRATEGIES.items():
            per_ticker = []
            combined_trades = []
            # aggregate equity: mean across tickers, normalised to 100
            eq_by_ticker = []
            for t in tickers:
                trades, equity, final = run_single(dfs[t], t, sname, spec, capital)
                for tr in trades:
                    tr["universe"] = uname
                    all_trades.append(tr)
                    combined_trades.append(tr)
                m = metrics(equity, capital, trades)
                m["ticker"] = t
                m["split"] = split_stats(trades, capital)
                per_ticker.append(m)
                eq_by_ticker.append(equity)
            # combined metrics: sum cash
            comb_final = sum(m["final_cash"] for m in per_ticker)
            comb_cap = capital * len(tickers)
            # combined equity curve (mean of normalised)
            # align by date (all same calendar per universe except US/India holidays differ slightly — use first ticker dates, interpolate by last value)
            comb_eq = []
            for idx, (d, _) in enumerate(eq_by_ticker[0]):
                vals = []
                for eq in eq_by_ticker:
                    # find value on/before d
                    v = eq[min(idx, len(eq) - 1)][1] if idx < len(eq) else eq[-1][1]
                    vals.append(v / capital * 100)
                comb_eq.append((d, float(np.mean(vals))))
                agg_equity_rows.append({"strategy": sname, "universe": uname, "date": d,
                                        "mean_equity_pct": round(float(np.mean(vals)), 2)})
            comb_trades = combined_trades
            cm = metrics([(d, v / 100 * capital) for d, v in comb_eq], capital, comb_trades)
            # metrics() final_cash is wrong for normalised curve; override
            cm["final_cash"] = round(comb_final, 2)
            cm["total_return_pct"] = round((comb_final / comb_cap - 1) * 100, 2)
            cm["split"] = split_stats(comb_trades, comb_cap)
            uni["strategies"][sname] = {"per_ticker": per_ticker, "combined": cm}
            print(f" {sname}: {cm['total_return_pct']:+.2f}% CAGR {cm['cagr_pct']:+.2f}% "
                  f"Sharpe {cm['sharpe']} MaxDD {cm['max_drawdown_pct']}% "
                  f"{cm['trade_count']} trades {cm['win_rate_pct']}% wins expR {cm['expectancy_R']}", flush=True)
        # buy-and-hold, with real daily metrics (CAGR/Sharpe/MaxDD)
        bh_per, bh_finals, bh_eqs = [], 0.0, []
        for t in tickers:
            r, eq = run_buy_hold(dfs[t], t, capital)
            m = metrics(eq, capital, [])
            r.update({"cagr_pct": m.get("cagr_pct"), "sharpe": m.get("sharpe"),
                      "max_drawdown_pct": m.get("max_drawdown_pct")})
            bh_per.append(r)
            bh_finals += r["final_cash"]
            bh_eqs.append(eq)
        bh_comb = round((bh_finals / (capital * len(tickers)) - 1) * 100, 2)
        # combined B&H equity: mean normalised daily equity
        bh_comb_eq = []
        for idx, (d, _) in enumerate(bh_eqs[0]):
            vals = [eq[min(idx, len(eq) - 1)][1] / capital * 100 for eq in bh_eqs]
            bh_comb_eq.append((d, float(np.mean(vals))))
        bh_cm = metrics([(d, v / 100 * capital) for d, v in bh_comb_eq], capital, [])
        bh_cm["final_cash"] = round(bh_finals, 2)
        bh_cm["total_return_pct"] = bh_comb
        bh_cm["trade_count"] = len(tickers)
        uni["strategies"]["BENCH_buy_hold"] = {"per_ticker": bh_per, "combined": bh_cm}
        print(f" BENCH_buy_hold: {bh_comb:+.2f}% CAGR {bh_cm.get('cagr_pct')}% "
              f"Sharpe {bh_cm.get('sharpe')} MaxDD {bh_cm.get('max_drawdown_pct')}%", flush=True)
        # rotation — monthly metrics (sqrt(12), CAGR from actual dates)
        rtrades, req, rfinal = run_rotation(dfs, capital * len(tickers))
        rmetrics = metrics(req, capital * len(tickers), [], freq="monthly")
        rmetrics["final_cash"] = round(float(rfinal), 2)
        rmetrics["total_return_pct"] = round((rfinal / (capital * len(tickers)) - 1) * 100, 2)
        rmetrics["trade_count"] = len(rtrades)
        uni["strategies"]["S10_rotation"] = {"combined": rmetrics, "per_ticker": []}
        print(f" S10_rotation: {rmetrics['total_return_pct']:+.2f}% Sharpe {rmetrics.get('sharpe')} "
              f"MaxDD {rmetrics.get('max_drawdown_pct')}% months {len(rtrades)}", flush=True)
        summary["universes"][uname] = uni

    with open(os.path.join(RES_DIR, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
    if all_trades:
        with open(os.path.join(RES_DIR, "trades.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(all_trades[0].keys()))
            w.writeheader()
            w.writerows(all_trades)
    with open(os.path.join(RES_DIR, "equity.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["strategy", "universe", "date", "mean_equity_pct"])
        w.writeheader()
        w.writerows(agg_equity_rows)
    print(f"\nSaved: {RES_DIR}/summary.json, trades.csv ({len(all_trades)} trades), equity.csv ({len(agg_equity_rows)} rows)")


if __name__ == "__main__":
    main()
