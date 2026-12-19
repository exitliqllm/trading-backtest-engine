# BNF risk system — backtest on real market data

Reel: https://www.instagram.com/reel/DgXX94Jxvk_/
Creator: @tradinggaintg (Faizan Khan | TradingGain, verified, 16,920 followers)
Posted: 2026-11-30. 69,093 likes, 351 comments, 86 seconds.
Caption story: Takashi Kotegawa (BNF) started with about ₹12 lakh and built
it into roughly ₹1,300 crore. Biggest weapon: risk management.

## The 4 rules in the reel

1. Trade with only 50% of your capital. Keep the other 50% as backup.
2. Max loss per day = 2%. Hit it, close the screen.
3. Position sizing: Quantity = Daily loss ÷ Stop loss (per share).
4. Risk:reward 1:3. Lose 10 points, make 30.

Reel claim: "On a ₹1 lakh account, even with 15 losing days out of 30,
this math can still end in profit."

## What the reel does NOT give

No entry signal. Risk rules alone cannot be backtested — you need a rule
for *when* to buy. This build uses a simple, mechanical, fully disclosed
trend entry, and tests the risk rules under it. It does NOT claim BNF
used this entry. Any result here is entry + risk rules together.

Entry used: Close > SMA20 > SMA50 at the close, enter at next day's open.
No lookahead. 1 position at a time per ticker.

## How the rules were implemented (primary variant)

- Capital: ₹100,000 per ticker, tested independently on 5 tickers.
  A real single ₹1L account cannot run all 5 at ₹50k each at once —
  the per-ticker view tests the rules, not a runnable ₹1L portfolio.
- Rule 1: position value ≤ ₹50,000.
- Rule 2: daily loss budget = 2% × ₹100,000 = ₹2,000. A full-budget
  stop-out blocks new entries the next trading day.
- Rule 3: qty = min(₹2,000 ÷ per-share risk, ₹50,000 ÷ entry price).
- Rule 4: stop = entry − 4%, target = entry + 12% (1:3).
  Why 4%? With a 2% stop, risking ₹2,000 needs a ₹100,000 position —
  double the 50% cap. 4% is the *minimum* stop that lets Rules 1+2+3
  hold at the same time (₹50,000 × 4% = ₹2,000). The reel's rules as
  literally stated are mutually inconsistent with a tight stop.
  A "tight 2/6" variant (stop 2%, target 6%) is run to show that.
- Exits: intraday from daily OHLC, stop first if both hit the same day;
  gap below stop exits at the open. Max hold 10 trading days, then
  exit at close.
- Fees: 0.10% per side (0.20% round trip), proxy for Indian brokerage +
  STT + charges. A no-fee variant isolates the fee drag.

## Data — real, not demo

