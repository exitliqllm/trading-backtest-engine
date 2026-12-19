# Trading engine — extensive backtest, all best methods

Pat's follow-up, 2026-12-01: "Not just this method use all the best
methods available … build the engine and backtest backtest extensively."

This is that engine, plus a second, narrower controlled engine that
was built in parallel on the original 5-stock / 5-year data (see
`bnf/` Addendum 2). Both engines
agree on the headline — read both, they test different things.

## What "best methods" means here

A curated set of canonical, published, reproducible methods, with
parameters chosen BEFORE running (textbook values, not fitted to
this data). No secret edge, no per-ticker tuning, no leverage, no
shorts, long-only, daily bars.

Single-ticker strategies (S1–S9, 1 position at a time, 50% capital
cap, 1% risk per trade except S1 at 2%, 0.20% round-trip fees):
- S1 bnf_trend_4_12 — BNF rules + SMA20>SMA50, stop 4%, target 12%, 10d
- S2 trend_atr — SMA20>SMA50, 2xATR stop, 2R target, 20d
- S3 golden_cross — SMA50>SMA200, hold until cross down, 2xATR stop, 3xATR trail
- S4 momentum_126 — 126d return >10% and Close>SMA200, 2xATR stop, 2R, 20d
- S5 bnf_dip — BNF's reported style: Close <= 80% of SMA25, exit +8% / reclaim / 10d
- S6 rsi_meanrev — RSI14 <30, exit RSI>55 / +5% / 10d, 1.5xATR stop
- S7 bollinger — Close < lower Bollinger(20,2), exit >SMA20 / 10d, 2xATR stop
- S8 donchian — Close > prior 20d high, 2xATR stop, 3R target, 20d
- S9 macd_trend — MACD > signal and Close>SMA50, 2xATR stop, 2R, 20d

Portfolio strategy (different engine, fully invested):
- S10 rotation — monthly, top-3 by 126d return in the universe,
  equal weight, rebalance at month-end close, 0.10% fee per side.
  Month-end execution is an academic approximation — in real life
  you trade at the next open. Monthly Sharpe/CAGR are computed
  monthly (sqrt(12)), NOT daily. MaxDD is monthly, so it understates
  intra-month drawdown.

Benchmark: buy-and-hold, 100% invested at first evaluated close,
held to end, no fees. Yahoo closes are NOT dividend-adjusted, so
buy-and-hold total return is understated — that biases AGAINST
buy-and-hold.

## Data — real, not demo

Yahoo Finance v8 chart API, 10 years, 2016-12-01 to 2026-11-30.
- INDIA (INR, Rs 100k/ticker): RELIANCE, TCS, HDFCBANK, INFY, SBIN,
  ITC, MARUTI, LT, HINDUNILVR, BAJFINANCE — 2,470 rows each.
  (TATAMOTORS.NS returned 404 from Yahoo, replaced with MARUTI.NS.)
- US (USD, $100k/ticker): AAPL, MSFT, NVDA, AMZN, GOOGL, META, JPM,
  JNJ, XOM, PG — 2,511 rows each.
- ETF (USD, $100k/ticker): SPY, QQQ, DIA, IWM, VTI, EFA, GLD, TLT
  — 2,511 rows each.
