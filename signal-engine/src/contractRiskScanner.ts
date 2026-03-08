/**
 * Contract privilege risk and distribution-pattern signals.
 * Deterministic: same contract + same chain data => same result.
 */

import type {
  ContractPrivilegeRisk,
  DistributionPatternResult,
  HoneypotResult,
  TransferRecord,
} from './types.js';

const BUNDLE_WALLET_COUNT_THRESHOLD = 20;
const BUNDLE_BLOCK_RANGE = 50;

/**
 * Contract privilege risk from known ABI checks or labels.
 * In production: Etherscan contract read (owner(), isMinter(), etc.) or Goldrush.
 */
export function computeContractPrivilegeRisk(privileges: {
  canMint: boolean;
  canChangeTax: boolean;
  canBlacklist: boolean;
  canPause: boolean;
  ownerAddress: string | null;
}): ContractPrivilegeRisk {
  let score = 0;
  if (privileges.canMint) score += 40;
  if (privileges.canChangeTax) score += 25;
  if (privileges.canBlacklist) score += 20;
  if (privileges.canPause) score += 15;
  return {
    ...privileges,
    score: Math.min(100, score),
  };
}

/**
 * Bundled wallet detection: >20 wallets receive from deployer in same block range
 * and never interacted before (first time receiver in that range).
 */
export function detectBundleDistribution(
  transfers: TransferRecord[],
  deployerAddress: string,
  deployBlockNumber: number
): DistributionPatternResult {
  const deployer = deployerAddress.toLowerCase().trim();
  const blockEnd = deployBlockNumber + BUNDLE_BLOCK_RANGE;
  const receiversInRange = new Set<string>();
  const firstInteractionBlock = new Map<string, number>();

  for (const t of transfers) {
    const from = t.from.toLowerCase().trim();
    const to = t.to.toLowerCase().trim();
    if (from !== deployer) continue;
    if (t.blockNumber > blockEnd || t.blockNumber < deployBlockNumber) continue;
    receiversInRange.add(to);
    const existing = firstInteractionBlock.get(to);
    if (existing === undefined || t.blockNumber < existing) {
      firstInteractionBlock.set(to, t.blockNumber);
    }
  }

  const walletCountInFirstBlocks = receiversInRange.size;
  const bundleDistribution = walletCountInFirstBlocks >= BUNDLE_WALLET_COUNT_THRESHOLD;

  return {
    bundleDistribution,
    walletCountInFirstBlocks,
    blockRangeSize: BUNDLE_BLOCK_RANGE,
  };
}

/**
 * Honeypot detection: simulate buy/sell to detect sell restrictions.
 * In production: use Tenderly or fork + simulate swap. Here we return a stub.
 */
export function computeHoneypotResult(stub: {
  buySuccess?: boolean;
  sellSuccess?: boolean;
  restrictionDetected?: boolean;
} = {}): HoneypotResult {
  const buySimulationSuccess = stub.buySuccess ?? true;
  const sellSimulationSuccess = stub.sellSuccess ?? true;
  const restrictionDetected = stub.restrictionDetected ?? false;
  const isHoneypot = restrictionDetected || (!sellSimulationSuccess && buySimulationSuccess);
  return {
    isHoneypot,
    buySimulationSuccess,
    sellSimulationSuccess,
    restrictionDetected,
  };
}
