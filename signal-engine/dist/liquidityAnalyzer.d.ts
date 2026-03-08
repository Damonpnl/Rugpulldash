/**
 * Liquidity safety: LP value, locked value, lock ratio, market cap / liquidity ratio.
 * Deterministic given same API/cache inputs.
 */
import type { LiquidityResult } from './types.js';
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
export declare function computeLiquidityRisk(inputs: LiquidityInputs): LiquidityResult;
/**
 * Placeholder for fetching LP data from DexScreener / Uniswap subgraph.
 * In production: call APIs with cache; return LiquidityInputs.
 */
export declare function fetchLiquidityInputs(_tokenAddress: string, _chainId: number, _cache?: import('./types.js').DataCache): Promise<LiquidityInputs | null>;
