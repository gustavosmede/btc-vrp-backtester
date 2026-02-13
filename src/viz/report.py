import logging
from pathlib import Path
from typing import Dict

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

logger = logging.getLogger(__name__)


def build_figures(portfolio: pd.DataFrame) -> Dict[str, go.Figure]:
    figs = {}
    if portfolio.empty:
        return figs

    figs["equity"] = px.line(portfolio, x="timestamp", y=portfolio["cum_pnl"], title="Equity Curve (cum PnL)")
    dd = portfolio["cum_pnl"] - portfolio["cum_pnl"].cummax()
    figs["drawdown"] = px.area(portfolio, x="timestamp", y=dd, title="Drawdown")
    figs["returns_hist"] = px.histogram(portfolio, x="returns", nbins=40, title="Daily Returns Histogram")
    figs["pnl_components"] = px.line(
        portfolio,
        x="timestamp",
        y=["pnl_option", "pnl_hedge", "funding", "fees"],
        title="PnL Breakdown",
    )
    figs["delta_exposure"] = px.line(portfolio, x="timestamp", y="hedge_position", title="Delta Exposure (Perp)")
    figs["scatter"] = px.scatter(portfolio, x="spot", y="returns", trendline="ols", title="Returns vs Spot Level")
    return figs


def save_html_report(portfolio: pd.DataFrame, output_path: Path = Path("reports/vrp_report.html")) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figs = build_figures(portfolio)
    if not figs:
        logger.warning("No figures to save")
        return output_path

    html_parts = [fig.to_html(full_html=False, include_plotlyjs="cdn") for fig in figs.values()]
    html = "\n".join(html_parts)
    output_path.write_text(html)
    logger.info("Report written to %s", output_path)
    return output_path
