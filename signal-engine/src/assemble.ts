/**
 * Assemble full RugSignals from classified holders, transfers, and liquidity/contract data.
 * Computes whale_cluster_dominance (first 100 blocks from deployer) and all sub-scores.
 * Deterministic.
 */

import type {
  RugSignals,
  HolderConcentrationResult,
  HolderBalance,
  TransferRecord,
  TokenContext,
  InsiderClusterResult,
} from './types.js';
import { computeTrueHolderConcentration, classifyWallet } from './walletClassifier.js';
import { detectDeployer, computeInsiderCluster, getAddressesReceivedFromDeployerInFirstNBlocks } from './insiderCluster.js';
import { computeLiquidityRisk } from './liquidityAnalyzer.js';
import { computeContractPrivilegeRisk, detectBundleDistribution, computeHoneypotResult } from './contractRiskScanner.js';
import { computeMarketStructure } from './marketStructureAnalyzer.js';

const WHALE_CLUSTER_BLOCKS = 100;

function sumBalancesForAddresses(
  holders: HolderBalance[],
  addresses: Set<string>
): number {
  const addrSet = new Set([...addresses].map((a) => a.toLowerCase().trim()));
  return holders
    .filter((h) => addrSet.has(h.address.toLowerCase().trim()))
    .reduce((s, h) => s + h.balanceFormatted, 0);
}

/**
 * Compute whale_cluster_dominance = sum(balances of wallets that received from deployer in first 100 blocks) / circulating_supply.
 */
export function computeWhaleClusterDominance(
  holders: HolderBalance[],
  circulatingSupplyFormatted: number,
  transfers: TransferRecord[],
  deployerAddress: string,
  deployBlockNumber: number
): number {
  if (circulatingSupplyFormatted <= 0) return 0;
  const addrs = getAddressesReceivedFromDeployerInFirstNBlocks(
    transfers,
    deployerAddress,
    deployBlockNumber,
    WHALE_CLUSTER_BLOCKS
  );
  addrs.add(deployerAddress.toLowerCase().trim());
  const sum = sumBalancesForAddresses(holders, addrs);
  return Math.min(1, sum / circulatingSupplyFormatted);
}

export interface AssembleInputs {
  holders: HolderBalance[];
  transfers: TransferRecord[];
  totalSupplyFormatted: number;
  decimals: number;
  tokenContext: TokenContext;
  /** Optional: contract labels or isContract/isLpPair per address */
  walletLabels?: Map<string, { isContract?: boolean; isLpPair?: boolean; label?: string }>;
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
  honeypotStub?: { buySuccess?: boolean; sellSuccess?: boolean; restrictionDetected?: boolean };
}

/**
 * Build full RugSignals from on-chain–style inputs.
 * Classifies wallets, detects deployer, computes concentration + insider + liquidity + contract + distribution + honeypot.
 */
export function assembleRugSignals(inputs: AssembleInputs): RugSignals {
  const {
    holders,
    transfers,
    totalSupplyFormatted,
    decimals,
    tokenContext,
    walletLabels = new Map(),
    liquidityInputs,
    contractPrivileges,
    honeypotStub,
  } = inputs;

  const labels = walletLabels;
  const classified: HolderBalance[] = holders.map((h) => {
    const opts = labels.get(h.address.toLowerCase());
    const cl = classifyWallet(h.address, {
      isContract: opts?.isContract,
      isLpPair: opts?.isLpPair,
      label: opts?.label,
    });
    return { ...h, category: cl.category };
  });

  const conc = computeTrueHolderConcentration(classified, totalSupplyFormatted, decimals);
  const deployerInfo = detectDeployer(transfers, tokenContext.deployerAddress ?? undefined);
  const deployerAddress = deployerInfo?.deployerAddress ?? tokenContext.deployerAddress ?? '0x0';
  const deployBlockNumber = deployerInfo?.deployBlockNumber ?? tokenContext.deployBlockNumber ?? 0;

  const whaleClusterDominance = computeWhaleClusterDominance(
    classified,
    conc.circulatingSupplyFormatted,
    transfers,
    deployerAddress,
    deployBlockNumber
  );

  const holderConcentration: HolderConcentrationResult = {
    circulatingSupply: String(Math.round(conc.circulatingSupplyFormatted * 10 ** decimals)),
    circulatingSupplyFormatted: conc.circulatingSupplyFormatted,
    trueHolderConcentration: conc.trueHolderConcentration,
    whaleDominance: conc.whaleDominance,
    whaleClusterDominance,
    top10ExcludedCount: conc.top10ExcludedCount,
    top10IncludedBalances: conc.top10IncludedBalances,
  };

  const holderBalancesForInsider = classified.map((h) => ({ address: h.address, balanceFormatted: h.balanceFormatted }));
  const insiderCluster: InsiderClusterResult = deployerInfo
    ? computeInsiderCluster(
        transfers,
        totalSupplyFormatted,
        holderBalancesForInsider,
        deployerAddress,
        deployBlockNumber,
        decimals
      )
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

  const liquidity = computeLiquidityRisk(
    liquidityInputs ?? {
      lpValueUsd: 0,
      lpLockedUsd: 0,
      marketCapUsd: 0,
    }
  );

  const contractPrivilege = computeContractPrivilegeRisk(
    contractPrivileges ?? {
      canMint: false,
      canChangeTax: false,
      canBlacklist: false,
      canPause: false,
      ownerAddress: null,
    }
  );

  const distributionPattern = deployerInfo
    ? detectBundleDistribution(transfers, deployerAddress, deployBlockNumber)
    : { bundleDistribution: false, walletCountInFirstBlocks: 0, blockRangeSize: 0 };

  const honeypot = computeHoneypotResult(honeypotStub);

  const liqInputs = liquidityInputs ?? { lpValueUsd: 0, lpLockedUsd: 0, marketCapUsd: 0 };
  const marketStructure = computeMarketStructure({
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
