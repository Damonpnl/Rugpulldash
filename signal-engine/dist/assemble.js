"use strict";
/**
 * Assemble full RugSignals from classified holders, transfers, and liquidity/contract data.
 * Computes whale_cluster_dominance (first 100 blocks from deployer) and all sub-scores.
 * Deterministic.
 */
Object.defineProperty(exports, "__esModule", { value: true });
exports.computeWhaleClusterDominance = computeWhaleClusterDominance;
exports.assembleRugSignals = assembleRugSignals;
const walletClassifier_js_1 = require("./walletClassifier.js");
const insiderCluster_js_1 = require("./insiderCluster.js");
const liquidityAnalyzer_js_1 = require("./liquidityAnalyzer.js");
const contractRiskScanner_js_1 = require("./contractRiskScanner.js");
const marketStructureAnalyzer_js_1 = require("./marketStructureAnalyzer.js");
const WHALE_CLUSTER_BLOCKS = 100;
function sumBalancesForAddresses(holders, addresses) {
    const addrSet = new Set([...addresses].map((a) => a.toLowerCase().trim()));
    return holders
        .filter((h) => addrSet.has(h.address.toLowerCase().trim()))
        .reduce((s, h) => s + h.balanceFormatted, 0);
}
/**
 * Compute whale_cluster_dominance = sum(balances of wallets that received from deployer in first 100 blocks) / circulating_supply.
 */
function computeWhaleClusterDominance(holders, circulatingSupplyFormatted, transfers, deployerAddress, deployBlockNumber) {
    if (circulatingSupplyFormatted <= 0)
        return 0;
    const addrs = (0, insiderCluster_js_1.getAddressesReceivedFromDeployerInFirstNBlocks)(transfers, deployerAddress, deployBlockNumber, WHALE_CLUSTER_BLOCKS);
    addrs.add(deployerAddress.toLowerCase().trim());
    const sum = sumBalancesForAddresses(holders, addrs);
    return Math.min(1, sum / circulatingSupplyFormatted);
}
/**
 * Build full RugSignals from on-chain–style inputs.
 * Classifies wallets, detects deployer, computes concentration + insider + liquidity + contract + distribution + honeypot.
 */
function assembleRugSignals(inputs) {
    const { holders, transfers, totalSupplyFormatted, decimals, tokenContext, walletLabels = new Map(), liquidityInputs, contractPrivileges, honeypotStub, } = inputs;
    const labels = walletLabels;
    const classified = holders.map((h) => {
        const opts = labels.get(h.address.toLowerCase());
        const cl = (0, walletClassifier_js_1.classifyWallet)(h.address, {
            isContract: opts?.isContract,
            isLpPair: opts?.isLpPair,
            label: opts?.label,
        });
        return { ...h, category: cl.category };
    });
    const conc = (0, walletClassifier_js_1.computeTrueHolderConcentration)(classified, totalSupplyFormatted, decimals);
    const deployerInfo = (0, insiderCluster_js_1.detectDeployer)(transfers, tokenContext.deployerAddress ?? undefined);
    const deployerAddress = deployerInfo?.deployerAddress ?? tokenContext.deployerAddress ?? '0x0';
    const deployBlockNumber = deployerInfo?.deployBlockNumber ?? tokenContext.deployBlockNumber ?? 0;
    const whaleClusterDominance = computeWhaleClusterDominance(classified, conc.circulatingSupplyFormatted, transfers, deployerAddress, deployBlockNumber);
    const holderConcentration = {
        circulatingSupply: String(Math.round(conc.circulatingSupplyFormatted * 10 ** decimals)),
        circulatingSupplyFormatted: conc.circulatingSupplyFormatted,
        trueHolderConcentration: conc.trueHolderConcentration,
        whaleDominance: conc.whaleDominance,
        whaleClusterDominance,
        top10ExcludedCount: conc.top10ExcludedCount,
        top10IncludedBalances: conc.top10IncludedBalances,
    };
    const holderBalancesForInsider = classified.map((h) => ({ address: h.address, balanceFormatted: h.balanceFormatted }));
    const insiderCluster = deployerInfo
        ? (0, insiderCluster_js_1.computeInsiderCluster)(transfers, totalSupplyFormatted, holderBalancesForInsider, deployerAddress, deployBlockNumber, decimals)
        : {
            deployerAddress: '0x0',
            deployBlockNumber: 0,
            insiderWallets: [],
            insiderHoldings: 0,
            insiderSold: 0,
            insiderSellPressure: 0,
            highRiskInsiderDump: false,
            highRiskInsiderControl: false,
        };
    const liquidity = (0, liquidityAnalyzer_js_1.computeLiquidityRisk)(liquidityInputs ?? {
        lpValueUsd: 0,
        lpLockedUsd: 0,
        marketCapUsd: 0,
    });
    const contractPrivilege = (0, contractRiskScanner_js_1.computeContractPrivilegeRisk)(contractPrivileges ?? {
        canMint: false,
        canChangeTax: false,
        canBlacklist: false,
        canPause: false,
        ownerAddress: null,
    });
    const distributionPattern = deployerInfo
        ? (0, contractRiskScanner_js_1.detectBundleDistribution)(transfers, deployerAddress, deployBlockNumber)
        : { bundleDistribution: false, walletCountInFirstBlocks: 0, blockRangeSize: 0 };
    const honeypot = (0, contractRiskScanner_js_1.computeHoneypotResult)(honeypotStub);
    const liqInputs = liquidityInputs ?? { lpValueUsd: 0, lpLockedUsd: 0, marketCapUsd: 0 };
    const marketStructure = (0, marketStructureAnalyzer_js_1.computeMarketStructure)({
        liquidityUsd: liqInputs.lpValueUsd,
        marketCapUsd: liqInputs.marketCapUsd > 0 ? liqInputs.marketCapUsd : null,
        holderCount: holders.length,
    });
    return {
        holderConcentration,
        insiderCluster,
        liquidity,
        contractPrivilege,
        distributionPattern,
        honeypot,
        marketStructure,
    };
}
