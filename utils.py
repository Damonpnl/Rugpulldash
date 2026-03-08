"""
Rug Pull Signal Dashboard - Data fetching and risk scoring utilities.
Supports Dune Analytics API (Ethereum) with fallback to mock data.
Also integrates: Etherscan (contract creator), Goldrush (token holders),
DexScreener (pair liquidity), Uniswap V2 subgraph (pair reserves).
Solana: extend by adding fetch_from_solana() (RPC + token program) and
mapping mint/freeze authority and holder data to the same row schema.
"""

import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # optional: app works without .env if vars set in environment
from datetime import datetime, timedelta
from typing import Any, TypedDict

import pandas as pd


# ---------------------------------------------------------------------------
# Shared types for API responses (used by app and utils)
# ---------------------------------------------------------------------------
class EtherscanCreatorResult(TypedDict, total=False):
    contractCreator: str
    txHash: str
    contractAddress: str


class TokenMetadataResult(TypedDict, total=False):
    name: str | None
    symbol: str | None
    launch_date: str | None


class HolderAnalysisResult(TypedDict, total=False):
    true_holder_concentration: float | None
    whale_dominance: float | None
    raw_top10_pct: float | None
    excluded_pct: float
    excluded_categories: dict[str, int]
    deployer_holding_pct: float | None
    real_holder_count: int

# Risk scoring delegated to risk_engine; re-export for backward compatibility.
from risk_engine.risk_score_calculator import (
    compute_risk_score,
    compute_risk_score_with_context,
    add_risk_columns,
)

# ---------------------------------------------------------------------------
# Etherscan API
# ---------------------------------------------------------------------------
def fetch_etherscan_contract_creator(contract_address: str) -> EtherscanCreatorResult | None:
    """
    Get contract creator (deployer) and creation tx from Etherscan.
    Requires ETHERSCAN_API_KEY in environment.
    Returns {"contractCreator": str, "txHash": str, "contractAddress": str} or None.
    """
    api_key = (os.environ.get("ETHERSCAN_API_KEY") or "").strip()
    if not api_key:
        return None
    addr = (contract_address or "").strip()
    if not addr or not addr.startswith("0x"):
        return None
    try:
        import requests
        url = "https://api.etherscan.io/v2/api"
        params = {
            "chainid": "1",
            "module": "contract",
            "action": "getcontractcreation",
            "contractaddresses": addr,
            "apikey": api_key,
        }
        resp = requests.get(url, params=params, timeout=15)
        if not resp.ok:
            return None
        resp_json = resp.json()
        if resp_json.get("status") != "1" or resp_json.get("message") != "OK":
            return None
        creation_list = resp_json.get("result")
        if not creation_list or not isinstance(creation_list, list) or len(creation_list) == 0:
            return None
        creation_record = creation_list[0]
        return {
            "contractCreator": (creation_record.get("contractCreator") or "").strip(),
            "txHash": (creation_record.get("txHash") or "").strip(),
            "contractAddress": (creation_record.get("contractAddress") or addr).strip(),
        }
    except Exception:
        return None


def normalize_eth_address(value: str | None) -> str | None:
    """
    Validate and normalize an Ethereum contract address (0x + 40 hex chars).
    Returns the stripped address if valid, else None.
    """
    if not value:
        return None
    addr = (value or "").strip()
    if not addr.startswith("0x"):
        return None
    hex_part = addr[2:]
    if len(hex_part) != 40:
        return None
    try:
        int(hex_part, 16)
    except ValueError:
        return None
    return addr


def validate_eth_address_for_ui(value: str | None) -> tuple[bool, str | None]:
    """
    Validate user input as Ethereum address for UI. Returns (is_valid, warning_message).
    warning_message is set when the input looks like a different format (e.g. 64-char hash/Solana).
    """
    if not value or not (value := value.strip()):
        return False, None
    if not value.startswith("0x"):
        return False, None
    hex_len = len(value) - 2
    if hex_len == 40:
        return True, None
    if hex_len == 64:
        return False, "That looks like a 32-byte hash (e.g. Solana address or tx hash), not an Ethereum contract. Holder data is for **Ethereum ERC20** only — use a 42-character address (0x + 40 hex)."
    if hex_len >= 42:
        return True, None
    return False, None


