/**
 * Composite rug risk score and warning labels.
 * total_risk_score = 0.35 * holder + 0.25 * insider + 0.15 * contract + 0.25 * market_structure
 * Categories: 0-30 low, 30-60 moderate, 60-80 high, 80-100 extreme.
 * Hard overrides force HIGH RISK when: liquidity < $10k, ratio > 100,
 * holder_count < 100 AND dev sells, or insider control > 40%.
 * Deterministic.
 */
import type { CompositeRugScore, RugSignals } from './types.js';
export declare function computeCompositeScore(signals: RugSignals): CompositeRugScore;
