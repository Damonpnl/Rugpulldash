#!/usr/bin/env node
"use strict";
/**
 * CLI: read JSON from stdin (dashboard metrics), output composite score JSON.
 * Usage: echo '{"top10HolderPct":45,...}' | node dist/cli.js
 */
Object.defineProperty(exports, "__esModule", { value: true });
const fromMetrics_js_1 = require("./fromMetrics.js");
function parsePayload(raw) {
    const rawPayload = JSON.parse(raw || '{}');
    const deployerHolding = rawPayload.deployerHoldingPct !== undefined && rawPayload.deployerHoldingPct !== null
        ? Number(rawPayload.deployerHoldingPct)
        : rawPayload.deployer_holding_pct !== undefined && rawPayload.deployer_holding_pct !== null
            ? Number(rawPayload.deployer_holding_pct)
            : null;
    return {
        top10HolderPct: Number(rawPayload.top10HolderPct ?? rawPayload.top10_holder_pct ?? 0),
        devSellPct: Number(rawPayload.devSellPct ?? rawPayload.dev_sell_pct ?? 0),
        lpLockedPct: Number(rawPayload.lpLockedPct ?? rawPayload.lp_locked_pct ?? 50),
        largeTransferDetected: Boolean(rawPayload.largeTransferDetected ?? rawPayload.large_transfer_detected ?? false),
        deployerAddress: rawPayload.deployerAddress ?? rawPayload.deployer_address ?? null,
        liquidityUsd: rawPayload.liquidityUsd ?? rawPayload.liquidity_usd ?? null,
        marketCapUsd: rawPayload.marketCapUsd ?? rawPayload.market_cap_usd ?? null,
        volume24hUsd: rawPayload.volume24hUsd ?? rawPayload.volume_24h_usd ?? null,
        volume7dUsd: rawPayload.volume7dUsd ?? rawPayload.volume_7d_usd ?? null,
        holderCount: rawPayload.holderCount ?? rawPayload.holder_count ?? null,
        athPriceUsd: rawPayload.athPriceUsd ?? rawPayload.ath_price_usd ?? null,
        currentPriceUsd: rawPayload.currentPriceUsd ?? rawPayload.current_price_usd ?? null,
        canMint: rawPayload.canMint ?? rawPayload.mint_authority_renounced === false,
        canChangeTax: rawPayload.canChangeTax ?? false,
        canBlacklist: rawPayload.canBlacklist ?? false,
        canPause: rawPayload.canPause ?? rawPayload.freeze_authority_disabled === false,
        trueHolderConcentration: rawPayload.trueHolderConcentration ?? rawPayload.true_holder_concentration ?? null,
        whaleDominance: rawPayload.whaleDominance ?? rawPayload.whale_dominance ?? null,
        deployerHoldingPct: deployerHolding,
    };
}
function main() {
    let stdin = '';
    process.stdin.setEncoding('utf8');
    process.stdin.on('data', (chunk) => {
        stdin += chunk;
    });
    process.stdin.on('end', () => {
        try {
            const metrics = parsePayload(stdin);
            const compositeScore = (0, fromMetrics_js_1.scoreFromMetrics)(metrics);
            process.stdout.write(JSON.stringify(compositeScore, null, 0));
        }
        catch (err) {
            process.stderr.write(String(err));
            process.exit(1);
        }
    });
}
main();