# ---------------------------------------------------------------------------
# Goldrush (Covalent) API - token holders
# ---------------------------------------------------------------------------
def fetch_goldrush_token_holders(
    chain_name: str,
    token_address: str,
    block_height: str | int | None = None,
    page_size: int = 100,
    page_number: int = 0,
) -> list[dict[str, Any]] | None:
    """
    Get ERC20 token holders from Goldrush (Covalent).
    Requires GOLDRUSH_API_KEY in environment.
    chain_name: e.g. "eth-mainnet" (case-sensitive).
    Returns list of {"address": str, "balance": str, "balance_quote": float} or None.
    """
    api_key = (os.environ.get("GOLDRUSH_API_KEY") or "").strip()
    if not api_key:
        return None
    addr = (token_address or "").strip()
    if not addr or not addr.startswith("0x"):
        return None
    try:
        import requests
        base = "https://api.covalenthq.com"
        path = f"/v1/{chain_name}/tokens/{addr}/token_holders_v2/"
        params = {"page-size": page_size, "page-number": page_number}
        if block_height is not None:
            params["block-height"] = str(block_height)
        r = requests.get(
            base + path,
            params=params,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=30,
        )
        if not r.ok:
            return None
        resp_json = r.json()
        if resp_json.get("error"):
            return None
        holder_items = resp_json.get("items") or (resp_json.get("data") or {}).get("items")
        if not isinstance(holder_items, list):
            return None
        return holder_items
    except Exception:
        return None


def goldrush_holder_count(chain_name: str, token_address: str) -> int | None:
    """
    Return number of token holders from Goldrush (first page, so a lower bound if paginated).
    Used for market structure adoption risk (e.g. holder_count < 300 = HIGH).
    """
    holders = fetch_goldrush_token_holders(chain_name, token_address, page_size=100)
    if not holders:
        return None
    return len(holders)


def top10_holder_pct_from_goldrush(chain_name: str, token_address: str) -> float | None:
    """
    Compute true top-10 holder concentration from Goldrush, excluding burn addresses,
    LP contracts, CEX hot wallets, and DEX infrastructure (see analyze_token_holders).
    Returns 0-100 or None on failure.
    For the full breakdown (whale_dominance, excluded counts, deployer holding) use
    analyze_token_holders() directly with the raw holder list.
    """
    holders = fetch_goldrush_token_holders(chain_name, token_address, page_size=100)
    if not holders:
        return None
    holder_analysis = analyze_token_holders(holders)
    return holder_analysis.get("true_holder_concentration")


# ---------------------------------------------------------------------------
# CoinGecko API (no key; rate limited) — CEX + DEX market cap and volume
# ---------------------------------------------------------------------------
def fetch_coingecko_token_market(contract_address: str, platform_id: str = "ethereum") -> dict[str, Any] | None:
    """
    Fetch CEX-inclusive market cap and 24h volume from CoinGecko (includes CEX and DEX).
    Returns {"market_cap_usd": float, "volume_24h_usd": float, "price_usd": float} or None.
    Uses simple token_price endpoint; no API key required (rate limited).
    """
    addr = (contract_address or "").strip().lower()
    if not addr or not addr.startswith("0x"):
        return None
    try:
        import requests
        url = "https://api.coingecko.com/api/v3/simple/token_price/" + platform_id
        params = {
            "contract_addresses": addr,
            "vs_currencies": "usd",
            "include_24hr_vol": "true",
            "include_market_cap": "true",
        }
        r = requests.get(url, params=params, timeout=15)
        if not r.ok:
            return None
        resp_json = r.json()
        token_data = resp_json.get(addr)
        if not token_data or not isinstance(token_data, dict):
            return None
        market_cap = token_data.get("usd_market_cap")
        volume_24h = token_data.get("usd_24h_vol")
        price = token_data.get("usd")
        market_metrics = {}
        if market_cap is not None and isinstance(market_cap, (int, float)):
            market_metrics["market_cap_usd"] = float(market_cap)
        if volume_24h is not None and isinstance(volume_24h, (int, float)):
            market_metrics["volume_24h_usd"] = float(volume_24h)
        if price is not None and isinstance(price, (int, float)):
            market_metrics["price_usd"] = float(price)
        return market_metrics if market_metrics else None
    except Exception:
        return None


# ---------------------------------------------------------------------------
# DexScreener API (no key; public)
# ---------------------------------------------------------------------------
def fetch_dexscreener_token_pairs(chain_id: str, token_address: str) -> list[dict[str, Any]] | None:
    """
    Get DEX pairs for a token from DexScreener. No API key.
    chain_id: e.g. "ethereum", "base", "bsc"
    Returns list of pair objects with liquidity.usd, priceUsd, baseToken, quoteToken, etc.
    """
    addr = (token_address or "").strip()
    if not addr or not addr.startswith("0x"):
        return None
    try:
        import requests
        url = f"https://api.dexscreener.com/token-pairs/v1/{chain_id}/{addr}"
        r = requests.get(url, timeout=15)
        if not r.ok:
            return None
        resp_json = r.json()
        if isinstance(resp_json, list):
            return resp_json
        if isinstance(resp_json, dict) and "pairs" in resp_json:
            return resp_json.get("pairs") or []
        return None
    except Exception:
        return None


