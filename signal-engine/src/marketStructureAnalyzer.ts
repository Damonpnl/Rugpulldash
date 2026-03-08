/**
 * Market Structure Risk Module.
 * Evaluates economic stability of a token market: liquidity depth,
 * marketcap/liquidity ratio, trading activity, holder base size, and price collapse.
 * Used to correctly flag fragile microcap tokens as high risk.
 */

import type { MarketStructureInput, MarketStructureResult } from './types.js';

// --- Liquidity risk (total DEX liquidity) ---
const LIQUIDITY_HIGH_THRESHOLD_USD = 20_000;   // below = HIGH
const LIQUIDITY_MEDIUM_MAX_USD = 100_000;      // 20k–100k = MEDIUM, above = LOW
const LIQUIDITY_HARD_OVERRIDE_USD = 10_000;    // below = hard override HIGH RISK

// --- Market cap / liquidity ratio ---
const RATIO_HIGH_THRESHOLD = 40;               // above = HIGH manipulation risk
const RATIO_MEDIUM_MIN = 20;                   // 20–40 = MEDIUM, below = LOW
const RATIO_HARD_OVERRIDE = 100;               // above = hard override HIGH RISK (only when liquidity is low)
/** DEX liquidity above this = large-cap token (e.g. SHIB); ratio > 100 is CEX dominance, not rug. */
const LIQUIDITY_LARGE_CAP_THRESHOLD_USD = 1_000_000;
/** CEX-dominant large cap: use 24h volume (CEX+DEX) as effective liquidity for ratio. */
const LARGE_CAP_MARKET_CAP_USD = 500_000_000;   // $500M+ market cap
const LARGE_CAP_VOLUME_24H_USD = 1_000_000;     // $1M+ 24h volume => treat as liquid CEX-traded

// --- Trading activity ---
const VOLUME_24H_HIGH_RISK_USD = 1_000;        // below = HIGH volume risk
const VOLUME_7D_HIGH_RISK_USD = 10_000;       // below = HIGH volume risk

// --- Holder base ---
const HOLDER_HIGH_RISK = 300;                  // below = HIGH
const HOLDER_MEDIUM_RISK = 1_000;              // below = MEDIUM

// --- Price collapse (drawdown from ATH) ---
const DRAWDOWN_HIGH = 0.90;                   // >90% = HIGH
const DRAWDOWN_MEDIUM_MIN = 0.70;             // 70–90% = MEDIUM

// --- Composite weights ---
const W_LIQUIDITY = 0.35;
const W_MARKETCAP_LIQUIDITY = 0.25;
const W_VOLUME = 0.20;
const W_HOLDER = 0.10;
const W_COLLAPSE = 0.10;

/**
 * Liquidity risk from total DEX liquidity.
 * < $20k HIGH, $20k–$100k MEDIUM, > $100k LOW.
 */
function liquidityRisk(liquidityUsd: number): { risk: 'low' | 'medium' | 'high'; score: number } {
  if (liquidityUsd < LIQUIDITY_HIGH_THRESHOLD_USD) {
    return { risk: 'high', score: 100 };
  }
  if (liquidityUsd < LIQUIDITY_MEDIUM_MAX_USD) {
    return { risk: 'medium', score: 50 };
  }
  return { risk: 'low', score: 0 };
}

/**
 * 2. Market cap to liquidity ratio risk.
 * > 40 HIGH, 20–40 MEDIUM, < 20 LOW.
 */
function marketCapLiquidityRisk(ratio: number): { risk: 'low' | 'medium' | 'high'; score: number } | null {
  if (!Number.isFinite(ratio) || ratio < 0) return null;
  if (ratio > RATIO_HIGH_THRESHOLD) {
    return { risk: 'high', score: 100 };
  }
  if (ratio >= RATIO_MEDIUM_MIN) {
    return { risk: 'medium', score: 50 };
  }
  return { risk: 'low', score: 0 };
}

/**
 * 3. Trading activity risk from 24h and 7d volume.
 * 24h < $1k or 7d < $10k => HIGH.
 */
function volumeRisk(volume24hUsd: number | null | undefined, volume7dUsd: number | null | undefined): { risk: 'low' | 'medium' | 'high'; score: number } | null {
  const v24 = volume24hUsd != null && Number.isFinite(volume24hUsd) ? volume24hUsd : null;
  const v7 = volume7dUsd != null && Number.isFinite(volume7dUsd) ? volume7dUsd : null;
  if (v24 === null && v7 === null) return null;

  const high24 = v24 !== null && v24 < VOLUME_24H_HIGH_RISK_USD;
  const high7 = v7 !== null && v7 < VOLUME_7D_HIGH_RISK_USD;
  if (high24 || high7) {
    return { risk: 'high', score: 100 };
  }
  return { risk: 'low', score: 0 };
}

/**
 * 4. Holder base size risk.
 * < 300 HIGH, < 1000 MEDIUM, else LOW.
 */
function holderRisk(holderCount: number | null | undefined): { risk: 'low' | 'medium' | 'high'; score: number } | null {
  if (holderCount == null || !Number.isFinite(holderCount) || holderCount < 0) return null;
  if (holderCount < HOLDER_HIGH_RISK) {
    return { risk: 'high', score: 100 };
  }
  if (holderCount < HOLDER_MEDIUM_RISK) {
    return { risk: 'medium', score: 50 };
  }
  return { risk: 'low', score: 0 };
}

/**
 * 5. Price collapse risk (drawdown from ATH).
 * drawdown = (ATH - current) / ATH. > 90% HIGH, 70–90% MEDIUM.
 */
