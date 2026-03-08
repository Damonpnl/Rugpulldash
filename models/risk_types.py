"""
Risk scoring types: inputs to the risk engine and structured output (RiskReport).
"""

from typing import Literal, TypedDict


RiskTier = Literal["low", "medium", "high"]


class RiskFactor(TypedDict, total=False):
    """A single risk factor with sub-score and explanation."""
    name: str
    score: float  # 0-100
    message: str


class TokenMetrics(TypedDict, total=False):
    """
    Normalized token metrics passed into the risk calculator.
    All optional; missing values use safe defaults to avoid over-penalising.
    """
    top10_holder_pct: float
    dev_sell_pct: float | None
    lp_locked_pct: float | None
    liquidity_usd: float | None
    market_cap_usd: float | None
    mint_authority_renounced: bool
    freeze_authority_disabled: bool
    large_transfer_detected: bool
    # Wallet-classified holder analysis (when available)
    whale_dominance: float
    deployer_holding_pct: float | None
    holder_analysis_done: bool


class RiskReport(TypedDict, total=False):
    """
    Structured output of the risk engine.
    calculate_risk_score(token_metrics) -> RiskReport
    """
    risk_score: int  # 0-100 (same as overall_score; kept for API compatibility)
    overall_score: int  # 0-100
    risk_tier: RiskTier
    individual_risk_factors: list[RiskFactor]
    key_flags: str  # Concise UI summary
    explanation: str
