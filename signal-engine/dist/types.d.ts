/**
 * Shared types for the rug-pull signal engine.
 * All calculations are deterministic: same inputs => same outputs.
 */
export type WalletCategory = 'exchange' | 'liquidity_pool' | 'burn' | 'team_dev' | 'normal';
export interface WalletClassification {
    address: string;
    category: WalletCategory;
    label?: string;
}
export interface HolderBalance {
    address: string;
    balance: string;
    balanceFormatted: number;
    category: WalletCategory;
}
export interface TransferRecord {
    from: string;
    to: string;
    value: string;
    blockNumber: number;
    transactionHash: string;
}
export interface TokenContext {
    contractAddress: string;
    decimals: number;
    totalSupply: string;
    deployerAddress?: string;
    deployBlockNumber?: number;
}
/** Circulating supply = total supply - burn - locked (excluded from "true" holders) */
export interface HolderConcentrationResult {
    circulatingSupply: string;
    circulatingSupplyFormatted: number;
    trueHolderConcentration: number;
    whaleDominance: number;
    whaleClusterDominance: number;
    top10ExcludedCount: number;
    top10IncludedBalances: number[];
}
export interface InsiderWallet {
    address: string;
    firstReceivedBlock: number;
    fromDeployer: boolean;
}
export interface InsiderClusterResult {
    deployerAddress: string;
    deployBlockNumber: number;
    insiderWallets: InsiderWallet[];
    insiderHoldings: number;
    insiderSold: number;
    insiderSellPressure: number;
    highRiskInsiderDump: boolean;
    highRiskInsiderControl: boolean;
}
export interface LiquidityPoolInfo {
    pairAddress: string;
    tokenReserve: string;
    quoteReserve: string;
    lpTotalSupply: string;
    lpValueUsd: number;
}
export interface LiquidityResult {
    lpValueUsd: number;
    lpLockedUsd: number;
    lpLockRatio: number;
    marketCapToLiquidityRatio: number;
    highManipulationRisk: boolean;
    lpUnlockRisk: boolean;
}
export interface ContractPrivilegeRisk {
    canMint: boolean;
    canChangeTax: boolean;
    canBlacklist: boolean;
    canPause: boolean;
    ownerAddress: string | null;
    score: number;
}
export interface DistributionPatternResult {
    bundleDistribution: boolean;
    walletCountInFirstBlocks: number;
    blockRangeSize: number;
}
export interface HoneypotResult {
    isHoneypot: boolean;
    buySimulationSuccess: boolean;
    sellSimulationSuccess: boolean;
    restrictionDetected: boolean;
}
export interface MarketStructureInput {
    liquidityUsd: number;
    marketCapUsd?: number | null;
    volume24hUsd?: number | null;
    volume7dUsd?: number | null;
    holderCount?: number | null;
    /** All-time-high price in USD (for drawdown detection). */
    athPriceUsd?: number | null;
    /** Current price in USD. */
    currentPriceUsd?: number | null;
}
export interface MarketStructureResult {
    liquidityRisk: 'low' | 'medium' | 'high';
    liquidityScore: number;
    marketCapLiquidityRisk: 'low' | 'medium' | 'high' | null;
    marketCapLiquidityScore: number;
    volumeRisk: 'low' | 'medium' | 'high' | null;
    volumeScore: number;
    holderRisk: 'low' | 'medium' | 'high' | null;
    holderScore: number;
    collapseRisk: 'low' | 'medium' | 'high' | null;
    collapseScore: number;
    compositeScore: number;
    /** Raw holder count passed in — used for hard-override thresholds. */
    rawHolderCount: number | null;
    /** True if any hard-override condition met (liquidity < $10k, ratio > 100). */
    hardOverride: boolean;
    overrideReasons: string[];
}
export interface RugSignals {
    holderConcentration: HolderConcentrationResult;
    insiderCluster: InsiderClusterResult;
    liquidity: LiquidityResult;
    contractPrivilege: ContractPrivilegeRisk;
    distributionPattern: DistributionPatternResult;
    honeypot: HoneypotResult;
    marketStructure: MarketStructureResult;
}
export type RiskCategory = 'low' | 'moderate' | 'high' | 'extreme';
export interface CompositeRugScore {
    score: number;
    category: RiskCategory;
    /** Human-readable classification e.g. "HIGH RISK MICROCAP" when hard override or high market structure. */
    classificationLabel?: string;
    holderConcentrationScore: number;
    insiderSellScore: number;
    liquidityRiskScore: number;
    contractPrivilegeScore: number;
    distributionPatternScore: number;
    marketStructureScore: number;
    /** Full market structure result for dashboard: Liquidity Risk, Market Manipulation Risk, etc. */
    marketStructure: MarketStructureResult;
    /** True if a hard override condition was met — category forced to ≥ high. */
    hardOverride: boolean;
    overrideReasons: string[];
    warnings: RugWarning[];
}
export type WarningLabel = 'Whale Controlled Supply' | 'Insider Dumping' | 'Insider Control' | 'Liquidity Rug Risk' | 'LP Unlock Risk' | 'Privileged Contract' | 'Bundle Distribution' | 'Honeypot / Sell Restriction' | 'High Manipulation Risk' | 'Microcap Liquidity Risk' | 'High Market Cap to Liquidity Ratio' | 'Low Trading Activity' | 'Low Holder Base' | 'Price Collapse Detected' | 'Hard Override: Extreme Risk';
export interface RugWarning {
    label: WarningLabel;
    severity: 'high' | 'medium' | 'low';
    message: string;
    value?: number | string;
}
/** Cache interface to reduce API load (Etherscan, Goldrush, DexScreener, etc.) */
export interface DataCache {
    get<T>(key: string): Promise<T | null>;
    set(key: string, value: unknown, ttlSeconds?: number): Promise<void>;
}