def dexscreener_liquidity_usd(chain_id: str, token_address: str) -> float | None:
    """Sum liquidity (USD) across all pairs for the token. Returns total or None."""
    pairs = fetch_dexscreener_token_pairs(chain_id, token_address)
    if not pairs:
        return None
    total = 0.0
    for p in pairs:
        liq = p.get("liquidity")
        if isinstance(liq, dict) and "usd" in liq:
            total += float(liq["usd"])
        elif isinstance(liq, (int, float)):
            total += float(liq)
    return total if total > 0 else None


def dexscreener_volume_24h_usd(chain_id: str, token_address: str) -> float | None:
    """Sum 24h volume (USD) across DexScreener pairs for the token. Returns total or None."""
    pairs = fetch_dexscreener_token_pairs(chain_id, token_address)
    if not pairs:
        return None
    total = 0.0
    for p in pairs:
        vol = p.get("volume")
        if isinstance(vol, dict) and "h24" in vol:
            total += float(vol["h24"])
        elif isinstance(vol, (int, float)):
            total += float(vol)
    return total if total > 0 else None


# ---------------------------------------------------------------------------
# Uniswap V2 subgraph
# ---------------------------------------------------------------------------
def fetch_uniswap_v2_pairs(token_address: str) -> list[dict[str, Any]] | None:
    """
    Get Uniswap V2 pairs containing the token via subgraph.
    Requires UNISWAP_V2_SUBGRAPH_URL in environment (or uses default).
    Returns list of {"id": str, "reserveUSD": str, "token0": {"id": str}, "token1": {"id": str}}.
    """
    url = (os.environ.get("UNISWAP_V2_SUBGRAPH_URL") or "").strip()
    if not url:
        return None  # Hosted service removed; configure UNISWAP_V2_SUBGRAPH_URL to re-enable
    addr = (token_address or "").strip().lower()
    if not addr or not addr.startswith("0x"):
        return None
    try:
        import requests
        # Query pairs where token0 or token1 is this token (subgraph uses lowercase id)
        query = """
        query PairsByToken($token: String!) {
          pairs0: pairs(first: 100, where: { token0: $token }) {
            id reserveUSD reserve0 reserve1 token0 { id symbol } token1 { id symbol }
          }
          pairs1: pairs(first: 100, where: { token1: $token }) {
            id reserveUSD reserve0 reserve1 token0 { id symbol } token1 { id symbol }
          }
        }
        """
        r = requests.post(
            url,
            json={"query": query, "variables": {"token": addr}},
            headers={"Content-Type": "application/json"},
            timeout=20,
        )
        if not r.ok:
            return None
        resp_json = r.json()
        if resp_json.get("errors"):
            return None
        out = []
        for key in ("pairs0", "pairs1"):
            for p in (resp_json.get("data") or {}).get(key) or []:
                out.append(p)
        return out if out else None
    except Exception:
        return None


def uniswap_v2_liquidity_usd(token_address: str) -> float | None:
    """Sum reserveUSD across Uniswap V2 pairs for the token. Returns total or None."""
    pairs = fetch_uniswap_v2_pairs(token_address)
    if not pairs:
        return None
    total = 0.0
    for p in pairs:
        try:
            total += float(p.get("reserveUSD") or 0)
        except (TypeError, ValueError):
            pass
    return total if total > 0 else None

# Known burn / dead addresses to exclude from holder concentration calculations.
# These are not real holders — treating them as concentrated ownership is misleading.
BURN_ADDRESSES: frozenset[str] = frozenset({
    "0x0000000000000000000000000000000000000000",  # zero address
    "0x000000000000000000000000000000000000dead",  # EVM dead address (Vitalik burned SHIB here)
    "0x0000000000000000000000000000000000000001",
    "0xdead000000000000000042069420694206942069",  # common alt dead address
})

