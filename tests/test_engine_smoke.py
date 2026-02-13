import sys
from pathlib import Path
import datetime as dt

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.backtest.engine import run_backtest
from src.backtest.strategy_vrp import StrategyConfig


def test_smoke_backtest_runs():
    cfg = StrategyConfig(start_date=dt.datetime(2024, 10, 1), end_date=dt.datetime(2024, 11, 15), contracts=0.1)
    result = run_backtest(cfg)
    portfolio = result.get("portfolio")
    assert portfolio is not None
    assert not portfolio.empty
