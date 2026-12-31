"""Read-time Gold features and signals. No contact details, account numbers or free text."""

from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.modules.customers.rule_registry import DEFAULT_PARAMETERS
from app.modules.customers.signal_catalog import (
    CARD_CLASSIC, CARD_PLATINUM, CARE, CASA_LOW, INSURANCE_GAP, MATURITY,
    PREMIUM, RECON_MISMATCH, SIGNALS, UTILIZATION,
)


def _ref(kind: str, value: Any) -> Optional[str]:
    if value is None:
        return None
    token = hashlib.sha256(f"{kind}:{value}".encode()).hexdigest()[:24]
    return f"{kind}:{token}"


def _features(profile: Dict[str, Any]) -> Dict[str, Any]:
    return (profile.get("features") or {}).get("values") or profile


def rule_param(profile: Dict[str, Any], key: str, default: Any) -> Any:
    return (profile.get("rule_release") or {}).get("parameters", {}).get(key, default)


def _threshold(profile: dict, kind: str):
    key = SIGNALS[kind].parameter
    return rule_param(profile, key, DEFAULT_PARAMETERS[key]) if key else None


def _maturing(profile: Dict[str, Any]) -> bool:
    days = _features(profile).get(SIGNALS[MATURITY].feature)
    return days is not None and 0 <= int(days) <= _threshold(profile, MATURITY)


def _high_utilization(profile: Dict[str, Any]) -> bool:
    ratio = _features(profile).get(SIGNALS[UTILIZATION].feature)
    return ratio is not None and float(ratio) >= _threshold(profile, UTILIZATION)


def is_maturing(profile: Dict[str, Any]) -> bool:
    if "decision_signals" in profile:
        return any(s["kind"] == MATURITY for s in profile["decision_signals"])
    return _maturing(profile)


def is_high_utilization(profile: Dict[str, Any]) -> bool:
    if "decision_signals" in profile:
        return any(s["kind"] == UTILIZATION for s in profile["decision_signals"])
    return _high_utilization(profile)


def has_signal(profile: Dict[str, Any], kind: str) -> bool:
    return any(s.get("kind") == kind for s in (profile.get("decision_signals") or []))


def build_features(profile: Dict[str, Any], as_of: datetime) -> Dict[str, Any]:
    """Project only the measured inputs. The UI's zero default for missing utilization is not a measurement."""
    ratio = profile.get("max_card_utilization")
    if "utilization_card_id" in profile and profile["utilization_card_id"] is None:
        ratio = None
    assets = float(profile.get("total_assets") or 0)
    casa = float(profile.get("casa_balance") or 0)
    casa_ratio = round(casa / assets, 4) if assets > 0 else None
    return {
        "version": "v2",
        "as_of": as_of.isoformat(),
        "provider": "POSTGRESQL",
        "values": {
            "days_to_next_maturity": profile.get("days_to_next_maturity"),
            "max_card_utilization": float(ratio) if ratio is not None else None,
            "open_incident_count": profile.get("open_incident_count"),
            "has_retained_card": profile.get("has_retained_card"),
            "sales_block_kind": profile.get("sales_block_kind"),
            "total_assets": assets,
            "casa_ratio": casa_ratio,
            "has_credit_card": int(bool(profile.get("has_credit_card"))),
            "recon_status": profile.get("recon_status") or "OK",
            "insurance_known": bool(profile.get("insurance_known") is True),
            "insurance_million": float(profile["insurance_million"]) if profile.get("insurance_known") is True and profile.get("insurance_million") is not None else None,
        },
        "entity_refs": {
            "deposit": _ref("deposit", profile.get("maturity_account_id")),
            "card": _ref("card", profile.get("utilization_card_id")),
            "ticket": _ref("ticket", profile.get("open_ticket_id")),
        },
    }


def detect_signals(profile: Dict[str, Any], *, has_card: Optional[bool] = None) -> List[Dict[str, Any]]:
    """Detect structured signals from features and governed rule thresholds."""
    features = profile["features"]
    vals = features["values"]
    result: List[Dict[str, Any]] = []
    release_id = (profile.get("rule_release") or {}).get("release_id")

    def emit(kind: str, entity: str | None = None) -> None:
        feature = SIGNALS[kind].feature
        result.append({
            "version": "v2",
            "kind": kind,
            "entity_ref": features["entity_refs"].get(entity) if entity else None,
            "detected_at": features["as_of"],
            "evidence_ref": feature,
            "observed_value": vals.get(feature),
            "threshold_value": 0 if kind == INSURANCE_GAP else _threshold(profile, kind),
            "release_id": release_id,
        })

    block = vals.get("sales_block_kind")
    if block in CARE:
        emit(CARE[block], "ticket")
    if _maturing(profile):
        emit(MATURITY, "deposit")
    if _high_utilization(profile):
        emit(UTILIZATION, "card")

    card_owned = bool(has_card) if has_card is not None else bool(vals.get("has_credit_card"))
    premium = profile.get("segment") in PREMIUM
    assets = float(vals.get("total_assets") or 0)
    if not card_owned and premium and assets >= _threshold(profile, CARD_PLATINUM):
        emit(CARD_PLATINUM)
    if not card_owned and assets >= _threshold(profile, CARD_CLASSIC):
        emit(CARD_CLASSIC)
    if vals.get("casa_ratio") is not None and assets > 0 and float(vals["casa_ratio"]) < _threshold(profile, CASA_LOW):
        emit(CASA_LOW)
    if vals.get("insurance_known") is True and vals.get("insurance_million") == 0 and premium:
        emit(INSURANCE_GAP)
    if vals.get("recon_status") and vals["recon_status"] != "OK":
        emit(RECON_MISMATCH)
    return result
