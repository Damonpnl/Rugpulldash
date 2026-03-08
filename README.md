# Rug Pull Signal Dashboard
(human + AI made)
A Streamlit MVP that analyzes **recent Ethereum tokens** for common rug pull red flags and surfaces a simple risk score and plain-English explanations. Built for the **SafeChain** initiative as an educational risk tool for young investors.

**Versions:**  
- **v1** – Real token list and launch dates from Dune; risk metrics are demo/placeholder (e.g. based on launch date).  
- **v2** – Adds **real holder concentration** from Dune: when you select a token, the app runs a per-token Dune query to compute top-10 holder % and shows it with a fallback to the demo value if the query fails or is rate-limited.

<!-- Screenshots: add later, e.g. ![Dashboard](docs/screenshot.png) -->

## Features

- **Risk scoring (0–100)** and tier (**low / medium / high**) from rule-based indicators:
  - High holder concentration (e.g. top 10 wallets hold >40–50% supply)
  - Dev/creator wallet large sells or transfers post-launch
  - Liquidity removal or low/unlocked LP
  - Mint authority not renounced (when detectable)
  - Freeze authority enabled (when detectable)
  - Sudden large transfers from creator wallet
- **Dashboard**: sidebar (token input, demo/mock toggle, token limit), main table of recent tokens, key flags, and explainable risk text.
- **Charts**: holder concentration by risk tier, risk score distribution. Placeholder for price/volume when data is available.
- **Data**: Dune Analytics API (Ethereum) with fallback to **mock/demo data** so the app runs without API keys. For **single-token lookup** (sidebar "Enter token contract address"), optional APIs improve results: Etherscan (deployer), Goldrush (holder concentration), DexScreener/Uniswap (liquidity), CoinGecko (market cap & 24h volume). See `.env.example`.

## How to run

1. **Clone / open the project** and create a virtual environment (recommended):

   ```bash
   python -m venv .venv
   .venv\Scripts\activate   # Windows
   # source .venv/bin/activate  # Linux/macOS
   ```

2. **Install dependencies**:

   ```bash
   pip install -r requirements.txt
   ```

3. **Run the Streamlit app**:

   ```bash
   streamlit run app.py
   ```

   Open the URL shown in the terminal (e.g. `http://localhost:8501`).

4. **Optional – Signal-engine (advanced risk score)**  
   To see the "Advanced risk (signal-engine)" expander when a token is selected, install Node.js and run `npm install` then `npm run build` inside the `signal-engine/` folder.

