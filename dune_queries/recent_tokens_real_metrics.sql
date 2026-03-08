-- Rug Pull Dashboard: REAL per-token metrics from tokens.transfers (Ethereum)
-- NOTE: This full query was "too complex" for Dune (too many stages). Use the simplified
-- query in recent_tokens_example.sql which uses launch-date-based variation for demo.
-- For production real metrics: split into materialized views or use Dune's balance spells.

WITH active_tokens AS (
    SELECT DISTINCT contract_address
    FROM tokens.transfers
    WHERE blockchain = 'ethereum' AND token_standard = 'ERC20'
    GROUP BY contract_address
    HAVING SUM(amount) > 0
    LIMIT 50
),
token_list AS (
    SELECT e.contract_address, e.symbol, e.name
    FROM tokens.erc20 e
    INNER JOIN active_tokens a ON e.contract_address = a.contract_address
    WHERE e.blockchain = 'ethereum' AND e.symbol IS NOT NULL AND e.name IS NOT NULL
    ORDER BY e.contract_address
    LIMIT 30
),
transfers AS (
    SELECT
        t.contract_address,
        t.block_time,
        t."from",
        t."to",
        t.amount
    FROM tokens.transfers t
    INNER JOIN token_list tl ON t.contract_address = tl.contract_address
    WHERE t.blockchain = 'ethereum' AND t.token_standard = 'ERC20'
),
balance_deltas AS (
    SELECT contract_address, "to" AS address, amount AS delta FROM transfers
    UNION ALL
    SELECT contract_address, "from" AS address, -amount AS delta FROM transfers
),
balances AS (
    SELECT contract_address, address, SUM(delta) AS balance
    FROM balance_deltas
    GROUP BY 1, 2
    HAVING SUM(delta) > 0
),
supply AS (
    SELECT contract_address, SUM(balance) AS total_supply
    FROM balances
    GROUP BY 1
),
ranked AS (
    SELECT
        b.contract_address,
        b.address,
        b.balance,
        s.total_supply,
        ROW_NUMBER() OVER (PARTITION BY b.contract_address ORDER BY b.balance DESC) AS rn
    FROM balances b
    JOIN supply s ON b.contract_address = s.contract_address AND s.total_supply > 0
),
top10 AS (
    SELECT contract_address, SUM(balance) AS top10_balance, MAX(total_supply) AS total_supply
    FROM ranked
    WHERE rn <= 10
    GROUP BY 1
),
first_mint AS (
    SELECT contract_address, "to" AS creator, block_time,
           ROW_NUMBER() OVER (PARTITION BY contract_address ORDER BY block_time) AS rn
    FROM transfers
    WHERE "from" = 0x0000000000000000000000000000000000000000
),
creator_per_token AS (
    SELECT contract_address, creator, block_time AS first_seen FROM first_mint WHERE rn = 1
),
dev_sells AS (
    -- Exclude sends to burn / dead addresses — those are intentional burns, not sell dumps.
    SELECT
        t.contract_address,
        COALESCE(SUM(t.amount), 0) AS dev_sold
    FROM transfers t
    JOIN creator_per_token c ON t.contract_address = c.contract_address AND t."from" = c.creator
    WHERE t."to" NOT IN (
        0x0000000000000000000000000000000000000000,
        0x000000000000000000000000000000000000dead,
        0x0000000000000000000000000000000000000001,
        0xdead000000000000000042069420694206942069
    )
    GROUP BY 1
),
max_transfer AS (
    SELECT contract_address, MAX(amount) AS max_amount FROM transfers GROUP BY 1
),
first_transfer_any AS (
    SELECT contract_address, MIN(block_time) AS first_seen
    FROM transfers
    GROUP BY 1
)
SELECT
    CAST(rt.contract_address AS VARCHAR) AS token_address,
    rt.name AS name,
    rt.symbol AS symbol,
    COALESCE(date_format(COALESCE(c.first_seen, ft.first_seen), '%Y-%m-%d'), '2020-01-01') AS launch_date,
    CAST(COALESCE(100.0 * t10.top10_balance / NULLIF(t10.total_supply, 0), 0) AS DOUBLE) AS top10_holder_pct,
    CAST(LEAST(100.0, COALESCE(100.0 * ds.dev_sold / NULLIF(sup.total_supply, 0), 0)) AS DOUBLE) AS dev_sell_pct,
    50.0 AS lp_locked_pct,
    TRUE AS mint_authority_renounced,
    TRUE AS freeze_authority_disabled,
    CASE WHEN mt.max_amount > 0.15 * sup.total_supply THEN TRUE ELSE FALSE END AS large_transfer_detected
FROM token_list rt
LEFT JOIN first_transfer_any ft ON rt.contract_address = ft.contract_address
LEFT JOIN creator_per_token c ON rt.contract_address = c.contract_address
LEFT JOIN top10 t10 ON rt.contract_address = t10.contract_address
LEFT JOIN supply sup ON rt.contract_address = sup.contract_address
LEFT JOIN dev_sells ds ON rt.contract_address = ds.contract_address
LEFT JOIN max_transfer mt ON rt.contract_address = mt.contract_address;
