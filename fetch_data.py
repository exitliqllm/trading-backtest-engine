#!/usr/bin/env python3
"""Download the Yahoo Finance daily OHLC the two engines expect.

Raw Yahoo CSVs are not committed to this repo. This script recreates
them locally, using the same Yahoo v8 chart endpoint the original
backtests used:

  python3 fetch_data.py              # both datasets
  python3 fetch_data.py --bnf        # 5 NSE tickers, 5y  -> bnf/data/
  python3 fetch_data.py --extensive  # 28 tickers, 10y   -> extensive/data/
  python3 fetch_data.py --etf        # 8 ETFs, 10y       -> extensive/data/
  python3 fetch_data.py --etf --dry-run  # preview without downloading

Writes date,open,high,low,close,volume CSVs. Fails loudly if Yahoo
returns too few rows for a ticker; there is no synthetic fallback.
Downloaded data is gitignored -- do not commit it. Re-running fetches
a shifted window, so fresh numbers will differ slightly from the
published Dec 2026 reports in bnf/results/ and extensive/results/.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))

BNF_TICKERS = ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "SBIN.NS"]
ETF_TICKERS = ["SPY", "QQQ", "DIA", "IWM", "VTI", "EFA", "GLD", "TLT"]
EXTENSIVE_TICKERS = [
    # INDIA
    "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "SBIN.NS",
    "ITC.NS", "MARUTI.NS", "LT.NS", "HINDUNILVR.NS", "BAJFINANCE.NS",
    # US
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "JPM", "JNJ", "XOM", "PG",
    *ETF_TICKERS,
]


def fetch_ohlc(ticker: str, range_: str, min_rows: int) -> list[dict]:
    """Yahoo v8 chart API daily OHLC. Returns rows; raises on failure."""
    import requests

    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
           f"?range={range_}&interval=1d")
    r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    rows = []
    for ts, o, h, lo, c, v in zip(res["timestamp"], q["open"], q["high"],
                                  q["low"], q["close"], q["volume"]):
        if c is None or o is None or h is None or lo is None:
            continue
        rows.append({
            "date": datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat(),
            "open": round(float(o), 4), "high": round(float(h), 4),
            "low": round(float(lo), 4), "close": round(float(c), 4),
            "volume": int(v or 0),
        })
    if len(rows) < min_rows:
        raise RuntimeError(f"{ticker}: only {len(rows)} Yahoo rows, refusing")
    return rows


def download(tickers: list[str], range_: str, min_rows: int, out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    for t in tickers:
        rows = fetch_ohlc(t, range_, min_rows)
        path = os.path.join(out_dir, f"{t}.csv")
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(
                f, fieldnames=["date", "open", "high", "low", "close", "volume"])
            w.writeheader()
            w.writerows(rows)
        print(f"{t}: {len(rows)} rows {rows[0]['date']} to {rows[-1]['date']} -> {path}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bnf", action="store_true",
                    help="fetch the BNF dataset (5 NSE tickers, 5y)")
    ap.add_argument("--extensive", action="store_true",
                    help="fetch all 28 tickers including ETFs (10y)")
    ap.add_argument("--etf", action="store_true",
                    help="fetch the ETF subset of extensive (8 tickers, 10y)")
    ap.add_argument("--dry-run", action="store_true",
                    help="list tickers without downloading or writing files")
    args = ap.parse_args(argv)

    default = not (args.bnf or args.extensive or args.etf)
    datasets = []
    if default or args.bnf:
        datasets.append(("bnf", BNF_TICKERS, "5y", 200))
    if default or args.extensive:
        datasets.append(("extensive", EXTENSIVE_TICKERS, "10y", 500))
    elif args.etf:
        datasets.append(("extensive", ETF_TICKERS, "10y", 500))

    for name, tickers, period, min_rows in datasets:
        if args.dry_run:
            print(f"{name}/data/ ({period}): {', '.join(tickers)}")
        else:
            download(tickers, period, min_rows, os.path.join(BASE, name, "data"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
