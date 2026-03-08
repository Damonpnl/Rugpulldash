"""Streamlit dashboard for Ethereum token rug-pull risk analysis."""

import json
import os
import subprocess
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from utils import (
    load_token_data,
    add_risk_columns,
    get_mock_tokens,
    fetch_from_dune,
    get_top10_holder_pct,
    get_token_metadata,
    get_token_risk_metrics,
    compute_risk_score,
    compute_risk_score_with_context,
    fetch_etherscan_contract_creator,
    fetch_goldrush_token_holders,
    analyze_token_holders,
    detect_protocol_contracts_from_holders,
    top10_holder_pct_from_goldrush,
    fetch_dexscreener_token_pairs,
    dexscreener_liquidity_usd,
    dexscreener_volume_24h_usd,
    fetch_coingecko_token_market,
    goldrush_holder_count,
    uniswap_v2_liquidity_usd,
    normalize_eth_address,
    validate_eth_address_for_ui,
)

# ---------------------------------------------------------------------------
# Page config and title
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Rug Pull Signal Dashboard",
    page_icon="⚠️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("⚠️ Rug Pull Signal Dashboard")
st.caption("Educational risk tool for token due diligence — part of the SafeChain initiative")


def _display(value: str | None, default: str = "—") -> str:
    """Format a value for UI display; use default when value is missing or empty."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return default
    return str(value).strip()


def _cached(ttl_seconds: int):
    """Return a decorator that wraps a function with st.cache_data(ttl=ttl_seconds)."""
    def decorator(fn):
        return st.cache_data(ttl=ttl_seconds)(fn)
    return decorator


def _run_signal_engine(payload: dict, inputs_used: dict) -> None:
    """Invoke signal-engine CLI with token metrics; display composite score and data-source labels."""
    top10 = payload.get("top10HolderPct")
    dev_sell = payload.get("devSellPct")
    lp_lock = payload.get("lpLockedPct")
    cli_payload = {
        "top10HolderPct": float(top10) if top10 is not None and pd.notna(top10) else 0,
        "devSellPct": float(dev_sell) if dev_sell is not None and pd.notna(dev_sell) else 0,
        "lpLockedPct": float(lp_lock) if lp_lock is not None and pd.notna(lp_lock) else 50,
        "largeTransferDetected": bool(payload.get("largeTransferDetected", False)),
    }
    deployer = payload.get("deployerAddress")
    if deployer and str(deployer).strip().startswith("0x"):
        cli_payload["deployerAddress"] = str(deployer).strip()
    if payload.get("trueHolderConcentration") is not None and float(payload.get("trueHolderConcentration") or 0) > 0:
        cli_payload["trueHolderConcentration"] = float(payload["trueHolderConcentration"])
    if payload.get("whaleDominance") is not None and float(payload.get("whaleDominance") or 0) > 0:
        cli_payload["whaleDominance"] = float(payload["whaleDominance"])
    if payload.get("deployerHoldingPct") is not None:
        cli_payload["deployerHoldingPct"] = float(payload["deployerHoldingPct"])
    liq = payload.get("liquidityUsd")
    if liq is not None and pd.notna(liq) and float(liq) > 0:
        cli_payload["liquidityUsd"] = float(liq)
    mcap = payload.get("marketCapUsd")
    if mcap is not None and pd.notna(mcap) and float(mcap) > 0:
        cli_payload["marketCapUsd"] = float(mcap)
    if payload.get("volume24hUsd") is not None and pd.notna(payload.get("volume24hUsd")):
        cli_payload["volume24hUsd"] = float(payload["volume24hUsd"])
    if payload.get("volume7dUsd") is not None and pd.notna(payload.get("volume7dUsd")):
        cli_payload["volume7dUsd"] = float(payload["volume7dUsd"])
    if payload.get("holderCount") is not None and pd.notna(payload.get("holderCount")):
        cli_payload["holderCount"] = int(payload["holderCount"])

    engine_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "signal-engine")
    cli_js = os.path.join(engine_dir, "dist", "cli.js")
    if not os.path.isfile(cli_js):
        st.caption("_Signal-engine not built: run `npm run build` in `signal-engine/` to see advanced composite score._")
        return
    try:
        proc = subprocess.run(
            ["node", cli_js],
            input=json.dumps(cli_payload),
            capture_output=True,
            text=True,
            timeout=15,
            cwd=engine_dir,
        )
    except FileNotFoundError:
        st.caption("_Node.js not found; install it to run the signal-engine._")
        return
    except subprocess.TimeoutExpired:
        st.caption("_Signal-engine timed out._")
        return
    if proc.returncode != 0 or not proc.stdout.strip():
        return
    try:
        score_output = json.loads(proc.stdout.strip())
    except json.JSONDecodeError:
        return
    iu = inputs_used
    with st.expander("Advanced risk (signal-engine)"):
        st.metric("Composite score", score_output.get("score", "—"))
        st.metric("Category", str(score_output.get("category", "—")).capitalize())
        if score_output.get("classificationLabel"):
            st.metric("Classification", score_output.get("classificationLabel"))
        if score_output.get("hardOverride"):
            st.warning("Hard override applied: " + "; ".join(score_output.get("overrideReasons", [])))
        label = iu.get("top10_source_label", "Dune")
        parts = ["Top 10 % " + ("✓ " + label if iu.get("source_top10") and label else "—")]
        parts.append("Dev sell % " + ("✓ Dune" if iu.get("source_dev_sell") else "—"))
        parts.append("LP % " + ("✓ Dune" if iu.get("source_lp") else "default (50%)"))
        liq_val = iu.get("liquidity_usd")
        parts.append("Liquidity USD " + ("✓ DexScreener/Uniswap" if (liq_val is not None and float(liq_val or 0) > 0) else "—"))
        dep = iu.get("deployer_address")
        parts.append("Deployer " + ("✓ Etherscan" if (dep and str(dep).strip().startswith("0x")) else "—"))
        if iu.get("source_coingecko"):
            parts.append("Market cap & 24h vol ✓ CoinGecko (CEX+DEX)")
        parts.append("Large transfer " + ("✓ Dune" if iu.get("source_large_transfer") else "default (false)"))
        st.caption("**Inputs used:** " + " · ".join(parts))
        st.caption("**Score breakdown (0–100 each):**")
        sc1, sc2, sc3, sc4, sc5, sc6 = st.columns(6)
        with sc1:
            st.metric("Holder", score_output.get("holderConcentrationScore", "—"))
        with sc2:
            st.metric("Insider", score_output.get("insiderSellScore", "—"))
        with sc3:
            st.metric("Contract", score_output.get("contractPrivilegeScore", "—"))
        with sc4:
            st.metric("Market structure", score_output.get("marketStructureScore", "—"))
        with sc5:
            st.metric("Liquidity (legacy)", score_output.get("liquidityRiskScore", "—"))
        with sc6:
            st.metric("Distribution", score_output.get("distributionPatternScore", "—"))
        st.caption("Weights: 35% holder, 25% insider, 15% contract, 25% market structure.")
        market_structure = score_output.get("marketStructure") or {}
        if market_structure:
            st.caption("**Market structure:**")
            liq_risk = market_structure.get("liquidityRisk")
            mcap_risk = market_structure.get("marketCapLiquidityRisk")
            vol_risk = market_structure.get("volumeRisk")
            hold_risk = market_structure.get("holderRisk")
            st.caption(
                f"Liquidity risk: {(str(liq_risk).upper() if liq_risk else '—')} · "
                f"Market cap/liquidity risk: {(str(mcap_risk).upper() if mcap_risk else '—')} · "
                f"Trading activity risk: {(str(vol_risk).upper() if vol_risk else '—')} · "
                f"Adoption (holder) risk: {(str(hold_risk).upper() if hold_risk else '—')}"
            )
        if score_output.get("warnings"):
            st.caption("**Warnings:**")
            for warning in score_output.get("warnings", [])[:10]:
                st.warning(f"**{warning.get('label', '')}**: {warning.get('message', '')}")
        else:
            st.caption("No warnings for this token.")

# ---------------------------------------------------------------------------
# Cached data loading (avoids re-fetching on every interaction)
# ---------------------------------------------------------------------------
@st.cache_data(ttl=300)
def get_cached_tokens(use_mock: bool, limit: int):
    """Load and score tokens; cache for 5 minutes."""
    df = load_token_data(use_mock_fallback=use_mock, limit=limit)
    if df.empty:
        return df
    return add_risk_columns(df)


# ---------------------------------------------------------------------------
# Sidebar: token selector and options
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Options")
    # When DUNE_API_KEY is set, default to live data (unchecked); otherwise default to mock
    dune_key_set = bool(os.environ.get("DUNE_API_KEY"))
    use_mock = st.checkbox(
        "Use demo/mock data (disable when Dune API is configured)",
        value=not dune_key_set,
        help="When checked, uses generated sample tokens. Uncheck to use Dune live data (requires DUNE_API_KEY and DUNE_QUERY_RECENT_TOKENS).",
    )
    if dune_key_set and use_mock:
        st.caption("Dune API key detected — uncheck to try live data.")
    limit = st.slider("Number of tokens to load", min_value=10, max_value=50, value=30, step=5)
    st.divider()
    st.subheader("Token lookup")
    token_address_input = st.text_input(
        "Enter token contract address",
        placeholder="0x...",
        help="Paste any ERC20 contract address to see real on-chain holder concentration (Top 10 %). Overrides the dropdown when set.",
    )
    st.caption("Or pick a token from the dropdown below.")

# Load data once (cached)
df = get_cached_tokens(use_mock=use_mock, limit=limit)

if df.empty:
    st.warning("No token data available.")
    last_err = getattr(fetch_from_dune, "last_error", None)
    if last_err:
        st.error(f"Dune API: {last_err}")
    if os.environ.get("DUNE_API_KEY"):
        st.info("Create a query on Dune that returns token data, add its ID to .env as **DUNE_QUERY_RECENT_TOKENS**, or enable **Use demo/mock data** in the sidebar to see sample data.")
    else:
        st.info("Set **DUNE_API_KEY** (and optionally **DUNE_QUERY_RECENT_TOKENS**) in .env, or enable **Use demo/mock data** in the sidebar.")
    st.stop()

# Coerce numeric columns (Dune/API often returns numbers as strings)
for col in ("top10_holder_pct", "dev_sell_pct", "lp_locked_pct", "risk_score"):
    if col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

# Apply slider limit (Dune returns a fixed query size; mock respects limit at fetch time)
df = df.head(limit)

# Warn if all risk scores are identical (current Dune query uses placeholder metrics per row)
if len(df) > 1 and "risk_score" in df.columns and df["risk_score"].nunique() == 1:
    st.info(
        "**Same rating for every token:** Your Dune query is returning placeholder risk metrics (e.g. 35% holder concentration, 75% LP locked for all rows). "
        "The risk scoring logic is working; to see different scores per token, update the query to compute real per-token metrics (holder concentration, dev sells, LP lock). "
        "See **DUNE_SETUP.md** → \"Improving the query\" for how to add real metrics, or use **Use demo/mock data** to see varied scores."
    )

# Resolve address column (Dune may return token_address or contract_address, any casing)
addr_col = None
for c in df.columns:
    if c and str(c).lower() in ("token_address", "contract_address"):
        addr_col = c
        break
if addr_col is None:
    addr_col = "token_address"  # fallback for mock data

# Build token list for sidebar dropdown (recent tokens); keep mapping to resolve address
token_display_to_address: dict[str, str] = {}
token_options = ["— Select a token —"]
for _, row in df.head(20).iterrows():
    raw = row.get(addr_col)
    addr = (str(raw).strip() if pd.notna(raw) and raw != "" else "") or ""
    display = f"{row.get('symbol', '')} ({addr[:10]}...)" if addr else (f"{row.get('symbol', '')} (no address)" or "—")
    token_options.append(display)
    token_display_to_address[display] = addr
selected_in_sidebar = st.sidebar.selectbox("Recent tokens (quick select)", token_options)
selected_address = (token_display_to_address.get(selected_in_sidebar) or "").strip() or None

# Custom address from "Enter token contract address" overrides dropdown when set and valid
custom_addr = (token_address_input or "").strip()
if custom_addr:
    is_valid, warning = validate_eth_address_for_ui(custom_addr)
    if warning:
        st.warning(warning)
    if is_valid:
        selected_address = normalize_eth_address(custom_addr) or custom_addr.strip()
    else:
        selected_address = None

# Cached data loaders (TTL: 5 min token list, 15–30 min per-address, 2 h protocol contracts)
get_cached_top10_holder_pct = _cached(1800)(get_top10_holder_pct)
get_cached_token_metadata = _cached(1800)(get_token_metadata)
get_cached_token_risk_metrics = _cached(1800)(get_token_risk_metrics)
get_cached_etherscan_creator = _cached(1800)(fetch_etherscan_contract_creator)
get_cached_goldrush_top10 = _cached(1800)(lambda addr: top10_holder_pct_from_goldrush("eth-mainnet", addr))
get_cached_goldrush_holders_raw = _cached(1800)(lambda addr: fetch_goldrush_token_holders("eth-mainnet", addr, page_size=100))


@_cached(7200)
def get_cached_protocol_contracts(contract_address: str, lp_addresses_key: tuple[str, ...]) -> frozenset:
    """Detect large holders that are protocol smart contracts via Etherscan eth_getCode."""
    holders = fetch_goldrush_token_holders("eth-mainnet", contract_address, page_size=100)
    if not holders:
        return frozenset()
    return detect_protocol_contracts_from_holders(holders, lp_pair_addresses=frozenset(lp_addresses_key))


get_cached_coingecko_market = _cached(900)(lambda addr: fetch_coingecko_token_market(addr, "ethereum"))
get_cached_dexscreener_pairs = _cached(900)(lambda addr: fetch_dexscreener_token_pairs("ethereum", addr))
get_cached_dexscreener_liquidity_usd = _cached(900)(lambda addr: dexscreener_liquidity_usd("ethereum", addr))
get_cached_dexscreener_volume_24h = _cached(900)(lambda addr: dexscreener_volume_24h_usd("ethereum", addr))
get_cached_goldrush_holder_count = _cached(1800)(lambda addr: goldrush_holder_count("eth-mainnet", addr))
get_cached_uniswap_v2_liquidity_usd = _cached(1800)(uniswap_v2_liquidity_usd)

# ---------------------------------------------------------------------------
# Selected token: real holder concentration (v2)
# ---------------------------------------------------------------------------
custom_lookup = bool(custom_addr and selected_address)
token_selected = selected_in_sidebar and selected_in_sidebar != "— Select a token —"
if token_selected and not selected_address:
    st.subheader("Selected token: holder concentration")
    st.warning("Could not resolve contract address for this selection. The data may be missing a token address column.")
    st.divider()
elif selected_address:
    if custom_lookup:
        st.caption(f"Analyzing custom address: `{selected_address[:10]}...{selected_address[-6:]}`")

    # Determine if this token is already in the loaded table (instant — no API call).
    demo_row = df[df[addr_col].astype(str).str.strip() == selected_address] if addr_col in df.columns else pd.DataFrame()
    from_table = len(demo_row) > 0

    # Fetch all external data under one spinner so the user sees progress.
    with st.spinner("Fetching on-chain data… (first lookup may take up to 2 min for Dune queries)"):
        real_top10_pct = get_cached_top10_holder_pct(selected_address)
        goldrush_holders_raw = get_cached_goldrush_holders_raw(selected_address)
        etherscan_creator = get_cached_etherscan_creator(selected_address)
        dexscreener_pairs = get_cached_dexscreener_pairs(selected_address)
        dexscreener_liq = get_cached_dexscreener_liquidity_usd(selected_address)
        uniswap_liq = get_cached_uniswap_v2_liquidity_usd(selected_address)
        coingecko_market = get_cached_coingecko_market(selected_address)
        if not from_table:
            token_metadata = get_cached_token_metadata(selected_address)
            risk_metrics = get_cached_token_risk_metrics(selected_address)

    # Resolve market cap and volume: prefer CoinGecko (CEX + DEX) for large-cap / CEX-traded tokens
    liquidity_usd = dexscreener_liq if dexscreener_liq is not None else uniswap_liq
    market_cap_usd: float | None = (coingecko_market or {}).get("market_cap_usd")
    volume_24h_cex: float | None = (coingecko_market or {}).get("volume_24h_usd")
    if market_cap_usd is None and dexscreener_pairs:
        for pair in dexscreener_pairs:
            mc = pair.get("marketCap") or pair.get("fdv")
            if mc is not None:
                try:
                    v = float(mc)
                    if v > 0:
                        market_cap_usd = v if market_cap_usd is None else max(market_cap_usd, v)
                except (TypeError, ValueError):
                    pass

    # Wallet-classified holder analysis (LP/CEX/burn excluded from concentration)
    lp_pair_addresses: frozenset[str] = frozenset(
        pair.get("pairAddress", "").lower()
        for pair in (dexscreener_pairs or [])
        if pair.get("pairAddress")
    )
    deployer_addr = (etherscan_creator or {}).get("contractCreator")

    protocol_contracts: frozenset[str] = frozenset()
    if goldrush_holders_raw:
        lp_key = tuple(sorted(lp_pair_addresses))
        protocol_contracts = get_cached_protocol_contracts(selected_address, lp_key)

    holder_analysis: dict = {}
    if goldrush_holders_raw:
        holder_analysis = analyze_token_holders(
            goldrush_holders_raw,
            lp_pair_addresses=lp_pair_addresses,
            deployer_address=deployer_addr,
            extra_exclusions=protocol_contracts,
        )

    # --- Resolve top-10 holder % ---
    # Priority: Dune parameterized query > Goldrush true concentration > demo table value
    used_goldrush_for_top10 = False
    goldrush_true_concentration = holder_analysis.get("true_holder_concentration")
    whale_dominance = holder_analysis.get("whale_dominance", 0.0) or 0.0
    deployer_holding_pct = holder_analysis.get("deployer_holding_pct")

    if real_top10_pct is None and goldrush_true_concentration is not None:
        real_top10_pct = goldrush_true_concentration
        used_goldrush_for_top10 = True

    demo_top10 = None
    if from_table and "top10_holder_pct" in demo_row.columns:
        v = demo_row["top10_holder_pct"].iloc[0]
        if pd.notna(v):
            try:
                demo_top10 = float(v)
            except (TypeError, ValueError):
                pass
    use_demo = real_top10_pct is None
    real_returned_zero = real_top10_pct is not None and real_top10_pct == 0.0
    if real_returned_zero and demo_top10 is not None:
        use_demo = True
        display_pct = demo_top10
    else:
        display_pct = (demo_top10 if use_demo else real_top10_pct) if (demo_top10 is not None or real_top10_pct is not None) else None

    # Build detail fields
    if from_table:
        token_row = demo_row.iloc[0]
        detail_symbol = _display(token_row.get("symbol"))
        detail_name = _display(token_row.get("name"))
        detail_launch = _display(token_row.get("launch_date"))
        detail_risk_score = token_row.get("risk_score")
        detail_risk_tier = token_row.get("risk_tier") or "—"
        detail_flags = token_row.get("key_flags") or "—"
        detail_explanation = token_row.get("explanation") or ""
        detail_top10 = float(token_row.get("top10_holder_pct", 0)) if pd.notna(token_row.get("top10_holder_pct")) else (display_pct or 0)
        detail_dev_sell = token_row.get("dev_sell_pct")
        detail_lp = token_row.get("lp_locked_pct")
    else:
        detail_symbol = _display(token_metadata.get("symbol") if token_metadata else None)
        detail_name = _display(token_metadata.get("name") if token_metadata else None)
        detail_launch = _display(token_metadata.get("launch_date") if token_metadata else None)
        detail_top10 = display_pct if display_pct is not None else 0

        if risk_metrics is not None:
            detail_dev_sell = risk_metrics.get("dev_sell_pct", 0)
            detail_lp = risk_metrics.get("lp_locked_pct")
            if detail_lp is not None:
                # Full Dune data — standard weighted scorer.
                synthetic = pd.Series({
                    "top10_holder_pct": detail_top10,
                    "dev_sell_pct": detail_dev_sell,
                    "lp_locked_pct": detail_lp,
                    "mint_authority_renounced": True,
                    "freeze_authority_disabled": True,
                    "large_transfer_detected": risk_metrics.get("large_transfer_detected", False),
                })
                risk_out = compute_risk_score(synthetic)
            else:
                risk_out = compute_risk_score_with_context(
                    top10_pct=detail_top10,
                    liquidity_usd=liquidity_usd,
                    market_cap_usd=market_cap_usd,
                    dev_sell_pct=detail_dev_sell,
                    whale_dominance=whale_dominance,
                    deployer_holding_pct=deployer_holding_pct,
                    holder_analysis_done=bool(holder_analysis),
                )
        else:
            detail_dev_sell = None
            detail_lp = None
            risk_out = compute_risk_score_with_context(
                top10_pct=detail_top10,
                liquidity_usd=liquidity_usd,
                market_cap_usd=market_cap_usd,
                whale_dominance=whale_dominance,
                deployer_holding_pct=deployer_holding_pct,
                holder_analysis_done=bool(holder_analysis),
            )
        detail_risk_score = risk_out["risk_score"]
        detail_risk_tier = risk_out["risk_tier"]
        detail_flags = risk_out["key_flags"]
        detail_explanation = risk_out["explanation"]

    st.subheader("Selected token: details")
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.metric("Symbol", str(detail_symbol)[:12] or "—")
    with c2:
        st.metric("Name", str(detail_name)[:20] + ("…" if len(str(detail_name or "")) > 20 else "") or "—")
    with c3:
        st.metric("Launch date", str(detail_launch) if detail_launch not in (None, "") else "—")
    with c4:
        st.metric("Risk score", detail_risk_score if detail_risk_score is not None else "—")
    with c5:
        st.metric("Risk tier", str(detail_risk_tier) if detail_risk_tier else "—")
    st.caption(f"**Key flags:** {detail_flags}")

    # Etherscan: contract creator (deployer)
    if etherscan_creator and etherscan_creator.get("contractCreator"):
        creator = etherscan_creator["contractCreator"]
        tx_hash = etherscan_creator.get("txHash") or ""
        st.caption(f"**Deployer (Etherscan):** [{creator[:10]}...{creator[-8:]}](https://etherscan.io/address/{creator})")
        if tx_hash:
            st.caption(f"Creation tx: [Etherscan](https://etherscan.io/tx/{tx_hash})")

    # DexScreener & Uniswap V2: liquidity (already fetched above)
    if dexscreener_pairs is not None:
        st.caption(f"**DexScreener:** [View pairs](https://dexscreener.com/ethereum/{selected_address})")
    if dexscreener_liq is not None:
        st.caption(f"**Liquidity (DexScreener):** ${dexscreener_liq:,.0f} USD")
    if uniswap_liq is not None:
        st.caption(f"**Liquidity (Uniswap V2):** ${uniswap_liq:,.0f} USD")
    if coingecko_market:
        _cg_mcap = coingecko_market.get("market_cap_usd")
        _cg_vol = coingecko_market.get("volume_24h_usd")
        if _cg_mcap is not None or _cg_vol is not None:
            st.caption("**CoinGecko (CEX + DEX):** " + (f"Market cap ${_cg_mcap:,.0f}" if _cg_mcap else "") + (" · " if _cg_mcap and _cg_vol else "") + (f"24h vol ${_cg_vol:,.0f}" if _cg_vol else ""))

    with st.expander("Risk metrics & explanation"):
        _dev_f = pd.to_numeric(detail_dev_sell, errors="coerce") if detail_dev_sell is not None else None
        if _dev_f is not None and pd.notna(_dev_f):
            _dev_f = min(100.0, _dev_f)
        _lp_f = pd.to_numeric(detail_lp, errors="coerce") if detail_lp is not None else None
        _liq_display = dexscreener_liq if dexscreener_liq is not None else uniswap_liq

        # Holder concentration — show true (classified) vs raw if Goldrush data available
        _raw_top10 = holder_analysis.get("raw_top10_pct")
        _true_conc = holder_analysis.get("true_holder_concentration")
        _excl_pct = holder_analysis.get("excluded_pct", 0.0)
        _excl_cats = holder_analysis.get("excluded_categories", {})
        _real_count = holder_analysis.get("real_holder_count", 0)

        if _true_conc is not None and _raw_top10 is not None and _true_conc != _raw_top10:
            hc1, hc2 = st.columns(2)
            with hc1:
                st.metric("Top 10 holders % (adjusted)", f"{_true_conc:.1f}%",
                          help="Excludes burn, LP contracts, CEX wallets, and DEX infrastructure.")
            with hc2:
                st.metric("Raw top 10 %", f"{_raw_top10:.1f}%",
                          help="Unfiltered — includes burn/LP/CEX addresses.")
            _excl_label = ", ".join(
                f"{v} {k.replace('_', ' ')}" for k, v in _excl_cats.items()
            )
            st.caption(
                f"Excluded {_excl_pct:.0f}% of supply in non-holder addresses ({_excl_label}). "
                f"{_real_count} real holders analyzed."
            )
        else:
            st.metric("Top 10 holders %", f"{detail_top10:.1f}%" if detail_top10 is not None else "—")

        # Whale dominance (only show when we have holder analysis)
        if whale_dominance and whale_dominance > 0:
            st.metric("Largest single holder", f"{whale_dominance:.1f}%",
                      help="Single largest non-excluded wallet as % of circulating supply.")

        # Deployer still holding
        if deployer_holding_pct is not None:
            st.metric("Deployer current holding", f"{deployer_holding_pct:.1f}%",
                      help="Deployer address found in top holders — they have not fully exited.")

        st.metric(
            "Dev sell %",
            f"{_dev_f:.1f}%" if _dev_f is not None and pd.notna(_dev_f) else "N/A",
            help="Creator/insider outflows to non-burn addresses as % of current circulating supply (from Dune).",
        )
        if _dev_f is None and not from_table:
            st.caption("Dev sell requires Dune per-token query (DUNE_QUERY_TOKEN_RISK_METRICS); scored as 0%.")
        elif _dev_f is not None and pd.notna(_dev_f) and float(_dev_f) >= 99.0:
            st.caption(
                "**Why 100%?** The Dune query defines this as (creator outflows to non-burn) ÷ (current circulating supply). "
                "When the creator has sent most supply to LP/CEX/other, the ratio hits 100%. It’s a strong distribution signal; "
                "use alongside holder concentration and deployer holding."
            )
        if _lp_f is not None and pd.notna(_lp_f):
            st.metric("LP locked %", f"{_lp_f:.1f}%")
        elif (dexscreener_liq if dexscreener_liq is not None else uniswap_liq) is not None and (dexscreener_liq or uniswap_liq or 0) > 0:
            liq_display = dexscreener_liq if dexscreener_liq is not None else uniswap_liq
            st.metric("LP locked %", "N/A", help="Lock data unavailable — DEX liquidity used as proxy in scoring.")
            st.caption(f"LP lock unknown — scoring uses DEX liquidity: ${liq_display:,.0f} USD.")
        else:
            st.metric("LP locked %", "N/A", help="No LP lock or liquidity data available.")
            st.caption("LP lock and liquidity data unavailable; scored as moderate risk.")
        st.write(detail_explanation or "No explanation available.")
        sources = []
        if etherscan_creator and etherscan_creator.get("contractCreator"):
            sources.append("Etherscan (deployer)")
        if used_goldrush_for_top10 or goldrush_holders_raw is not None:
            sources.append("Goldrush (holder analysis)")
        if dexscreener_liq is not None:
            sources.append("DexScreener (liquidity)")
        if uniswap_liq is not None:
            sources.append("Uniswap V2 (liquidity)")
        if coingecko_market and (coingecko_market.get("market_cap_usd") or coingecko_market.get("volume_24h_usd")):
            sources.append("CoinGecko (market cap & volume, CEX+DEX)")
        if from_table or detail_dev_sell is not None or detail_lp is not None or (display_pct is not None and not used_goldrush_for_top10):
            sources.append("Dune (token list, metadata, risk metrics)")
        st.caption("**Data sources:** " + (" · ".join(sources) if sources else "—"))

    if display_pct is None:
        st.info("Holder data unavailable for this token. Set DUNE_QUERY_TOP10_HOLDER in .env for real on-chain data, or ensure the token list includes demo metrics.")
    else:
        if use_demo:
            st.warning("Real holder data unavailable – using demo estimate." if not real_returned_zero else "Real query returned 0% (no transfer data?) – showing demo estimate.")
        elif real_returned_zero:
            st.caption("Real query returned 0% – may mean no transfer data found for this token.")
        st.markdown("**Top 10 Holders**")
        col_a, col_b = st.columns(2)
        with col_a:
            st.metric("Top 10 Holders", f"{display_pct:.1f}%")
        with col_b:
            rest_pct = max(0, 100 - display_pct)
            fig_hold = go.Figure(data=[
                go.Bar(name="Top 10", x=["Concentration"], y=[display_pct], marker_color="#e74c3c"),
                go.Bar(name="Rest", x=["Concentration"], y=[rest_pct], marker_color="#27ae60"),
            ])
            fig_hold.update_layout(barmode="stack", title="Top 10 vs rest of supply", yaxis_title="% of supply", showlegend=True)
            st.plotly_chart(fig_hold, use_container_width=True)
        if real_top10_pct is not None and real_top10_pct > 40:
            st.caption(f"High concentration risk: top 10 holders control {real_top10_pct:.1f}% of supply (threshold 40%).")

    # Advanced risk: signal-engine (TypeScript) composite score
    large_transfer_detected = False if not from_table else bool((demo_row.iloc[0].get("large_transfer_detected") or False) if len(demo_row) > 0 else False)
    volume_24h: float | None = volume_24h_cex
    if volume_24h is None and dexscreener_pairs:
        try:
            vol_sum = sum(float((pair.get("volume") or {}).get("h24") or 0) for pair in dexscreener_pairs)
            if vol_sum > 0:
                volume_24h = vol_sum
        except (TypeError, ValueError):
            pass
    holder_count_raw: int | None = len(goldrush_holders_raw) if goldrush_holders_raw else get_cached_goldrush_holder_count(selected_address)
    holder_count_val = None if holder_count_raw == 100 else holder_count_raw

    signal_payload = {
        "top10HolderPct": float(detail_top10) if detail_top10 is not None else 0,
        "devSellPct": float(detail_dev_sell) if detail_dev_sell is not None and pd.notna(detail_dev_sell) else 0,
        "lpLockedPct": float(detail_lp) if detail_lp is not None and pd.notna(detail_lp) else 50,
        "largeTransferDetected": large_transfer_detected,
        "deployerAddress": deployer_addr,
        "liquidityUsd": liquidity_usd,
        "marketCapUsd": market_cap_usd,
        "trueHolderConcentration": holder_analysis.get("true_holder_concentration"),
        "whaleDominance": whale_dominance if whale_dominance else None,
        "deployerHoldingPct": deployer_holding_pct if deployer_holding_pct is not None else (0 if holder_analysis else None),
        "volume24hUsd": volume_24h,
        "holderCount": holder_count_val,
    }
    signal_inputs_used = {
        "source_top10": display_pct is not None or (from_table and detail_top10 is not None),
        "top10_source_label": "Goldrush" if used_goldrush_for_top10 else "Dune",
        "source_dev_sell": detail_dev_sell is not None and pd.notna(detail_dev_sell),
        "source_lp": detail_lp is not None and pd.notna(detail_lp),
        "source_large_transfer": from_table,
        "liquidity_usd": liquidity_usd,
        "deployer_address": deployer_addr,
        "source_coingecko": bool(coingecko_market and (market_cap_usd is not None or volume_24h_cex is not None)),
    }
    _run_signal_engine(signal_payload, signal_inputs_used)
    st.divider()

# ---------------------------------------------------------------------------
# Main: summary metrics
# ---------------------------------------------------------------------------
col1, col2, col3, col4 = st.columns(4)
with col1:
    st.metric("Tokens analyzed", len(df))
with col2:
    high = (df["risk_tier"] == "high").sum()
    st.metric("High risk", high, delta=None)
with col3:
    med = (df["risk_tier"] == "medium").sum()
    st.metric("Medium risk", med)
with col4:
    low = (df["risk_tier"] == "low").sum()
    st.metric("Low risk", low)

st.divider()

# ---------------------------------------------------------------------------
# Main: token table (key columns only for readability)
# ---------------------------------------------------------------------------
display_cols = ["symbol", "name", "launch_date", "risk_score", "risk_tier", "key_flags"]
available = [c for c in display_cols if c in df.columns]
table_df = df[available].copy()
table_df = table_df.rename(columns={
    "risk_score": "Risk score",
    "risk_tier": "Risk tier",
    "key_flags": "Key flags",
    "launch_date": "Launch date",
})
st.subheader("Recent tokens")
st.dataframe(
    table_df,
    use_container_width=True,
    hide_index=True,
)

# ---------------------------------------------------------------------------
# Visuals: holder distribution (bar) and risk distribution
# ---------------------------------------------------------------------------
st.subheader("Charts")
chart_col1, chart_col2 = st.columns(2)

with chart_col1:
    # Bar: average top-10 holder % by risk tier
    if "top10_holder_pct" in df.columns and "risk_tier" in df.columns:
        agg = df.groupby("risk_tier", as_index=False).agg(
            avg_top10=("top10_holder_pct", "mean"),
            count=("risk_tier", "count"),
        )
    else:
        agg = pd.DataFrame()
    if not agg.empty:
        # Order tiers for display: low, medium, high
        tier_order = ["low", "medium", "high"]
        agg["risk_tier"] = pd.Categorical(agg["risk_tier"], categories=tier_order, ordered=True)
        agg = agg.sort_values("risk_tier")
        fig_bar = px.bar(
            agg,
            x="risk_tier",
            y="avg_top10",
            color="risk_tier",
            color_discrete_map={"high": "#e74c3c", "medium": "#f39c12", "low": "#27ae60"},
            labels={"risk_tier": "Risk tier", "avg_top10": "Avg. top 10 holder %"},
            title="Avg. holder concentration by risk tier",
        )
        fig_bar.update_layout(showlegend=False)
        st.plotly_chart(fig_bar, use_container_width=True)
    else:
        st.write("No data for chart.")

with chart_col2:
    # Risk score distribution (histogram)
    fig_hist = px.histogram(
        df,
        x="risk_score",
        nbins=20,
        labels={"risk_score": "Risk score (0–100)"},
        title="Distribution of risk scores",
    )
    st.plotly_chart(fig_hist, use_container_width=True)

# ---------------------------------------------------------------------------
# Explainable output: expanders per token
# ---------------------------------------------------------------------------
st.subheader("Risk explanations")
for idx, row in df.head(15).iterrows():
    with st.expander(f"**{row.get('symbol', 'N/A')}** — {row.get('risk_tier', 'N/A')} risk (score {row.get('risk_score', 0)})"):
        st.write(row.get("explanation", "No explanation available."))
        st.caption(f"Flags: {row.get('key_flags', '—')}")

# ---------------------------------------------------------------------------
# Footer and data source note
# ---------------------------------------------------------------------------
st.divider()
st.caption("Data: Dune Analytics (Ethereum) or demo mock data. For educational purposes only — not financial advice. SafeChain project.")
