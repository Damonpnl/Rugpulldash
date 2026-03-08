"""
Rug-pull risk indicators: sub-scores (0–100) and messages per factor.
Each function returns (score, message). Higher score = higher risk.
Explainability: comments describe why each factor matters for rug detection.
"""

from risk_engine.constants import (
    HOLDER_CONCENTRATION_HIGH,
    HOLDER_CONCENTRATION_MED,
    DEV_SELL_PCT_HIGH,
    DEV_SELL_PCT_MED,
    LP_LOCKED_PCT_SAFE,
    LP_LOCKED_PCT_LOW,
)


def score_holder_concentration(top10_pct: float) -> tuple[float, str]:
    """
    Score holder concentration. High concentration increases rug pull risk because
    a small number of wallets control the majority of supply and can dump or
    coordinate to move price.
    Returns (0-100 sub-score, flag message).
    """
    if top10_pct >= HOLDER_CONCENTRATION_HIGH:
        return 90, f"High concentration: top 10 hold {top10_pct:.1f}%"
    if top10_pct >= HOLDER_CONCENTRATION_MED:
        return 60, f"Medium concentration: top 10 hold {top10_pct:.1f}%"
    if top10_pct >= 25:
        return 30, f"Moderate concentration: top 10 hold {top10_pct:.1f}%"
    return 10, f"Low concentration: top 10 hold {top10_pct:.1f}%"


def score_holder_concentration_v2(
    true_concentration: float,
    whale_dominance: float = 0.0,
) -> tuple[float, str]:
    """
    Score using wallet-classified true holder data (burn/LP/CEX excluded).
    Single-wallet dominance amplifies risk: one whale can dump even if top-10
    aggregate looks moderate.
    Returns (0-100 sub-score, flag message).
    """
    if true_concentration >= HOLDER_CONCENTRATION_HIGH:
        score = 90
        msg = f"High concentration: top 10 real holders control {true_concentration:.1f}%"
    elif true_concentration >= HOLDER_CONCENTRATION_MED:
        score = 60
        msg = f"Medium concentration: top 10 real holders control {true_concentration:.1f}%"
    elif true_concentration >= 25:
        score = 30
        msg = f"Moderate concentration: top 10 real holders control {true_concentration:.1f}%"
    else:
        score = 10
        msg = f"Low concentration: top 10 real holders control {true_concentration:.1f}%"
    if whale_dominance >= 20:
        score = min(100, score + 20)
        msg += f"; single wallet dominates at {whale_dominance:.1f}%"
    return score, msg


def score_dev_sell(dev_sell_pct: float) -> tuple[float, str]:
    """
    Score developer/insider sell percentage. Large dev sells post-launch indicate
    dump risk; small or zero sells are safer.
    """
    if dev_sell_pct >= DEV_SELL_PCT_HIGH:
        return 95, f"Large dev sell detected: {dev_sell_pct:.1f}% of supply"
    if dev_sell_pct >= DEV_SELL_PCT_MED:
        return 65, f"Moderate dev sell: {dev_sell_pct:.1f}% of supply"
    if dev_sell_pct > 0:
        return 35, f"Small dev sell: {dev_sell_pct:.1f}% of supply"
    return 5, "No significant dev sell detected"


def score_lp_lock(lp_locked_pct: float) -> tuple[float, str]:
    """
    Score LP lock percentage. Higher locked LP = lower risk (liquidity cannot be
    removed easily). Unlocked or low lock = rug risk (creator can pull LP).
    We invert for risk score: more locked → lower score.
    """
    if lp_locked_pct >= LP_LOCKED_PCT_SAFE:
        return 5, f"LP largely locked: {lp_locked_pct:.1f}%"
    if lp_locked_pct >= LP_LOCKED_PCT_LOW:
        return 50, f"Moderate LP lock: {lp_locked_pct:.1f}%"
    if lp_locked_pct > 0:
        return 80, f"Low/unlocked LP: {lp_locked_pct:.1f}% locked"
    return 95, "Liquidity removal or no lock detected"


def score_mint_authority(renounced: bool) -> tuple[float, str]:
    """
    Mint authority: if not renounced, the contract can mint new tokens and
    dilute holders (common in rug/exploit). ERC20: typically not applicable;
    we default to safe in per-address lookup.
    """
    if renounced:
        return 0, "Mint authority renounced"
    return 85, "Mint authority not renounced (new tokens can be minted)"


def score_freeze_authority(disabled: bool) -> tuple[float, str]:
    """
    Freeze authority: if enabled, owner can freeze wallets (red flag for abuse).
    ERC20: typically not applicable; we default to safe in per-address lookup.
    """
    if disabled:
        return 0, "Freeze authority disabled"
    return 75, "Freeze authority enabled (wallets can be frozen)"


def score_large_transfer(detected: bool) -> tuple[float, str]:
    """
    Sudden large transfer from creator/insider can signal dump or wash trading.
    """
    if detected:
        return 70, "Sudden large transfer from creator/insider detected"
    return 0, "No suspicious large transfer in window"


def score_liquidity_usd(
    liquidity_usd: float | None,
    market_cap_usd: float | None = None,
) -> tuple[float, str]:
    """
    Score LP risk from absolute on-chain liquidity (DexScreener / Uniswap V2).
    Higher liquidity = harder to rug = lower risk score. Optionally adjusts by
    market-cap-to-liquidity ratio (thin liquidity vs large mcap = manipulation risk).
    """
    if liquidity_usd is None or liquidity_usd <= 0:
        return 50, "On-chain liquidity data unavailable"

    if liquidity_usd >= 10_000_000:
        score = 5
        msg = f"Very high liquidity: ${liquidity_usd:,.0f}"
    elif liquidity_usd >= 1_000_000:
        score = 20
        msg = f"High liquidity: ${liquidity_usd:,.0f}"
    elif liquidity_usd >= 100_000:
        score = 45
        msg = f"Moderate liquidity: ${liquidity_usd:,.0f}"
    elif liquidity_usd >= 10_000:
        score = 70
        msg = f"Low liquidity: ${liquidity_usd:,.0f}"
    else:
        score = 90
        msg = f"Very low liquidity: ${liquidity_usd:,.0f}"

    if market_cap_usd and market_cap_usd > 0:
        ratio = liquidity_usd / market_cap_usd
        if ratio >= 0.10:
            score = max(0, score - 10)
        elif ratio < 0.01 and market_cap_usd < 1_000_000_000:
            score = min(100, score + 15)

    return score, msg