# Known CEX deposit/hot wallet addresses.
# These represent thousands of users' custodial balances — not a single whale.
# Excluding them from holder concentration avoids false "concentrated ownership" signals
# for tokens where CEX listings are responsible for large on-chain balances.
KNOWN_CEX_ADDRESSES: frozenset[str] = frozenset({
    "0xbe0eb53f46cd790cd13851d5eff43d12404d33e8",  # Binance 7
    "0xf977814e90da44bfa03b6295a0616a897441acec",  # Binance 8
    "0x28c6c06298d514db089934071355e5743bf21d60",  # Binance 14
    "0x21a31ee1afc51d94c2efccaa2092ad1028285549",  # Binance 15
    "0xdfd5293d8e347dfe59e90efd55b2956a1343963d",  # Binance 16
    "0x56eddb7aa87536c09ccc2793473599fd21a8b17f",  # Binance 17
    "0x9696f59e4d72e237be84ffd425dcad154bf96976",  # Binance 18
    "0x4d9ff50ef4da947364bb9650892b2554e7be5e2b",  # Binance 19
    "0xab83d182f3485cf1d6ccdd34c7d1b1a619146628",  # Binance 20
    "0x503828976d22510aad0201ac7ec88293211d23da",  # Coinbase
    "0xddfabcdc4d8ffc6d5beaf154f18b778f892a0740",  # Coinbase 2
    "0x3cd751e6b0078be393132286c442345e5dc49699",  # Coinbase 3
    "0xb5d85cbf7cb3ee0d56b3bb207d5fc4b82f43f511",  # Coinbase 4
    "0xa9d1e08c7793af67e9d92fe308d5697fb81d3e43",  # Coinbase 5
    "0x71660c4005ba85c37ccec55d0c4493e66fe775d3",  # Coinbase 6
    "0x2910543af39aba0cd09dbb2d50200b3e800a63d2",  # Kraken 1
    "0xae2d4617c862309a3d75a0ffb358c7a5009c673f",  # Kraken 2
    "0x6cc5f688a315f3dc28a7781717a9a798a59fda7b",  # OKEx 1
    "0x236f9f97e0e62388479bf9e5ba4889e46b0273c3",  # Bitfinex
    "0x742d35cc6634c0532925a3b844bc454e4438f44e",  # Bitfinex 2
    "0x77696bb39917c91a0c3908d577d5e322095425ca",  # Robinhood
    "0x1b3cb81e51011b549d78bf720b0d924ac763a7c2",  # Bybit 1
    "0x4e9ce36e442e55ecd9025b9a6e0d88485d628a67",  # Bybit 2
    "0xf16e9b0d03470827a95cdfd0cb8a8a3b46969b91",  # KuCoin 1
    "0x2b5634c42055806a59e9107ed44d43c426e58258",  # KuCoin 2
    "0xd7ddc00feaccfb6a36c8a8b3e8f4d3e9f56d3ead",  # Gate.io
    "0x0d0707963952f2fba59dd06f2b425ace40b492fe",  # Gate.io 2
})

# DEX factory, router, and infrastructure addresses.
# These appear in holder snapshots but are transient/infrastructure — not real token owners.
KNOWN_DEX_INFRASTRUCTURE: frozenset[str] = frozenset({
    "0x5c69bee701ef814a2b6a3edd4b1652cb9cc5aa6f",  # Uniswap V2 Factory
    "0x1f98431c8ad98523631ae4a59f267346ea31f984",  # Uniswap V3 Factory
    "0xc0aee478e3658e2610c5f7a4a2e1777ce9e4f2ac",  # Sushiswap Factory
    "0x7a250d5630b4cf539739df2c5dacb4c659f2488d",  # Uniswap V2 Router 02
    "0xe592427a0aece92de3edee1f18e0157c05861564",  # Uniswap V3 Router
    "0x68b3465833fb72a70ecdf485e0e4c7bd8665fc45",  # Uniswap Universal Router
    "0xef1c6e67703c7bd7107eed8303fbe6ec2554bf6b",  # Uniswap Universal Router (old)
    "0x3fc91a3afd70395cd496c647d5a6cc9d4b2b7fad",  # Uniswap Universal Router v2
    "0xd9e1ce17f2641f24ae83637ab66a2cca9c378b9f",  # Sushiswap Router
})


def classify_wallet(
    address: str,
    lp_pair_addresses: frozenset[str] | None = None,
) -> str:
    """
    Classify a holder wallet into one of: 'burn', 'lp', 'cex', 'dex_infra', 'holder'.
    'holder' = real token owner (human or protocol contract). All other categories are
    excluded from true holder concentration calculations to avoid false positives.

    lp_pair_addresses: lowercase LP contract addresses for this specific token
                       (extracted from DexScreener pair data).
    """
    addr_lower = (address or "").lower().strip()
    if not addr_lower:
        return "holder"
    if addr_lower in BURN_ADDRESSES:
        return "burn"
    if lp_pair_addresses and addr_lower in lp_pair_addresses:
        return "lp"
    if addr_lower in KNOWN_DEX_INFRASTRUCTURE:
        return "dex_infra"
    if addr_lower in KNOWN_CEX_ADDRESSES:
        return "cex"
    return "holder"


