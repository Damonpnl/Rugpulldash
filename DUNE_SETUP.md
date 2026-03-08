# How to Get Live Data with Dune

To use live token data in the Rug Pull Signal Dashboard you need a **Dune query** that returns rows with the columns the app expects, and its **Query ID** in your `.env`.

---

## Option A: Create the query via script (recommended if you have Dune Analyst plan)

If your Dune account has an **Analyst plan or higher**, you can create the query and get the ID in one step:

```bash
cd d:\Coding_projects\Rugpulldetector
.\.venv\Scripts\Activate.ps1
python scripts/create_dune_query.py
```

The script uses your `DUNE_API_KEY` from `.env`, creates the "Rug Pull Dashboard - Recent tokens" query via the Dune API, and prints the **query ID**. Add that to `.env` as `DUNE_QUERY_RECENT_TOKENS=<id>` and restart the Streamlit app.

---

## Option B: Dune MCP (when the server is healthy)

If you use the **Dune MCP** in Cursor and it is connected (no error in Cursor Settings → MCP), you can ask the AI to "create the Dune query for the Rug Pull dashboard" and it can call `createDuneQuery`, then `executeQueryById` and `getExecutionResults` to create the query and give you the ID. Right now the Dune MCP in this project shows as errored (`mcps/user-dune/STATUS.md`), so ensure the server is configured with your API key and is running before relying on it.

---

## Option C: Create the query manually on Dune

### Step 1: Create a Dune account and get your API key

1. Go to [dune.com](https://dune.com) and sign up / log in.
2. Click your profile (top right) → **Settings** → **API Keys**.
3. Create an API key and add it to your `.env`:
   ```env
   DUNE_API_KEY=your_key_here
   ```

---

### Step 2: Create a query that returns the required columns

The dashboard expects each row to have **these columns** (names and types matter):

| Column | Type | Description |
|--------|------|-------------|
| `token_address` | string | Contract address (0x...) |
| `name` | string | Token name |
| `symbol` | string | Token symbol |
| `launch_date` | string | Date (YYYY-MM-DD) |
| `top10_holder_pct` | number | % of supply held by top 10 wallets (0–100) |
| `dev_sell_pct` | number | % of supply sold by dev/creator (0–100) |
| `lp_locked_pct` | number | % of liquidity locked (0–100) |
| `mint_authority_renounced` | boolean | true = renounced (safer) |
| `freeze_authority_disabled` | boolean | true = disabled (safer) |
| `large_transfer_detected` | boolean | true = large transfer from creator detected |

You can start with the **example query** in `dune_queries/recent_tokens_example.sql` (see below). It uses Dune’s Ethereum data and returns the right column names; you can replace placeholder metrics with real logic later.

### Step 2: Create the query on Dune

1. In Dune, go to **Explore** → **New query**.
2. Pick **Ethereum** as the dataset.
3. Paste the contents of `dune_queries/recent_tokens_example.sql` (or your own SQL that returns the same columns).
4. Click **Run** and confirm you get a result table.
5. **Save** the query (e.g. name: “Rug Pull Dashboard – recent tokens”).
6. Open the saved query and copy its **Query ID** from the URL:
   - URL looks like: `https://dune.com/queries/1234567/12345`
   - The **Query ID** is the first number: **1234567**.

---

### Step 3: Set the Query ID in `.env`

Add (or edit) in your `.env`:

```env
DUNE_QUERY_RECENT_TOKENS=1234567
```

Use your actual query ID instead of `1234567`.

---

### Step 4 (or after Option A): Use live data in the dashboard

1. Restart the Streamlit app (or refresh the page).
2. In the sidebar, leave **“Use demo/mock data”** **unchecked** (with `DUNE_API_KEY` set it should default to unchecked).
3. The table should fill with results from your Dune query.

If you see “No token data available”, check:

- `DUNE_API_KEY` is set in `.env`.
- `DUNE_QUERY_RECENT_TOKENS` is set to the correct query ID.
- The Dune query runs successfully and returns at least one row with the column names above.

---

## Improving the query (real metrics)

The example query uses **placeholder** values for risk metrics (e.g. 0 or 50 for percentages). To get real rug-pull signals you’ll need to:

- **top10_holder_pct**: Compute from balance data (e.g. sum of top 10 balances / total supply). Dune has balance tables and spells; you may need to join `tokens.transfers` or use community spells for “top holders by token”.
- **dev_sell_pct**: Identify creator/dev wallets (e.g. first minter or a known address) and sum their outbound transfers vs. total supply.
- **lp_locked_pct**: Use liquidity pool data and lock contracts (e.g. Uniswap pair + locker contracts); depends on which chain and DEX you use.
- **mint_authority_renounced / freeze_authority_disabled**: Usually require reading contract state or a spell that exposes these (more common on Solana; on Ethereum this is token-implementation dependent).
- **large_transfer_detected**: Flag tokens where a large % of supply was moved in one or few transfers (from `tokens.transfers` grouped by token and block/time).

You can copy existing Dune “token overview” or “holder concentration” queries and adapt them to output one row per token with these columns, then use that query ID as `DUNE_QUERY_RECENT_TOKENS`.

---

## v2: Real top-10 holder % for selected token

The dashboard can show **real on-chain** top-10 holder concentration when you select a token from the "Recent tokens" dropdown. This uses a **separate Dune query** that takes a single parameter (`contract_address`) and returns one row with `top10_holder_pct`.

### Create the top-10 holder query on Dune

1. In Dune, go to **Explore** → **New query**.
2. Paste the contents of **`dune_queries/top10_holder_pct.sql`**.
3. Add a **parameter**: name `contract_address`, type **Text** (Dune treats `0x...` as varbinary in the SQL).
4. Run with a sample token address; confirm one row with `top10_holder_pct`.
5. **Save** the query and copy the **Query ID** from the URL. Add to `.env`: `DUNE_QUERY_TOP10_HOLDER=1234567`.

When you select a token in the dashboard, the app calls this query with that token's contract address. On success you see **"Top 10 Holders: XX.X%"** and a bar chart (top 10 vs rest). On failure or rate limit, the app shows the demo value with a warning: *"Real holder data unavailable – using demo estimate."* Results are cached 30 minutes per token.
