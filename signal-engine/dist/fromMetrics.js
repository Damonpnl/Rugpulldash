"use strict";
/**
 * Build RugSignals from dashboard-style metrics (no raw holders/transfers).
 * Lets the Streamlit dashboard pass top10%, dev_sell%, lp%, etc. and get the composite score.
 */
Object.defineProperty(exports, "__esModule", { value: true });
exports.buildSignalsFromMetrics = buildSignalsFromMetrics;
exports.scoreFromMetrics = scoreFromMetrics;
const rugScoreEngine_js_1 = require("./rugScoreEngine.js");
const marketStructureAnalyzer_js_1 = require("./marketStructureAnalyzer.js");
/**
 * Build minimal RugSignals from high-level metrics for composite scoring.
 */
function buildSignalsFromMetrics(metrics) {
    const circulating = 100;
    const effectiveTop10 = Math.min(100, typeof metrics.trueHolderConcentration === 'number' && metrics.trueHolderConcentration > 0
        ? metrics.trueHolderConcentration
        : metrics.top10HolderPct);
    const trueHolderConcentration = effectiveTop10 / 100;
    const whaleDominance = typeof metrics.whaleDominance === 'number' && metrics.whaleDominance > 0
        ? metrics.whaleDominance / 100
        : 0;
    const cappedDevSellPct = Math.min(100, Math.max(0, metrics.devSellPct));
    const deployerHoldingKnown = metrics.deployerHoldingPct !== undefined && metrics.deployerHoldingPct !== null;
    const deployerHoldingPct = typeof metrics.deployerHoldingPct === 'number' && metrics.deployerHoldingPct > 0
        ? metrics.deployerHoldingPct / 100
        : 0;
    const insiderHoldings = deployerHoldingPct;
    const highRiskInsiderControl = insiderHoldings > 0.30;
    const deployerAddress = (metrics.deployerAddress && metrics.deployerAddress !== '0x0') ? metrics.deployerAddress : '0x0';
    const lpValueUsd = typeof metrics.liquidityUsd === 'number' && metrics.liquidityUsd > 0 ? metrics.liquidityUsd : 100;
    const lpLockedUsd = lpValueUsd * (Math.min(100, Math.max(0, metrics.lpLockedPct)) / 100);
    const marketCapUsd = typeof metrics.marketCapUsd === 'number' && metrics.marketCapUsd > 0 ? metrics.marketCapUsd : lpValueUsd * 10;
    const volume24hUsd = typeof metrics.volume24hUsd === 'number' && metrics.volume24hUsd >= 0 ? metrics.volume24hUsd : 0;
    const effectiveLiquidity = Math.max(lpValueUsd, volume24hUsd);
    const marketCapToLiquidityRatio = effectiveLiquidity > 0 ? marketCapUsd / effectiveLiquidity : 10;
    return {
        holderConcentration: {
            circulatingSupply: String(circulating),
            circulatingSupplyFormatted: circulating,
            trueHolderConcentration,
            whaleDominance,
            whaleClusterDominance: 0,
            top10ExcludedCount: 0,
            top10IncludedBalances: [effectiveTop10],
        },
        insiderCluster: {
            deployerAddress,
            deployBlockNumber: 0,
            insiderWallets: [],
            insiderHoldings,
            insiderSold: cappedDevSellPct / 100,
            insiderSellPressure: Math.min(1, cappedDevSellPct / 100),
            highRiskInsiderDump: cappedDevSellPct >= 50 && (!deployerHoldingKnown || deployerHoldingPct > 0.05),
            highRiskInsiderControl,
        },
        liquidity: {
            lpValueUsd,
            lpLockedUsd,
            lpLockRatio: lpValueUsd > 0 ? Math.min(1, lpLockedUsd / lpValueUsd) : metrics.lpLockedPct / 100,
            marketCapToLiquidityRatio,
            highManipulationRisk: marketCapToLiquidityRatio > 30 && lpValueUsd < 1_000_000,
            lpUnlockRisk: false,
        },
        contractPrivilege: {
            canMint: metrics.canMint ?? false,
            canChangeTax: metrics.canChangeTax ?? false,
            canBlacklist: metrics.canBlacklist ?? false,
            canPause: metrics.canPause ?? false,
            ownerAddress: null,
            score: (metrics.canMint ? 40 : 0) +
                (metrics.canChangeTax ? 25 : 0) +
                (metrics.canBlacklist ? 20 : 0) +
                (metrics.canPause ? 15 : 0),
        },
        distributionPattern: {
            bundleDistribution: false,
            walletCountInFirstBlocks: 0,
            blockRangeSize: 0,
        },
        honeypot: {
            isHoneypot: false,
            buySimulationSuccess: true,
            sellSimulationSuccess: true,
            restrictionDetected: false,
        },
        marketStructure: (0, marketStructureAnalyzer_js_1.computeMarketStructure)({
            liquidityUsd: lpValueUsd,
            marketCapUsd: marketCapUsd > 0 ? marketCapUsd : null,
            volume24hUsd: metrics.volume24hUsd ?? null,
            volume7dUsd: metrics.volume7dUsd ?? null,
            holderCount: metrics.holderCount ?? null,
            athPriceUsd: metrics.athPriceUsd ?? null,
            currentPriceUsd: metrics.currentPriceUsd ?? null,
        }),
    };
}
/**
 * Score from dashboard metrics only. Returns composite score + warnings.
 */
function scoreFromMetrics(metrics) {
    const signals = buildSignalsFromMetrics(metrics);
    return (0, rugScoreEngine_js_1.computeCompositeScore)(signals);
}
