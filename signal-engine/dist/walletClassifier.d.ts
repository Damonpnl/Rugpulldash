/**
 * Wallet classifier: exchange, LP contract, burn, team/dev, normal.
 * Deterministic: same address + same labels => same category.
 * Excludes burn, LP, exchange from "true" holder concentration.
 */
import type { WalletCategory, WalletClassification, HolderBalance } from './types.js';
/**
 * Classify a single wallet.
 * Deterministic: no randomness; contract detection via provided set.
 */
export declare function classifyWallet(address: string, options?: {
    isContract?: boolean;
    isLpPair?: boolean;
    label?: string;
    knownExchanges?: Set<string>;
    knownBurns?: Set<string>;
}): WalletClassification;
export declare function isExcludedFromConcentration(category: WalletCategory): boolean;
/**
 * Filter holder list to only wallets that count toward true holder concentration.
 * Sorted by balance descending (deterministic).
 */
export declare function filterHoldersForConcentration(holders: HolderBalance[]): HolderBalance[];
/**
 * Compute true holder concentration: sum(top 10 non-excluded) / circulating_supply.
 * circulating_supply = total_supply - sum(burn) - sum(lp_holdings) - sum(exchange).
 * If no circulating supply, returns 0.
 */
export declare function computeTrueHolderConcentration(holders: HolderBalance[], totalSupplyFormatted: number, decimals: number): {
    trueHolderConcentration: number;
    whaleDominance: number;
    top10IncludedBalances: number[];
    circulatingSupplyFormatted: number;
    top10ExcludedCount: number;
};
