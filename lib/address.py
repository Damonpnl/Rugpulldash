"""
Ethereum address validation and normalization.
"""


def normalize_eth_address(value: str | None) -> str | None:
    """
    Validate and normalize an Ethereum contract address (0x + 40 hex chars).
    Returns the stripped address if valid, else None.
    """
    if not value:
        return None
    addr = (value or "").strip()
    if not addr.startswith("0x"):
        return None
    hex_part = addr[2:]
    if len(hex_part) != 40:
        return None
    try:
        int(hex_part, 16)
    except ValueError:
        return None
    return addr


def validate_eth_address_for_ui(value: str | None) -> tuple[bool, str | None]:
    """
    Validate user input as Ethereum address for UI. Returns (is_valid, warning_message).
    warning_message is set when the input looks like a different format (e.g. 64-char hash/Solana).
    """
    if not value or not (value := value.strip()):
        return False, None
    if not value.startswith("0x"):
        return False, None
    hex_len = len(value) - 2
    if hex_len == 40:
        return True, None
    if hex_len == 64:
        return False, (
            "That looks like a 32-byte hash (e.g. Solana address or tx hash), not an Ethereum contract. "
            "Holder data is for **Ethereum ERC20** only — use a 42-character address (0x + 40 hex)."
        )
    if hex_len >= 42:
        return True, None
    return False, None
