"""Mean-reversion variant: BNF's reported entry, scaled to large caps.

BNF's reported style: buy stocks 20-35% below their 25-day MA, sell
the rebound within days. On the 5 large-cap NSE stocks in data/*.csv
(2021-12-01 to 2026-11-30), that entry NEVER fires: deepest dip in
5 years is 15.7% below SMA25 (INFY, 2026-02-24). Zero days at <=80%.

So this variant tests the closest testable version on the same stocks:
entry when Close <= 90% of SMA25 (a 10% dip), same risk rules as the
primary backtest (50% cap, Rs 2,000 daily budget, 4% stop / 12%
target, 10d max hold, 0.2% round-trip fees), enter next open.
No lookahead. Run: python3 mean_reversion.py
"""
from __future__ import annotations
import csv, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import backtest as bt

def run_mr(ticker, rows, dip=0.90):
    closes = [r["close"] for r in rows]
    cash = bt.CAPITAL
    position = None
    trades = []
    halt_until = -1
    signals = 0
    for i in range(50, len(rows)):
        if position is not None:
            row = rows[i]
            exit_price, reason = None, None
            if row["open"] <= position["stop"]:
                exit_price, reason = row["open"], "gap-stop"
            elif row["low"] <= position["stop"]:
                exit_price, reason = position["stop"], "stop"
            elif row["high"] >= position["target"]:
                exit_price, reason = position["target"], "target"
            elif row["close"] >= position["sma25_at_entry"]:
                exit_price, reason = row["close"], "rebound-to-SMA25"
            elif i - position["entry_idx"] >= 10:
                exit_price, reason = row["close"], "time-10d"
            elif i == len(rows) - 1:
                exit_price, reason = row["close"], "end"
            if exit_price is not None:
                gross = position["shares"] * (exit_price - position["entry"])
                fee = position["shares"] * (position["entry"] + exit_price) * 0.001
                pnl = gross - fee
                cash += position["shares"] * exit_price * (1 - 0.001)
                trades.append({**position, "exit_date": row["date"], "exit_price": exit_price,
                               "exit_reason": reason, "pnl": round(pnl, 2),
                               "hold_days": i - position["entry_idx"]})
                if pnl <= -bt.DAILY_BUDGET * 0.95:
                    halt_until = i + 1
                position = None
            continue
        if i >= len(rows) - 1 or i <= halt_until:
            continue
        sma25 = sum(closes[i-24:i+1]) / 25
        if closes[i] / sma25 > dip:
            continue
        signals += 1
        entry = rows[i+1]["open"]
        risk_share = entry * 0.04
        qty = min(int(bt.DAILY_BUDGET // risk_share), int(bt.DEPLOY_CAP // entry))
        if qty <= 0:
            continue
        cost = qty * entry
        buy_fee = cost * 0.001
        if cost + buy_fee > cash:
            continue
        cash -= cost + buy_fee
        position = {"ticker": ticker, "shares": qty, "entry": entry,
                    "stop": round(entry * 0.96, 2), "target": round(entry * 1.12, 2),
                    "entry_date": rows[i+1]["date"], "entry_idx": i+1,
                    "position_value": round(cost, 2),
                    "risk_planned": round(qty * risk_share, 2),
                    "sma25_at_entry": round(sma25, 2), "dip_pct": round((1 - closes[i]/sma25)*100, 1)}
    if position is not None:
        row = rows[-1]
        pnl = position["shares"] * (row["close"] - position["entry"]) - position["shares"] * (position["entry"] + row["close"]) * 0.001
        cash += position["shares"] * row["close"] * 0.999
        trades.append({**position, "exit_date": row["date"], "exit_price": row["close"],
                       "exit_reason": "end", "pnl": round(pnl, 2), "hold_days": len(rows)-1-position["entry_idx"]})
    wins = [t for t in trades if t["pnl"] > 0]
    bh = bt.CAPITAL * rows[-1]["close"] / rows[50]["close"]
    return {"ticker": ticker, "signals": signals, "trade_count": len(trades),
            "wins": len(wins), "final_cash": round(cash, 2),
            "return_pct": round((cash/bt.CAPITAL-1)*100, 2),
            "buy_hold_return_pct": round((bh/bt.CAPITAL-1)*100, 2), "trades": trades}

def main():
    out = []
    all_trades = []
    for t in bt.TICKERS:
        rows = list(csv.DictReader(open(os.path.join(bt.DATA_DIR, f"{t}.csv"))))
        for r in rows:
            for k in ("open","high","low","close"): r[k] = float(r[k])
        r = run_mr(t, rows)
        all_trades += r["trades"]
        print(f"{t}: signals {r['signals']} trades {r['trade_count']} wins {r['wins']} "
              f"return {r['return_pct']:+.2f}% vs B&H {r['buy_hold_return_pct']:+.2f}%")
        out.append({k: v for k, v in r.items() if k != "trades"})
    tot = sum(o["final_cash"] for o in out)
    print(f"COMBINED: Rs {tot:,.0f} ({(tot/500000-1)*100:+.2f}%) on Rs 500,000, "
          f"{sum(o['trade_count'] for o in out)} trades, {sum(o['wins'] for o in out)} wins")
    import collections
    print("exits:", collections.Counter(tr["exit_reason"] for tr in all_trades))
    for tr in all_trades:
        print(f"  {tr['ticker']} {tr['entry_date']} dip {tr['dip_pct']}% entry {tr['entry']} -> "
              f"{tr['exit_date']} {tr['exit_price']} ({tr['exit_reason']}, {tr['hold_days']}d) pnl Rs {tr['pnl']:,.0f}")
    with open(os.path.join(bt.RES_DIR, "mean_reversion.json"), "w") as f:
        json.dump({"variant": "mean-reversion 10% dip, same risk rules", "per_ticker": out,
                   "combined_final": round(tot, 2),
                   "combined_return_pct": round((tot/500000-1)*100, 2),
                   "trades": all_trades}, f, indent=2)

if __name__ == "__main__":
    main()
