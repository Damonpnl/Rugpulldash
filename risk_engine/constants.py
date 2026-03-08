"""
Risk model constants: thresholds and weights for the dashboard (Python) scorer.
Tunable here; signal-engine (TypeScript) has its own weights.
"""

# Holder concentration: high concentration = fewer wallets control supply = higher rug risk.
HOLDER_CONCENTRATION_HIGH = 50  # Top 10 hold > 50% → high risk
HOLDER_CONCENTRATION_MED = 40   # Top 10 hold > 40% → medium risk

# Developer sell: large post-launch sells by creator/insiders indicate dump risk.
DEV_SELL_PCT_HIGH = 10  # Dev sold > 10% supply → high
DEV_SELL_PCT_MED = 5    # Dev sold > 5% → medium

# LP lock: locked liquidity reduces ability to pull liquidity (rug). Unlocked = high risk.
LP_LOCKED_PCT_SAFE = 80  # LP locked > 80% → lower risk
LP_LOCKED_PCT_LOW = 50   # LP locked < 50% → high risk

# Composite score weights (sum = 1.0). Holder and dev sell are primary signals.
WEIGHT_HOLDER_CONC = 0.25
WEIGHT_DEV_SELL = 0.25
WEIGHT_LP = 0.20
WEIGHT_MINT_AUTH = 0.15
WEIGHT_FREEZE_AUTH = 0.10
WEIGHT_LARGE_TRANSFER = 0.05

# Tier thresholds (dashboard): low < 35, medium 35–64, high ≥ 65.
RISK_TIER_HIGH_THRESHOLD = 65
RISK_TIER_MED_THRESHOLD = 35