def detect_protocol_contracts_from_holders(
    holders: list[dict[str, Any]],
    lp_pair_addresses: frozenset[str] | None = None,
    min_holding_pct: float = 8.0,
    max_checks: int = 5,
) -> frozenset[str]:
    """
    Use Etherscan eth_getCode to find large holders that are smart contracts.

    Contracts holding >= min_holding_pct% of supply are very likely protocol
    infrastructure (staking, treasury, vesting) — not actual token sellers.
    Returns a frozenset of lowercase addresses to add to the exclusion set.

    Only checks addresses not already excluded by static lists (burn/CEX/DEX/LP).
    Requires ETHERSCAN_API_KEY in environment; returns empty set if unavailable.
    """
    api_key = (os.environ.get("ETHERSCAN_API_KEY") or "").strip()
    if not api_key or not holders:
        return frozenset()

    lp_set: frozenset[str] = frozenset(a.lower() for a in (lp_pair_addresses or set()))
    all_balances = [float(h.get("balance") or 0) for h in holders]
    total_supply = sum(all_balances)
    if total_supply <= 0:
        return frozenset()

    try:
        import requests
    except ImportError:
        return frozenset()

    # Burn addresses — any address starting with 0x000...
    _burn_prefixes = ("0x0000000000000000000000000000000000000",)
    static_excluded = KNOWN_CEX_ADDRESSES | KNOWN_DEX_INFRASTRUCTURE

    protocol_contracts: list[str] = []
    checks_done = 0
    for h in holders:
        if checks_done >= max_checks:
            break
        addr = (h.get("address") or "").lower().strip()
        if not addr or not addr.startswith("0x"):
            continue
        # Skip already-excluded addresses
        if any(addr.startswith(p) for p in _burn_prefixes):
            continue
        if addr in static_excluded or addr in lp_set:
            continue
        # Only check large holders
        try:
            bal = float(h.get("balance") or 0)
        except (TypeError, ValueError):
            continue
        if bal / total_supply * 100 < min_holding_pct:
            break  # holders are sorted descending — no point checking further

        # Call eth_getCode — "0x" means EOA, anything longer means contract
        try:
            r = requests.get(
                "https://api.etherscan.io/v2/api",
                params={
                    "chainid": "1",
                    "module": "proxy",
                    "action": "eth_getCode",
                    "address": addr,
                    "tag": "latest",
                    "apikey": api_key,
                },
                timeout=10,
            )
            checks_done += 1
            if r.ok:
                resp_json = r.json()
                code = resp_json.get("result", "0x")
                if isinstance(code, str) and len(code) > 4:  # "0x" = 2 chars; contract bytecode is longer
                    protocol_contracts.append(addr)
        except Exception:
            checks_done += 1

    return frozenset(protocol_contracts)


def analyze_token_holders(
    holders: list[dict[str, Any]],
    lp_pair_addresses: frozenset[str] | None = None,
    deployer_address: str | None = None,
    extra_exclusions: frozenset[str] | None = None,
) -> HolderAnalysisResult:
    """
    Classify token holders and compute concentration metrics with false positives removed.

    Excludes burn addresses, LP contracts (from DexScreener), CEX hot wallets, and
    DEX infrastructure from "real holder" concentration — preventing protocol-owned
    staking contracts and exchange custodial balances from inflating rug-pull risk.

    This is what separates a legitimate DeFi protocol (OHM treasury/staking counts
    as protocol — excluded) from a genuine rug (deployer still holds 40% — real holder).

    Args:
        holders:           Goldrush token_holders_v2 items, sorted descending by balance.
        lp_pair_addresses: Lowercase LP contract addresses from DexScreener.
        deployer_address:  Contract deployer (Etherscan). Checked against top 20 real holders.

    Returns dict with:
        true_holder_concentration  float | None  Top-10 real holders / circulating (0–100).
        whale_dominance            float | None  Single largest real holder / circulating (0–100).
        raw_top10_pct              float | None  Unfiltered top-10 % (for comparison display).
        excluded_pct               float         % of supply in excluded addresses.
        excluded_categories        dict[str,int] Count of excluded addresses per category.
        deployer_holding_pct       float | None  Deployer's % of circulating supply (if found).
        real_holder_count          int           Non-excluded holders in the page.
    """
    _empty: dict[str, Any] = {
        "true_holder_concentration": None,
        "whale_dominance": None,
        "raw_top10_pct": None,
        "excluded_pct": 0.0,
        "excluded_categories": {},
        "deployer_holding_pct": None,
        "real_holder_count": 0,
    }
    if not holders:
        return _empty

    try:
        lp_set: frozenset[str] = frozenset(a.lower() for a in (lp_pair_addresses or set()))
        extra_set: frozenset[str] = frozenset(a.lower() for a in (extra_exclusions or set()))
        deployer_lower = (deployer_address or "").lower().strip()

        # Classify every holder in the page
        classified: list[dict[str, Any]] = []
        for h in holders:
            addr = (h.get("address") or "").lower().strip()
            try:
                balance = float(h.get("balance") or 0)
            except (TypeError, ValueError):
                balance = 0.0
            # extra_exclusions are detected protocol contracts — treat as dex_infra
            if addr in extra_set:
                cat = "dex_infra"
            else:
                cat = classify_wallet(addr, lp_set)
            classified.append({
                "address": addr,
                "balance": balance,
                "category": cat,
            })

        total_supply = sum(h["balance"] for h in classified)
        if total_supply <= 0:
            return _empty

        # Unfiltered raw top-10 (for side-by-side comparison in the UI)
        raw_top10 = round(sum(h["balance"] for h in classified[:10]) / total_supply * 100, 2)

        # Separate real holders from infrastructure/noise
        excluded_categories: dict[str, int] = {}
        excluded_balance = 0.0
        real_holders: list[dict[str, Any]] = []
        for h in classified:
            cat = h["category"]
            if cat != "holder":
                excluded_categories[cat] = excluded_categories.get(cat, 0) + 1
                excluded_balance += h["balance"]
            else:
                real_holders.append(h)

        # Circulating supply excludes only burned tokens (CEX/LP still represent real value)
        burned_balance = sum(h["balance"] for h in classified if h["category"] == "burn")
        circulating = max(total_supply - burned_balance, total_supply * 0.01)  # floor at 1%

        # True holder concentration = top-10 real wallets / circulating supply
        top10_real_balance = sum(h["balance"] for h in real_holders[:10])
        true_concentration = round(top10_real_balance / circulating * 100, 2)

        # Whale dominance = single largest real wallet / circulating supply
        whale_dominance = (
            round(real_holders[0]["balance"] / circulating * 100, 2)
            if real_holders else 0.0
        )

        excluded_pct = round(excluded_balance / total_supply * 100, 1) if total_supply > 0 else 0.0

        # Check if deployer appears in top-20 real holders (insider still holding signal)
        deployer_holding_pct: float | None = None
        if deployer_lower:
            for h in real_holders[:20]:
                if h["address"] == deployer_lower:
                    deployer_holding_pct = round(h["balance"] / circulating * 100, 2)
                    break

        return {
            "true_holder_concentration": true_concentration,
            "whale_dominance": whale_dominance,
            "raw_top10_pct": raw_top10,
            "excluded_pct": excluded_pct,
            "excluded_categories": excluded_categories,
            "deployer_holding_pct": deployer_holding_pct,
            "real_holder_count": len(real_holders),
        }
    except Exception:
        return _empty


