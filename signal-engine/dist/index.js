"use strict";
/**
 * Rug-pull signal engine: modular, deterministic risk metrics for ERC20 tokens.
 * Use Etherscan, Goldrush, DexScreener, Uniswap subgraph in data layer; cache to reduce load.
 */
var __createBinding = (this && this.__createBinding) || (Object.create ? (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    var desc = Object.getOwnPropertyDescriptor(m, k);
    if (!desc || ("get" in desc ? !m.__esModule : desc.writable || desc.configurable)) {
      desc = { enumerable: true, get: function() { return m[k]; } };
    }
    Object.defineProperty(o, k2, desc);
}) : (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    o[k2] = m[k];
}));
var __exportStar = (this && this.__exportStar) || function(m, exports) {
    for (var p in m) if (p !== "default" && !Object.prototype.hasOwnProperty.call(exports, p)) __createBinding(exports, m, p);
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.cacheKey = exports.MemoryCache = exports.computeWhaleClusterDominance = exports.assembleRugSignals = void 0;
__exportStar(require("./types.js"), exports);
__exportStar(require("./walletClassifier.js"), exports);
__exportStar(require("./insiderCluster.js"), exports);
__exportStar(require("./liquidityAnalyzer.js"), exports);
__exportStar(require("./contractRiskScanner.js"), exports);
__exportStar(require("./rugScoreEngine.js"), exports);
var assemble_js_1 = require("./assemble.js");
Object.defineProperty(exports, "assembleRugSignals", { enumerable: true, get: function () { return assemble_js_1.assembleRugSignals; } });
Object.defineProperty(exports, "computeWhaleClusterDominance", { enumerable: true, get: function () { return assemble_js_1.computeWhaleClusterDominance; } });
var cache_js_1 = require("./cache.js");
Object.defineProperty(exports, "MemoryCache", { enumerable: true, get: function () { return cache_js_1.MemoryCache; } });
Object.defineProperty(exports, "cacheKey", { enumerable: true, get: function () { return cache_js_1.cacheKey; } });
