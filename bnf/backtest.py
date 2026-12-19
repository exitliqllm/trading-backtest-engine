"""BNF risk-management system — backtest on real Yahoo Finance OHLC data.

Reel: instagram.com/reel/DgXX94Jxvk_ — @tradinggaintg (Faizan Khan),
posted 2026-11-30. Takashi Kotegawa (BNF) story, 4 rules:
  1. Trade with only 50% of capital, keep 50% as backup.
  2. Max loss per day = 2%. Hit it, close the screen.
  3. Position sizing: Quantity = Daily loss / Stop loss (per share).
  4. Risk:reward 1:3. Lose 10 points, make 30.

What the reel does NOT give: any entry signal. A risk system alone
cannot be backtested — you need a rule for WHEN to buy. So this test
uses a simple, mechanical, fully disclosed trend entry (below) and
tests the RISK rules under it. It does NOT claim BNF used this entry.
Any edge (or lack of it) here comes from entry + risk rules together.

Implemented system (primary variant, "BNF-4/12"):
  Capital per ticker: Rs 100,000 (reel example), tested independently
    per ticker, 1 position at a time per ticker. A real single Rs 1L
    account cannot run all 5 tickers at once at Rs 50k each — the
    per-ticker view tests the rules, not a runnable Rs 1L portfolio.
  Rule 1: position value <= Rs 50,000.
  Rule 2: daily loss budget = 2% of Rs 100,000 = Rs 2,000. A stop-out
    that loses the full budget blocks new entries the next trading day.
  Rule 3: qty = floor(min(daily_budget / per_share_risk,
                           50_000 / entry_price)).
  Rule 4: stop = entry - 4%, target = entry + 12% (1:3).
    Why 4%? With a 2% stop, risking Rs 2,000 needs a Rs 100,000
    position — double the 50% cap. 4% is the *minimum* stop that lets
    Rules 1+2+3 hold simultaneously on a Rs 50k position
    (50,000 x 4% = 2,000). Variant "tight-2/6" (stop 2%, target 6%)
    is run to show what happens when the reel's rules are taken
    literally with a tighter stop: the 50% cap binds and real risk
    per trade falls to ~Rs 1,000.
  Entry (disclosed, not BNF's): at the close, Close > SMA20 > SMA50.
    Enter at NEXT day's open. No lookahead: SMA uses closes up to
    today only.
  Exits (intraday, from daily OHLC — conservative): each day after
    entry, if Low <= stop -> exit at stop; elif High >= target ->
    exit at target. If both hit the same day, stop is assumed first.
    Else if held 10 trading days -> exit at that day's close.
    Data ends -> exit at last close.
  Fees: 0.10% on buy value + 0.10% on sell value (0.20% round trip),
    a proxy for Indian brokerage + STT + charges. A no-fee variant
    is run to isolate the fee drag.
  No dividends, no slippage beyond the stop-at-stop assumption,
  no taxes, no overnight gap beyond OHLC (a gap below the stop
  exits at the day's OPEN if open < stop — handled in code).

Benchmark: buy-and-hold, Rs 100,000 at first evaluated close, held
to last close, same ticker, no fees.

Output: results/summary.json, results/trades.csv, results/report.md
Data: results are only as real as the Yahoo download — every run
saves the raw OHLC CSVs under data/ and records rows/source/dates.
If Yahoo fails, the run FAILS LOUDLY. No demo / synthetic data.
"""
from __future__ import annotations

import csv
import json
import math
import os
import sys
from datetime import datetime, timezone

import requests

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")
RES_DIR = os.path.join(BASE, "results")

TICKERS = ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "SBIN.NS"]
CAPITAL = 100_000.0
DEPLOY_CAP = 50_000.0          # Rule 1
DAILY_BUDGET = 2_000.0         # Rule 2: 2% of 100,000
MAX_HOLD = 10                  # trading days
WARMUP = 50                    # SMA50 needs 50 closes


def fetch_ohlc(ticker: str):
    """Yahoo v8 chart API, 5y daily OHLC. Returns (rows, meta). No fallback."""
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=5y&interval=1d"
    r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    stamps = res["timestamp"]
    q = res["indicators"]["quote"][0]
    rows = []
    for ts, o, h, l, c, v in zip(stamps, q["open"], q["high"], q["low"], q["close"], q["volume"]):
        if c is None or o is None or h is None or l is None:
            continue
        d = datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat()
        rows.append({"date": d, "open": round(float(o), 2), "high": round(float(h), 2),
                     "low": round(float(l), 2), "close": round(float(c), 2),
                     "volume": int(v or 0)})
    if len(rows) < 200:
        raise RuntimeError(f"{ticker}: only {len(rows)} Yahoo rows, refusing to backtest")
    return rows, res.get("meta", {})


