import math
from typing import Tuple

import numpy as np
from scipy.stats import norm


def _d1(S: float, K: float, T: float, sigma: float, r: float = 0.0) -> float:
    return (math.log(S / K) + (r + 0.5 * sigma**2) * T) / (sigma * math.sqrt(T))


def _d2(d1: float, sigma: float, T: float) -> float:
    return d1 - sigma * math.sqrt(T)


def put_price(S: float, K: float, T: float, sigma: float, r: float = 0.0) -> float:
    if T <= 0:
        return max(K - S, 0.0)
    d1 = _d1(S, K, T, sigma, r)
    d2 = _d2(d1, sigma, T)
    return K * math.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1)


def put_delta(S: float, K: float, T: float, sigma: float, r: float = 0.0) -> float:
    if T <= 0:
        return -1.0 if S < K else 0.0
    d1 = _d1(S, K, T, sigma, r)
    return norm.cdf(d1) - 1.0


def implied_vol_put(S: float, K: float, T: float, price: float, r: float = 0.0, tol: float = 1e-6, max_iter: int = 100) -> float:
    if T <= 0:
        return 0.0
    sigma = 0.5
    for _ in range(max_iter):
        p = put_price(S, K, T, sigma, r)
        vega = _vega(S, K, T, sigma, r)
        if vega < 1e-8:
            break
        incr = (p - price) / vega
        sigma -= incr
        if abs(incr) < tol:
            break
    return max(sigma, 1e-4)


def _vega(S: float, K: float, T: float, sigma: float, r: float = 0.0) -> float:
    if T <= 0:
        return 0.0
    d1 = _d1(S, K, T, sigma, r)
    return S * norm.pdf(d1) * math.sqrt(T)


def price_and_delta_put(S: float, K: float, T: float, sigma: float, r: float = 0.0) -> Tuple[float, float]:
    return put_price(S, K, T, sigma, r), put_delta(S, K, T, sigma, r)
