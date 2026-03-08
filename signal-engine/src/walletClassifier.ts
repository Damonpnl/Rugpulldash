/**
 * Wallet classifier: exchange, LP contract, burn, team/dev, normal.
 * Deterministic: same address + same labels => same category.
 * Excludes burn, LP, exchange from "true" holder concentration.
 */

import type { WalletCategory, WalletClassification, HolderBalance } from './types.js';

const BURN_ADDRESSES = new Set<string>([
  '0x0000000000000000000000000000000000000000',
  '0x000000000000000000000000000000000000dead',
  '0x0000000000000000000000000000000000000001',
]);

/** Known exchange hot/custody wallets (deterministic allowlist) */
const EXCHANGE_ADDRESSES = new Set<string>([
  '0x28c6c06298d514db089934071355e5743bf21d60', // Binance 14
  '0x21a31ee1afc51d94c2efccaa2092ad1028285549', // Binance 2
  '0xdfd5293d8e347dfe59e90efd55b2956a1343963d', // Binance 8
  '0x56eddb7aa87536c09ccc2793473599fd21a8d17a', // Binance 13
  '0x9696f59e4d72e237be84ffd425dcad154bf96976', // Binance 11
  '0x3f5ce5fbfe3e9af3971dd833d26ba9b5c936f0be', // Binance 1
  '0xd551234ae421e3bcba99a0da6d736074f22192ff', // Binance 3
  '0x564286362092d8e7936f0549571a803b203aaced', // Binance 4
  '0x0681d8db095565fe8e346219f153fd74d4e077d7', // Binance 5
  '0xfe9e8709d3215310075d67e3ed32a380ccf451c8', // Binance 6
  '0x4e9ce36e442e55ecd9025b9a6e0d88485d628a67', // Binance 7
  '0xbe0eb53f46cd790cd13851d5eff43d12404d33e8', // Binance 9
  '0xf977814e90da44bfa03b6295a0616a897441acec', // Binance 10
  '0x001866ae5b3de6caa5a51539fd4419ec1ce479ac', // Binance 12
  '0xeb2629a2734e272bcc07bda959863f316f4bd4cf', // Binance Cold
  '0xa9d1e08c7793af67e9d92fe308d5697fb81d3e43', // Coinbase 1
  '0x71660c4005ba85c37ccec55d0c4493e66fe775d3', // Coinbase 2
  '0x503828976d22510aad0201ac7ec88293211d23da', // Coinbase 3
  '0xddfabcdc4d8ffc6d5beaf154f18b778f892a0740', // Coinbase 4
  '0x3cd751e6b0078be393132286c442345e5dc49699', // Coinbase 5
  '0xa090e606e30bd747d4e6245a1517ebe430f0057e', // OKX
  '0x6cc5f688a315f3dc28a7781717a9a798a59fda7b', // OKX 2
]);

function normalizeAddress(addr: string): string {
  return addr.toLowerCase().trim();
}

/**
 * Classify a single wallet.
 * Deterministic: no randomness; contract detection via provided set.
 */
export function classifyWallet(
  address: string,
  options: {
    isContract?: boolean;
    isLpPair?: boolean;
    label?: string;
    knownExchanges?: Set<string>;
    knownBurns?: Set<string>;
  } = {}
): WalletClassification {
  const addr = normalizeAddress(address);
  const knownBurns = options.knownBurns ?? BURN_ADDRESSES;
  const knownExchanges = options.knownExchanges ?? EXCHANGE_ADDRESSES;

  if (knownBurns.has(addr)) {
    return { address: addr, category: 'burn', label: options.label ?? 'burn' };
  }
  if (knownExchanges.has(addr)) {
    return { address: addr, category: 'exchange', label: options.label ?? 'exchange' };
  }
  if (options.isLpPair === true || (options.isContract === true && options.label?.toLowerCase().includes('pair'))) {
    return { address: addr, category: 'liquidity_pool', label: options.label ?? 'lp' };
  }
  if (options.isContract === true) {
    return { address: addr, category: 'normal', label: options.label };
  }
  return { address: addr, category: 'normal', label: options.label };
}

/** Categories to exclude from "true" holder concentration (per requirements) */
const EXCLUDED_FOR_CONCENTRATION: Set<WalletCategory> = new Set([
  'burn',
  'liquidity_pool',
  'exchange',
]);

export function isExcludedFromConcentration(category: WalletCategory): boolean {
  return EXCLUDED_FOR_CONCENTRATION.has(category);
}

/**
 * Filter holder list to only wallets that count toward true holder concentration.
 * Sorted by balance descending (deterministic).
 */
export function filterHoldersForConcentration(holders: HolderBalance[]): HolderBalance[] {
  const included = holders.filter((h) => !isExcludedFromConcentration(h.category));
  return [...included].sort((a, b) => b.balanceFormatted - a.balanceFormatted);
}

/**
 * Compute true holder concentration: sum(top 10 non-excluded) / circulating_supply.
 * circulating_supply = total_supply - sum(burn) - sum(lp_holdings) - sum(exchange).
 * If no circulating supply, returns 0.
 */
export function computeTrueHolderConcentration(
  holders: HolderBalance[],
  totalSupplyFormatted: number,
  decimals: number
): {
  trueHolderConcentration: number;
  whaleDominance: number;
  top10IncludedBalances: number[];
  circulatingSupplyFormatted: number;
  top10ExcludedCount: number;
} {
  const excluded = holders.filter((h) => isExcludedFromConcentration(h.category));
  const excludedSum = excluded.reduce((s, h) => s + h.balanceFormatted, 0);
  const circulatingSupplyFormatted = Math.max(0, totalSupplyFormatted - excludedSum);
  if (circulatingSupplyFormatted <= 0) {
    return {
      trueHolderConcentration: 0,
      whaleDominance: 0,
      top10IncludedBalances: [],
      circulatingSupplyFormatted: 0,
      top10ExcludedCount: 0,
    };
  }

  const included = filterHoldersForConcentration(holders);
  const top10 = included.slice(0, 10);
  const top10Sum = top10.reduce((s, h) => s + h.balanceFormatted, 0);
  const trueHolderConcentration = top10Sum / circulatingSupplyFormatted;
  const largestHolder = included[0]?.balanceFormatted ?? 0;
  const whaleDominance = largestHolder / circulatingSupplyFormatted;

  return {
    trueHolderConcentration: Math.min(1, trueHolderConcentration),
    whaleDominance: Math.min(1, whaleDominance),
    top10IncludedBalances: top10.map((h) => h.balanceFormatted),
    circulatingSupplyFormatted,
    top10ExcludedCount: holders.length - included.length,
  };
}
