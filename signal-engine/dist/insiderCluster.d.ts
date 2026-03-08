/**
 * Insider cluster: deployer + early receivers from deployer (first 500 blocks).
 * Computes insider_holdings, insider_sold, insider_sell_pressure.
 * Deterministic: same transfers + same deployer => same result.
 */
import type { TransferRecord, InsiderClusterResult, InsiderWallet } from './types.js';
/**
 * Detect deployer: "from" of the first transfer (mint) or contract creator.
 * If no transfers, returns null.
 */
export declare function detectDeployer(transfers: TransferRecord[], creatorAddress?: string | null): {
    deployerAddress: string;
    deployBlockNumber: number;
} | null;
/**
 * Wallets that received tokens from deployer within first N blocks.
 */
export declare function getAddressesReceivedFromDeployerInFirstNBlocks(transfers: TransferRecord[], deployerAddress: string, deployBlockNumber: number, nBlocks: number): Set<string>;
/**
 * Wallets that received tokens from deployer within first INSIDER_BLOCK_WINDOW blocks.
 */
export declare function findInsiderWallets(transfers: TransferRecord[], deployerAddress: string, deployBlockNumber: number): InsiderWallet[];
/**
 * Build insider cluster result.
 * insider_holdings = sum(balance(insider_wallets)) / total_supply
 * insider_sold = sum(transfers_out(insider_wallets)) / total_supply
 * insider_sell_pressure = insider_sold / insider_holdings (0 if holdings 0)
 */
export declare function computeInsiderCluster(transfers: TransferRecord[], totalSupplyFormatted: number, holderBalances: Array<{
    address: string;
    balanceFormatted: number;
}>, deployerAddress: string, deployBlockNumber: number, decimals: number, transferValuesFormatted?: Map<string, number>): InsiderClusterResult;
