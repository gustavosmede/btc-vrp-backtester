.PHONY: setup fetch backtest app lint test

UV?=uv
PYTHON?=python

setup:
	@command -v $(UV) >/dev/null 2>&1 && $(UV) sync --all-extras --dev || pip install -e .[dev]

fetch:
	$(PYTHON) -m src.deribit.marketdata --start-date 2024-10-01 --end-date 2024-12-31 --otm-pct 0.05 --target-tenor 30

backtest:
	$(PYTHON) -m src.backtest.engine --start-date 2024-10-01 --end-date 2024-12-31 --otm-pct 0.05 --target-tenor 30 --sizing-mode contracts --contracts 1

app:
	streamlit run apps/streamlit_app.py

test:
	pytest
