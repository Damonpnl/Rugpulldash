/**
 * Liquidity safety: LP value, locked value, lock ratio, market cap / liquidity ratio.
 * Deterministic given same API/cache inputs.
 */

import type { LiquidityResult } from './types.js';

const HIGH_MANIPULATION_RATIO = 30;
const LP_UNLOCK_RISK_THRESHOLD = 0.4; // deployer/insider hold > 40% LP tokens

export interface LiquidityInputs {
  lpValueUsd: number;
  lpLockedUsd: number;
  marketCapUsd: number;
  /** LP token holder distribution: address -> share of LP supply (0-1). Include deployer + insider addresses. */
  lpHolderShares?: Map<string, number>;
  insiderAndDeployerAddresses?: Set<string>;
}

/**
 * Compute liquidity metrics.
 * lp_lock_ratio = lp_locked / lp_value (0 if lp_value 0).
 * marketcap_to_liquidity = market_cap / total_liquidity (total_liquidity = lp_value for single pool).
 */
export function computeLiquidityRisk(inputs: LiquidityInputs): LiquidityResult {
  const { lpValueUsd, lpLockedUsd, marketCapUsd, lpHolderShares, insiderAndDeployerAddresses } = inputs;
  const totalLiquidity = Math.max(0, lpValueUsd);
  const lpLockRatio = totalLiquidity > 0 ? Math.min(1, lpLockedUsd / totalLiquidity) : 0;
  const marketCapToLiquidityRatio = totalLiquidity > 0 ? marketCapUsd / totalLiquidity : 0;
  const highManipulationRisk = marketCapToLiquidityRatio > HIGH_MANIPULATION_RATIO;

  let lpUnlockRisk = false;
  if (lpHolderShares && insiderAndDeployerAddresses && insiderAndDeployerAddresses.size > 0) {
    const insiderShare = [...insiderAndDeployerAddresses].reduce(
      (sum, addr) => sum + (lpHolderShares.get(addr.toLowerCase()) ?? 0),
      0
    );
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
export async function fetchLiquidityInputs(
  _tokenAddress: string,
  _chainId: number,
  _cache?: import('./types.js').DataCache
): Promise<LiquidityInputs | null> {
  return null;
}
