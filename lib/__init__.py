"""
Shared utilities: HTTP client, address validation, and data parsing.
"""

from lib.api_client import get_json, get_json_post
from lib.parse import safe_float, safe_int, coerce_numeric_series
from lib.address import normalize_eth_address, validate_eth_address_for_ui

__all__ = [
    "get_json",
    "get_json_post",
    "safe_float",
    "safe_int",
    "coerce_numeric_series",
    "normalize_eth_address",
    "validate_eth_address_for_ui",
]