def sma(closes, n, end_idx):
    w = closes[max(0, end_idx - n + 1): end_idx + 1]
    return sum(w) / len(w) if len(w) == n else None


def run_ticker(ticker, rows, stop_pct, target_pct, fee_pct=0.001, use_cap=True):
    """One ticker, one variant. Returns dict with trades + stats."""
    closes = [r["close"] for r in rows]
    cash = CAPITAL
    position = None
    trades = []
    halt_until_idx = -1  # Rule 2 cool-off: no new entry on/before this idx
    signals = 0
    for i in range(WARMUP, len(rows)):
        # --- exits first, on today's OHLC (position entered earlier) ---
        if position is not None:
            row = rows[i]
            exit_price, reason = None, None
            # Gap below stop: exit at open (worse than stop, real world)
            if row["open"] <= position["stop"]:
                exit_price, reason = row["open"], "gap-stop"
            elif row["low"] <= position["stop"]:
                exit_price, reason = position["stop"], "stop"
            elif row["high"] >= position["target"]:
                exit_price, reason = position["target"], "target"
            elif i - position["entry_idx"] >= MAX_HOLD:
                exit_price, reason = row["close"], "time-10d"
            elif i == len(rows) - 1:
                exit_price, reason = row["close"], "end"
            if exit_price is not None:
                gross = position["shares"] * (exit_price - position["entry"])
                fee = position["shares"] * (position["entry"] + exit_price) * fee_pct
                pnl = gross - fee
                cash += position["shares"] * exit_price - position["shares"] * exit_price * fee_pct
                # cash accounting: entry already deducted buy fee at entry;
                # here add proceeds net of sell fee (buy fee handled below)
                trades.append({**position, "exit_date": row["date"], "exit_price": exit_price,
                               "exit_reason": reason, "gross_pnl": round(gross, 2),
                               "fees": round(fee, 2),
                               "pnl": round(pnl, 2),
                               "hold_days": i - position["entry_idx"]})
                # Rule 2: a full-budget loss halts entries tomorrow
                if trades[-1]["pnl"] <= -DAILY_BUDGET * 0.95:
                    halt_until_idx = i + 1
                position = None
            continue
        # --- entries: signal at today's close, enter tomorrow's open ---
        if i >= len(rows) - 1:
            break
        if i <= halt_until_idx:
            continue
        s20 = sma(closes, 20, i)
        s50 = sma(closes, 50, i)
        if s20 is None or s50 is None:
            continue
        if not (closes[i] > s20 > s50):
            continue
        signals += 1
        entry = rows[i + 1]["open"]
        risk_share = entry * stop_pct
        qty_by_risk = int(DAILY_BUDGET // risk_share) if risk_share > 0 else 0
        qty_by_cap = int(DEPLOY_CAP // entry) if use_cap else 10**9
        qty = min(qty_by_risk, qty_by_cap)
        if qty <= 0:
            continue
        cost = qty * entry
        buy_fee = cost * fee_pct
        if cost + buy_fee > cash:
            continue
        cash -= cost + buy_fee
        position = {"ticker": ticker, "shares": qty, "entry": entry,
                    "stop": round(entry * (1 - stop_pct), 2),
                    "target": round(entry * (1 + target_pct), 2),
                    "entry_date": rows[i + 1]["date"], "entry_idx": i + 1,
                    "position_value": round(cost, 2),
                    "risk_planned": round(qty * risk_share, 2),
                    "buy_fee": round(buy_fee, 2)}
    # safety: should have exited on last day; if not, force close
    if position is not None:
        row = rows[-1]
        gross = position["shares"] * (row["close"] - position["entry"])
        pnl = gross - position["buy_fee"] - position["shares"] * row["close"] * fee_pct
        cash += position["shares"] * row["close"] * (1 - fee_pct)
        trades.append({**position, "exit_date": row["date"], "exit_price": row["close"],
                       "exit_reason": "end", "gross_pnl": round(gross, 2),
                       "fees": round(position["buy_fee"] + position["shares"] * row["close"] * fee_pct, 2),
                       "pnl": round(pnl, 2), "hold_days": len(rows) - 1 - position["entry_idx"]})
    wins = [t for t in trades if t["pnl"] > 0]
    losses = [t for t in trades if t["pnl"] <= 0]
    # R-multiples: pnl / planned risk
    r_mults = [t["pnl"] / t["risk_planned"] for t in trades if t["risk_planned"] > 0]
    bh_entry = rows[WARMUP]["close"]
    bh_final = CAPITAL * rows[-1]["close"] / bh_entry
    return {"ticker": ticker, "window": f"{rows[WARMUP]['date']} to {rows[-1]['date']}",
            "rows": len(rows), "signals": signals, "trades": trades,
            "trade_count": len(trades), "wins": len(wins),
            "win_rate_pct": round(100 * len(wins) / len(trades), 1) if trades else 0.0,
            "avg_win": round(sum(t["pnl"] for t in wins) / len(wins), 2) if wins else 0.0,
            "avg_loss": round(sum(t["pnl"] for t in losses) / len(losses), 2) if losses else 0.0,
            "avg_R": round(sum(r_mults) / len(r_mults), 3) if r_mults else 0.0,
            "expectancy_R": round(sum(r_mults) / len(r_mults), 3) if r_mults else 0.0,
            "total_fees": round(sum(t["fees"] for t in trades), 2),
            "final_cash": round(cash, 2),
            "return_pct": round((cash / CAPITAL - 1) * 100, 2),
            "buy_hold_final": round(bh_final, 2),
            "buy_hold_return_pct": round((bh_final / CAPITAL - 1) * 100, 2),
            "max_trade_loss": round(min((t["pnl"] for t in trades), default=0), 2),
            "max_trade_win": round(max((t["pnl"] for t in trades), default=0), 2)}


VARIANTS = [
    ("bnf-4-12-fees", 0.04, 0.12, 0.001, True),
    ("bnf-4-12-nofee", 0.04, 0.12, 0.0, True),
    ("tight-2-6-fees", 0.02, 0.06, 0.001, True),
    ("nocap-4-12-fees", 0.04, 0.12, 0.001, False),
]


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(RES_DIR, exist_ok=True)
    all_data = {}
    for t in TICKERS:
        rows, meta = fetch_ohlc(t)
        all_data[t] = rows
        with open(os.path.join(DATA_DIR, f"{t}.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["date", "open", "high", "low", "close", "volume"])
            w.writeheader()
            w.writerows(rows)
        print(f"{t}: {len(rows)} rows {rows[0]['date']} to {rows[-1]['date']} "
              f"currency={meta.get('currency')} last_close={rows[-1]['close']}", flush=True)

    summary = {"run_at": datetime.now().isoformat(timespec="seconds"),
               "capital_per_ticker": CAPITAL, "tickers": TICKERS,
               "method": open(os.path.join(BASE, "backtest.py")).read().split('"""')[1].strip()[:2000],
               "variants": {}}
    all_trades = []
    for name, stop_pct, tgt_pct, fee, use_cap in VARIANTS:
        results = []
        for t in TICKERS:
            r = run_ticker(t, all_data[t], stop_pct, tgt_pct, fee, use_cap)
            trades = r.pop("trades")
            for tr in trades:
                tr["variant"] = name
                all_trades.append(tr)
            r["trades"] = len(trades)
            results.append(r)
        n = len(TICKERS)
        combined_final = sum(r["final_cash"] for r in results)
        combined_bh = sum(r["buy_hold_final"] for r in results)
        total_trades = sum(r["trade_count"] for r in results)
        total_wins = sum(r["wins"] for r in results)
        summary["variants"][name] = {
            "stop_pct": stop_pct, "target_pct": tgt_pct, "fee_per_side": fee,
            "cap_50pct": use_cap, "results": results,
            "combined": {"final": round(combined_final, 2),
                         "return_pct": round((combined_final / (CAPITAL * n) - 1) * 100, 2),
                         "buy_hold_final": round(combined_bh, 2),
                         "buy_hold_return_pct": round((combined_bh / (CAPITAL * n) - 1) * 100, 2),
                         "total_trades": total_trades, "total_wins": total_wins,
                         "win_rate_pct": round(100 * total_wins / total_trades, 1) if total_trades else 0.0,
                         "total_fees": round(sum(r["total_fees"] for r in results), 2)}}
        c = summary["variants"][name]["combined"]
        print(f"{name}: final Rs {c['final']:,.0f} ({c['return_pct']:+.2f}%) "
              f"vs B&H Rs {c['buy_hold_final']:,.0f} ({c['buy_hold_return_pct']:+.2f}%) | "
              f"{c['total_trades']} trades, {c['win_rate_pct']}% wins, fees Rs {c['total_fees']:,.0f}", flush=True)

    with open(os.path.join(RES_DIR, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
    with open(os.path.join(RES_DIR, "trades.csv"), "w", newline="") as f:
        if all_trades:
            w = csv.DictWriter(f, fieldnames=list(all_trades[0].keys()))
            w.writeheader()
            w.writerows(all_trades)
    print(f"Saved: {RES_DIR}/summary.json, trades.csv ({len(all_trades)} trades), data/*.csv")


if __name__ == "__main__":
    main()
