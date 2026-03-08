/**
 * Assemble full RugSignals from classified holders, transfers, and liquidity/contract data.
 * Computes whale_cluster_dominance (first 100 blocks from deployer) and all sub-scores.
 * Deterministic.
 */
import type { RugSignals, HolderBalance, TransferRecord, TokenContext } from './types.js';
/**
 * Compute whale_cluster_dominance = sum(balances of wallets that received from deployer in first 100 blocks) / circulating_supply.
 */
export declare function computeWhaleClusterDominance(holders: HolderBalance[], circulatingSupplyFormatted: number, transfers: TransferRecord[], deployerAddress: string, deployBlockNumber: number): number;
export interface AssembleInputs {
    holders: HolderBalance[];
    transfers: TransferRecord[];
    totalSupplyFormatted: number;
    decimals: number;
    tokenContext: TokenContext;
    /** Optional: contract labels or isContract/isLpPair per address */
    walletLabels?: Map<string, {
        isContract?: boolean;
        isLpPair?: boolean;
        label?: string;
    }>;
    /** Liquidity inputs (from DexScreener / Uniswap). If null, uses stub values. */
    liquidityInputs?: {
        lpValueUsd: number;
        lpLockedUsd: number;
        marketCapUsd: number;
        lpHolderShares?: Map<string, number>;
        insiderAndDeployerAddresses?: Set<string>;
    } | null;
    /** Contract privileges (from Etherscan/Goldrush). If null, assumes no privileges. */
    contractPrivileges?: {
        canMint: boolean;
        canChangeTax: boolean;
        canBlacklist: boolean;
        canPause: boolean;
        ownerAddress: string | null;
    } | null;
    honeypotStub?: {
        buySuccess?: boolean;
        sellSuccess?: boolean;
        restrictionDetected?: boolean;
    };
}
/**
 * Build full RugSignals from on-chain–style inputs.
 * Classifies wallets, detects deployer, computes concentration + insider + liquidity + contract + distribution + honeypot.
 */
export declare function assembleRugSignals(inputs: AssembleInputs): RugSignals;
