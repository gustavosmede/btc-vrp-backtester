import datetime as dt
from dataclasses import dataclass
from typing import List

import pandas as pd

from src.deribit.instruments import OptionContract, choose_contract, list_puts
from src.deribit.marketdata import estimate_iv_series, get_spot_series, option_mark_series, perp_funding_series
from src.deribit.client import DeribitClient
from src.models.black_scholes import price_and_delta_put


def first_trading_day_of_month(start: dt.datetime, end: dt.datetime) -> List[dt.datetime]:
    dates = pd.date_range(start=start, end=end, freq="MS")
    return [dt.datetime.combine(date.date(), dt.time(0, 0)) for date in dates]


def month_roll_dates(start: dt.datetime, end: dt.datetime) -> List[dt.datetime]:
    return first_trading_day_of_month(start, end)


@dataclass
class StrategyConfig:
    start_date: dt.datetime
    end_date: dt.datetime
    otm_pct: float = 0.05
    target_tenor_days: int = 30
    option_fee_bps: float = 2.0
    perp_fee_bps: float = 1.0
    option_slippage_bps: float = 5.0
    perp_slippage_bps: float = 1.0
    iv_multiplier: float = 1.2
    iv_window: int = 30
    sizing_mode: str = "contracts"  # or target_notional
    contracts: float = 1.0
    target_notional_usd: float = 10000.0
    funding_rate: float = 0.0
    currency: str = "BTC"
    contract_multiplier: float = 1.0  # Deribit options are 1 BTC notionally


class VRPDataLoader:
    def __init__(self, client: DeribitClient):
        self.client = client

    def fetch_core(self, cfg: StrategyConfig):
        spot_df = get_spot_series(cfg.start_date, cfg.end_date, self.client)
        iv_series = estimate_iv_series(spot_df, window=cfg.iv_window, iv_multiplier=cfg.iv_multiplier)
        funding = perp_funding_series(spot_df, cfg.funding_rate)
        return spot_df, iv_series, funding

    def select_contract(self, spot: float, entry_date: dt.datetime, cfg: StrategyConfig) -> OptionContract:
        puts = list_puts(self.client, currency=cfg.currency)
        return choose_contract(
            puts,
            spot,
            entry_date,
            otm_pct=cfg.otm_pct,
            target_tenor_days=cfg.target_tenor_days,
        )

    def option_marks(self, contract: OptionContract, spot_df: pd.DataFrame, iv_series: pd.Series):
        return option_mark_series(contract.instrument_name, contract.strike, contract.expiry, spot_df, iv_series, self.client)


@dataclass
class PositionState:
    contract: OptionContract
    hedge_position: float
    contracts: float
    last_option_price: float


@dataclass
class TradeSummary:
    entry_date: dt.datetime
    expiry: dt.datetime
    instrument: str
    strike: float
    contracts: float
    entry_spot: float
    entry_option_price: float
