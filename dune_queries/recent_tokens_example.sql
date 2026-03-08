-- Rug Pull Dashboard: example query for "Recent tokens" (Ethereum)
-- Paste this into a new Dune query, run it, save, then set DUNE_QUERY_RECENT_TOKENS to the query ID.
--
-- Required output columns:
--   token_address, name, symbol, launch_date,
--   top10_holder_pct, dev_sell_pct, lp_locked_pct,
--   mint_authority_renounced, freeze_authority_disabled, large_transfer_detected

WITH recent_tokens AS (
    SELECT
        contract_address,
        symbol,
        name
    FROM tokens.erc20
    WHERE blockchain = 'ethereum'
      AND symbol IS NOT NULL
      AND name IS NOT NULL
    ORDER BY contract_address
    LIMIT 50
),
first_transfer AS (
    SELECT
        contract_address,
        MIN(block_time) AS first_seen
    FROM tokens.transfers
    WHERE blockchain = 'ethereum'
    GROUP BY 1
)
SELECT
    CAST(rt.contract_address AS VARCHAR) AS token_address,
    rt.name AS name,
    rt.symbol AS symbol,
    COALESCE(date_format(ft.first_seen, '%Y-%m-%d'), '2020-01-01') AS launch_date,
    -- Varied placeholder metrics (based on launch date so each token differs; replace with real logic for production)
    CAST(25.0 + mod(COALESCE(day_of_month(ft.first_seen), 1), 50) AS DOUBLE) AS top10_holder_pct,
    CAST(mod(COALESCE(day_of_month(ft.first_seen), 1), 18) AS DOUBLE) AS dev_sell_pct,
    CAST(40.0 + mod(COALESCE(month(ft.first_seen), 1), 55) AS DOUBLE) AS lp_locked_pct,
    TRUE AS mint_authority_renounced,
    TRUE AS freeze_authority_disabled,
    mod(COALESCE(day_of_month(ft.first_seen), 1), 5) = 0 AS large_transfer_detected
FROM recent_tokens rt
LEFT JOIN first_transfer ft ON rt.contract_address = ft.contract_address;
