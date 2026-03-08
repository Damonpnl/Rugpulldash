# Risk Model

This document describes how the Rug Pull Signal Dashboard computes token risk. The system uses two complementary scorers: the **dashboard (Python) risk engine** for the main table and detail panel, and the optional **signal-engine (TypeScript)** for an advanced composite score when a token is selected.

---

## Rug Pull Indicators

The dashboard risk engine evaluates six factors that are commonly associated with rug pulls and exit scams:

| Indicator | Weight | Description |
|-----------|--------|-------------|
| **Holder concentration** | 25% | Share of supply held by the top 10 wallets. High concentration means fewer parties can dump or coordinate. |
| **Developer sell** | 25% | Percentage of supply sold or transferred by creator/insider wallets after launch. Large sells indicate dump risk. |
| **Liquidity lock** | 20% | Share of LP tokens that are locked or otherwise not withdrawable. Low or unlocked LP allows the team to remove liquidity. |
| **Mint authority** | 15% | Whether the contract can mint new tokens (dilution risk). Often N/A for standard ERC20; defaults to safe when unknown. |
| **Freeze authority** | 10% | Whether the owner can freeze wallets. Often N/A for ERC20; defaults to safe when unknown. |
| **Large transfer** | 5% | Detection of sudden large transfers from creator/insider wallets in a time window (dump or wash-trading signal). |

Each factor is converted to a **sub-score from 0 to 100** (higher = higher risk). The composite score is the weighted sum of these sub-scores, clamped to 0–100. Missing data uses **safe defaults** (e.g. no penalty for missing dev-sell or LP-lock data) so established tokens are not over-penalised.

---

## Holder Concentration Model

Holder concentration measures how much of the token supply is controlled by a small set of wallets.

### Raw vs adjusted concentration

- **Raw top-10 %** — Sum of balances of the top 10 holder addresses as a percentage of total supply. Simple but can be misleading: it includes burn addresses, LP contracts, and CEX hot wallets, which are not “real” holders in the same sense as users or insiders.

- **True (adjusted) concentration** — Used when wallet-classified holder data is available (e.g. from Goldrush + Etherscan). We exclude:
  - **Burn / dead addresses** (e.g. `0x...dead`) so burned supply does not inflate concentration.
  - **Liquidity pool contracts** (from DexScreener pair data) so LP tokens are not counted as a single whale.
  - **Known CEX deposit/hot wallets** so exchange custodial balances do not appear as one large holder.
  - **DEX infrastructure** (routers, factories) and **detected protocol contracts** (e.g. staking/treasury) so protocol-owned supply is not treated as insider concentration.

**Circulating supply** for the adjusted metric is total supply minus burned balance. True holder concentration = (top 10 *real* holder balances) / circulating supply, as a percentage.

### Scoring thresholds (dashboard)

| Top 10 real holders | Sub-score | Tier |
|---------------------|-----------|------|
| ≥ 50% | 90 | High concentration |
| ≥ 40% | 60 | Medium concentration |
| ≥ 25% | 30 | Moderate concentration |
| &lt; 25% | 10 | Low concentration |

### Whale dominance

When we have wallet-classified data, we also compute **whale dominance**: the single largest *real* holder as a percentage of circulating supply. If whale dominance ≥ 20%, we add +20 to the holder sub-score (capped at 100). This reflects the extra risk of one wallet being able to move the market or dump unilaterally.

---

## Liquidity Lock Analysis

Liquidity lock reduces the ability of the team to withdraw LP and “rug” the pool.

### LP lock percentage (Dune)

When the data source provides **LP locked %** (e.g. from a Dune query), we score it directly:

| LP locked | Sub-score | Interpretation |
|-----------|-----------|----------------|
| ≥ 80% | 5 | Largely locked — lower risk |
| ≥ 50% | 50 | Moderate lock |
| &gt; 0% | 80 | Low or partially unlocked |
| 0% or no lock | 95 | Liquidity removal or no lock detected |

Higher locked share = lower risk, so we *invert* for the risk sub-score: more locked → lower score.

### Liquidity USD proxy (when LP lock is unknown)

For **custom address lookups** where LP lock % is not available, we use **on-chain liquidity (USD)** from DexScreener or the Uniswap V2 subgraph as a proxy:

| Liquidity (USD) | Sub-score |
|-----------------|-----------|
| ≥ $10 M | 5 |
| ≥ $1 M | 20 |
| ≥ $100 K | 45 |
| ≥ $10 K | 70 |
| &lt; $10 K | 90 |

