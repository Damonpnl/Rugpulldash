"""
Token data service: token list, metadata, and per-token risk metrics.
Primary source: Dune Analytics. Fallback: mock data for demo mode.
"""

from utils import (
    load_token_data,
    fetch_from_dune,
    get_mock_tokens,
    get_top10_holder_pct,
    get_token_metadata,
    get_token_risk_metrics,
)

__all__ = [
    "load_token_data",
    "fetch_from_dune",
    "get_mock_tokens",
    "get_top10_holder_pct",
    "get_token_metadata",
    "get_token_risk_metrics",
]
