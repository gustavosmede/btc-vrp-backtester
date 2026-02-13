import datetime as dt
import logging
import math
from typing import Dict, Optional

import numpy as np
import pandas as pd

from src.data.cache import load_or_compute
from src.models.black_scholes import price_and_delta_put

from .client import DeribitClient, safe_call

logger = logging.getLogger(__name__)


def _to_ms(ts: dt.datetime) -> int:
    return int(ts.timestamp() * 1000)


def synthetic_price_path(start: dt.datetime, end: dt.datetime, start_price: float = 40000, vol: float = 0.6) -> pd.DataFrame:
    dates = pd.date_range(start=start, end=end, freq="1D")
    n = len(dates)
    dt_year = 1 / 365
    prices = [start_price]
    rng = np.random.default_rng(42)
    for _ in range(1, n):
        shock = rng.normal(0, vol * math.sqrt(dt_year))
        prices.append(prices[-1] * math.exp(shock))
    return pd.DataFrame({"timestamp": dates, "price": prices})


def get_spot_series(
    start: dt.datetime,
    end: dt.datetime,
    client: Optional[DeribitClient] = None,
    force: bool = False,
) -> pd.DataFrame:
    client = client or DeribitClient()

    def compute():
        # Deribit tradingview uses ms timestamps
        res = safe_call(
            client.get_tradingview,
            "BTC-PERPETUAL",
            start=_to_ms(start),
            end=_to_ms(end + dt.timedelta(days=1)),
            resolution="1D",
        )
        if not res or not res.get("ticks"):
            logger.warning("Falling back to synthetic spot series")
            return synthetic_price_path(start, end)

        df = pd.DataFrame({
            "timestamp": pd.to_datetime(res["ticks"], unit="ms"),
            "price": res["close"],
        })
        df = df.sort_values("timestamp")
        return df

    return load_or_compute(
        "spot-series",
        {"start": start.isoformat(), "end": end.isoformat()},
        compute,
        force=force,
    )


def estimate_iv_series(spot_df: pd.DataFrame, window: int = 30, iv_multiplier: float = 1.2) -> pd.Series:
    returns = spot_df["price"].pct_change()
    realized_vol = returns.rolling(window).std() * np.sqrt(365)
    iv = realized_vol * iv_multiplier
    iv = iv.bfill().fillna(iv_multiplier * 0.5)
    iv.index = pd.DatetimeIndex(pd.to_datetime(spot_df["timestamp"]))
    return iv


def option_mark_series(
    contract_name: str,
    strike: float,
    expiry: dt.datetime,
    spot_df: pd.DataFrame,
    iv_series: pd.Series,
    client: Optional[DeribitClient] = None,
) -> pd.DataFrame:
    client = client or DeribitClient()

    def compute():
        res = safe_call(
            client.get_tradingview,
            contract_name,
            start=_to_ms(spot_df["timestamp"].min()),
            end=_to_ms(spot_df["timestamp"].max() + pd.Timedelta(days=1)),
            resolution="1D",
        )
        if res and res.get("ticks") and res.get("close"):
            df = pd.DataFrame({
                "timestamp": pd.to_datetime(res["ticks"], unit="ms"),
                "mark_price": res["close"],
            })
            return df

        # fallback: price via BS using iv_series
        rows = []
        for ts, spot in zip(spot_df["timestamp"], spot_df["price"]):
            T = max((expiry - ts.to_pydatetime()).days / 365, 0.0001)
            if iv_series.empty:
                sigma = 0.6
            else:
                idx = iv_series.index.get_indexer([ts], method="nearest")[0]
                sigma = float(iv_series.iloc[idx])
            price, delta = price_and_delta_put(spot, strike, T, sigma)
            rows.append({"timestamp": ts, "mark_price": price, "model_delta": delta, "model_iv": sigma})
        return pd.DataFrame(rows)

    return load_or_compute(
        "option-series",
        {
            "contract": contract_name,
            "strike": strike,
            "expiry": expiry.isoformat(),
            "start": spot_df["timestamp"].min().isoformat(),
            "end": spot_df["timestamp"].max().isoformat(),
        },
        compute,
    )


def perp_funding_series(spot_df: pd.DataFrame, funding_rate: float = 0.0) -> pd.Series:
    # constant funding for demo; extendable
    daily = pd.Series(funding_rate / 365, index=spot_df["timestamp"])
    return daily