Yahoo Finance v8 chart API, 5 years daily OHLC, fetched 2026-12-01.
Tickers: RELIANCE.NS, TCS.NS, HDFCBANK.NS, INFY.NS, SBIN.NS.
1,235 rows each, 2021-12-01 to 2026-11-30, currency INR.
Warm-up 50 days for SMA50, so evaluated window starts ~Feb 2022.
Raw OHLC saved in data/*.csv. If Yahoo had failed, the run would
have failed loudly — no synthetic/demo data was used.

## Results — primary variant (BNF 4% stop / 12% target, with fees)

Combined, ₹500,000 paper (₹100k × 5 tickers):
- System: ₹466,835, **−6.63%** over ~4.9 years
- Buy-and-hold, same tickers/dates: ₹591,874, **+18.37%**
- Trades: 232, wins 103, **win rate 44.4%**
- Avg win ₹1,704, avg loss −₹1,618, realised win/loss ratio **1.05×, not 3×**
- Expectancy: **−0.073 R per trade** (−₹143 per trade)
- Fees paid: ₹22,870 (4.57% of capital)
- Target hit: only **3 of 232 trades**. Stop/gap-stop: 77. Time-exit (10d): 148.

Per ticker (system vs buy-and-hold):
- RELIANCE: −4.18% vs +25.90%, 43 trades, 46.5% wins
- TCS: −12.02% vs −31.04%, 36 trades, 38.9% wins (system beat B&H here, still lost)
- HDFCBANK: −11.68% vs +14.65%, 52 trades, 42.3% wins
- INFY: −9.96% vs −33.07%, 44 trades, 50.0% wins (system beat B&H here, still lost)
- SBIN: +4.67% vs +115.43%, 57 trades, 43.9% wins (only profitable ticker, far behind B&H)

## Why the reel's math does not survive contact with real prices

The reel's 15-win / 15-loss example is arithmetic, not a backtest:
15 × ₹6,000 − 15 × ₹2,000 = +₹60,000. That assumes every win pays
the full 3R (+₹6,000) and every loss costs exactly 1R (−₹2,000).

In the real backtest:
- Win rate 44.4% is *above* the 25% break-even win rate for a true 1:3
  system — so the win rate is not the problem.
- The problem is the payoff: avg win is only 1.05× avg loss, because
  148 of 232 trades never reached the target and were closed by the
  10-day timer at small gains/losses. Only 3 trades ever paid 3R.
- A 12% target on large-cap Indian stocks in 10 days is very rare.
  Large caps simply do not move 12% in 10 days very often.

Sensitivity — longer holds do not rescue it (same entry, 4%/12%, fees):
- Hold 20d: −3.75%, 162 trades, 9 targets hit
- Hold 30d: −6.41%, 140 trades, 13 targets hit
- Hold 60d: −2.50%, 112 trades, 20 targets hit
Still negative in every case, still far behind buy-and-hold +18.37%.

No-fee version: −2.06% (vs −6.63% with fees), 232 trades, 45.3% wins.
Fees explain about 4.6 points of the loss, but the system loses
even before fees. The entry + target structure is the main problem,
not costs alone.

Tight variant (stop 2%, target 6%, fees): −6.37%, 309 trades,
win rate 34.0%, 45 targets hit, 195 stops/gap-stops.
Here the 50% cap binds as predicted: average planned risk is only
₹986 per trade, not ₹2,000, because qty is capped by ₹50,000 ÷ price.
You cannot risk the full 2% with a 2% stop and only half your capital
deployed.

## Verdict

- The 4 rules are sound risk *discipline* — they cap how much you can
  lose per trade and per day. They do not create an edge on their own.
- With a plain trend entry on large-cap Indian stocks, the system
  **loses money: −6.63% vs +18.37% buy-and-hold**, expectancy −0.073R.
- The reel's "15 losses out of 30 still profitable" claim is true
  *only* if every win is a full 3R win. In real data, wins averaged
  ~1R, so a 44% win rate still lost money.
- Do not trade this with real money on this entry. If you want to
  pursue it, the next test is a different entry — BNF's own reported
  style was the opposite of this one (see below) — not a tweak to
  the stop/target percentages.

## BNF fact-check (context, not part of the backtest)

- Starting capital ~¥1.6 million (~$13,000–$15,000) in 2000: broadly
  matches published accounts. Peak fortune ~¥15–19 billion (~$150m+)
  by 2007–08: broadly matches press reports, unaudited.
- The biggest single win was not risk management in the abstract:
  the Dec 2005 J-Com / Mizuho "fat finger" error, ~¥2 billion in
  about 10 minutes, a once-in-decades market error. Not repeatable.
- BNF's reported style was buying stocks that had fallen sharply,
  20–35% below their 25-day moving average, and selling the rebound
  within days — mean-reversion, the opposite of the trend entry
  tested here. The reel's 4 rules are the creator's distillation;
  they are not documented as BNF's own rule set.
- Sources: Plain Investor, Ultima Markets, Equation Series profiles
  of Kotegawa (search, 2026-12-01). All figures press-reported /
  self-reported, unaudited.

## Files

- backtest.py — the full system, method in its header docstring
- data/*.csv — raw Yahoo OHLC, 5 tickers, 1,235 rows each
- results/summary.json — all variants, per-ticker stats
- results/trades.csv — 1,005 trades across 4 variants
- results/report.md — this file

## Addendum 1 — BNF's actual entry (mean-reversion), tested 2026-12-01

BNF's reported style is buying 20–35% below the 25-day MA. On these
5 large caps over 5 years that entry NEVER fires — deepest dip in the
whole sample is 15.7% below SMA25 (INFY, 2026-02-24). Zero days at
≤80% of SMA25 on any ticker. A 20–35% dip entry cannot be replicated
on large caps; BNF traded volatile (mostly smaller) Japanese stocks,
not Nifty large caps.

Closest testable version — dip to 90% of SMA25, same risk rules:
21 trades in 5 years, +1.86% combined (₹509,312 on ₹500k), 52.4% wins,
SBIN +11.38% driving it, RELIANCE 0 trades. Without the risk overlay
the same entry is +4.69% (19 trades, 68.4% wins) — the 4% stop cut
dip-buying winners more than it saved. Sample is far too small
(21 trades) to trust. Full trade list in mean_reversion.py output,
results/mean_reversion.json.

## Addendum 2 — Multi-strategy engine, Pat's follow-up 2026-12-01

"Not just this method use all the best methods available … build the
engine and backtest backtest extensively." Engine: engine.py — one
risk overlay (BNF 4%/12%, 10d hold, fees), 7 entry families + 2
no-stop controls, same data, trades split in-sample 2022–24 vs
out-of-sample 2025–26. Results, combined ₹500k, vs buy-and-hold +18.37%:

- momentum20 (20d return >5% + above SMA20): +3.20%, 190 trades,
  46.8% wins — IS +₹16,841, OOS −₹861 (flat out-of-sample)
- sma_cross (SMA10 crosses above SMA20): +2.24%, 158 trades — IS +₹14,996, OOS −₹3,799
- dip10 (10% below SMA25): +1.86%, 21 trades — IS +₹6,333, OOS +₹2,979 (only entry positive in both periods, n=21)
- breakout20 (close > 20d high): +0.60%, 158 trades — IS +₹10,221, OOS −₹7,215
- rsi30 (RSI-14 < 30): −1.41%, 161 trades — IS +₹19,258, OOS −₹26,302 (worst IS/OOS flip)
- bollinger (close < lower band): −5.82%, 132 trades — negative in both periods
- trend (SMA, the original test): −6.63%, 232 trades — negative in both periods
- Controls: trend with NO stop/target −7.64% (risk overlay helped trend
  by ~1pt); dip10 with NO stop/target +4.69% (risk overlay hurt dip-buying)

Verdict: NO entry tested beats buy-and-hold +18.37% on these stocks.
The best full-period numbers are in-sample-driven and fade or reverse
out-of-sample. Dip-buying is the only family positive in both periods,
and only on 19–21 trades — not enough evidence to trade. The engine
is built to extend: add a strategy by adding one signal function in
engine.py; add tickers by extending TICKERS in backtest.py and
re-running. Do not trade any of these with real money on this evidence.

Paper only. No live orders, no broker connection. Not financial advice.
