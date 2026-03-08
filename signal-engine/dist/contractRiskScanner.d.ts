/**
 * Contract privilege risk and distribution-pattern signals.
 * Deterministic: same contract + same chain data => same result.
 */
import type { ContractPrivilegeRisk, DistributionPatternResult, HoneypotResult, TransferRecord } from './types.js';
/**
 * Contract privilege risk from known ABI checks or labels.
 * In production: Etherscan contract read (owner(), isMinter(), etc.) or Goldrush.
 */
export declare function computeContractPrivilegeRisk(privileges: {
    canMint: boolean;
    canChangeTax: boolean;
    canBlacklist: boolean;
    canPause: boolean;
    ownerAddress: string | null;
}): ContractPrivilegeRisk;
/**
 * Bundled wallet detection: >20 wallets receive from deployer in same block range
 * and never interacted before (first time receiver in that range).
 */
export declare function detectBundleDistribution(transfers: TransferRecord[], deployerAddress: string, deployBlockNumber: number): DistributionPatternResult;
/**
 * Honeypot detection: simulate buy/sell to detect sell restrictions.
 * In production: use Tenderly or fork + simulate swap. Here we return a stub.
 */
export declare function computeHoneypotResult(stub?: {
    buySuccess?: boolean;
    sellSuccess?: boolean;
    restrictionDetected?: boolean;
}): HoneypotResult;
