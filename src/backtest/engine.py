import argparse
import datetime as dt
import logging
from dataclasses import asdict
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from src.deribit.client import DeribitClient
from src.deribit.marketdata import option_mark_series
from src.models.black_scholes import price_and_delta_put
from .metrics import compute_metrics
from .strategy_vrp import PositionState, StrategyConfig, TradeSummary, VRPDataLoader, month_roll_dates

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

CONTRACT_MULTIPLIER = 1.0  # Deribit options notionally 1 BTC


def run_backtest(cfg: StrategyConfig) -> Dict[str, pd.DataFrame]:
    client = DeribitClient()
    loader = VRPDataLoader(client)
    spot_df, iv_series, funding_series = loader.fetch_core(cfg)

    roll_dates = month_roll_dates(cfg.start_date, cfg.end_date)
    records: List[dict] = []
    trades: List[TradeSummary] = []

    for i, roll_date in enumerate(roll_dates):
        if roll_date > cfg.end_date:
            break
        spot_on_entry = float(spot_df.loc[spot_df["timestamp"] >= roll_date, "price"].iloc[0])
        contract = loader.select_contract(spot_on_entry, roll_date, cfg)

        # sizing
        contracts = (
            cfg.contracts
            if cfg.sizing_mode == "contracts"
            else max(cfg.target_notional_usd / max(spot_on_entry, 1e-8), 0.01)
        )

        option_df = loader.option_marks(contract, spot_df, iv_series)
        option_df = option_df.rename(columns={"mark_price": "option_price"})
        merged = pd.merge_asof(
            spot_df.sort_values("timestamp"),
            option_df.sort_values("timestamp"),
            on="timestamp",
        )
        merged = merged[(merged["timestamp"] >= roll_date) & (merged["timestamp"] <= cfg.end_date)]
        merged = merged[merged["timestamp"] <= contract.expiry]
        if merged.empty:
            logger.warning("No data for contract %s; skipping", contract.instrument_name)
            continue

        state = PositionState(contract=contract, hedge_position=0.0, contracts=contracts, last_option_price=float(merged.iloc[0]["option_price"]))

        trades.append(
            TradeSummary(
                entry_date=roll_date,
                expiry=contract.expiry,
                instrument=contract.instrument_name,
                strike=contract.strike,
                contracts=contracts,
                entry_spot=spot_on_entry,
                entry_option_price=state.last_option_price,
            )
        )

        for idx in range(len(merged)):
            row = merged.iloc[idx]
            date = row["timestamp"].to_pydatetime()
            spot = float(row["price"])
            option_price = float(row.get("option_price", state.last_option_price))
            T = max((contract.expiry - date).days / 365, 1e-6)
            if iv_series.empty:
                sigma = 0.6
            else:
                iv_idx = iv_series.index.get_indexer([row["timestamp"]], method="nearest")[0]
                sigma = float(iv_series.iloc[iv_idx])
            _, option_delta = price_and_delta_put(spot, contract.strike, T, sigma)

            if idx == 0:
                # entry fees and hedge
                option_fee = option_price * contracts * CONTRACT_MULTIPLIER * (cfg.option_fee_bps / 10000)
                option_slip = option_price * contracts * CONTRACT_MULTIPLIER * (cfg.option_slippage_bps / 10000)
                hedge_position = -option_delta * contracts
                hedge_fee = abs(hedge_position) * spot * (cfg.perp_fee_bps / 10000)
                hedge_slip = abs(hedge_position) * spot * (cfg.perp_slippage_bps / 10000)
                state.hedge_position = hedge_position
                pnl_option = 0.0
                pnl_hedge = 0.0
                cash = -(option_fee + option_slip + hedge_fee + hedge_slip)
            else:
                prev = merged.iloc[idx - 1]
                spot_prev = float(prev["price"])
                option_prev = float(prev.get("option_price", option_price))

                pnl_option = -(option_price - option_prev) * contracts * CONTRACT_MULTIPLIER
                pnl_hedge = state.hedge_position * (spot - spot_prev)
                # rebalance hedge to new delta
                desired_hedge = -option_delta * contracts
                hedge_trade = desired_hedge - state.hedge_position
                hedge_fee = abs(hedge_trade) * spot * (cfg.perp_fee_bps / 10000)
                hedge_slip = abs(hedge_trade) * spot * (cfg.perp_slippage_bps / 10000)
                state.hedge_position = desired_hedge
                option_fee = 0.0
                option_slip = 0.0
                cash = -(hedge_fee + hedge_slip)

            funding = float(funding_series.loc[row["timestamp"]]) * state.hedge_position * spot
            total_pnl = pnl_option + pnl_hedge + funding + cash
            records.append(
                {
                    "timestamp": date,
                    "spot": spot,
                    "option_price": option_price,
                    "option_delta": option_delta,
                    "hedge_position": state.hedge_position,
                    "pnl_option": pnl_option,
                    "pnl_hedge": pnl_hedge,
                    "funding": funding,
                    "fees": cash,
                    "total_pnl": total_pnl,
                    "contract": contract.instrument_name,
                    "strike": contract.strike,
                    "expiry": contract.expiry,
                    "contracts": contracts,
                }
            )
            state.last_option_price = option_price

    pnl_df = pd.DataFrame(records)
    if pnl_df.empty:
        logger.warning("No PnL records generated; returning empty frames")
        portfolio = pd.DataFrame()
        metrics = {}
    else:
        pnl_df = pnl_df.sort_values("timestamp")
        pnl_df["cum_pnl"] = pnl_df["total_pnl"].cumsum()
        pnl_df["returns"] = pnl_df["total_pnl"] / pnl_df["spot"]  # proxy
        metrics = compute_metrics(pnl_df)
        portfolio = pnl_df

    trades_df = pd.DataFrame([asdict(t) for t in trades])
    return {"portfolio": portfolio, "trades": trades_df, "metrics": pd.DataFrame([metrics])}


