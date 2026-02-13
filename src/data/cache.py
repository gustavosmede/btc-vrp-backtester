import hashlib
import json
import os
from pathlib import Path
from typing import Any, Callable, Optional

import pandas as pd

CACHE_DIR = Path(__file__).resolve().parent.parent.parent / "data"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _hash_key(namespace: str, params: dict) -> str:
    payload = json.dumps({"namespace": namespace, "params": params}, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def load_or_compute(
    namespace: str,
    params: dict,
    compute_fn: Callable[[], pd.DataFrame],
    force: bool = False,
    suffix: str = "parquet",
) -> pd.DataFrame:
    """Load cached DataFrame or compute and cache.

    Cached files live under data/<namespace>-<hash>.parquet
    """

    cache_dir = CACHE_DIR
    cache_dir.mkdir(exist_ok=True, parents=True)
    key = _hash_key(namespace, params)
    path = cache_dir / f"{namespace}-{key}.{suffix}"

    if path.exists() and not force:
        return pd.read_parquet(path)

    df = compute_fn()
    if not isinstance(df, pd.DataFrame):
        raise TypeError("compute_fn must return a pandas DataFrame")
    df.to_parquet(path, index=False)
    return df


def cache_exists(namespace: str, params: dict, suffix: str = "parquet") -> bool:
    key = _hash_key(namespace, params)
    path = CACHE_DIR / f"{namespace}-{key}.{suffix}"
    return path.exists()


def cache_path(namespace: str, params: dict, suffix: str = "parquet") -> Path:
    key = _hash_key(namespace, params)
    return CACHE_DIR / f"{namespace}-{key}.{suffix}"
