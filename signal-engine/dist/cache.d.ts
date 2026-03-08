/**
 * In-memory cache to reduce API load (Etherscan, Goldrush, DexScreener).
 * TTL in seconds; deterministic key => same result when cached.
 */
import type { DataCache } from './types.js';
export declare class MemoryCache implements DataCache {
    private store;
    private defaultTtlSeconds;
    constructor(defaultTtlSeconds?: number);
    get<T>(key: string): Promise<T | null>;
    set<T>(key: string, value: T, ttlSeconds?: number): Promise<void>;
    clear(): void;
}
export declare function cacheKey(prefix: string, ...parts: (string | number)[]): string;
