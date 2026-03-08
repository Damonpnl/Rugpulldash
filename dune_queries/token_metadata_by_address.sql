-- Rug Pull Dashboard: Token metadata (name, symbol, launch_date) for one address.
-- Parameter: contract_address (text, e.g. 0x...)
-- Returns: one row with name, symbol, launch_date.
-- Used for custom address lookup so the selected token section shows same-style details as the table.

SELECT
  e.name AS name,
  e.symbol AS symbol,
  COALESCE(date_format(MIN(t.block_time), '%Y-%m-%d'), NULL) AS launch_date
FROM tokens.erc20 e
LEFT JOIN tokens.transfers t
  ON e.contract_address = t.contract_address AND t.blockchain = 'ethereum'
WHERE e.blockchain = 'ethereum'
  AND e.contract_address = {{contract_address}}
GROUP BY e.contract_address, e.name, e.symbol;
