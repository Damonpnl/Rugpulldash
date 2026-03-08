/**
 * Insider cluster: deployer + early receivers from deployer (first 500 blocks).
 * Computes insider_holdings, insider_sold, insider_sell_pressure.
 * Deterministic: same transfers + same deployer => same result.
 */

import type { TransferRecord, InsiderClusterResult, InsiderWallet } from './types.js';

const INSIDER_BLOCK_WINDOW = 500;
const INSIDER_HOLDINGS_HIGH_RISK_THRESHOLD = 0.3;  // >30% supply
const INSIDER_SELL_PRESSURE_HIGH_RISK_THRESHOLD = 0.5;

function normalizeAddr(a: string): string {
  return a.toLowerCase().trim();
}

/**
 * Detect deployer: "from" of the first transfer (mint) or contract creator.
 * If no transfers, returns null.
 */
export function detectDeployer(
  transfers: TransferRecord[],
  creatorAddress?: string | null
): { deployerAddress: string; deployBlockNumber: number } | null {
  if (creatorAddress) {
    const creator = normalizeAddr(creatorAddress);
    const firstByCreator = transfers
      .filter((t) => normalizeAddr(t.from) === creator)
      .sort((a, b) => a.blockNumber - b.blockNumber)[0];
    if (firstByCreator) {
      return { deployerAddress: creator, deployBlockNumber: firstByCreator.blockNumber };
    }
  }
  if (transfers.length === 0) return null;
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
export function getAddressesReceivedFromDeployerInFirstNBlocks(
  transfers: TransferRecord[],
  deployerAddress: string,
  deployBlockNumber: number,
  nBlocks: number
): Set<string> {
  const deployer = normalizeAddr(deployerAddress);
  const blockEnd = deployBlockNumber + nBlocks;
  const set = new Set<string>();
  for (const t of transfers) {
    if (normalizeAddr(t.from) !== deployer) continue;
    if (t.blockNumber < deployBlockNumber || t.blockNumber > blockEnd) continue;
    set.add(normalizeAddr(t.to));
  }
  return set;
}

/**
 * Wallets that received tokens from deployer within first INSIDER_BLOCK_WINDOW blocks.
 */
export function findInsiderWallets(
  transfers: TransferRecord[],
  deployerAddress: string,
  deployBlockNumber: number
): InsiderWallet[] {
  const deployer = normalizeAddr(deployerAddress);
  const blockEnd = deployBlockNumber + INSIDER_BLOCK_WINDOW;
  const receivedFromDeployer = new Map<string, number>();

  for (const t of transfers) {
    if (normalizeAddr(t.from) !== deployer) continue;
    if (t.blockNumber > blockEnd) continue;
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
function sumBalances(
  holderBalances: Array<{ address: string; balanceFormatted: number }>,
  addresses: Set<string>
): number {
  const addrSet = new Set([...addresses].map(normalizeAddr));
  return holderBalances
    .filter((h) => addrSet.has(normalizeAddr(h.address)))
    .reduce((s, h) => s + h.balanceFormatted, 0);
}

/**
 * Sum outbound transfer amounts for a set of addresses.
 * value in TransferRecord is raw (wei/smallest unit); pass decimals to get formatted amount.
 */
function sumTransfersOut(
  transfers: TransferRecord[],
  addresses: Set<string>,
  decimals: number,
  valuesFormattedOverride?: Map<string, number>
): number {
  const addrSet = new Set([...addresses].map(normalizeAddr));
  const divisor = 10 ** decimals;
  let sum = 0;
  for (const t of transfers) {
    if (!addrSet.has(normalizeAddr(t.from))) continue;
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
export function computeInsiderCluster(
  transfers: TransferRecord[],
  totalSupplyFormatted: number,
  holderBalances: Array<{ address: string; balanceFormatted: number }>,
  deployerAddress: string,
  deployBlockNumber: number,
  decimals: number,
  transferValuesFormatted?: Map<string, number>
): InsiderClusterResult {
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
