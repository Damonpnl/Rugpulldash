"""
Centralized HTTP client for external APIs.
Uses consistent timeouts and error handling; returns None on failure.
"""

from typing import Any

DEFAULT_TIMEOUT = 15
POST_TIMEOUT = 30


def get_json(
    url: str,
    *,
    params: dict[str, str | int | float] | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> dict[str, Any] | list[Any] | None:
    """
    GET request; returns parsed JSON or None on failure.
    Used by DexScreener, CoinGecko, Etherscan, etc.
    """
    try:
        import requests
    except ImportError:
        return None
    try:
        r = requests.get(url, params=params, headers=headers or {}, timeout=timeout)
        if not r.ok:
            return None
        return r.json() if r.content else None
    except Exception:
        return None


def get_json_post(
    url: str,
    *,
    json_body: dict[str, Any],
    headers: dict[str, str] | None = None,
    timeout: int = POST_TIMEOUT,
) -> dict[str, Any] | None:
    """
    POST request with JSON body; returns parsed JSON or None on failure.
    Used by Dune, Uniswap subgraph, etc.
    """
    try:
        import requests
    except ImportError:
        return None
    try:
        r = requests.post(
            url,
            json=json_body,
            headers=headers or {"Content-Type": "application/json"},
            timeout=timeout,
        )
        if not r.ok:
            return None
        return r.json() if r.content else None
    except Exception:
        return None