function collapseRisk(athPriceUsd: number | null | undefined, currentPriceUsd: number | null | undefined): { risk: 'low' | 'medium' | 'high'; score: number } | null {
  const ath = athPriceUsd != null && Number.isFinite(athPriceUsd) && athPriceUsd > 0 ? athPriceUsd : null;
  const cur = currentPriceUsd != null && Number.isFinite(currentPriceUsd) && currentPriceUsd >= 0 ? currentPriceUsd : null;
  if (ath === null || cur === null) return null;

  const drawdown = (ath - cur) / ath;
  if (drawdown > DRAWDOWN_HIGH) {
    return { risk: 'high', score: 100 };
  }
  if (drawdown >= DRAWDOWN_MEDIUM_MIN) {
    return { risk: 'medium', score: 50 };
  }
  return { risk: 'low', score: 0 };
}

/**
 * Compute market structure result from inputs.
 * Uses CEX-inclusive data: effective liquidity = max(DEX liquidity, 24h volume) so
 * large CEX-traded tokens (e.g. SHIB) get a sane market cap/liquidity ratio.
 * Large-cap rule: market cap > $500M and 24h volume > $1M => LOW liquidity and ratio risk.
 */
export function computeMarketStructure(input: MarketStructureInput): MarketStructureResult {
  const liquidityUsd = Number.isFinite(input.liquidityUsd) && input.liquidityUsd >= 0 ? input.liquidityUsd : 0;
  const volume24h = input.volume24hUsd != null && Number.isFinite(input.volume24hUsd) && input.volume24hUsd >= 0 ? input.volume24hUsd : 0;
  const marketCapUsd = input.marketCapUsd != null && Number.isFinite(input.marketCapUsd) && input.marketCapUsd >= 0 ? input.marketCapUsd : null;

  // Effective liquidity for ratio: include CEX depth via 24h volume (CEX+DEX). So tokens
  // with huge CEX volume but modest DEX liquidity get ratio = mcap / volume, not mcap / dex_liq.
  const effectiveLiquidity = Math.max(liquidityUsd, volume24h);
  const ratio = effectiveLiquidity > 0 && marketCapUsd != null ? marketCapUsd / effectiveLiquidity : (liquidityUsd > 0 && marketCapUsd != null ? marketCapUsd / liquidityUsd : 0);

  const isLargeCapCex = marketCapUsd != null && marketCapUsd >= LARGE_CAP_MARKET_CAP_USD && volume24h >= LARGE_CAP_VOLUME_24H_USD;

  const liq = isLargeCapCex ? { risk: 'low' as const, score: 0 } : liquidityRisk(liquidityUsd);
  const mcapLiq = isLargeCapCex ? { risk: 'low' as const, score: 0 } : marketCapLiquidityRisk(ratio);
  const vol = volumeRisk(input.volume24hUsd, input.volume7dUsd);
  const hold = holderRisk(input.holderCount);
  const coll = collapseRisk(input.athPriceUsd, input.currentPriceUsd);

  // Composite: 0.35 liquidity + 0.25 marketcap_liquidity + 0.20 volume + 0.10 holder + 0.10 collapse
  let composite = W_LIQUIDITY * liq.score;
  composite += mcapLiq ? W_MARKETCAP_LIQUIDITY * mcapLiq.score : 0;
  composite += vol ? W_VOLUME * vol.score : 0;
  composite += hold ? W_HOLDER * hold.score : 0;
  composite += coll ? W_COLLAPSE * coll.score : 0;
  // Normalize if some components are missing (weights don't sum to 1)
  const totalWeight = W_LIQUIDITY + (mcapLiq ? W_MARKETCAP_LIQUIDITY : 0) + (vol ? W_VOLUME : 0) + (hold ? W_HOLDER : 0) + (coll ? W_COLLAPSE : 0);
  if (totalWeight < 1 && totalWeight > 0) {
    composite = (composite / totalWeight) * (W_LIQUIDITY + W_MARKETCAP_LIQUIDITY + W_VOLUME + W_HOLDER + W_COLLAPSE);
  }
  const compositeScore = Math.round(Math.min(100, Math.max(0, composite)));

  const overrideReasons: string[] = [];
  if (liquidityUsd < LIQUIDITY_HARD_OVERRIDE_USD) {
    overrideReasons.push(`Liquidity $${liquidityUsd.toLocaleString()} < $10,000`);
  }
  // Only treat ratio > 100 as hard override when DEX liquidity is low. Large-cap tokens (e.g. SHIB)
  // have most volume on CEX, so a high mcap/DEX-liquidity ratio is normal — not a rug signal.
  if (
    liquidityUsd > 0 &&
    liquidityUsd < LIQUIDITY_LARGE_CAP_THRESHOLD_USD &&
    marketCapUsd != null &&
    ratio > RATIO_HARD_OVERRIDE
  ) {
    overrideReasons.push(`Market cap/liquidity ratio ${ratio.toFixed(0)} > 100`);
  }
  const hardOverride = overrideReasons.length > 0;

  return {
    liquidityRisk: liq.risk,
    liquidityScore: liq.score,
    marketCapLiquidityRisk: mcapLiq?.risk ?? null,
    marketCapLiquidityScore: mcapLiq?.score ?? 0,
    volumeRisk: vol?.risk ?? null,
    volumeScore: vol?.score ?? 0,
    holderRisk: hold?.risk ?? null,
    holderScore: hold?.score ?? 0,
    collapseRisk: coll?.risk ?? null,
    collapseScore: coll?.score ?? 0,
    compositeScore,
    rawHolderCount: input.holderCount != null && Number.isFinite(input.holderCount) ? input.holderCount : null,
    hardOverride,
    overrideReasons,
  };
}
