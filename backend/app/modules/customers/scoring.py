"""Per-candidate scoring and deterministic order-independent ranking (T09 / C04, F04).

Separates three distinct scoring concepts:
  1. rm_priority_score: work-queue prioritization points for the customer (NOT conversion probability).
  2. candidate_rank_score: per-candidate composite ranking score comparing eligible candidates cleanly.
  3. ml_propensity_score: external ML positive_response prediction bound strictly to ONE candidate.
"""

from __future__ import annotations

from typing import Any, Dict, List

from app.modules.customers.rule_registry import DEFAULT_PARAMETERS
from app.modules.customers.action_catalog import get_action
from app.modules.customers.features import is_high_utilization, is_maturing

# Deterministic tie-break priority when two eligible candidates tie on tier & composite rank score.
PRODUCT_TIE_ORDER: Dict[str, int] = {
    "VAB_TD_RENEWAL_VIP": 1,
    "VAB_TD_ONLINE": 2,
    "VAB_VISA_PLATINUM": 3,
    "VAB_CREDIT_LIMIT_UP": 4,
    "VAB_VISA_CLASSIC": 5,
    "VAB_BANCASSURANCE": 6,
    "VAB_CASA_GROWTH": 7,
    "VAB_LOAN_FLEX": 8,
    "VAB_LOAN_SECURED": 9,
}


def rm_priority_score(profile: Dict[str, Any]) -> int:
    """POC RM customer priority points (62..97), NOT a purchase probability."""
    score = 62
    score += {"Priority": 14, "Affluent": 9, "SME": 7}.get(profile.get("segment"), 0)
    score += {"AA": 8, "A": 5}.get(profile.get("credit_rating"), 0)
    if is_maturing(profile):
        score += 9
    assets = float(profile.get("total_assets") or 0)
    if assets >= 2_000_000_000:
        score += 5
    elif assets >= 500_000_000:
        score += 2
    if is_high_utilization(profile):
        score += 4
    return min(97, score)


def score_candidate(profile: Dict[str, Any], candidate: Dict[str, Any]) -> Dict[str, Any]:
    """Compute per-candidate score breakdown and composite rank score.

    Never mutates or transfers scores across candidates.
    """
    action_code = candidate["action_code"]
    product_code = candidate.get("product_code")
    signals = set(candidate.get("signal_kinds") or [])
    segment = str(profile.get("segment") or "Mass")
    assets = float(profile.get("total_assets") or 0)
    action_meta = get_action(action_code)

    # 1. Urgency (0..100)
    urgency = 30
    if "DEPOSIT_MATURITY_DUE" in signals:
        days = profile.get("days_to_next_maturity")
        urgency = 100 if days is not None and int(days) <= 7 else 92
    elif "HIGH_CARD_UTILIZATION" in signals:
        urgency = 80
    elif "DUE_CALLBACK" in signals:
        urgency = 78
    elif action_code == "FOLLOW_EXISTING_LEAD":
        urgency = 85

    # 2. Need fit / suitability (0..100)
    suitability = 60
    if product_code == "VAB_TD_RENEWAL_VIP" and "DEPOSIT_MATURITY_DUE" in signals:
        suitability = 96
    elif product_code == "VAB_TD_ONLINE" and "DEPOSIT_MATURITY_DUE" in signals:
        suitability = 90
    elif product_code == "VAB_VISA_PLATINUM" and segment in ("Priority", "Affluent"):
        suitability = 86
    elif product_code == "VAB_CREDIT_LIMIT_UP" and "HIGH_CARD_UTILIZATION" in signals:
        suitability = 84
    elif product_code == "VAB_VISA_CLASSIC":
        suitability = 72
    elif product_code == "VAB_BANCASSURANCE":
        suitability = 74
    elif "ML_PROPENSITY_SIGNAL" in signals:
        suitability = 70

    # 3. Customer & business value (0..100)
    value = 55
    if segment == "Priority":
        value = 92
    elif segment == "Affluent":
        value = 82
    elif segment == "SME":
        value = 76
    if assets >= 2_000_000_000:
        value = min(100, value + 6)
    elif assets >= 500_000_000:
        value = min(100, value + 3)

    # 4. External ML response score (optional, strictly per-candidate)
    ml_score = candidate.get("ml_propensity_score")
    has_ml = isinstance(ml_score, (int, float)) and not isinstance(ml_score, bool)
    response_component = float(ml_score) if has_ml else float(rm_priority_score(profile))

    # Composite rank score used for ordering eligible candidates within the same mandatory tier
    params = (profile.get("rule_release") or {}).get("parameters") or {}
    weights = params.get("rank_weights", DEFAULT_PARAMETERS["rank_weights"])
    components = (suitability, urgency, response_component, value)
    composite = round(sum(w * x for w, x in zip(weights, components, strict=True)) / 100, 2)

    # Display score: validated external ML score when present for THIS candidate; otherwise RM priority points
    if action_meta["requires_offer"]:
        if has_ml:
            display_score = max(0, min(100, round(float(ml_score))))
            score_source = "AIDP"
        else:
            display_score = rm_priority_score(profile)
            score_source = "RULES"
    else:
        display_score = None
        score_source = "NONE"

    # Effective tier: retention / open-lead for maturing deposit outranks standard cross-sell
    tier = int(candidate.get("tier", action_meta["tier"]))
    if action_code == "FOLLOW_EXISTING_LEAD" and "DEPOSIT_MATURITY_DUE" in signals:
        tier = 2
    elif action_code == "FOLLOW_EXISTING_LEAD":
        tier = 3

    return {
        **candidate,
        "tier": tier,
        "rank_score": composite,
        "display_score": display_score,
        "score_source": score_source,
        "score_breakdown": {
            "suitability": suitability,
            "urgency": urgency,
            "response": round(response_component, 2),
            "value": value,
            "rm_priority_points": rm_priority_score(profile),
            "ml_propensity_score": round(float(ml_score), 2) if has_ml else None,
        },
    }


def rank_candidates(profile: Dict[str, Any], candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Score and sort eligible candidates deterministically regardless of input row order."""
    scored = [score_candidate(profile, c) for c in candidates]
    scored.sort(
        key=lambda c: (
            int(c["tier"]),
            -float(c["rank_score"]),
            PRODUCT_TIE_ORDER.get(str(c.get("product_code") or ""), 99),
            str(c.get("action_code") or ""),
            str(c.get("product_code") or ""),
            str(c.get("offer_id") or ""),
        )
    )
    return scored
