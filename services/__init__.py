"""
Services layer: data ingestion and normalization.
- Token data: Dune token list, metadata, risk metrics; mock data.
- Liquidity: DexScreener, Uniswap V2, CoinGecko.
- Holder analysis: Goldrush holders, Etherscan deployer, wallet classification.
"""

from services.token_data_service import (
    load_token_data,
    fetch_from_dune,
    get_mock_tokens,
    get_top10_holder_pct,
    get_token_metadata,
    get_token_risk_metrics,
)
from services.liquidity_service import (
    fetch_dexscreener_token_pairs,
    dexscreener_liquidity_usd,
    dexscreener_volume_24h_usd,
    fetch_uniswap_v2_pairs,
    uniswap_v2_liquidity_usd,
    fetch_coingecko_token_market,
)
from services.holder_analysis_service import (
    fetch_etherscan_contract_creator,
    fetch_goldrush_token_holders,
    analyze_token_holders,
    top10_holder_pct_from_goldrush,
    goldrush_holder_count,
    detect_protocol_contracts_from_holders,
)

__all__ = [
    "load_token_data",
    "fetch_from_dune",
    "get_mock_tokens",
    "get_top10_holder_pct",
    "get_token_metadata",
    "get_token_risk_metrics",
    "fetch_dexscreener_token_pairs",
    "dexscreener_liquidity_usd",
    "dexscreener_volume_24h_usd",
    "fetch_uniswap_v2_pairs",
    "uniswap_v2_liquidity_usd",
    "fetch_coingecko_token_market",
    "fetch_etherscan_contract_creator",
    "fetch_goldrush_token_holders",
    "analyze_token_holders",
    "top10_holder_pct_from_goldrush",
    "goldrush_holder_count",
    "detect_protocol_contracts_from_holders",
]
