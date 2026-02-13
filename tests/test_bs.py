import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.models.black_scholes import put_price, put_delta


def test_put_price_monotonic():
    p1 = put_price(40000, 38000, 30/365, 0.6)
    p2 = put_price(40000, 36000, 30/365, 0.6)
    assert p1 > p2


def test_put_delta_sign():
    delta = put_delta(40000, 38000, 30/365, 0.5)
    assert delta < 0
