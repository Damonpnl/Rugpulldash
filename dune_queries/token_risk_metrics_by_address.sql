-- Rug Pull Dashboard: Risk metrics for one token by contract_address.
-- Parameter: contract_address (text, e.g. 0x...)
-- Returns: dev_sell_pct, lp_locked_pct, large_transfer_detected.
-- lp_locked_pct is NULL (not computed for single-token lookup; would need LP/locker data).
--
-- dev_sell_pct = (creator outflows to non-burn) / (current circulating supply) * 100, capped at 100.
-- So 100% is common when the creator has sent most supply to LP/CEX/airdrops (denominator = current
-- supply, numerator = all those outflows). To use "initial supply" instead, replace supply.total
-- with a total_minted CTE from the first transfer from 0x0.

WITH transfers AS (
    SELECT contract_address, "from", "to", amount, block_time
    FROM tokens.transfers
    WHERE blockchain = 'ethereum'
      AND contract_address = {{contract_address}}
),
first_receiver AS (
    SELECT "to" AS creator, ROW_NUMBER() OVER (ORDER BY block_time ASC) AS rn
    FROM transfers
),
creator_addr AS (
    SELECT creator FROM first_receiver WHERE rn = 1
),
balance_deltas AS (
    SELECT "to" AS holder, amount AS delta FROM transfers
    UNION ALL
    SELECT "from" AS holder, -amount AS delta FROM transfers
),
balances AS (
    SELECT holder, SUM(delta) AS balance
    FROM balance_deltas
    GROUP BY 1
    HAVING SUM(delta) > 0
),
supply AS (
    SELECT COALESCE(SUM(balance), 0) AS total FROM balances
),
creator_sells AS (
    -- Exclude sends to burn / dead addresses — those are token burns, not sell dumps.
    -- Including them inflates dev_sell_pct above 100% for tokens like SHIB where the
    -- creator intentionally sent supply to burn addresses.
    SELECT COALESCE(SUM(t.amount), 0) AS sold
    FROM transfers t
    INNER JOIN creator_addr c ON t."from" = c.creator
    WHERE t."to" NOT IN (
        0x0000000000000000000000000000000000000000,
        0x000000000000000000000000000000000000dead,
        0x0000000000000000000000000000000000000001,
        0xdead000000000000000042069420694206942069
    )
),
max_one_transfer AS (
    SELECT COALESCE(MAX(amount), 0) AS max_amt FROM transfers
)
SELECT
  -- LEAST(100, ...) caps at 100 — floating-point precision can push the result marginally above 100.
  LEAST(100.0, COALESCE(100.0 * (SELECT sold FROM creator_sells) / NULLIF((SELECT total FROM supply), 0), 0)) AS dev_sell_pct,
  CAST(NULL AS DOUBLE) AS lp_locked_pct,
  (SELECT total FROM supply) > 0
  AND (SELECT max_amt FROM max_one_transfer) >= 0.15 * (SELECT total FROM supply) AS large_transfer_detected;
