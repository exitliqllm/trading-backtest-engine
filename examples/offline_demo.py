#!/usr/bin/env python3
"""Offline smoke demo on the included synthetic sample (stdlib only).

This proves the plumbing runs with no network and no installs. The data
in data/sample.csv is synthetic, so the numbers below are NOT market
results and say nothing about any strategy.

Rule shown: hold while yesterday's close was above its 10-day simple
moving average, otherwise sit in cash. The signal is lagged one day
(no lookahead) and each switch costs 10 bps.

Run from the repo root:  python3 examples/offline_demo.py
"""
import csv
import os
import statistics

SAMPLE = os.path.join(os.path.dirname(__file__), "..", "data", "sample.csv")
WINDOW = 10
COST = 0.0010  # 10 bps per switch


def main():
    with open(SAMPLE, newline="") as f:
        rows = list(csv.DictReader(f))
    closes = [float(r["close"]) for r in rows]

    buy_hold = closes[-1] / closes[0] - 1

    equity, position, switches = 1.0, 0, 0
    for t in range(WINDOW, len(closes)):
        sma = statistics.fmean(closes[t - WINDOW:t])  # data up to t-1
        want = 1 if closes[t - 1] > sma else 0
        if want != position:
            equity *= 1 - COST
            switches += 1
            position = want
        if position:
            equity *= closes[t] / closes[t - 1]

    print(f"rows: {len(rows)} ({rows[0]['date']} to {rows[-1]['date']}, synthetic)")
    print(f"buy-and-hold on sample: {buy_hold:+.2%}")
    print(f"SMA{WINDOW} trend, lagged, 10 bps/switch: {equity - 1:+.2%} "
          f"({switches} switches)")
    print("Synthetic data: plumbing check only, not a market result.")


if __name__ == "__main__":
    main()