Warm-up 200 days (SMA200). Evaluated ~Sep 2017–Nov 2026.
In-sample / out-of-sample split: 2024-01-01.
Raw OHLC saved in data/*.csv. Total: 13,881 single-ticker trades
+ 999 rotation month-positions (333 per universe).

## Headline results — combined, ~9.2 years

### India (Rs 1,000,000 paper, 10 tickers)
Buy-and-hold: **+181.50%, CAGR 12.21%, Sharpe 0.75, MaxDD -36.61%**
- S9 MACD: +8.23%, CAGR 0.88%, Sharpe 0.60, MaxDD -4.85%, 827 trades, 45.1% wins, expR +0.101
- S8 Donchian: +5.24%, CAGR 0.57%, Sharpe 0.44, 536 trades, expR +0.104
- S2 Trend ATR: +4.14%, CAGR 0.45%, Sharpe 0.31, 780 trades, expR +0.054
- S4 Momentum126: +3.18%, 723 trades, expR +0.046
- S1 BNF: +3.02%, 1,033 trades, expR +0.012
- S6 RSI: +2.28%, 253 trades, expR +0.096
- S3 Golden Cross: -0.65%, 67 trades, expR -0.076
- S5 BNF dip: -0.63%, only 19 trades, expR -0.343
- S7 Bollinger: -2.64%, 425 trades, expR -0.073
- S10 Rotation: +75.94%, CAGR 6.36%, Sharpe 0.39, MaxDD -48.16% — IS +93.5%, OOS -8.9%

### US ($1,000,000 paper, 10 tickers)
Buy-and-hold: **+629.00%, CAGR 24.19%, Sharpe 0.93, MaxDD -37.15%**
- S1 BNF: +21.35%, CAGR 2.13%, Sharpe 0.59, MaxDD -6.18%, 1,201 trades, 48.9% wins, expR +0.089
- S2 Trend ATR: +14.26%, CAGR 1.46%, Sharpe 0.81, MaxDD -2.59%, 866 trades, expR +0.165
- S9 MACD: +12.75%, CAGR 1.32%, Sharpe 0.71, 907 trades, expR +0.141
- S4 Momentum126: +9.53%, 886 trades, expR +0.108
- S8 Donchian: +6.72%, 610 trades, expR +0.111
- S6 RSI: +4.42%, 205 trades, 53.7% wins, expR +0.219 (best expectancy)
- S7 Bollinger: +4.03%, 449 trades, 55.2% wins, expR +0.090
- S3 Golden Cross: +2.75%, 65 trades, expR +0.421 (few trades, large R)
- S5 BNF dip: -0.22%, only 21 trades, expR -0.107
- S10 Rotation: **+1,001.82%, CAGR 29.91%, Sharpe 1.25, MaxDD -29.38% — IS +482%, OOS +89.6%**
  Independently re-checked with a separate script: +1,004%. This is
  the ONLY method in the whole engine that beats buy-and-hold.

### ETF ($800,000 paper, 8 tickers)
Buy-and-hold: **+140.16%, CAGR 10.03%, Sharpe 0.70, MaxDD -26.74%**
- S2 Trend ATR: +5.64%, CAGR 0.60%, Sharpe 0.27, 681 trades, expR +0.080
- S9 MACD: +5.41%, 724 trades, expR +0.074
- S6 RSI: +3.27%, 175 trades, expR +0.139
- S8 Donchian: +3.17%, 518 trades, expR +0.064
- S1 BNF: +2.24%, 908 trades, expR +0.010
- S3 Golden Cross: +1.04%, 43 trades, expR +0.195
- S4 Momentum126: +0.02%, 542 trades, expR -0.001
- S5 BNF dip: -0.09%, only 11 trades
- S7 Bollinger: -2.90%, 406 trades, expR -0.064
- S10 Rotation: +76.73%, CAGR 6.41%, Sharpe 0.50, MaxDD -27.78% — IS +28.2%, OOS +38.2%

## What this actually means

1. **No single-ticker timing strategy beats buy-and-hold, anywhere.**
   Best single-ticker total over 9 years is +21% (US BNF) vs +629%
   buy-and-hold; India +8% vs +182%; ETF +6% vs +140%. The gap is
   not close. These strategies are only 50% invested and out of the
   market most days, so in a 2017–2026 bull market they miss most
   of the upside. Their MaxDD is far lower (-1% to -9% vs -27% to
   -37% for buy-and-hold) — they buy lower drawdown at the price
   of far lower return. Sharpe is sometimes comparable (US Trend ATR
   0.81 vs B&H 0.93), but CAGR is an order of magnitude lower.

2. **Out-of-sample is where most strategies fade — India especially.**
   India, IS vs OOS pnl on capital: MACD +10.30% then -2.07%,
   Donchian +6.21% then -0.97%, BNF +5.06% then -2.03%, Bollinger
   -0.14% then -2.50%. US holds up better: every S1–S9 strategy is
   positive OOS, best Trend ATR +4.93% OOS. ETF is mixed: RSI
   +0.66% IS then +2.60% OOS is the only clean hold-up; Momentum
   and Donchian flip negative OOS.

3. **BNF's literal dip entry almost never fires on large caps.**
   S5: 19 trades India, 21 US, 11 ETF in 9 years across all tickers.
   The parallel controlled engine found the same: deepest dip in
   5 years on the 5 NSE stocks was 15.7% below SMA25 — never 20–35%.
   BNF traded volatile smaller Japanese stocks in a bear market,
   not large caps. Do not expect that entry to fire often here.

4. **Momentum rotation is the exception — and it is concentrated.**
   US rotation +1,002% vs B&H +629%, CAGR 29.9% vs 24.2%, Sharpe
   1.25 vs 0.93, MaxDD -29% vs -37%. It works by holding 33% in
   each of the top-3 momentum names — in practice, overweighting
   NVDA/META through their surges — while equal-weight B&H holds
   10% in each. That concentration is the risk: India rotation
   did the same thing and failed OOS (-8.9%, MaxDD -48%), ETF
   rotation lagged B&H (+77% vs +140%). A 3-stock, 33%-each
   portfolio is not diversified. Do not read US rotation as a
   proven money printer; read it as the one lane worth a
   paper-forward test, with position limits.

5. **The parallel controlled engine agrees.**
   Same BNF risk overlay, 7 entries, 5 NSE stocks, 5 years,
   IS 2022–24 / OOS 2025–26 (bnf-risk-system/engine.py):
   momentum20 +3.20% (OOS flat -₹861), sma_cross +2.24%,
   dip10 +1.86% (only entry positive in both periods, n=21),
   breakout20 +0.60%, rsi30 -1.41% (IS +₹19k, OOS -₹26k — worst
   flip), bollinger -5.82%, trend -6.63%. No entry beats
   buy-and-hold +18.37% there either.

## Verdict

- Do not trade any single-ticker S1–S9 strategy with real money
  on this evidence. They are positive-expectancy in the US
  (expR +0.09 to +0.22) but their CAGR is 0.3–2.1% — below a
  savings account in effect, once you account for time, taxes
  and attention. Their value is risk control, not return.
- The only lane that earned a next step is **US momentum
  rotation (S10)** — paper-forward it, with a cap (e.g. max 20%
  per name, not 33%), real next-open execution, and a 2027
  out-of-sample check before any real money. India/ETF rotation
  do not earn that step.
- If you want a simple, honest default from this whole exercise:
  buy-and-hold a diversified ETF basket beat every timing
  method tested except US rotation, at the cost of -27% to -37%
  drawdowns. That trade-off — return vs drawdown — is the real
  decision, not which indicator to use.

## Files

- engine.py — full engine, method in header docstring
- data/*.csv — raw Yahoo OHLC, 28 tickers, 10y
- results/summary.json — all strategies, per-ticker + combined + IS/OOS
- results/trades.csv — 13,881 single-ticker trades
- results/equity.csv — mean equity curves, per strategy+universe
- results/report.md — this file
- Parallel controlled engine: bnf/engine.py,
  results/engine_results.json, results/report.md Addendum 2

Paper only. No live orders, no broker connection. Not financial advice.
Corrections: an earlier run of this engine reported rotation Sharpe
6.2 / CAGR 36,268% — that was a bug, treating monthly equity points
as daily. Fixed 2026-12-01: monthly Sharpe sqrt(12), CAGR from
actual dates, fees 0.10% per side added to rotation. Corrected
figures are the ones in this report.
