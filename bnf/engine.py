"""Multi-strategy engine — same risk rules, different entries, same real data.

Pat's follow-up (2026-12-01): "Not just this method use all the best
methods available use all the best methods available for trading and
build the engine and backtest backtest extensively."

What this is: one engine, one risk overlay, many entry families, all
run on the SAME data (Yahoo OHLC, 5 NSE large caps, 2021-12-01 to
2026-11-30, 1,235 rows each) so entries are compared fairly. Nothing
here is tuned per ticker. Paper only, no live orders.

RISK OVERLAY (held constant across every strategy, BNF rules):
  capital Rs 100,000 per ticker, position <= Rs 50,000, daily loss
  budget Rs 2,000, qty = min(2000 / per-share risk, 50000 / entry),
  stop = entry - 4%, target = entry + 12%, max hold 10 trading days,
  fees 0.10% per side, stop-first if stop and target hit the same day,
  gap below stop exits at the open, full-budget loss halts entries
  the next trading day. Enter at next day's open after the signal.

ENTRY FAMILIES (all computed from data up to the signal close only):
  trend       Close > SMA20 > SMA50
  dip10       Close <= 90% of SMA25 (BNF mean-reversion, scaled down:
              the literal 20-35% dip NEVER fires on these stocks)
  breakout20  Close > highest high of prior 20 days
  bollinger   Close < SMA20 - 2*std(20 closes)
  rsi30       RSI-14 < 30
  momentum20  20-day return > +5% and Close > SMA20
  sma_cross   SMA10 crosses above SMA20 today
CONTROL (risk overlay off, same entries):
  trend_nostop / dip_nostop: no stop/target, exit at 10-day close only.
  This isolates what the BNF risk rules add or cost.

SPLITS: trades are attributed by entry date to in-sample
(2022-01-01..2024-12-31) and out-of-sample (2025-01-01..2026-11-30).
A strategy that only works in-sample is flagged, not celebrated.

Run: python3 engine.py  -> results/engine_results.json
"""
from __future__ import annotations
import csv, json, math, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import backtest as bt

CAPITAL = 100_000.0

def sma(closes, n, i):
    w = closes[i-n+1:i+1]
    return sum(w)/len(w) if len(w) == n else None

def std(closes, n, i):
    w = closes[i-n+1:i+1]
    if len(w) < n: return None
    m = sum(w)/len(w)
    return math.sqrt(sum((x-m)**2 for x in w)/len(w))

def rsi(closes, i, n=14):
    if i < n: return None
    gains, losses = [], []
    for j in range(i-n+1, i+1):
        d = closes[j] - closes[j-1]
        gains.append(max(d, 0.0)); losses.append(max(-d, 0.0))
    ag = sum(gains)/n; al = sum(losses)/n
    return 100 - (100/(1+ag/al)) if al else 100.0

def signal(name, rows, closes, i):
    c = closes[i]
    if name == "trend":
        s20, s50 = sma(closes, 20, i), sma(closes, 50, i)
        return s20 is not None and s50 is not None and c > s20 > s50
    if name == "dip10":
        s25 = sma(closes, 25, i)
        return s25 is not None and c <= 0.90 * s25
    if name == "breakout20":
        if i < 20: return False
        return c > max(r["high"] for r in rows[i-20:i])
    if name == "bollinger":
        s20, sd = sma(closes, 20, i), std(closes, 20, i)
        return s20 is not None and sd is not None and c < s20 - 2*sd
    if name == "rsi30":
        v = rsi(closes, i)
        return v is not None and v < 30
    if name == "momentum20":
        if i < 20: return False
        s20 = sma(closes, 20, i)
        return s20 is not None and c > s20 and closes[i]/closes[i-20] - 1 > 0.05
    if name == "sma_cross":
        if i < 20: return False
        a_now, b_now = sma(closes, 10, i), sma(closes, 20, i)
        a_prev, b_prev = sma(closes, 10, i-1), sma(closes, 20, i-1)
        return None not in (a_now, b_now, a_prev, b_prev) and a_now > b_now and a_prev <= b_prev
    raise ValueError(name)

STRATEGIES = ["trend", "dip10", "breakout20", "bollinger", "rsi30", "momentum20", "sma_cross"]

