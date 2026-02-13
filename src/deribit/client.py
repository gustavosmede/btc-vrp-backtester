import logging
import time
from typing import Any, Dict, Optional

import requests
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


class DeribitClient:
    """Minimal Deribit public REST wrapper with retries and graceful fallbacks."""

    def __init__(self, base_url: str = "https://www.deribit.com/api/v2"):
        self.base_url = base_url.rstrip("/")

    @retry(wait=wait_exponential(multiplier=1, min=1, max=8), stop=stop_after_attempt(3))
    def _get(self, path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        resp = requests.get(url, params=params, timeout=10)
        if resp.status_code == 429:
            # backoff manually
            retry_after = int(resp.headers.get("Retry-After", "1"))
            time.sleep(retry_after)
            resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        if "result" not in data:
            raise ValueError(f"Unexpected response: {data}")
        return data["result"]

    def get_instruments(self, currency: str = "BTC", kind: str = "option") -> Dict[str, Any]:
        params = {"currency": currency, "kind": kind, "expired": False}
        return self._get("/public/get_instruments", params=params)

    def get_ticker(self, instrument_name: str) -> Dict[str, Any]:
        return self._get("/public/ticker", params={"instrument_name": instrument_name})

    def get_tradingview(self, instrument_name: str, start: int, end: int, resolution: str = "1D") -> Dict[str, Any]:
        params = {
            "instrument_name": instrument_name,
            "start_timestamp": start,
            "end_timestamp": end,
            "resolution": resolution,
        }
        return self._get("/public/get_tradingview_chart_data", params=params)

    def get_order_book(self, instrument_name: str) -> Dict[str, Any]:
        return self._get("/public/get_order_book", params={"instrument_name": instrument_name})


def safe_call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except Exception as exc:  # broad but we log
        logger.warning("Deribit call failed: %s", exc)
        return None