def _ensure_df(df: Any) -> pd.DataFrame:
    """Ensure we have a pandas DataFrame."""
    if df is None:
        return pd.DataFrame()
    if isinstance(df, pd.DataFrame):
        return df
    return pd.DataFrame(df)


# ---------------------------------------------------------------------------
# Dune Analytics integration (Ethereum)
# ---------------------------------------------------------------------------
def fetch_from_dune() -> pd.DataFrame:
    """
    Fetch recent token / holder / transfer data from Dune Analytics.
    Requires DUNE_API_KEY in environment. On failure or missing key, returns empty DataFrame.
    To extend: use Dune query IDs for:
      - Recent ERC20 token deployments (ethereum.contracts / tokens.erc20)
      - Holder distribution (balances by token)
      - Large transfers (token Transfer events)
      - LP lock status (e.g. Uniswap V2 pair lock)
    """
    api_key = os.environ.get("DUNE_API_KEY")
    if not api_key:
        return pd.DataFrame()

    query_id_str = os.environ.get("DUNE_QUERY_RECENT_TOKENS", "0")
    if not query_id_str or query_id_str == "0":
        return pd.DataFrame()

    # Try direct REST API first (avoids dune_client parsing issues)
    df = _fetch_dune_via_requests(api_key, int(query_id_str))
    if df is not None and not df.empty:
        return df

    try:
        from dune_client.client import DuneClient
        from dune_client.query import QueryBase

        client = DuneClient(api_key=api_key)
        query_id = int(query_id_str)
        query = QueryBase(name="Recent tokens", query_id=query_id)
        df = client.run_query_dataframe(query)
        if df is not None and not df.empty:
            return _ensure_df(df)
        run_result = client.run_query(query)
        if run_result and getattr(run_result, "result", None) and run_result.result and getattr(run_result.result, "rows", None):
            return _ensure_df(run_result.result.rows)
        return pd.DataFrame()
    except Exception as e:
        fetch_from_dune.last_error = getattr(e, "message", str(e))
        return pd.DataFrame()


