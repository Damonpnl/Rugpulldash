/**
 * In-memory cache to reduce API load (Etherscan, Goldrush, DexScreener).
 * TTL in seconds; deterministic key => same result when cached.
 */

import type { DataCache } from './types.js';

interface Entry<T> {
  value: T;
  expiresAt: number;
}

export class MemoryCache implements DataCache {
  private store = new Map<string, Entry<unknown>>();
  private defaultTtlSeconds: number;

  constructor(defaultTtlSeconds = 300) {
    this.defaultTtlSeconds = defaultTtlSeconds;
  }

  async get<T>(key: string): Promise<T | null> {
    const entry = this.store.get(key) as Entry<T> | undefined;
    if (!entry) return null;
    if (Date.now() > entry.expiresAt) {
      this.store.delete(key);
      return null;
    }
    return entry.value;
  }

  async set<T>(key: string, value: T, ttlSeconds?: number): Promise<void> {
    const ttl = ttlSeconds ?? this.defaultTtlSeconds;
    this.store.set(key, {
      value,
      expiresAt: Date.now() + ttl * 1000,
    });
  }

  clear(): void {
    this.store.clear();
  }
}

export function cacheKey(prefix: string, ...parts: (string | number)[]): string {
  return [prefix, ...parts.map(String)].join(':');
}
