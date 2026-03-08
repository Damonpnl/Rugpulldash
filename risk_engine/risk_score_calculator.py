"""
Composite risk score calculator.
Interface: calculate_risk_score(token_metrics) -> RiskReport
Also supports row-based (DataFrame) scoring for the token table.
"""

from typing import Any

import pandas as pd

from models.risk_types import RiskReport, RiskTier, TokenMetrics, RiskFactor
from risk_engine.constants import (
    WEIGHT_HOLDER_CONC,
    WEIGHT_DEV_SELL,
    WEIGHT_LP,
    WEIGHT_MINT_AUTH,
    WEIGHT_FREEZE_AUTH,
    WEIGHT_LARGE_TRANSFER,
    HOLDER_CONCENTRATION_MED,
    DEV_SELL_PCT_MED,
    LP_LOCKED_PCT_LOW,
    RISK_TIER_HIGH_THRESHOLD,
    RISK_TIER_MED_THRESHOLD,
)
from risk_engine.rugpull_indicators import (
    score_holder_concentration,
    score_holder_concentration_v2,
    score_dev_sell,
    score_lp_lock,
    score_liquidity_usd,
    score_mint_authority,
    score_freeze_authority,
    score_large_transfer,
)


def _tier_from_score(risk_score: float) -> RiskTier:
    if risk_score >= RISK_TIER_HIGH_THRESHOLD:
        return "high"
    if risk_score >= RISK_TIER_MED_THRESHOLD:
        return "medium"
    return "low"


def calculate_risk_score(metrics: TokenMetrics) -> RiskReport:
    """
    Compute a structured risk report from normalized token metrics.
    Missing metrics use safe defaults so we do not over-penalise.
    Returns RiskReport with overall_score, risk_tier, individual_risk_factors, explanation.
    """
    top10 = float(metrics.get("top10_holder_pct", 0))
    whale = float(metrics.get("whale_dominance", 0))
    deployer_pct = metrics.get("deployer_holding_pct")
    holder_analysis_done = bool(metrics.get("holder_analysis_done"))
    dev_sell_pct = metrics.get("dev_sell_pct")
    lp_locked_pct = metrics.get("lp_locked_pct")
    liquidity_usd = metrics.get("liquidity_usd")
    market_cap_usd = metrics.get("market_cap_usd")

    if whale > 0 or deployer_pct is not None:
        s_conc, msg_conc = score_holder_concentration_v2(top10, whale)
    else:
        s_conc, msg_conc = score_holder_concentration(top10)

    s_lp, msg_lp = score_liquidity_usd(liquidity_usd, market_cap_usd)
    has_lp_data = liquidity_usd is not None and liquidity_usd > 0

    if dev_sell_pct is not None:
        s_dev, msg_dev = score_dev_sell(min(100.0, float(dev_sell_pct)))
        if deployer_pct is not None and deployer_pct > 5:
            s_dev = min(100, s_dev + 20)
            msg_dev += f"; deployer still holds {deployer_pct:.1f}% of supply"
        elif holder_analysis_done and deployer_pct is None and float(dev_sell_pct) >= 50:
            s_dev = min(s_dev, 30)
            msg_dev = (
                f"Dev sold {float(dev_sell_pct):.1f}% (deployer not currently holding — "
                "possible protocol distribution)"
            )
    elif deployer_pct is not None and deployer_pct > 10:
        s_dev = 60 if deployer_pct > 20 else 35
        msg_dev = f"Deployer holds {deployer_pct:.1f}% of supply (insider risk)"
    else:
        s_dev, msg_dev = 5, "Dev sell data unavailable for this lookup"

    s_mint, msg_mint = 0, "Mint authority not applicable (ERC20)"
    s_freeze, msg_freeze = 0, "Freeze authority not applicable (ERC20)"
    s_xfer, msg_xfer = score_large_transfer(bool(metrics.get("large_transfer_detected", False)))

    # Use LP lock when available; otherwise liquidity_usd scoring already applied in s_lp
    if lp_locked_pct is not None:
        s_lp, msg_lp = score_lp_lock(float(lp_locked_pct))

    weighted = (
        WEIGHT_HOLDER_CONC * s_conc
        + WEIGHT_DEV_SELL * s_dev
        + WEIGHT_LP * s_lp
        + WEIGHT_MINT_AUTH * s_mint
        + WEIGHT_FREEZE_AUTH * s_freeze
        + WEIGHT_LARGE_TRANSFER * s_xfer
    )
    risk_score = int(round(min(100, max(0, weighted))))
    risk_tier = _tier_from_score(risk_score)

    factors: list[RiskFactor] = [
        {"name": "holder_concentration", "score": s_conc, "message": msg_conc},
        {"name": "dev_sell", "score": s_dev, "message": msg_dev},
        {"name": "lp", "score": s_lp, "message": msg_lp},
        {"name": "mint_authority", "score": s_mint, "message": msg_mint},
        {"name": "freeze_authority", "score": s_freeze, "message": msg_freeze},
        {"name": "large_transfer", "score": s_xfer, "message": msg_xfer},
    ]
    flags = [msg_conc]
    if dev_sell_pct is not None or deployer_pct is not None:
        flags.append(msg_dev)
    if has_lp_data or lp_locked_pct is not None:
        flags.append(msg_lp)
    key_flags = " | ".join(flags[:5])

    parts = [f"{risk_tier.capitalize()} risk (score {risk_score}):"]
    parts.append(f"Top 10 real holders control {top10:.1f}% of circulating supply.")
    if whale >= 20:
        parts.append(f"Single largest wallet: {whale:.1f}%.")
    parts.append(msg_dev)
    if has_lp_data:
        parts.append(f"Total DEX liquidity: ${liquidity_usd:,.0f} USD (used as LP proxy).")
    else:
        parts.append("Liquidity data unavailable.")
    missing = []
    if dev_sell_pct is None and deployer_pct is None:
        missing.append("dev sell")
    missing.append("LP lock %")
    missing.append("contract authority")
    parts.append(
        f"{', '.join(m.capitalize() for m in missing)} not available for this lookup (requires Dune per-token queries)."
    )
    explanation = " ".join(parts)

    return {
        "risk_score": risk_score,
        "overall_score": risk_score,
        "risk_tier": risk_tier,
        "individual_risk_factors": factors,
        "key_flags": key_flags,
        "explanation": explanation,
    }


