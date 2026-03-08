/**
 * Market Structure Risk Module.
 * Evaluates economic stability of a token market: liquidity depth,
 * marketcap/liquidity ratio, trading activity, holder base size, and price collapse.
 * Used to correctly flag fragile microcap tokens as high risk.
 */
import type { MarketStructureInput, MarketStructureResult } from './types.js';
/**
 * Compute market structure result from inputs.
 * Uses CEX-inclusive data: effective liquidity = max(DEX liquidity, 24h volume) so
 * large CEX-traded tokens (e.g. SHIB) get a sane market cap/liquidity ratio.
 * Large-cap rule: market cap > $500M and 24h volume > $1M => LOW liquidity and ratio risk.
 */
export declare function computeMarketStructure(input: MarketStructureInput): MarketStructureResult;