5. **Optional – Dune Analytics**  
   To use live data instead of mock data:
   - Sign up at [Dune](https://dune.com) and create an API key.
   - Copy `.env.example` to `.env` and set `DUNE_API_KEY=your_api_key` (the app loads `.env` automatically). Or set the env var in your shell.
   - Create a Dune query that returns token-level fields (e.g. token address, name, symbol, launch date, top10_holder_pct, dev_sell_pct, lp_locked_pct, mint_authority_renounced, freeze_authority_disabled, large_transfer_detected) and set `DUNE_QUERY_RECENT_TOKENS` to that query ID.
   - In the app sidebar, uncheck **“Use demo/mock data”** so the app uses the Dune query.

## System architecture

The codebase is structured so that **data ingestion**, **risk analysis**, and **UI** are clearly separated:

| Layer | Purpose |
|-------|--------|
| **Data ingestion** | `utils.py` + `services/` — Dune, Etherscan, Goldrush, DexScreener, Uniswap V2, CoinGecko API calls. |
| **Data normalization** | Same layer; raw API responses are parsed into consistent shapes. |
| **Risk analysis** | `risk_engine/` — Composite score from holder concentration, dev sell, LP lock, liquidity, contract flags. Interface: `calculate_risk_score(token_metrics) -> RiskReport`. |
| **UI** | `app.py` — Streamlit only; no business logic. Uses cached data and risk reports from the above. |

- **`services/`** — Facades for token data, liquidity, and holder analysis (re-exports from `utils.py` for a clear entry point).
- **`risk_engine/`** — Rug-pull indicators (sub-scores), constants, and the composite calculator. Produces `RiskReport` with `overall_score`, `risk_tier`, `individual_risk_factors`, `explanation`.
- **`models/`** — Shared type definitions (`TokenMetrics`, `RiskReport`, token/holder types) for clearer contracts between layers.
- **`lib/`** — Shared utilities (HTTP client, address validation, parsing) for reuse across services.

## Project structure

- `app.py` – Streamlit UI only (sidebar, table, charts, expanders); no heavy business logic.
- `utils.py` – Data loading (Dune + mock), external API calls, holder classification; re-exports risk scoring from `risk_engine`.
- `risk_engine/` – Risk scoring: `risk_score_calculator.py`, `rugpull_indicators.py`, `constants.py`. Interface: `calculate_risk_score(metrics) -> RiskReport`.
- `services/` – Token data, liquidity, and holder-analysis facades (import from here or from `utils`).
- `models/` – Type definitions: `TokenMetrics`, `RiskReport`, token/holder TypedDicts.
- `lib/` – Shared API client, address validation, parsing helpers.
- `requirements.txt` – Python dependencies.
- `signal-engine/` – TypeScript composite risk scorer (optional); see [Signal-engine (advanced risk)](#signal-engine-advanced-risk) below.
- `dune_queries/` – Example Dune SQL for token list and per-address metrics.
- `.env.example` – Copy to `.env` and set API keys (see below).
- `DUNE_SETUP.md` – Dune setup and expected query schema.
- `README.md` – This file.

## Relation to SafeChain

This dashboard is an **educational risk tool** for the larger **SafeChain** project, A real-time safety layer for decentralized financial markets that predicts manipulation networks, simulates exploit scenarios, and blocks high-risk transactions before capital is deployed.


## Getting live data from Dune

To use real token data instead of mock data:

1. Set `DUNE_API_KEY` in `.env` (copy from `.env.example`).
2. Create a Dune query that returns the columns the app expects (see **[DUNE_SETUP.md](DUNE_SETUP.md)** for step-by-step instructions and an example query in `dune_queries/recent_tokens_example.sql`).
3. Set `DUNE_QUERY_RECENT_TOKENS` in `.env` to your query ID (the number from the query URL).
4. Uncheck "Use demo/mock data" in the sidebar (it defaults to unchecked when the API key is set).

For **single-token lookup** (entering an ERC20 address in the sidebar), you can optionally set `ETHERSCAN_API_KEY`, `GOLDRUSH_API_KEY`, and the Dune per-token query IDs in `.env`; see `.env.example` for the full list. DexScreener and CoinGecko work without keys (rate-limited).

## Risk model (dashboard score)

The **Python risk engine** (`risk_engine/`) computes a 0–100 score from six factors:

| Factor | Weight | Rationale |
|--------|--------|-----------|
| Holder concentration | 25% | High top-10 holder % increases rug risk (few wallets can dump or coordinate). |
| Dev sell | 25% | Large post-launch sells by creator/insiders indicate dump risk. |
| LP lock | 20% | Locked liquidity reduces ability to pull LP; unlocked = higher risk. |
| Mint authority | 15% | Not renounced → contract can mint and dilute (ERC20: often N/A). |
| Freeze authority | 10% | Enabled → owner can freeze wallets (ERC20: often N/A). |
| Large transfer | 5% | Sudden large moves from creator/insider can signal dump or wash trading. |

**Tiers:** low (&lt;35), medium (35–64), high (≥65). Missing metrics use safe defaults so established tokens are not over-penalised. For custom address lookup, liquidity (DexScreener/Uniswap) is used as an LP proxy when LP lock % is unavailable.

**Two systems:** (1) **Dashboard score** (Python, above) powers the token table and detail panel. (2) **Advanced composite score** (TypeScript, `signal-engine/`) is shown in the "Advanced risk" expander when a token is selected; see [Signal-engine (advanced risk)](#signal-engine-advanced-risk) below.

## Signal-engine (advanced risk)

Optional **TypeScript** module that computes a second composite score when you select a token. Deterministic: same inputs ⇒ same outputs.

### Modules

| Module | Purpose |
|--------|--------|
| **walletClassifier.ts** | Classify wallets: exchange, LP, burn, team/dev, normal. Exclude burn/LP/exchange from true holder concentration. |
| **insiderCluster.ts** | Deployer detection; insiders = wallets that received from deployer in first 500 blocks. `insider_holdings`, `insider_sold`, `insider_sell_pressure`. |
| **liquidityAnalyzer.ts** | LP value, locked value, `lp_lock_ratio`, market cap / liquidity ratio; LP unlock risk (deployer/insider >40% LP tokens). |
| **contractRiskScanner.ts** | Contract privileges (mint, tax, blacklist, pause), bundle distribution detection, honeypot stub. |
| **rugScoreEngine.ts** | Composite score (0–100), categories (low / moderate / high / extreme), warning labels. |
| **assemble.ts** | Assembles full `RugSignals` from holders, transfers, and optional liquidity/contract data; computes `whale_cluster_dominance`. |
| **cache.ts** | In-memory cache for API responses. |

### Composite score (signal-engine)

Weights: **holder 35%**, **insider 25%**, **contract 15%**, **market structure 25%**.  
**Categories:** 0–30 Low · 30–60 Moderate · 60–80 High · 80–100 Extreme.  
Hard overrides can force high risk (e.g. liquidity &lt; $10k, holder count &lt; 100 with dev sells, insider control &gt; 40%).

### Metrics produced

- **True holder concentration** — top 10 non-exchange, non-LP, non-burn / circulating supply  
- **Whale dominance** — largest single holder / circulating supply  
- **Whale cluster dominance** — sum(wallets that received from deployer in first 100 blocks) / circulating  
- **Insider holdings / sold / sell pressure** — insiders = first 500 blocks from deployer  
- **LP lock ratio**, **market cap / liquidity**, **LP unlock risk**  
- **Contract privileges** (mint, tax, blacklist, pause)  
- **Bundle distribution** — &gt;20 wallets from deployer in same block range  

### Build and use

```bash
cd signal-engine
npm install
npm run build
```

The dashboard calls `node signal-engine/dist/cli.js` with a JSON payload (top10 %, dev sell %, LP %, liquidity, deployer, etc.) and displays the composite score and warnings in the **Advanced risk** expander. Warnings include: Whale Controlled Supply, Insider Dumping, Insider Control, Liquidity Rug Risk, LP Unlock Risk, Privileged Contract, Bundle Distribution, Honeypot / Sell Restriction, High Manipulation Risk.

## Data sources

| Source | Purpose | Key required |
|--------|---------|--------------|
| Dune Analytics | Token list, per-token top-10 %, metadata, dev_sell_pct, lp_locked_pct, large_transfer | `DUNE_API_KEY`, query IDs in `.env` |
| Etherscan | Contract creator (deployer), creation tx, contract detection for holder exclusion | `ETHERSCAN_API_KEY` |
| Goldrush (Covalent) | Token holders for wallet-classified concentration (excludes burn/LP/CEX) | `GOLDRUSH_API_KEY` |
| DexScreener | DEX pairs, liquidity USD, 24h volume | No |
| Uniswap V2 subgraph | Pair reserves (liquidity USD) | `UNISWAP_V2_SUBGRAPH_URL` optional |
| CoinGecko | Market cap, 24h volume (CEX + DEX) | No (rate limited) |

## Extending the MVP

- **Real Dune queries**: Add query IDs for recent ERC20 deployments, holder distribution, large transfers, and LP lock status; map their columns to the fields expected by `utils.py`.
- **Solana**: Use Solana RPC + token programs (mint/freeze authority, holder concentration, large transfers). Structure the pipeline similarly (fetch → score → display) and add a chain selector in the UI.
- **Single-token lookup**: Use the sidebar “Enter token contract address” to call a Dune (or other) API by address and show one-token analysis.

## License

Use and modify as needed for the SafeChain initiative.
