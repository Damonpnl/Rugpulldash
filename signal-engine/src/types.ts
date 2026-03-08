/**
 * Shared types for the rug-pull signal engine.
 * All calculations are deterministic: same inputs => same outputs.
 */

export type WalletCategory =
  | 'exchange'
  | 'liquidity_pool'
  | 'burn'
  | 'team_dev'
  | 'normal';

export interface WalletClassification {
  address: string;
  category: WalletCategory;
  label?: string;
}

export interface HolderBalance {
  address: string;
  balance: string; // raw wei/smallest unit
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
  trueHolderConcentration: number; // sum(top 10 non-excluded) / circulating_supply [0-1]
  whaleDominance: number;         // largest_holder / circulating_supply [0-1]
  whaleClusterDominance: number;  // sum(wallets from deployer in first 100 blocks) / circulating [0-1]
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
  insiderHoldings: number;      // sum(balance(insider)) / total_supply [0-1]
  insiderSold: number;         // sum(transfers_out(insider)) / total_supply [0-1]
  insiderSellPressure: number; // insider_sold / insider_holdings (0 if no holdings)
  highRiskInsiderDump: boolean; // pressure > 0.5
  highRiskInsiderControl: boolean; // insider control > 30%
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
  lpLockRatio: number;           // lp_locked / lp_value [0-1]
  marketCapToLiquidityRatio: number; // market_cap / total_liquidity
  highManipulationRisk: boolean;     // ratio > 30
  lpUnlockRisk: boolean;             // deployer/insider hold > 40% LP tokens
}

export interface ContractPrivilegeRisk {
  canMint: boolean;
  canChangeTax: boolean;
  canBlacklist: boolean;
  canPause: boolean;
  ownerAddress: string | null;
  score: number; // 0-100 composite
}

export interface DistributionPatternResult {
  bundleDistribution: boolean; // >20 wallets from deployer in same block range, no prior interaction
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
  liquidityScore: number;               // 0-100
  marketCapLiquidityRisk: 'low' | 'medium' | 'high' | null;
  marketCapLiquidityScore: number;      // 0-100
  volumeRisk: 'low' | 'medium' | 'high' | null;
  volumeScore: number;                  // 0-100
  holderRisk: 'low' | 'medium' | 'high' | null;
  holderScore: number;                  // 0-100
  collapseRisk: 'low' | 'medium' | 'high' | null;
  collapseScore: number;                // 0-100
  compositeScore: number;               // 0-100 weighted composite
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
  score: number;                    // 0-100
  category: RiskCategory;
  /** Human-readable classification e.g. "HIGH RISK MICROCAP" when hard override or high market structure. */
  classificationLabel?: string;
  holderConcentrationScore: number; // 0-100
  insiderSellScore: number;
  liquidityRiskScore: number;       // LP lock-based (legacy, kept for display)
  contractPrivilegeScore: number;
  distributionPatternScore: number;
  marketStructureScore: number;     // 0-100 (new market structure module)
  /** Full market structure result for dashboard: Liquidity Risk, Market Manipulation Risk, etc. */
  marketStructure: MarketStructureResult;
  /** True if a hard override condition was met — category forced to ≥ high. */
  hardOverride: boolean;
  overrideReasons: string[];
  warnings: RugWarning[];
}

export type WarningLabel =
  | 'Whale Controlled Supply'
  | 'Insider Dumping'
  | 'Insider Control'
  | 'Liquidity Rug Risk'
  | 'LP Unlock Risk'
  | 'Privileged Contract'
  | 'Bundle Distribution'
  | 'Honeypot / Sell Restriction'
  | 'High Manipulation Risk'
  | 'Microcap Liquidity Risk'
  | 'High Market Cap to Liquidity Ratio'
  | 'Low Trading Activity'
  | 'Low Holder Base'
  | 'Price Collapse Detected'
  | 'Hard Override: Extreme Risk';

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
