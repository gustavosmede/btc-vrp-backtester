import numpy as np
import pandas as pd


def annualized_return(returns: pd.Series, periods_per_year: int = 365) -> float:
    if returns.empty:
        return 0.0
    compounded = (1 + returns).prod()
    years = len(returns) / periods_per_year
    if years == 0:
        return 0.0
    return compounded ** (1 / years) - 1


def annualized_vol(returns: pd.Series, periods_per_year: int = 365) -> float:
    return returns.std() * np.sqrt(periods_per_year)


def sharpe_ratio(returns: pd.Series, rf: float = 0.0, periods_per_year: int = 365) -> float:
    excess = returns - rf / periods_per_year
    vol = annualized_vol(excess, periods_per_year)
    if vol == 0:
        return 0.0
    return annualized_return(excess, periods_per_year) / vol


def max_drawdown(equity: pd.Series) -> float:
    roll_max = equity.cummax()
    dd = equity / roll_max - 1
    return dd.min()


def compute_metrics(pnl_df: pd.DataFrame) -> dict:
    if pnl_df.empty:
        return {}
    returns = pnl_df["returns"].fillna(0)
    equity = (1 + returns).cumprod()

    metrics = {
        "ann_return": annualized_return(returns),
        "ann_vol": annualized_vol(returns),
        "sharpe": sharpe_ratio(returns),
        "max_drawdown": max_drawdown(equity),
        "skew": returns.skew(),
        "kurtosis": returns.kurtosis(),
        "hit_ratio": (returns > 0).mean(),
        "total_days": len(returns),
    }

    if "spot" in pnl_df.columns:
        spot_ret = pnl_df["spot"].pct_change().fillna(0)
        metrics["corr_with_spot"] = returns.corr(spot_ret)

    return metrics