def _dune_execute_post(
    api_key: str,
    query_id: int,
    query_parameters: dict[str, str | int | float] | None = None,
) -> tuple[str | None, str | None]:
    """
    POST to Dune execute endpoint. Returns (execution_id, error_message).
    If error_message is set, execution_id is None.
    """
    try:
        import requests
    except ImportError:
        return None, "requests not available"
    headers = {"X-DUNE-API-KEY": api_key, "Content-Type": "application/json"}
    base = "https://api.dune.com/api/v1"
    if query_parameters is not None:
        r = requests.post(
            f"{base}/query/{query_id}/execute",
            headers=headers,
            json={"query_parameters": query_parameters},
            timeout=30,
        )
    else:
        r = requests.post(f"{base}/query/{query_id}/execute", headers=headers, timeout=30)
    exec_data = r.json() if r.content else {}
    if not r.ok:
        return None, exec_data.get("error", r.text or str(r.status_code))
    if "error" in exec_data:
        return None, exec_data.get("error", "Unknown Dune API error")
    execution_id = exec_data.get("execution_id")
    if not execution_id:
        return None, exec_data.get("error", "No execution_id in response")
    return execution_id, None


def _dune_poll_and_fetch(
    api_key: str, execution_id: str, max_poll_iterations: int
) -> list[dict[str, Any]] | None:
    """Poll Dune execution status until complete, then fetch and return result rows."""
    import time
    try:
        import requests
    except ImportError:
        return None
    headers = {"X-DUNE-API-KEY": api_key, "Content-Type": "application/json"}
    base = "https://api.dune.com/api/v1"
    for _ in range(max_poll_iterations):
        r = requests.get(f"{base}/execution/{execution_id}/status", headers=headers, timeout=15)
        if not r.ok:
            return None
        status = r.json()
        state = status.get("state", "")
        if state == "QUERY_STATE_COMPLETED":
            break
        if state in ("QUERY_STATE_FAILED", "QUERY_STATE_CANCELLED", "QUERY_STATE_EXPIRED"):
            return None
        time.sleep(2)
    else:
        return None
    r = requests.get(f"{base}/execution/{execution_id}/results", headers=headers, timeout=30)
    if not r.ok:
        return None
    resp_json = r.json()
    query_result = resp_json.get("result")
    if not query_result:
        return None
    rows = query_result.get("rows")
    return rows if isinstance(rows, list) else None


def _fetch_dune_via_requests(api_key: str, query_id: int) -> pd.DataFrame | None:
    """Fetch query results via Dune REST API (execute -> poll -> get results). Returns DataFrame or None."""
    execution_id, err = _dune_execute_post(api_key, query_id, None)
    if err is not None:
        fetch_from_dune.last_error = err
        return None
    assert execution_id is not None
    rows = _dune_poll_and_fetch(api_key, execution_id, max_poll_iterations=30)
    if not rows:
        return None
    return _ensure_df(rows)


def _execute_dune_query_with_params(
    api_key: str, query_id: int, query_parameters: dict[str, str | int | float]
) -> list[dict[str, Any]] | None:
    """
    Execute a parameterized Dune query, poll until complete, return result rows or None.
    query_parameters: e.g. {"contract_address": "0x..."}.
    """
    execution_id, err = _dune_execute_post(api_key, query_id, query_parameters)
    if err is not None or execution_id is None:
        return None
    return _dune_poll_and_fetch(api_key, execution_id, max_poll_iterations=90)


def get_top10_holder_pct(contract_address: str) -> float | None:
    """
    Fetch real on-chain top-10 holder concentration for a token from Dune.
    Requires DUNE_API_KEY and DUNE_QUERY_TOP10_HOLDER in environment.
    Returns percentage (0–100) or None on failure / missing config / rate limit.
    """
    api_key = os.environ.get("DUNE_API_KEY")
    if not api_key:
        return None
    query_id_str = os.environ.get("DUNE_QUERY_TOP10_HOLDER", "").strip()
    if not query_id_str or query_id_str == "0":
        return None
    try:
        query_id = int(query_id_str)
    except ValueError:
        return None
    addr = (contract_address or "").strip()
    if not addr or not addr.startswith("0x"):
        return None

    rows = _execute_dune_query_with_params(
        api_key, query_id, {"contract_address": addr}
    )
    if not rows or len(rows) == 0:
        return None
    first_row = rows[0]
    val = first_row.get("top10_holder_pct")
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def get_token_metadata(contract_address: str) -> TokenMetadataResult | None:
    """
    Fetch name, symbol, launch_date for one ERC20 from Dune.
    Requires DUNE_API_KEY and DUNE_QUERY_TOKEN_METADATA in environment.
    Returns {"name": str, "symbol": str, "launch_date": str | None} or None.
    """
    api_key = os.environ.get("DUNE_API_KEY")
    if not api_key:
        return None
    query_id_str = os.environ.get("DUNE_QUERY_TOKEN_METADATA", "").strip()
    if not query_id_str or query_id_str == "0":
        return None
    try:
        query_id = int(query_id_str)
    except ValueError:
        return None
    addr = (contract_address or "").strip()
    if not addr or not addr.startswith("0x"):
        return None

    rows = _execute_dune_query_with_params(
        api_key, query_id, {"contract_address": addr}
    )
    if not rows or len(rows) == 0:
        return None
    record = rows[0]
    name = record.get("name")
    symbol = record.get("symbol")
    launch_date = record.get("launch_date")
    if name is not None:
        name = str(name).strip() or None
    if symbol is not None:
        symbol = str(symbol).strip() or None
    if launch_date is not None:
        launch_date = str(launch_date).strip() or None
    return {"name": name, "symbol": symbol, "launch_date": launch_date}


