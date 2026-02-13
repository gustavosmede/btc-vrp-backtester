import datetime as dt
from dataclasses import dataclass
from typing import List, Optional

import pandas as pd

from .client import DeribitClient, safe_call


@dataclass
class OptionContract:
    instrument_name: str
    kind: str
    strike: float
    expiry: dt.datetime
    option_type: str


FIRST_DAY = dt.time(0, 0)


def parse_instrument_name(name: str) -> Optional[OptionContract]:
    try:
        parts = name.split("-")
        symbol, expiry_raw, strike_raw, opt_type = parts
        expiry = dt.datetime.strptime(expiry_raw, "%d%b%y")
        strike = float(strike_raw)
        kind = "option"
        return OptionContract(name, kind, strike, expiry, opt_type)
    except Exception:
        return None


def list_puts(client: DeribitClient, currency: str = "BTC") -> pd.DataFrame:
    instruments = safe_call(client.get_instruments, currency=currency, kind="option") or []
    rows = []
    for ins in instruments:
        name = ins.get("instrument_name")
        parsed = parse_instrument_name(name)
        if not parsed or parsed.option_type != "P":
            continue
        rows.append(
            {
                "instrument_name": name,
                "strike": parsed.strike,
                "expiry": parsed.expiry,
                "option_type": parsed.option_type,
            }
        )
    return pd.DataFrame(rows)


def choose_contract(
    puts: pd.DataFrame,
    spot: float,
    entry_date: dt.datetime,
    otm_pct: float = 0.05,
    target_tenor_days: int = 30,
    min_days: int = 25,
    max_days: int = 40,
) -> OptionContract:
    if puts.empty:
        expiry = entry_date + dt.timedelta(days=target_tenor_days)
        strike = round(spot * (1 - otm_pct), 0)
        name = f"BTC-{expiry.strftime('%d%b%y').upper()}-{int(strike)}-P"
        return OptionContract(name, "option", strike, expiry, "P")

    puts = puts.copy()
    puts["days"] = (puts["expiry"] - entry_date).dt.days
    filtered = puts[(puts["days"] >= min_days) & (puts["days"] <= max_days)]
    if filtered.empty:
        filtered = puts
    target_strike = spot * (1 - otm_pct)
    filtered["strike_diff"] = (filtered["strike"] - target_strike).abs()
    filtered["tenor_diff"] = (filtered["days"] - target_tenor_days).abs()
    filtered = filtered.sort_values(["tenor_diff", "strike_diff"])
    best = filtered.iloc[0]
    return OptionContract(
        best["instrument_name"], "option", float(best["strike"]), pd.to_datetime(best["expiry"]).to_pydatetime(), "P"
    )
