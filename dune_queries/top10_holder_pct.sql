-- Rug Pull Dashboard: Real on-chain top 10 holder % for a single token.
-- Parameter: contract_address (text, e.g. 0x...)
-- Returns: one row with top10_holder_pct (double).
-- Uses tokens.transfers (balance = sum(in) - sum(out) per holder).

WITH transfers AS (
    SELECT contract_address, "from", "to", amount
    FROM tokens.transfers
    WHERE blockchain = 'ethereum'
      AND contract_address = {{contract_address}}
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
total_supply AS (
    SELECT SUM(balance) AS total FROM balances
),
ranked AS (
    SELECT holder, balance,
           balance * 100.0 / (SELECT total FROM total_supply) AS pct_of_supply,
           ROW_NUMBER() OVER (ORDER BY balance DESC) AS rank
    FROM balances
)
SELECT COALESCE(SUM(pct_of_supply), 0) AS top10_holder_pct
FROM ranked
WHERE rank <= 10;