def run(ticker, rows, strat, use_risk=True):
    closes = [r["close"] for r in rows]
    cash = CAPITAL
    position = None
    trades = []
    halt_until = -1
    signals = 0
    base = strat.replace("_nostop", "")
    for i in range(50, len(rows)):
        if position is not None:
            row = rows[i]
            exit_price, reason = None, None
            if use_risk:
                if row["open"] <= position["stop"]:
                    exit_price, reason = row["open"], "gap-stop"
                elif row["low"] <= position["stop"]:
                    exit_price, reason = position["stop"], "stop"
                elif row["high"] >= position["target"]:
                    exit_price, reason = position["target"], "target"
                elif i - position["entry_idx"] >= 10:
                    exit_price, reason = row["close"], "time-10d"
                elif i == len(rows) - 1:
                    exit_price, reason = row["close"], "end"
            else:
                if i - position["entry_idx"] >= 10 or i == len(rows) - 1:
                    exit_price, reason = row["close"], "time-10d" if i - position["entry_idx"] >= 10 else "end"
            if exit_price is not None:
                gross = position["shares"] * (exit_price - position["entry"])
                fee = position["shares"] * (position["entry"] + exit_price) * 0.001
                pnl = gross - fee
                cash += position["shares"] * exit_price * 0.999
                trades.append({**position, "exit_date": row["date"], "exit_price": exit_price,
                               "exit_reason": reason, "pnl": round(pnl, 2),
                               "hold_days": i - position["entry_idx"]})
                if pnl <= -bt.DAILY_BUDGET * 0.95:
                    halt_until = i + 1
                position = None
            continue
        if i >= len(rows) - 1 or i <= halt_until:
            continue
        if not signal(base, rows, closes, i):
            continue
        signals += 1
        entry = rows[i+1]["open"]
        if use_risk:
            risk_share = entry * 0.04
            qty = min(int(bt.DAILY_BUDGET // risk_share), int(bt.DEPLOY_CAP // entry))
            stop, target = round(entry*0.96, 2), round(entry*1.12, 2)
        else:
            qty = int(bt.DEPLOY_CAP // entry)
            stop, target = None, None
        if qty <= 0:
            continue
        cost = qty * entry
        buy_fee = cost * 0.001
        if cost + buy_fee > cash:
            continue
        cash -= cost + buy_fee
        position = {"ticker": ticker, "shares": qty, "entry": entry, "stop": stop,
                    "target": target, "entry_date": rows[i+1]["date"], "entry_idx": i+1,
                    "position_value": round(cost, 2),
                    "risk_planned": round(qty * (entry*0.04), 2) if use_risk else round(cost*0.04, 2)}
    if position is not None:
        row = rows[-1]
        pnl = position["shares"] * (row["close"] - position["entry"]) - position["shares"] * (position["entry"] + row["close"]) * 0.001
        cash += position["shares"] * row["close"] * 0.999
        trades.append({**position, "exit_date": row["date"], "exit_price": row["close"],
                       "exit_reason": "end", "pnl": round(pnl, 2), "hold_days": len(rows)-1-position["entry_idx"]})
    wins = [t for t in trades if t["pnl"] > 0]
    bh = CAPITAL * rows[-1]["close"] / rows[50]["close"]
    def period_pnl(lo, hi):
        return round(sum(t["pnl"] for t in trades if lo <= t["entry_date"] <= hi), 2)
    return {"ticker": ticker, "strategy": strat, "signals": signals,
            "trade_count": len(trades), "wins": len(wins),
            "win_rate_pct": round(100*len(wins)/len(trades), 1) if trades else 0.0,
            "final_cash": round(cash, 2), "return_pct": round((cash/CAPITAL-1)*100, 2),
            "buy_hold_return_pct": round((bh/CAPITAL-1)*100, 2),
            "avg_win": round(sum(t["pnl"] for t in wins)/len(wins), 2) if wins else 0.0,
            "avg_loss": round(sum(t["pnl"] for t in trades if t["pnl"] <= 0)/max(1, len(trades)-len(wins)), 2) if trades else 0.0,
            "is_pnl": period_pnl("2022-01-01", "2024-12-31"),
            "oos_pnl": period_pnl("2025-01-01", "2026-11-30"),
            "exits": dict(collections.Counter(t["exit_reason"] for t in trades)),
            "trades": trades}

def main():
    data = {}
    for t in bt.TICKERS:
        rows = list(csv.DictReader(open(os.path.join(bt.DATA_DIR, f"{t}.csv"))))
        for r in rows:
            for k in ("open", "high", "low", "close"): r[k] = float(r[k])
        data[t] = rows
    all_strats = STRATEGIES + ["trend_nostop", "dip10_nostop"]
    summary = {}
    for strat in all_strats:
        use_risk = not strat.endswith("_nostop")
        per = [run(t, data[t], strat, use_risk) for t in bt.TICKERS]
        tot_final = sum(p["final_cash"] for p in per)
        tot_tr = sum(p["trade_count"] for p in per)
        tot_w = sum(p["wins"] for p in per)
        tot_is = sum(p["is_pnl"] for p in per)
        tot_oos = sum(p["oos_pnl"] for p in per)
        summary[strat] = {
            "use_risk_overlay": use_risk,
            "combined_return_pct": round((tot_final/500000-1)*100, 2),
            "combined_final": round(tot_final, 2),
            "total_trades": tot_tr, "total_wins": tot_w,
            "win_rate_pct": round(100*tot_w/tot_tr, 1) if tot_tr else 0.0,
            "is_pnl_total": round(tot_is, 2), "oos_pnl_total": round(tot_oos, 2),
            "per_ticker": [{k: v for k, v in p.items() if k != "trades"} for p in per],
        }
        print(f"{strat:16} ret {(tot_final/500000-1)*100:+6.2f}%  trades {tot_tr:3} win% {100*tot_w/max(1,tot_tr):4.1f}  "
              f"IS Rs {tot_is:+9,.0f}  OOS Rs {tot_oos:+9,.0f}", flush=True)
    with open(os.path.join(bt.RES_DIR, "engine_results.json"), "w") as f:
        json.dump({"run_at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
                   "note": "Same data, same risk overlay, different entries. Buy-and-hold combined +18.37%.",
                   "strategies": summary}, f, indent=2)
    print("Saved results/engine_results.json")

if __name__ == "__main__":
    main()