def compute_risk_score_with_context(
    top10_pct: float,
    liquidity_usd: float | None = None,
    market_cap_usd: float | None = None,
    dev_sell_pct: float | None = None,
    whale_dominance: float = 0.0,
    deployer_holding_pct: float | None = None,
    holder_analysis_done: bool = False,
) -> dict[str, Any]:
    """
    Compute a rug risk score for a custom address lookup using all available data.
    Uses wallet-classified true holder concentration when whale_dominance > 0 or
    deployer_holding_pct is set. Returns dict with risk_score, risk_tier, key_flags, explanation.
    """
    metrics: TokenMetrics = {
        "top10_holder_pct": top10_pct,
        "whale_dominance": whale_dominance,
        "deployer_holding_pct": deployer_holding_pct,
        "holder_analysis_done": holder_analysis_done,
        "liquidity_usd": liquidity_usd,
        "market_cap_usd": market_cap_usd,
        "dev_sell_pct": dev_sell_pct,
        "large_transfer_detected": False,
    }
    report = calculate_risk_score(metrics)
    return {
        "risk_score": report["risk_score"],
        "risk_tier": report["risk_tier"],
        "key_flags": report["key_flags"],
        "explanation": report["explanation"],
    }


def compute_risk_score(row: pd.Series) -> dict[str, Any]:
    """
    Compute overall risk score (0-100) from a token table row.
    Row must have: top10_holder_pct, dev_sell_pct, lp_locked_pct,
    mint_authority_renounced, freeze_authority_disabled, large_transfer_detected.
    """
    top10 = float(row.get("top10_holder_pct", 0))
    dev_sell = min(100.0, float(row.get("dev_sell_pct", 0)))
    lp_lock = float(row.get("lp_locked_pct", 0))
    mint_renounced = bool(row.get("mint_authority_renounced", True))
    freeze_disabled = bool(row.get("freeze_authority_disabled", True))
    large_xfer = bool(row.get("large_transfer_detected", False))

    s_conc, msg_conc = score_holder_concentration(top10)
    s_dev, msg_dev = score_dev_sell(dev_sell)
    s_lp, msg_lp = score_lp_lock(lp_lock)
    s_mint, msg_mint = score_mint_authority(mint_renounced)
    s_freeze, msg_freeze = score_freeze_authority(freeze_disabled)
    s_xfer, msg_xfer = score_large_transfer(large_xfer)

    weighted = (
        WEIGHT_HOLDER_CONC * s_conc
        + WEIGHT_DEV_SELL * s_dev
        + WEIGHT_LP * s_lp
        + WEIGHT_MINT_AUTH * s_mint
        + WEIGHT_FREEZE_AUTH * s_freeze
        + WEIGHT_LARGE_TRANSFER * s_xfer
    )
    risk_score = min(100, max(0, round(weighted, 0)))
    risk_tier = _tier_from_score(risk_score)

    flags = [msg_conc, msg_dev, msg_lp, msg_mint, msg_freeze, msg_xfer]
    risk_keywords = (
        "high", "medium", "large", "moderate", "small dev", "not renounced",
        "enabled", "low/unlocked", "liquidity removal", "sudden large",
    )
    flags = [
        f for f in flags
        if f and ("No " not in f and ("not renounced" in f or "enabled" in f or any(k in f.lower() for k in risk_keywords)))
    ]
    if not flags:
        flags = ["No major red flags in dataset"]

    explanation = _build_explanation(
        risk_tier, risk_score, top10, dev_sell, lp_lock,
        mint_renounced, freeze_disabled, large_xfer,
    )
    return {
        "risk_score": int(risk_score),
        "risk_tier": risk_tier,
        "key_flags": " | ".join(flags[:5]),
        "explanation": explanation,
    }


