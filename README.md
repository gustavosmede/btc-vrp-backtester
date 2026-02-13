# Deribit BTC VRP Backtester

Backtest and visualize a simple BTC volatility risk premium (VRP) strategy: sell monthly ~5% OTM puts on Deribit and delta-hedge daily with BTC-PERPETUAL.

## What is the VRP?
The volatility risk premium is the tendency for implied volatility (IV) to exceed subsequent realized volatility (RV). Shorting options and hedging delta seeks to harvest this premium while controlling directional risk.

## Strategy rules (implemented)
- Calendar: enter on the first day of each month between `start_date` and `end_date`.
- Contract: pick the expiry closest to 30d (25-40d window) and strike nearest to `0.95 * spot`.
- Position: short put, hold until expiry or next rollover.
- Hedge: daily delta-neutral hedge using BTC-PERPETUAL.
- Pricing: mark with Deribit `mark_price` when available; otherwise BS model with IV fallback (realized vol * multiplier).
- Costs: configurable fees and slippage (bps) on option and perp trades; optional funding (default off).
- Sizing: fixed contracts or target notional in USD.

## Repo layout
```
src/
  deribit/      # client + data access (with graceful offline fallbacks)
  data/         # parquet cache helpers
  models/       # Black–Scholes pricing + greeks
  backtest/     # engine, strategy config, metrics
  viz/          # Plotly figure + HTML report
apps/           # streamlit dashboard
notebooks/      # quick demo notebook
data/           # cached data + sample_results.parquet
reports/        # static HTML reports
```

## Quick start
Requirements: Python 3.12, `uv` (preferred) or pip.

```bash
make setup          # install deps
make backtest       # runs a 3‑month demo and saves data/sample_results.parquet
make app            # launch Streamlit UI
```

Manual run:
```bash
python -m src.backtest.engine --start-date 2024-10-01 --end-date 2024-12-31 \
  --otm-pct 0.05 --target-tenor 30 --sizing-mode contracts --contracts 1
```

The Streamlit app will load `data/sample_results.parquet` by default and lets you rerun with custom parameters.

## Data + caching
- Public Deribit endpoints are used when reachable (no API key needed).
- If endpoints are unavailable, synthetic price/IV series are generated so the demo always runs.
- Parquet caches live in `data/` with hashed filenames; re-runs reuse cached data unless parameters change.
- Option greeks/IV: prefers Deribit marks; fallback uses Black–Scholes with IV estimated from realized vol (window 30d, multiplier configurable).

## Outputs
- `data/sample_results.parquet`: portfolio-level PnL, returns, greeks.
- `reports/vrp_report.html`: Plotly visual report (equity, drawdown, histograms, PnL breakdown, delta exposure).
- Streamlit charts: equity curve, drawdown, rolling stats, top/bottom days, scatter vs spot.

## Metrics
Annualized return/vol, Sharpe, max drawdown, skew, kurtosis, hit ratio, correlation vs BTC.

## Deribit contract notes
- Deribit BTC options are 1 BTC notional with USD quote; here we use `contract_multiplier=1.0` (1 BTC). If your data shows discrepancies, adjust in `StrategyConfig` and rerun.
- The helper `normalize_contract_pnl` is conceptually built into PnL via `CONTRACT_MULTIPLIER`; tweak if your venue settings differ.
- Sanity check: if mark-to-market PnL looks off by ~spot factor, revisit the multiplier.

## Limitations
- Public API history for greeks/IV can be sparse; BS fallback may differ from real marks.
- Funding is modeled as constant (default 0) for simplicity.
- No transaction latency or order-book depth modeling; slippage is a simple bps haircut.
- Calendar uses UTC first-of-month; adjust if you need exchange-specific holidays.

## Extending
- Add alternative hedging frequencies (intra-day) in `engine.py`.
- Plug richer data (per-instrument marks/greeks) in `deribit/marketdata.py`.
- Enhance risk dashboards in `viz/report.py` or the Streamlit app.

## License
MIT
# btc-vrp-backtester
