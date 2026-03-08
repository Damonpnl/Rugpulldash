"use strict";
/**
 * In-memory cache to reduce API load (Etherscan, Goldrush, DexScreener).
 * TTL in seconds; deterministic key => same result when cached.
 */
Object.defineProperty(exports, "__esModule", { value: true });
exports.MemoryCache = void 0;
exports.cacheKey = cacheKey;
class MemoryCache {
    store = new Map();
    defaultTtlSeconds;
    constructor(defaultTtlSeconds = 300) {
        this.defaultTtlSeconds = defaultTtlSeconds;
    }
    async get(key) {
        const entry = this.store.get(key);
        if (!entry)
            return null;
        if (Date.now() > entry.expiresAt) {
            this.store.delete(key);
            return null;
        }
        return entry.value;
    }
    async set(key, value, ttlSeconds) {
        const ttl = ttlSeconds ?? this.defaultTtlSeconds;
        this.store.set(key, {
            value,
            expiresAt: Date.now() + ttl * 1000,
        });
    }
    clear() {
        this.store.clear();
    }
}
exports.MemoryCache = MemoryCache;
function cacheKey(prefix, ...parts) {
    return [prefix, ...parts.map(String)].join(':');
}
