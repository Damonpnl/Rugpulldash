"use strict";
/**
 * Insider cluster: deployer + early receivers from deployer (first 500 blocks).
 * Computes insider_holdings, insider_sold, insider_sell_pressure.
 * Deterministic: same transfers + same deployer => same result.
 */
Object.defineProperty(exports, "__esModule", { value: true });
exports.detectDeployer = detectDeployer;
exports.getAddressesReceivedFromDeployerInFirstNBlocks = getAddressesReceivedFromDeployerInFirstNBlocks;
exports.findInsiderWallets = findInsiderWallets;
exports.computeInsiderCluster = computeInsiderCluster;
const INSIDER_BLOCK_WINDOW = 500;
const INSIDER_HOLDINGS_HIGH_RISK_THRESHOLD = 0.3; // >30% supply
const INSIDER_SELL_PRESSURE_HIGH_RISK_THRESHOLD = 0.5;
function normalizeAddr(a) {
    return a.toLowerCase().trim();
}
/**
 * Detect deployer: "from" of the first transfer (mint) or contract creator.
 * If no transfers, returns null.
 */
function detectDeployer(transfers, creatorAddress) {
    if (creatorAddress) {
        const creator = normalizeAddr(creatorAddress);
        const firstByCreator = transfers
            .filter((t) => normalizeAddr(t.from) === creator)
            .sort((a, b) => a.blockNumber - b.blockNumber)[0];
        if (firstByCreator) {
            return { deployerAddress: creator, deployBlockNumber: firstByCreator.blockNumber };
        }
    }
    if (transfers.length === 0)
        return null;
    const sorted = [...transfers].sort((a, b) => a.blockNumber - b.blockNumber);
    const first = sorted[0];
    return {
        deployerAddress: normalizeAddr(first.from),
        deployBlockNumber: first.blockNumber,
    };
}
const WHALE_CLUSTER_BLOCK_WINDOW = 100;
/**
 * Wallets that received tokens from deployer within first N blocks.
 */
function getAddressesReceivedFromDeployerInFirstNBlocks(transfers, deployerAddress, deployBlockNumber, nBlocks) {
    const deployer = normalizeAddr(deployerAddress);
    const blockEnd = deployBlockNumber + nBlocks;
    const set = new Set();
    for (const t of transfers) {
        if (normalizeAddr(t.from) !== deployer)
            continue;
        if (t.blockNumber < deployBlockNumber || t.blockNumber > blockEnd)
            continue;
        set.add(normalizeAddr(t.to));
    }
    return set;
}
/**
 * Wallets that received tokens from deployer within first INSIDER_BLOCK_WINDOW blocks.
 */
function findInsiderWallets(transfers, deployerAddress, deployBlockNumber) {
    const deployer = normalizeAddr(deployerAddress);
    const blockEnd = deployBlockNumber + INSIDER_BLOCK_WINDOW;
    const receivedFromDeployer = new Map();
    for (const t of transfers) {
        if (normalizeAddr(t.from) !== deployer)
            continue;
        if (t.blockNumber > blockEnd)
            continue;
        const to = normalizeAddr(t.to);
        const existing = receivedFromDeployer.get(to);
        if (existing === undefined || t.blockNumber < existing) {
            receivedFromDeployer.set(to, t.blockNumber);
        }
    }
    return Array.from(receivedFromDeployer.entries()).map(([address, firstReceivedBlock]) => ({
        address,
        firstReceivedBlock,
        fromDeployer: true,
    }));
}
/**
 * Sum current balances for a set of addresses (from holder list).
 */
function sumBalances(holderBalances, addresses) {
    const addrSet = new Set([...addresses].map(normalizeAddr));
    return holderBalances
        .filter((h) => addrSet.has(normalizeAddr(h.address)))
        .reduce((s, h) => s + h.balanceFormatted, 0);
}
/**
 * Sum outbound transfer amounts for a set of addresses.
 * value in TransferRecord is raw (wei/smallest unit); pass decimals to get formatted amount.
 */
function sumTransfersOut(transfers, addresses, decimals, valuesFormattedOverride) {
    const addrSet = new Set([...addresses].map(normalizeAddr));
    const divisor = 10 ** decimals;
    let sum = 0;
    for (const t of transfers) {
        if (!addrSet.has(normalizeAddr(t.from)))
            continue;
        const key = `${t.transactionHash}-${t.from}-${t.to}-${t.blockNumber}`;
        const val = valuesFormattedOverride?.get(key) ?? parseFloat(t.value) / divisor;
        sum += val;
    }
    return sum;
}
/**
 * Build insider cluster result.
 * insider_holdings = sum(balance(insider_wallets)) / total_supply
 * insider_sold = sum(transfers_out(insider_wallets)) / total_supply
 * insider_sell_pressure = insider_sold / insider_holdings (0 if holdings 0)
 */
function computeInsiderCluster(transfers, totalSupplyFormatted, holderBalances, deployerAddress, deployBlockNumber, decimals, transferValuesFormatted) {
    const insiderWallets = findInsiderWallets(transfers, deployerAddress, deployBlockNumber);
    const insiderSet = new Set(insiderWallets.map((w) => w.address));
    insiderSet.add(normalizeAddr(deployerAddress));
    const insiderHoldingsSum = sumBalances(holderBalances, insiderSet);
    const insiderHoldings = totalSupplyFormatted > 0 ? insiderHoldingsSum / totalSupplyFormatted : 0;
    const insiderSoldSum = sumTransfersOut(transfers, insiderSet, decimals, transferValuesFormatted);
    const insiderSold = totalSupplyFormatted > 0 ? insiderSoldSum / totalSupplyFormatted : 0;
    const insiderSellPressure = insiderHoldingsSum > 0 ? insiderSoldSum / insiderHoldingsSum : 0;
    return {
        deployerAddress: normalizeAddr(deployerAddress),
        deployBlockNumber,
        insiderWallets,
        insiderHoldings: Math.min(1, insiderHoldings),
        insiderSold: Math.min(1, insiderSold),
        insiderSellPressure,
        highRiskInsiderDump: insiderSellPressure > INSIDER_SELL_PRESSURE_HIGH_RISK_THRESHOLD,
        highRiskInsiderControl: insiderHoldings > INSIDER_HOLDINGS_HIGH_RISK_THRESHOLD,
    };
}