def main():
    parser = argparse.ArgumentParser(description="BTC VRP Backtester")
    parser.add_argument("--start-date", type=str, required=False, default="2024-10-01")
    parser.add_argument("--end-date", type=str, required=False, default="2024-12-31")
    parser.add_argument("--otm-pct", type=float, default=0.05)
    parser.add_argument("--target-tenor", type=int, default=30)
    parser.add_argument("--sizing-mode", type=str, choices=["contracts", "target_notional"], default="contracts")
    parser.add_argument("--contracts", type=float, default=1.0)
    parser.add_argument("--target-notional-usd", type=float, default=10000.0)
    parser.add_argument("--option-fee-bps", type=float, default=2.0)
    parser.add_argument("--perp-fee-bps", type=float, default=1.0)
    parser.add_argument("--option-slippage-bps", type=float, default=5.0)
    parser.add_argument("--perp-slippage-bps", type=float, default=1.0)
    parser.add_argument("--funding-rate", type=float, default=0.0)
    parser.add_argument("--iv-multiplier", type=float, default=1.2)
    args = parser.parse_args()

    cfg = StrategyConfig(
        start_date=dt.datetime.fromisoformat(args.start_date),
        end_date=dt.datetime.fromisoformat(args.end_date),
        otm_pct=args.otm_pct,
        target_tenor_days=args.target_tenor,
        option_fee_bps=args.option_fee_bps,
        perp_fee_bps=args.perp_fee_bps,
        option_slippage_bps=args.option_slippage_bps,
        perp_slippage_bps=args.perp_slippage_bps,
        sizing_mode=args.sizing_mode,
        contracts=args.contracts,
        target_notional_usd=args.target_notional_usd,
        funding_rate=args.funding_rate,
        iv_multiplier=args.iv_multiplier,
    )

    result = run_backtest(cfg)
    portfolio = result.get("portfolio", pd.DataFrame())
    if portfolio.empty:
        logger.error("No results computed")
        return

    output_path = "data/sample_results.parquet"
    portfolio.to_parquet(output_path, index=False)
    logger.info("Saved results to %s", output_path)

    print(result.get("metrics"))


if __name__ == "__main__":
    main()
