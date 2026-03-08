"""
Token and holder data types used across data ingestion and risk analysis.
"""

from typing import TypedDict


class EtherscanCreatorResult(TypedDict, total=False):
    """Result of Etherscan contract-creation lookup."""
    contractCreator: str
    txHash: str
    contractAddress: str


class TokenMetadata(TypedDict, total=False):
    """Name, symbol, and launch metadata for a token."""
    name: str | None
    symbol: str | None
    launch_date: str | None


# Alias for backward compatibility with existing code that uses TokenMetadataResult
TokenMetadataResult = TokenMetadata


class TokenRiskMetrics(TypedDict, total=False):
    """Per-token risk-related metrics from Dune or other sources."""
    dev_sell_pct: float
    lp_locked_pct: float | None
    large_transfer_detected: bool


class TokenRow(TypedDict, total=False):
    """Flat row schema for token list (Dune query or mock)."""
    token_address: str
    name: str
    symbol: str
    launch_date: str
    top10_holder_pct: float
    dev_sell_pct: float
    lp_locked_pct: float
    mint_authority_renounced: bool
    freeze_authority_disabled: bool
    large_transfer_detected: bool


class HolderAnalysisResult(TypedDict, total=False):
    """
    Output of wallet-classified holder analysis (burn/LP/CEX excluded).
    Used for true holder concentration and deployer-holding signals.
    """
    true_holder_concentration: float | None
    whale_dominance: float | None
    raw_top10_pct: float | None
    excluded_pct: float
    excluded_categories: dict[str, int]
    deployer_holding_pct: float | None
    real_holder_count: int