def get_token_risk_metrics(contract_address: str) -> dict[str, Any] | None:
    """
    Fetch dev_sell_pct, lp_locked_pct, large_transfer_detected for one ERC20 from Dune.
    Requires DUNE_API_KEY and DUNE_QUERY_TOKEN_RISK_METRICS in environment.
    Returns {"dev_sell_pct": float, "lp_locked_pct": float | None, "large_transfer_detected": bool} or None.
    """
    api_key = os.environ.get("DUNE_API_KEY")
    if not api_key:
        return None
    query_id_str = os.environ.get("DUNE_QUERY_TOKEN_RISK_METRICS", "").strip()
    if not query_id_str or query_id_str == "0":
        return None
    try:
        query_id = int(query_id_str)
    except ValueError:
        return None
    addr = (contract_address or "").strip()
    if not addr or not addr.startswith("0x"):
        return None

    rows = _execute_dune_query_with_params(
        api_key, query_id, {"contract_address": addr}
    )
    if not rows or len(rows) == 0:
        return None
    record = rows[0]
    dev_sell = record.get("dev_sell_pct")
    lp_locked = record.get("lp_locked_pct")
    large_xfer = record.get("large_transfer_detected")
    try:
        dev_sell_f = min(100.0, float(dev_sell)) if dev_sell is not None else 0.0
    except (TypeError, ValueError):
        dev_sell_f = 0.0
    try:
        lp_locked_f = float(lp_locked) if lp_locked is not None else None
    except (TypeError, ValueError):
        lp_locked_f = None
    large = bool(large_xfer) if large_xfer is not None else False
    return {
        "dev_sell_pct": dev_sell_f,
        "lp_locked_pct": lp_locked_f,
        "large_transfer_detected": large,
    }


def get_mock_tokens(limit: int = 30) -> pd.DataFrame:
    """
    Generate mock token data for demo when Dune is not configured or fails.
    Simulates: name, symbol, address, launch date, holder concentration,
    dev sell %, LP locked %, mint/freeze authority, large transfer flag.
    """
    import random
    random.seed(42)
    now = datetime.utcnow()
    tokens = []
    symbols = [
        "PEPE", "WOJAK", "TURBO", "AIDOGE", "FLOKI", "SHIB2", "BONK", "MEW",
        "TOSHI", "GROK", "PONKE", "DEGEN", "MEME", "BRETT", "POPCAT", "NEIRO",
        "TROLL", "MOODENG", "FARTCOIN", "SCAM", "SAFU", "RUG", "HODL", "GM"
    ]
    for i in range(min(limit, len(symbols))):
        sym = symbols[i % len(symbols)]
        name = f"{sym} Token"
        # Simulate launch in last 1–60 days
        launch_days_ago = random.randint(1, 60)
        launch_date = (now - timedelta(days=launch_days_ago)).strftime("%Y-%m-%d")
        # Holder concentration: top 10 % of supply (some high, some low)
        top10_pct = round(random.uniform(20, 75), 1)
        dev_sell_pct = round(random.uniform(0, 25), 1) if random.random() > 0.4 else 0
        lp_locked_pct = round(random.uniform(0, 100), 1)
        mint_renounced = random.random() > 0.5
        freeze_disabled = random.random() > 0.4
        large_transfer_detected = random.random() > 0.6
        tokens.append({
            "token_address": f"0x{''.join(random.choices('0123456789abcdef', k=40))}",
            "name": name,
            "symbol": sym,
            "launch_date": launch_date,
            "top10_holder_pct": top10_pct,
            "dev_sell_pct": dev_sell_pct,
            "lp_locked_pct": lp_locked_pct,
            "mint_authority_renounced": mint_renounced,
            "freeze_authority_disabled": freeze_disabled,
            "large_transfer_detected": large_transfer_detected,
        })
    return pd.DataFrame(tokens)


def load_token_data(use_mock_fallback: bool = True, limit: int = 40) -> pd.DataFrame:
    """
    Load token data: try Dune first. Use mock only when use_mock_fallback is True
    (so when user asks for live data and Dune returns empty, we return empty and show a message).
    """
    df = fetch_from_dune()
    if use_mock_fallback:
        if df.empty:
            df = get_mock_tokens(limit=limit)
    # When use_mock_fallback is False, return Dune result as-is (may be empty)
    return df


