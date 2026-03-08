"use strict";
/**
 * Liquidity safety: LP value, locked value, lock ratio, market cap / liquidity ratio.
 * Deterministic given same API/cache inputs.
 */
Object.defineProperty(exports, "__esModule", { value: true });
exports.computeLiquidityRisk = computeLiquidityRisk;
exports.fetchLiquidityInputs = fetchLiquidityInputs;
const HIGH_MANIPULATION_RATIO = 30;
const LP_UNLOCK_RISK_THRESHOLD = 0.4; // deployer/insider hold > 40% LP tokens
/**
 * Compute liquidity metrics.
 * lp_lock_ratio = lp_locked / lp_value (0 if lp_value 0).
 * marketcap_to_liquidity = market_cap / total_liquidity (total_liquidity = lp_value for single pool).
 */
function computeLiquidityRisk(inputs) {
    const { lpValueUsd, lpLockedUsd, marketCapUsd, lpHolderShares, insiderAndDeployerAddresses } = inputs;
    const totalLiquidity = Math.max(0, lpValueUsd);
    const lpLockRatio = totalLiquidity > 0 ? Math.min(1, lpLockedUsd / totalLiquidity) : 0;
    const marketCapToLiquidityRatio = totalLiquidity > 0 ? marketCapUsd / totalLiquidity : 0;
    const highManipulationRisk = marketCapToLiquidityRatio > HIGH_MANIPULATION_RATIO;
    let lpUnlockRisk = false;
    if (lpHolderShares && insiderAndDeployerAddresses && insiderAndDeployerAddresses.size > 0) {
        const insiderShare = [...insiderAndDeployerAddresses].reduce((sum, addr) => sum + (lpHolderShares.get(addr.toLowerCase()) ?? 0), 0);
        lpUnlockRisk = insiderShare > LP_UNLOCK_RISK_THRESHOLD;
    }
    return {
        lpValueUsd,
        lpLockedUsd,
        lpLockRatio,
        marketCapToLiquidityRatio,
        highManipulationRisk,
        lpUnlockRisk,
    };
}
/**
 * Placeholder for fetching LP data from DexScreener / Uniswap subgraph.
 * In production: call APIs with cache; return LiquidityInputs.
 */
async function fetchLiquidityInputs(_tokenAddress, _chainId, _cache) {
    return null;
}