We optionally adjust by **market-cap-to-liquidity ratio**: if liquidity is a large share of market cap (e.g. ≥ 10%), we reduce the sub-score slightly; if liquidity is very thin relative to market cap (ratio &lt; 1%) and market cap &lt; $1 B, we increase the sub-score. Large-cap CEX-heavy tokens are not penalised for high ratio when liquidity is above a floor.

---

## Developer Wallet Behavior

Developer and insider behavior is captured by **dev sell %** and **deployer holding %**.

### Dev sell percentage

- **Source:** Dune (or similar) per-token query. In the included Dune SQL, **dev_sell_pct** is defined as:  
  **(creator outflows to non-burn addresses) ÷ (current circulating supply)** × 100, capped at 100.  
  So when the creator has sent most of the supply to LP, CEX, or other addresses, this ratio often reaches **100%** — meaning “creator has moved out an amount ≥ current circulating supply,” not necessarily that they sold on the market. The dashboard shows a short note when the value is 100% so users can interpret it correctly.
- **Scoring:**

| Dev sell % | Sub-score |
|------------|-----------|
| ≥ 10% | 95 (large dev sell) |
| ≥ 5% | 65 (moderate) |
| &gt; 0% | 35 (small) |
| 0% | 5 (no significant dev sell) |

### Deployer still holding

When we have **wallet-classified holder data**, we check whether the **contract deployer** (from Etherscan) appears among the top real holders and compute **deployer holding %** (deployer balance / circulating supply).

- If **deployer holding %** is available and &gt; 5%, we add +20 to the dev-sell sub-score (capped at 100) and append a message that the deployer still holds that share — an insider risk even if Dune reports no sell.
- If we have no Dune dev-sell data but deployer holding % &gt; 10%, we still assign a dev sub-score (60 if &gt; 20%, else 35) so that “deployer still holds a large stake” is reflected.
- If holder analysis was run and the deployer is *not* in the top holders but Dune reports high dev sell (e.g. ≥ 50%), we cap the dev sub-score at 30 and note that this may be protocol distribution (e.g. staking rewards) rather than a rug dump.

---

## Risk Score Methodology

### Composite score (dashboard)

1. **Inputs** — Normalised token metrics: `top10_holder_pct`, `dev_sell_pct`, `lp_locked_pct`, optional `liquidity_usd`, `market_cap_usd`, `whale_dominance`, `deployer_holding_pct`, mint/freeze/large-transfer flags.
2. **Sub-scores** — Each factor is scored 0–100 by the corresponding indicator (holder, dev sell, LP/liquidity, mint, freeze, large transfer).
3. **Weighted sum** —  
   `score = 0.25×holder + 0.25×dev_sell + 0.20×lp + 0.15×mint + 0.10×freeze + 0.05×large_transfer`  
   rounded to an integer and clamped to [0, 100].
4. **Tiers** —  
   - **Low:** score &lt; 35  
   - **Medium:** 35 ≤ score &lt; 65  
   - **High:** score ≥ 65  

5. **Output** — A **RiskReport** with `risk_score`, `risk_tier`, `individual_risk_factors` (name, score, message per factor), `key_flags`, and a plain-language `explanation`.

### Advanced composite (signal-engine, optional)

The TypeScript **signal-engine** uses a different weighting and additional signals when a token is selected:

- **Weights:** Holder 35%, Insider 25%, Contract 15%, Market structure 25%.
- **Insider:** Insider cluster (wallets linked to deployer in early blocks), sell pressure, and control %; high-risk flags for dump or &gt; 30% insider control.
- **Contract:** Mint, tax, blacklist, pause capabilities.
- **Market structure:** Liquidity risk, market-cap-to-liquidity ratio, volume, holder count, optional collapse/drawdown.
- **Hard overrides:** Force high risk when e.g. liquidity &lt; $10k, ratio &gt; 100, holder count &lt; 100 with dev sells, or insider control &gt; 40%.
- **Categories:** Low (0–30), Moderate (30–60), High (60–80), Extreme (80–100).

See `signal-engine/README.md` and `signal-engine/src/rugScoreEngine.ts` for details.

### Data availability and safe defaults

- **Token table:** Scores use Dune (and mock) fields: `top10_holder_pct`, `dev_sell_pct`, `lp_locked_pct`, mint/freeze/large-transfer. Missing columns or failed lookups are handled inside the calculator (e.g. default 0 for mint/freeze when N/A).
- **Custom address lookup:** We may have only holder data (Goldrush) and liquidity (DexScreener/Uniswap). When LP lock % or dev sell % is missing, we use the liquidity-USD proxy for LP risk and do not penalise dev sell beyond deployer-holding when available. The explanation text states which metrics were unavailable.

This keeps the model **explainable** and **conservative**: missing data does not automatically imply high risk.
