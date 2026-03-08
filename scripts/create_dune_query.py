#!/usr/bin/env python3
"""
Create the "Recent tokens" Dune query via API and print the query ID for .env.
Requires: DUNE_API_KEY in .env, and a Dune account with Analyst plan or higher
(create-query API is paid). Loads SQL from dune_queries/recent_tokens_example.sql.
"""
import os
import sys
from pathlib import Path

# Load .env
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

def main():
    api_key = os.environ.get("DUNE_API_KEY")
    if not api_key:
        print("Error: DUNE_API_KEY not set. Add it to .env and run again.", file=sys.stderr)
        sys.exit(1)

    sql_path = Path(__file__).resolve().parent.parent / "dune_queries" / "recent_tokens_example.sql"
    if not sql_path.exists():
        print(f"Error: SQL file not found: {sql_path}", file=sys.stderr)
        sys.exit(1)

    query_sql = sql_path.read_text(encoding="utf-8")
    # Strip leading comment lines so we send only executable SQL
    lines = query_sql.strip().splitlines()
    while lines and lines[0].strip().startswith("--"):
        lines.pop(0)
    query_sql = "\n".join(lines).strip()

    import requests
    resp = requests.post(
        "https://api.dune.com/api/v1/query",
        headers={
            "X-DUNE-API-KEY": api_key,
            "Content-Type": "application/json",
        },
        json={
            "name": "Rug Pull Dashboard - Recent tokens",
            "description": "Recent Ethereum ERC20 tokens with placeholder risk metrics for Rug Pull Signal Dashboard.",
            "query_sql": query_sql,
            "is_private": False,
        },
        timeout=30,
    )

    if not resp.ok:
        msg = resp.text or resp.reason
        print(f"Error: Dune API returned {resp.status_code}: {msg}", file=sys.stderr)
        if resp.status_code == 403:
            print("Create-query may require an Analyst (or higher) plan.", file=sys.stderr)
        sys.exit(1)

    data = resp.json()
    query_id = data.get("query_id")  # CreateQueryResponse returns query_id (integer)
    if not query_id:
        print("Error: API response did not include query_id.", file=sys.stderr)
        print(data, file=sys.stderr)
        sys.exit(1)

    print(f"Query created successfully. Query ID: {query_id}")
    print()
    print("Add this to your .env file:")
    print(f"  DUNE_QUERY_RECENT_TOKENS={query_id}")
    print()
    print("Then restart the Streamlit app and uncheck 'Use demo/mock data' to use live data.")


if __name__ == "__main__":
    main()