def _build_explanation(
    risk_tier: str,
    score: float,
    top10: float,
    dev_sell: float,
    lp_lock: float,
    mint_renounced: bool,
    freeze_disabled: bool,
    large_xfer: bool,
) -> str:
    parts = [f"{risk_tier.capitalize()} risk (score {score:.0f}):"]
    if top10 >= HOLDER_CONCENTRATION_MED:
        parts.append(f"Top 10 holders control {top10:.1f}% of supply.")
    if dev_sell >= DEV_SELL_PCT_MED:
        parts.append(f"Creator/dev sold {dev_sell:.1f}% of supply post-launch.")
    if lp_lock < LP_LOCKED_PCT_LOW:
        parts.append(f"Low or unlocked liquidity ({lp_lock:.1f}% locked).")
    if not mint_renounced:
        parts.append("Mint authority not renounced.")
    if not freeze_disabled:
        parts.append("Freeze authority is enabled.")
    if large_xfer:
        parts.append("Large transfer from creator wallet detected.")
    if risk_tier == "low" and len(parts) == 1:
        parts.append("No major red flags in the analyzed metrics.")
    return " ".join(parts)


def add_risk_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Add risk_score, risk_tier, key_flags, explanation to dataframe."""
    if df.empty:
        df["risk_score"] = []
        df["risk_tier"] = []
        df["key_flags"] = []
        df["explanation"] = []
        return df
    if "dev_sell_pct" in df.columns:
        df = df.copy()
        df["dev_sell_pct"] = pd.to_numeric(df["dev_sell_pct"], errors="coerce").clip(upper=100.0)
    rows = []
    for _, row in df.iterrows():
        risk_result = compute_risk_score(row)
        rows.append(risk_result)
    risk_df = pd.DataFrame(rows)
    return pd.concat([df.reset_index(drop=True), risk_df], axis=1)
