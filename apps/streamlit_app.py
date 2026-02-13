import datetime as dt
from pathlib import Path

import pandas as pd
import streamlit as st

from src.backtest.engine import run_backtest
from src.backtest.strategy_vrp import StrategyConfig
from src.viz.report import build_figures

SAMPLE_PATH = Path("data/sample_results.parquet")


def load_sample() -> pd.DataFrame:
    if SAMPLE_PATH.exists():
        return pd.read_parquet(SAMPLE_PATH)
    return pd.DataFrame()


st.set_page_config(page_title="BTC VRP Backtester", layout="wide")
st.title("Deribit BTC VRP Backtester")

col1, col2, col3 = st.columns(3)
with col1:
    start_date = st.date_input("Start date", dt.date(2024, 10, 1))
    otm_pct = st.number_input("OTM %", value=0.05, step=0.01)
    option_fee_bps = st.number_input("Option fee (bps)", value=2.0)
    option_slippage_bps = st.number_input("Option slippage (bps)", value=5.0)
with col2:
    end_date = st.date_input("End date", dt.date(2024, 12, 31))
    target_tenor = st.number_input("Target tenor (days)", value=30)
    perp_fee_bps = st.number_input("Perp fee (bps)", value=1.0)
    perp_slippage_bps = st.number_input("Perp slippage (bps)", value=1.0)
with col3:
    sizing_mode = st.selectbox("Sizing mode", ["contracts", "target_notional"])
    contracts = st.number_input("Contracts", value=1.0)
    target_notional = st.number_input("Target notional USD", value=10000.0)
    iv_multiplier = st.number_input("IV multiplier (fallback)", value=1.2)

if st.button("Run backtest"):
    cfg = StrategyConfig(
        start_date=dt.datetime.combine(start_date, dt.time()),
        end_date=dt.datetime.combine(end_date, dt.time()),
        otm_pct=otm_pct,
        target_tenor_days=int(target_tenor),
        option_fee_bps=option_fee_bps,
        perp_fee_bps=perp_fee_bps,
        option_slippage_bps=option_slippage_bps,
        perp_slippage_bps=perp_slippage_bps,
        sizing_mode=sizing_mode,
        contracts=contracts,
        target_notional_usd=target_notional,
        iv_multiplier=iv_multiplier,
    )
    result = run_backtest(cfg)
    portfolio = result.get("portfolio", pd.DataFrame())
else:
    st.info("Showing sample results. Click Run backtest for fresh run.")
    portfolio = load_sample()
    result = {"portfolio": portfolio}

if portfolio.empty:
    st.warning("No data to display yet.")
    st.stop()

portfolio["timestamp"] = pd.to_datetime(portfolio["timestamp"])
metrics = result.get("metrics")
if metrics is not None and not metrics.empty:
    st.subheader("Performance metrics")
    st.dataframe(metrics.T.rename(columns={0: "value"}))

figs = build_figures(portfolio)
for name, fig in figs.items():
    st.plotly_chart(fig, use_container_width=True)

st.subheader("Worst 20 days")
worst = portfolio.sort_values("returns").head(20)[["timestamp", "returns", "total_pnl", "spot"]]
st.dataframe(worst)

st.subheader("Best 20 days")
best = portfolio.sort_values("returns", ascending=False).head(20)[["timestamp", "returns", "total_pnl", "spot"]]
st.dataframe(best)
