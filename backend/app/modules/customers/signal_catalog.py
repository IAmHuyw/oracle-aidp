"""Gold feature units and C360 signal routing. Empty product routes are deliberate."""
from typing import NamedTuple

FEATURE_UNITS = {
    "days_to_next_maturity": "days", "max_card_utilization": "ratio",
    "open_incident_count": "count", "has_retained_card": "flag",
    "sales_block_kind": "code", "total_assets": "VND", "casa_ratio": "ratio",
    "has_credit_card": "flag", "recon_status": "code", "insurance_known": "flag",
    "insurance_million": "million_VND",
}

PREMIUM = ("Priority", "Affluent")
MATURITY = "DEPOSIT_MATURITY_DUE"
UTILIZATION = "HIGH_CARD_UTILIZATION"
CARD_PLATINUM = "CARD_CROSS_SELL_PLATINUM"
CARD_CLASSIC = "CARD_CROSS_SELL_CLASSIC"
CASA_LOW = "CASA_RATIO_LOW"
INSURANCE_GAP = "INSURANCE_GAP"
RECON_MISMATCH = "RECON_MISMATCH"
CARE = {
    "incident": "INCIDENT_OPEN",
    "cooling": "COOLING_PERIOD",
    "card": "CARD_RETAINED",
    "followup": "FOLLOWUP_REQUIRED",
}


class Signal(NamedTuple):
    feature: str
    parameter: str | None = None
    product: str | None = None
    premium_product: str | None = None


SIGNALS = {
    **{kind: Signal("sales_block_kind") for kind in CARE.values()},
    MATURITY: Signal("days_to_next_maturity", "maturity_days", "VAB_TD_ONLINE", "VAB_TD_RENEWAL_VIP"),
    UTILIZATION: Signal("max_card_utilization", "utilization_threshold", "VAB_CREDIT_LIMIT_UP"),
    CARD_PLATINUM: Signal("total_assets", "platinum_min_assets", premium_product="VAB_VISA_PLATINUM"),
    CARD_CLASSIC: Signal("total_assets", "classic_min_assets", "VAB_VISA_CLASSIC"),
    CASA_LOW: Signal("casa_ratio", "casa_ratio_threshold"),
    INSURANCE_GAP: Signal("insurance_million", premium_product="VAB_BANCASSURANCE"),
    RECON_MISMATCH: Signal("recon_status"),
}


def product_for_signal(kind: str, segment: str) -> str | None:
    signal = SIGNALS.get(kind)
    if not signal:
        return None
    if segment in PREMIUM and signal.premium_product:
        return signal.premium_product
    return signal.product
