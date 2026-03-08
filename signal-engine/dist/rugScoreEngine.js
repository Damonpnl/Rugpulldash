"use strict";
/**
 * Composite rug risk score and warning labels.
 * total_risk_score = 0.35 * holder + 0.25 * insider + 0.15 * contract + 0.25 * market_structure
 * Categories: 0-30 low, 30-60 moderate, 60-80 high, 80-100 extreme.
 * Hard overrides force HIGH RISK when: liquidity < $10k, ratio > 100,
 * holder_count < 100 AND dev sells, or insider control > 40%.
 * Deterministic.
 */
Object.defineProperty(exports, "__esModule", { value: true });
exports.computeCompositeScore = computeCompositeScore;
const WEIGHT_HOLDER = 0.35;
const WEIGHT_INSIDER = 0.25;
const WEIGHT_CONTRACT = 0.15;
const WEIGHT_MARKET_STRUCTURE = 0.25;
function holderConcentrationToScore(h) {
    const c = h.trueHolderConcentration;
    if (c >= 0.7)
        return 95;
    if (c >= 0.5)
        return 80;
    if (c >= 0.4)
        return 65;
    if (c >= 0.25)
        return 45;
    return Math.min(100, Math.round(c * 100));
}
function insiderToScore(i) {
    let s = 0;
    if (i.highRiskInsiderDump)
        s += 50;
    if (i.highRiskInsiderControl)
        s += 40;
    s += Math.min(50, Math.round(i.insiderSellPressure * 80));
    s += Math.min(30, Math.round(i.insiderHoldings * 80));
    return Math.min(100, s);
}
function liquidityToScore(l) {
    let s = 0;
    if (l.highManipulationRisk)
        s += 60;
    if (l.lpUnlockRisk)
        s += 50;
    s += Math.round((1 - l.lpLockRatio) * 40);
    return Math.min(100, s);
}
function distributionToScore(d) {
    return d.bundleDistribution ? 70 : 0;
}
function honeypotToExtraWarning(h) {
    if (!h.isHoneypot)
        return null;
    return {
        label: 'Honeypot / Sell Restriction',
        severity: 'high',
        message: 'Sell restriction or honeypot behavior detected.',
        value: h.restrictionDetected ? 'restriction' : 'sell failed',
    };
}
/** Hard override: liquidity < $10k, ratio > 100, holder < 100 + dev sells, insider > 40% */
function checkHardOverrides(signals, ms) {
    const reasons = [...ms.overrideReasons];
    if (signals.liquidity.lpValueUsd > 0 && signals.liquidity.lpValueUsd < 10_000) {
        if (!reasons.some((r) => r.includes('$10,000'))) {
            reasons.push(`Liquidity $${signals.liquidity.lpValueUsd.toLocaleString()} < $10,000`);
        }
    }
    // Only apply ratio > 100 override when DEX liquidity is low. Large-caps (e.g. SHIB) have high
    // mcap/DEX-liquidity because most volume is on CEX — that's not a microcap rug signal.
    if (signals.liquidity.lpValueUsd > 0 &&
        signals.liquidity.lpValueUsd < 1_000_000 &&
        signals.liquidity.marketCapToLiquidityRatio > 100) {
        if (!reasons.some((r) => r.includes('ratio'))) {
            reasons.push(`Market cap/liquidity ratio ${signals.liquidity.marketCapToLiquidityRatio.toFixed(0)} > 100`);
        }
    }
    const holderCount = ms.rawHolderCount;
    const devSellsDetected = signals.insiderCluster.insiderSold > 0;
    if (holderCount != null && holderCount < 100 && devSellsDetected) {
        reasons.push(`Holder count ${holderCount} < 100 and dev sells detected`);
    }
    if (signals.insiderCluster.insiderHoldings > 0.4) {
        reasons.push(`Insider wallets control ${(signals.insiderCluster.insiderHoldings * 100).toFixed(0)}% of supply (>40%)`);
    }
    return {
        forceHighRisk: reasons.length > 0,
        reasons,
    };
}
function computeCompositeScore(signals) {
    const holderScore = holderConcentrationToScore(signals.holderConcentration);
    const insiderScore = insiderToScore(signals.insiderCluster);
    const liquidityScore = liquidityToScore(signals.liquidity);
    const contractScore = signals.contractPrivilege.score;
    const distributionScore = distributionToScore(signals.distributionPattern);
    const marketStructureScore = signals.marketStructure.compositeScore;
    const score = Math.round(WEIGHT_HOLDER * holderScore +
        WEIGHT_INSIDER * insiderScore +
        WEIGHT_CONTRACT * contractScore +
        WEIGHT_MARKET_STRUCTURE * marketStructureScore);
    let clamped = Math.max(0, Math.min(100, score));
    let category = clamped >= 80 ? 'extreme' : clamped >= 60 ? 'high' : clamped >= 30 ? 'moderate' : 'low';
    const hardOverrideResult = checkHardOverrides(signals, signals.marketStructure);
    if (hardOverrideResult.forceHighRisk) {
        category = category === 'extreme' ? 'extreme' : 'high';
        clamped = Math.max(clamped, 60);
    }
    const warnings = [];
    if (signals.holderConcentration.whaleDominance >= 0.4) {
        warnings.push({
            label: 'Whale Controlled Supply',
            severity: 'high',
            message: `Largest holder controls ${(signals.holderConcentration.whaleDominance * 100).toFixed(1)}% of circulating supply.`,
            value: `${(signals.holderConcentration.whaleDominance * 100).toFixed(1)}%`,
        });
    }
    if (signals.insiderCluster.highRiskInsiderDump) {
        warnings.push({
            label: 'Insider Dumping',
            severity: 'high',
            message: `Insider sell pressure ${(signals.insiderCluster.insiderSellPressure * 100).toFixed(0)}% (threshold 50%).`,
            value: signals.insiderCluster.insiderSellPressure,
        });
    }
    if (signals.insiderCluster.highRiskInsiderControl) {
        warnings.push({
            label: 'Insider Control',
            severity: 'high',
            message: `Insiders control ${(signals.insiderCluster.insiderHoldings * 100).toFixed(1)}% of supply (>30%).`,
            value: `${(signals.insiderCluster.insiderHoldings * 100).toFixed(1)}%`,
        });
    }
    if (signals.liquidity.highManipulationRisk) {
        warnings.push({
            label: 'High Manipulation Risk',
            severity: 'high',
            message: `Market cap / liquidity ratio ${signals.liquidity.marketCapToLiquidityRatio.toFixed(0)} (>30).`,
            value: signals.liquidity.marketCapToLiquidityRatio,
        });
    }
    if (signals.liquidity.lpUnlockRisk) {
        warnings.push({
            label: 'LP Unlock Risk',
            severity: 'high',
            message: 'Deployer or insiders hold >40% of LP tokens.',
        });
    }
    if (signals.liquidity.lpLockRatio < 0.5) {
        warnings.push({
            label: 'Liquidity Rug Risk',
            severity: 'medium',
            message: `Low LP lock ratio: ${(signals.liquidity.lpLockRatio * 100).toFixed(0)}%.`,
            value: `${(signals.liquidity.lpLockRatio * 100).toFixed(0)}%`,
        });
    }
    if (signals.contractPrivilege.score >= 40) {
        warnings.push({
            label: 'Privileged Contract',
            severity: signals.contractPrivilege.score >= 70 ? 'high' : 'medium',
            message: 'Contract owner has privileged capabilities (mint/tax/blacklist/pause).',
            value: signals.contractPrivilege.score,
        });
    }
    if (signals.distributionPattern.bundleDistribution) {
        warnings.push({
            label: 'Bundle Distribution',
            severity: 'medium',
            message: `>${signals.distributionPattern.walletCountInFirstBlocks} wallets received from deployer in first ${signals.distributionPattern.blockRangeSize} blocks.`,
            value: signals.distributionPattern.walletCountInFirstBlocks,
        });
    }
    const honeypotW = honeypotToExtraWarning(signals.honeypot);
    if (honeypotW)
        warnings.push(honeypotW);
    // Market structure warnings
    const ms = signals.marketStructure;
    if (ms.liquidityRisk === 'high') {
        warnings.push({
            label: 'Microcap Liquidity Risk',
            severity: 'high',
            message: `Liquidity $${signals.liquidity.lpValueUsd.toLocaleString()} is below $20,000 (High Risk).`,
            value: signals.liquidity.lpValueUsd,
        });
    }
    if (ms.marketCapLiquidityRisk === 'high') {
        warnings.push({
            label: 'High Market Cap to Liquidity Ratio',
            severity: 'high',
            message: `Market cap/liquidity ratio ${signals.liquidity.marketCapToLiquidityRatio.toFixed(0)} (>40).`,
            value: signals.liquidity.marketCapToLiquidityRatio,
        });
    }
    if (ms.volumeRisk === 'high') {
        warnings.push({
            label: 'Low Trading Activity',
            severity: 'high',
            message: '24h volume < $1,000 or 7d volume < $10,000.',
            value: 'low_volume',
        });
    }
    if (ms.holderRisk === 'high' || ms.holderRisk === 'medium') {
        warnings.push({
            label: 'Low Holder Base',
            severity: ms.holderRisk === 'high' ? 'high' : 'medium',
            message: `Holder count ${ms.rawHolderCount ?? '?'} (${ms.holderRisk} risk).`,
            value: ms.rawHolderCount ?? undefined,
        });
    }
    if (ms.collapseRisk === 'high' || ms.collapseRisk === 'medium') {
        warnings.push({
            label: 'Price Collapse Detected',
            severity: ms.collapseRisk === 'high' ? 'high' : 'medium',
            message: `Significant drawdown from ATH (${ms.collapseRisk} risk).`,
            value: ms.collapseScore,
        });
    }
    if (hardOverrideResult.forceHighRisk) {
        warnings.push({
            label: 'Hard Override: Extreme Risk',
            severity: 'high',
            message: hardOverrideResult.reasons.join('; '),
            value: 'override',
        });
    }
    const classificationLabel = category === 'extreme'
        ? 'EXTREME RISK'
        : category === 'high' || hardOverrideResult.forceHighRisk
            ? 'HIGH RISK MICROCAP'
            : category === 'moderate'
                ? 'MODERATE RISK'
                : 'LOW RISK';
    return {
        score: clamped,
        category,
        classificationLabel,
        holderConcentrationScore: holderScore,
        insiderSellScore: insiderScore,
        liquidityRiskScore: liquidityScore,
        contractPrivilegeScore: contractScore,
        distributionPatternScore: distributionScore,
        marketStructureScore: ms.compositeScore,
        marketStructure: ms,
        hardOverride: hardOverrideResult.forceHighRisk,
        overrideReasons: hardOverrideResult.reasons,
        warnings,
    };
}
