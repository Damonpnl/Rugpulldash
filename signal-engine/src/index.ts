/**
 * Rug-pull signal engine: modular, deterministic risk metrics for ERC20 tokens.
 * Use Etherscan, Goldrush, DexScreener, Uniswap subgraph in data layer; cache to reduce load.
 */

export * from './types.js';
export * from './walletClassifier.js';
export * from './insiderCluster.js';
export * from './liquidityAnalyzer.js';
export * from './contractRiskScanner.js';
export * from './rugScoreEngine.js';

export { assembleRugSignals, computeWhaleClusterDominance } from './assemble.js';
export { MemoryCache, cacheKey } from './cache.js';
