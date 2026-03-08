/**
 * Build RugSignals from dashboard-style metrics (no raw holders/transfers).
 * Lets the Streamlit dashboard pass top10%, dev_sell%, lp%, etc. and get the composite score.
 */
import type { CompositeRugScore, RugSignals } from './types.js';
export interface DashboardMetrics {
    top10HolderPct: number;
    devSellPct: number;
    lpLockedPct: number;
    largeTransferDetected: boolean;
    /** Deployer address (e.g. from Etherscan). Used for insider context when no transfer data. */
    deployerAddress?: string | null;
    /** Total liquidity in USD (e.g. from DexScreener or Uniswap). Used for liquidity risk. */
    liquidityUsd?: number | null;
    /** Market cap in USD (e.g. from DexScreener). Used for marketCapToLiquidity ratio. */
    marketCapUsd?: number | null;
    /** 24h trading volume USD (for market structure volume risk). */
    volume24hUsd?: number | null;
    /** 7d trading volume USD (for market structure volume risk). */
    volume7dUsd?: number | null;
    /** Holder count (for market structure adoption risk). */
    holderCount?: number | null;
    /** ATH price USD (for price collapse detection). */
    athPriceUsd?: number | null;
    /** Current price USD (for price collapse detection). */
    currentPriceUsd?: number | null;
    canMint?: boolean;
    canChangeTax?: boolean;
    canBlacklist?: boolean;
    canPause?: boolean;
    /**
     * True holder concentration (0–100) after excluding burn/LP/CEX/DEX-infra addresses.
     * When provided, used instead of top10HolderPct for concentration scoring — prevents
     * protocol-owned staking contracts from inflating rug risk (false positive for OHM-style tokens).
     */
    trueHolderConcentration?: number | null;
    /**
     * Single largest non-excluded wallet as % of circulating supply (0–100).
     * Separate from top10 aggregate — a single 30% holder is more dangerous than
     * ten holders at 3% each, even if both read as "30% top holder concentration".
     */
    whaleDominance?: number | null;
    /**
     * Deployer's current holdings as % of circulating supply (from holder analysis).
     * Non-zero means insider hasn't sold/burned their stake — adds to insider sell signal.
     */
    deployerHoldingPct?: number | null;
}
/**
 * Build minimal RugSignals from high-level metrics for composite scoring.
 */
export declare function buildSignalsFromMetrics(metrics: DashboardMetrics): RugSignals;
/**
 * Score from dashboard metrics only. Returns composite score + warnings.
 */
export declare function scoreFromMetrics(metrics: DashboardMetrics): CompositeRugScore;
