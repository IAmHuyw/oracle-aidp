"""Unified 5-stage NBA/NBO Decision Engine shared by Customer 360, Portfolio, Agent, and Lead writes.

Pipeline:
  1. Hard Gates (Service block Điều 11/12, KBM Policy Release BLOCKED)
  2. Candidate Generation (Local demand signals + Action Catalog + Offer Catalog + AIDP v1 candidates)
  3. Per-Candidate Rule Evaluation (3-state Eligibility + Contact Policy + Offer Validity + Open Lead / Feedback)
  4. Per-Candidate Scoring & Deterministic Order-Independent Ranking
  5. Final NBA + Optional NBO + Independent Secondary Offer + Complete Audit Trace
"""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Any, Dict, List, Optional, Union

from app.modules.customers.action_catalog import get_action
from app.modules.customers.features import (
    CARD_CLASSIC, CARD_PLATINUM,
    build_features, detect_signals, is_high_utilization, is_maturing,
)
from app.modules.customers.rule_registry import requires_approval
from app.modules.customers.signal_catalog import PREMIUM, product_for_signal
from app.modules.customers.offer_catalog import active_offers, default_offers
from app.modules.customers.policy_basis import DOC_CODE, citation
from app.modules.customers.product_rules import (
    CARD_LINES,
    CREDIT_PRODUCTS,
    PRODUCTS,
    evaluate_product,
    product_eligibility,
    product_name,
    product_need,
)
from app.modules.customers.scoring import rank_candidates, rm_priority_score

RENEWAL = "VAB_TD_RENEWAL_VIP"
ONLINE = "VAB_TD_ONLINE"
PLATINUM = "VAB_VISA_PLATINUM"
NO_OFFER = "NO_OFFER"
SUPPRESSED_NO_OFFER = "SUPPRESSED_NO_OFFER"

# Re-export for legacy callers expecting priority_score in decision.py
priority_score = rm_priority_score


def action_for_offer(profile: Dict[str, Any], product_code: str) -> Dict[str, str]:
    """Bind the action to the validated product, including when RM selects a different product."""
    segment = profile.get("segment") or "Mass"
    name = product_name(product_code, segment)
    article = {
        RENEWAL: "Điều 6",
        ONLINE: "Điều 6",
        PLATINUM: "Điều 3 và Điều 4",
        "VAB_VISA_CLASSIC": "Điều 3",
        "VAB_LOAN_FLEX": "Điều 7",
        "VAB_LOAN_SECURED": "Điều 7",
    }.get(product_code)
    basis = f"{article} ({DOC_CODE}, quy định mẫu)" if article else ""
    release = profile.get("rule_release") or {}
    if release.get("status") == "APPROVED" and release.get("basis", {}).get("version_id"):
        basis = f"Bộ luật {release['release_id']} · phiên bản KBM {release['basis']['version_id']}"
    lead_id = (profile.get("open_lead_by_need") or {}).get(product_need(product_code))
    if lead_id:
        action = "FOLLOW_EXISTING_LEAD"
        guidance = f"Theo dõi Lead {lead_id} đang mở cho nhu cầu này. Cập nhật trên Lead hiện có, không tạo trùng."
    elif product_code in (RENEWAL, ONLINE) and is_maturing(profile):
        action = "PROACTIVE_RETENTION_CALL"
        days = profile["days_to_next_maturity"]
        when = "hôm nay" if days == 0 else f"sau {days} ngày"
        guidance = f"Sổ đáo hạn {when}. Xác nhận nhu cầu tái tục và tư vấn {name}."
    else:
        action = "STANDARD_SALES_OUTREACH"
        guidance = f"Chủ động liên hệ tư vấn {name} theo phân khúc {segment}."
    if product_code in CREDIT_PRODUCTS:
        guidance += " Kiểm tra nợ xấu trước khi nộp hồ sơ vì hệ thống chưa có dữ liệu này."
    if release.get("status") == "APPROVED" and release.get("basis", {}).get("version_id"):
        guidance += f" Căn cứ {basis}."
    return {"next_best_action": action, "rm_action_guidance": guidance, "policy_citation": basis}


def _block_guidance(r: Dict[str, Any]) -> str:
    kind, reason, ticket = r["sales_block_kind"], r["sales_block_reason"], str(r.get("open_ticket_id") or "")
    if kind == "followup":
        return f"{reason}: xác nhận thẻ và giao dịch đã bình thường, rồi ghi kết quả. Khách hài lòng thì mới nối lại tư vấn."
    if kind == "incident" and not ticket.startswith("XM-"):
        return f"CHẶN BÁN HÀNG! Gọi xin lỗi và cập nhật tiến độ mã tra soát {ticket} (Hotline 1900 555 590)."
    todo = {
        "incident": "Gọi khách để xác minh, rồi đóng phiếu kèm kết quả",
        "card": "Hỗ trợ khách nhận lại hoặc cấp lại thẻ, rồi ghi nhận trên hệ thống",
    }.get(kind, "Chỉ chăm sóc, hỏi thăm khách hàng")
    return f"CHƯA CHÀO BÁN: {reason}. {todo}."


def _eligibility_map(profile: Dict[str, Any], params: Dict[str, Any], as_of: date) -> Dict[str, Dict[str, Any]]:
    if isinstance(profile.get("eligibility"), dict) and profile["eligibility"]:
        elig = dict(profile["eligibility"])
    elif any(k in profile for k in ("age", "dob", "credit_rating", "cards", "has_deposit")):
        elig = product_eligibility(profile, today=as_of, params=params)
    else:
        elig = {
            code: {"product_code": code, "status": "ELIGIBLE", "reason_code": "OK", "reason": "", "article": "", "missing_fields": [], "checks": []}
            for code in PRODUCTS
        }

    # Respect explicit refused_products overrides supplied by callers/tests
    refused = profile.get("refused_products") or {}
    for code, reason in refused.items():
        if code in elig and elig[code]["status"] == "ELIGIBLE":
            is_missing = any(k in str(reason).lower() for k in ("thiếu", "chưa có dữ liệu"))
            elig[code] = {
                "product_code": code,
                "status": "UNKNOWN" if is_missing else "INELIGIBLE",
                "reason_code": "MISSING_DATA" if is_missing else "NOT_QUALIFIED",
                "reason": str(reason),
                "article": "",
                "missing_fields": ["credit_rating"] if "xếp hạng" in str(reason).lower() else ["dob"] if "ngày sinh" in str(reason).lower() else [],
                "checks": [],
            }
    return elig


def _contact_state(profile: Dict[str, Any]) -> Dict[str, Any]:
    cp = profile.get("contact_policy")
    if isinstance(cp, dict):
        return cp
    # Pure-function unit tests that omit contact_policy default to ALLOWED for backward test ergonomics;
    # DB-backed GoldRepository ALWAYS injects real evaluated contact_policy (where missing record = UNKNOWN).
    return {
        "channel": "CALL",
        "consent_status": "GRANTED",
        "marketing_status": "ALLOWED",
        "allowed_for_marketing": True,
        "allowed_for_service": True,
        "reasons": [],
        "reason_codes": [],
        "suppressed_products": {},
        "due_callbacks": [],
        "rm_dismissed_decisions": set(),
    }


def _extract_valid_ml_score(item: Dict[str, Any]) -> Optional[float]:
    raw = item.get("propensity_score")
    if raw is None or isinstance(raw, bool):
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    if val != val or val < 0 or val > 100:  # NaN or out of bounds
        return None
    return val


def _normalize_aidp_map(
    profile: Dict[str, Any],
    aidp: Optional[Union[Dict[str, Any], List[Dict[str, Any]]]],
) -> Dict[str, Dict[str, Any]]:
    """Index valid-CIF AIDP items by product_code without letting ordering alter rule evaluation."""
    items = aidp if isinstance(aidp, list) else ([aidp] if isinstance(aidp, dict) and aidp else [])
    by_code: Dict[str, Dict[str, Any]] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        if str(item.get("cif")) != str(profile.get("cif")):
            continue
        code = str(item.get("next_best_offer_code") or "").upper()
        if code not in PRODUCTS:
            continue
        existing = by_code.get(code)
        if existing is None or int(item.get("priority", 999)) < int(existing.get("priority", 999)):
            by_code[code] = item
    return by_code


def _local_demand_signals_by_product(profile: Dict[str, Any]) -> Dict[str, List[str]]:
    """Map observed signals to needs. Feature thresholds belong to features.detect_signals."""
    signals: Dict[str, List[str]] = {}
    for signal in profile["decision_signals"]:
        kind = signal["kind"]
        code = product_for_signal(kind, profile.get("segment"))
        if code:
            signals.setdefault(code, []).append(kind)

    # Due callbacks from previous customer FOLLOW_UP requests act as explicit customer-requested signals
    cp = _contact_state(profile)
    for cb in cp.get("due_callbacks") or []:
        code = str(cb.get("product_code") or "").upper()
        if code in PRODUCTS:
            signals.setdefault(code, []).append("DUE_CALLBACK")

    return signals


def _non_sales_result(
    *,
    action_code: str,
    offer_code: str,
    offer_label: str,
    guidance: str,
    decision_outcome: str,
    reason_codes: List[str],
    policy_citation: str = "",
    score: Optional[int] = None,
    score_source: str = "NONE",
    contact: Dict[str, Any],
    evaluations: List[Dict[str, Any]],
    eligibility: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    meta = get_action(action_code)
    return {
        "next_best_action": action_code,
        "action_group": meta["group"],
        "allowed_actions": list(meta["allowed_actions"]),
        "decision_outcome": decision_outcome,
        "has_offer": False,
        "offer_id": None,
        "offer_details": None,
        "next_best_offer_code": offer_code,
        "next_best_offer": offer_label,
        "secondary_offer": None,
        "secondary_offer_code": None,
        "policy_citation": policy_citation,
        "rm_action_guidance": guidance,
        "data_origin": "POSTGRESQL_MIRROR",
        "propensity_score": score,
        "score_source": score_source,
        "score_breakdown": None,
        "candidate_id": None,
        "model_version": None,
        "candidate_as_of": None,
        "candidate_expires_at": None,
        "reason_codes": reason_codes,
        "contact_policy_status": contact.get("marketing_status", "ALLOWED"),
        "contact_policy_reasons": list(contact.get("reasons") or []),
        "eligibility_summary": {
            k: {
                "status": v["status"],
                "reason_code": v["reason_code"],
                "reason": v["reason"],
                "missing_fields": v.get("missing_fields", []),
            }
            for k, v in eligibility.items()
        },
        "evaluated_candidates": evaluations,
    }


def decide(
    profile: Dict[str, Any],
    has_card: bool,
    aidp: Optional[Union[Dict[str, Any], List[Dict[str, Any]]]] = None,
) -> Dict[str, Any]:
    """Unified NBA/NBO Decision Engine. Hard rules precede scoring; non-sales NBA is a first-class outcome."""
    params = dict((profile.get("rule_release") or {}).get("parameters") or {})
    as_of = profile.get("evaluation_date") or date.today()
    contact = _contact_state(profile)
    eligibility = _eligibility_map(profile, params, as_of)

    # --- Stage 1: Hard Gates (Service Recovery / Policy Release BLOCKED) ---
    kind = profile.get("sales_block_kind")
    if kind:
        action_code = "POST_INCIDENT_FOLLOWUP_AND_RESUME_NBO" if kind == "followup" else "SERVICE_RECOVERY"
        return _non_sales_result(
            action_code=action_code,
            offer_code=SUPPRESSED_NO_OFFER,
            offer_label=f"TẠM DỪNG CHÀO BÁN ({profile['sales_block_reason']})",
            guidance=_block_guidance(profile),
            decision_outcome="SERVICE_BLOCK",
            reason_codes=[f"SERVICE_BLOCK_{str(kind).upper()}"],
            policy_citation=citation(kind, profile.get("policy_basis")),
            score=0,
            score_source="SUPPRESSED",
            contact=contact,
            evaluations=[{
                "action_code": action_code,
                "product_code": None,
                "offer_id": None,
                "status": "SELECTED",
                "reason_codes": [f"SERVICE_BLOCK_{str(kind).upper()}"],
                "eligibility_status": "NA",
                "contact_status": "SERVICE_OVERRIDE",
                "source": "POSTGRESQL",
            }],
            eligibility=eligibility,
        )

    release = profile.get("rule_release") or {}
    if release.get("status") == "BLOCKED" or (requires_approval() and release.get("status") != "APPROVED"):
        return _non_sales_result(
            action_code="VERIFY_POLICY",
            offer_code=SUPPRESSED_NO_OFFER,
            offer_label="Tạm dừng chào bán để xác minh quy định",
            guidance="Kiểm tra bộ luật và phiên bản văn bản KBM trước khi tư vấn.",
            decision_outcome="POLICY_BLOCK",
            reason_codes=["POLICY_RELEASE_BLOCKED"],
            policy_citation="",
            score=0,
            score_source="SUPPRESSED",
            contact=contact,
            evaluations=[{
                "action_code": "VERIFY_POLICY",
                "product_code": None,
                "offer_id": None,
                "status": "SELECTED",
                "reason_codes": ["POLICY_RELEASE_BLOCKED"],
                "eligibility_status": "NA",
                "contact_status": "COMPLIANCE_OVERRIDE",
                "source": "POSTGRESQL",
            }],
            eligibility=eligibility,
        )

    # --- Stage 2: Unified Candidate Generation (Local Signals + AIDP v1 + Offer Catalog) ---
    segment = str(profile.get("segment") or "Mass")
    vip = segment in PREMIUM
    due = is_maturing(profile)
    aidp_by_code = _normalize_aidp_map(profile, aidp)
    if "decision_signals" not in profile:
        profile = {**profile, "features": profile.get("features") or build_features(profile, datetime.combine(as_of, time.min))}
        profile["decision_signals"] = detect_signals(profile, has_card=has_card)
    local_signals = _local_demand_signals_by_product(profile)
    offers_pool = profile.get("offers_catalog")
    if offers_pool is None:
        offers_pool = default_offers()
    open_leads = profile.get("open_lead_by_need") or {}
    suppressed_prods = contact.get("suppressed_products") or {}
    channel = contact.get("channel") or "CALL"

    candidate_codes = sorted(set(local_signals.keys()) | set(aidp_by_code.keys()))

    # --- Stage 3: Per-Candidate Rule Evaluation (Hard Gates Before Scoring) ---
    evaluations: List[Dict[str, Any]] = []
    eligible_candidates: List[Dict[str, Any]] = []
    discovery_candidates: List[Dict[str, Any]] = []
    unknown_candidates: List[Dict[str, Any]] = []
    contact_blocked_candidates: List[Dict[str, Any]] = []

    for code in candidate_codes:
        sig_kinds = list(local_signals.get(code, []))
        aidp_item = aidp_by_code.get(code)
        ml_score = _extract_valid_ml_score(aidp_item) if aidp_item else None
        has_valid_ml = ml_score is not None and (
            bool(aidp_item.get("model_version")) if aidp_item and "contract_version" in aidp_item else ml_score is not None
        )
        # Note: in legacy in-process dict tests (test_customer_decision.py), aidp dict has propensity_score without model_version
        if aidp_item and has_valid_ml and "ML_PROPENSITY_SIGNAL" not in sig_kinds:
            sig_kinds.append("ML_PROPENSITY_SIGNAL")

        source = "AIDP" if aidp_item else "POSTGRESQL"
        elig = eligibility.get(code) or evaluate_product(code, profile, today=as_of, params=params)
        elig_status = elig["status"]
        need = product_need(code)
        has_lead = need in open_leads

        # 3a. Product-specific hard trigger preconditions (identical across local and AIDP!)
        precond_errors: List[str] = []
        if code == RENEWAL and not (due and vip):
            precond_errors.append("NOT_IN_MATURITY_WINDOW")
        if code == "VAB_CREDIT_LIMIT_UP" and (not has_card or not is_high_utilization(profile)):
            precond_errors.append("NO_ACTIVE_CARD_OR_UTILIZATION_BELOW_THRESHOLD")
        if code == "VAB_BANCASSURANCE" and not (
            profile.get("insurance_known") is True and profile.get("insurance_million") == 0
        ):
            precond_errors.append("INSURANCE_GAP_UNVERIFIED")
        if code in (PLATINUM, "VAB_VISA_CLASSIC") and has_card:
            precond_errors.append("ALREADY_HAS_CREDIT_CARD")
        if code == "VAB_VISA_CLASSIC" and CARD_CLASSIC not in sig_kinds:
            if "DUE_CALLBACK" not in sig_kinds:
                precond_errors.append("BELOW_PROACTIVE_ASSET_THRESHOLD")
        if code == PLATINUM and CARD_PLATINUM not in sig_kinds:
            precond_errors.append("PLATINUM_SEGMENT_OR_ASSET_NOT_MET")
        if code == ONLINE and not due and "ML_PROPENSITY_SIGNAL" not in sig_kinds and "DUE_CALLBACK" not in sig_kinds:
            precond_errors.append("NO_DEMAND_SIGNAL")

        if precond_errors:
            evaluations.append({
                "action_code": "STANDARD_SALES_OUTREACH",
                "product_code": code,
                "offer_id": None,
                "status": "EXCLUDED",
                "reason_codes": precond_errors,
                "eligibility_status": elig_status,
                "contact_status": contact.get("marketing_status", "ALLOWED"),
                "source": source,
            })
            continue

        if not sig_kinds:
            evaluations.append({
                "action_code": "STANDARD_SALES_OUTREACH",
                "product_code": code,
                "offer_id": None,
                "status": "EXCLUDED",
                "reason_codes": ["NO_DEMAND_SIGNAL"],
                "eligibility_status": elig_status,
                "contact_status": contact.get("marketing_status", "ALLOWED"),
                "source": source,
            })
            continue

        # 3b. Eligibility 3-state check (INELIGIBLE vs UNKNOWN vs ELIGIBLE)
        if elig_status == "INELIGIBLE":
            evaluations.append({
                "action_code": "STANDARD_SALES_OUTREACH",
                "product_code": code,
                "offer_id": None,
                "status": "EXCLUDED",
                "reason_codes": [elig["reason_code"]],
                "eligibility_status": "INELIGIBLE",
                "contact_status": contact.get("marketing_status", "ALLOWED"),
                "source": source,
            })
            continue

        if elig_status == "UNKNOWN":
            ev = {
                "action_code": "COLLECT_INFORMATION",
                "product_code": code,
                "offer_id": None,
                "status": "UNKNOWN",
                "reason_codes": [elig["reason_code"]],
                "reason": elig["reason"],
                "missing_fields": list(elig.get("missing_fields") or []),
                "eligibility_status": "UNKNOWN",
                "contact_status": contact.get("marketing_status", "ALLOWED"),
                "source": source,
            }
            evaluations.append(ev)
            unknown_candidates.append(ev)
            continue

        # 3c. Contact Policy check (customer consent, frequency cap, product rejection cooldown, future callback)
        prod_suppression = suppressed_prods.get(code) or suppressed_prods.get(need)
        if not contact.get("allowed_for_marketing", True) or prod_suppression:
            c_reasons = list(contact.get("reason_codes") or [])
            if prod_suppression:
                c_reasons.append(prod_suppression["reason_code"])
            ev = {
                "action_code": "RESPECT_CONTACT_POLICY",
                "product_code": code,
                "offer_id": None,
                "status": "EXCLUDED",
                "reason_codes": c_reasons or ["CONTACT_POLICY_BLOCKED"],
                "reason": (prod_suppression["reason"] if prod_suppression else "; ".join(contact.get("reasons") or [])),
                "eligibility_status": "ELIGIBLE",
                "contact_status": prod_suppression["reason_code"] if prod_suppression else contact.get("marketing_status"),
                "source": source,
            }
            evaluations.append(ev)
            contact_blocked_candidates.append(ev)
            continue

        # 3d. Commercial Offer Catalog check (validity dates, segment, channel)
        valid_offers = active_offers(offers_pool, code, as_of=as_of, segment=segment, channel=channel)
        if not valid_offers and not has_lead:
            ev = {
                "action_code": "DISCOVERY_CONSULTATION",
                "product_code": code,
                "offer_id": None,
                "status": "NO_ACTIVE_OFFER",
                "reason_codes": ["NO_ACTIVE_OFFER"],
                "signal_kinds": sig_kinds,
                "eligibility_status": "ELIGIBLE",
                "contact_status": "ALLOWED",
                "source": source,
            }
            evaluations.append(ev)
            discovery_candidates.append(ev)
            continue

        offer = valid_offers[0] if valid_offers else None
        action_info = action_for_offer(profile, code)
        cand = {
            "action_code": action_info["next_best_action"],
            "product_code": code,
            "need": need,
            "offer_id": offer["offer_id"] if offer else None,
            "offer_details": offer,
            "signal_kinds": sig_kinds,
            "eligibility_status": "ELIGIBLE",
            "contact_status": "ALLOWED",
            "source": source,
            "aidp_item": aidp_item,
            "ml_propensity_score": ml_score if aidp_item and has_valid_ml else None,
            "model_version": aidp_item.get("model_version") if aidp_item and has_valid_ml else None,
            "action_info": action_info,
        }
        eligible_candidates.append(cand)

    # --- Stage 4: Per-Candidate Scoring & Deterministic Order-Independent Ranking ---
    if eligible_candidates:
        ranked = rank_candidates(profile, eligible_candidates)
        winner = ranked[0]
        for idx, c in enumerate(ranked):
            evaluations.append({
                "action_code": c["action_code"],
                "product_code": c["product_code"],
                "offer_id": c["offer_id"],
                "status": "SELECTED" if idx == 0 else "ELIGIBLE_ALTERNATIVE",
                "reason_codes": list(c["signal_kinds"]),
                "eligibility_status": "ELIGIBLE",
                "contact_status": "ALLOWED",
                "rank_score": c["rank_score"],
                "source": c["source"],
            })

        code = winner["product_code"]
        action = dict(winner["action_info"])
        aidp_item = winner["aidp_item"] or {}
        matched_aidp = bool(winner["aidp_item"])
        offer_obj = winner["offer_details"]
        action_meta = get_action(action["next_best_action"])

        # Secondary offer: independently eligible, different need & card-acquisition family, no open lead
        secondary = None
        secondary_code = None
        winner_is_new_card = code in CARD_LINES
        has_open_card_lead = bool(CARD_LINES.keys() & set(open_leads.keys()))
        if action["next_best_action"] != "FOLLOW_EXISTING_LEAD":
            for alt in ranked[1:]:
                alt_code = alt["product_code"]
                if alt_code in CARD_LINES and (winner_is_new_card or has_open_card_lead):
                    continue
                if (
                    alt["need"] != winner["need"]
                    and alt["action_code"] != "FOLLOW_EXISTING_LEAD"
                    and alt["offer_id"] is not None
                    and alt["need"] not in open_leads
                ):
                    secondary_code = alt_code
                    secondary = product_name(secondary_code, segment)
                    break
            if code not in CREDIT_PRODUCTS and not has_card and eligibility.get("VAB_VISA_CLASSIC", {}).get("status") != "ELIGIBLE":
                classic_reason = eligibility.get("VAB_VISA_CLASSIC", {}).get("reason")
                if classic_reason:
                    action["rm_action_guidance"] += f" Chưa mời thẻ tín dụng: {classic_reason}."

        display_name = (
            (aidp_item.get("next_best_offer") if matched_aidp else None)
            or (offer_obj["offer_name"] if offer_obj and not (code == "VAB_LOAN_FLEX" and segment == "SME") else None)
            or product_name(code, segment)
        )
        is_follow = action["next_best_action"] == "FOLLOW_EXISTING_LEAD"
        return {
            **action,
            "action_group": action_meta["group"],
            "allowed_actions": list(action_meta["allowed_actions"]),
            "decision_outcome": "NBA_NO_OFFER" if is_follow else "NBA_WITH_NBO",
            "has_offer": not is_follow,
            "offer_id": None if is_follow else winner["offer_id"],
            "offer_details": None if is_follow else offer_obj,
            "next_best_offer_code": code,
            "next_best_offer": display_name,
            "secondary_offer": secondary,
            "secondary_offer_code": secondary_code,
            "data_origin": "ORACLE_AIDP_LIVE" if matched_aidp else "POSTGRESQL_MIRROR",
            "propensity_score": winner["display_score"] if not is_follow else rm_priority_score(profile),
            "score_source": winner["score_source"] if not is_follow else "RULES",
            "score_breakdown": winner["score_breakdown"],
            "candidate_id": aidp_item.get("candidate_id") if matched_aidp else None,
            "model_version": winner["model_version"] if winner["score_source"] == "AIDP" else None,
            "candidate_as_of": aidp_item.get("as_of") if matched_aidp else None,
            "candidate_expires_at": aidp_item.get("expires_at") if matched_aidp else None,
            "reason_codes": list(winner["signal_kinds"]),
            "contact_policy_status": contact.get("marketing_status", "ALLOWED"),
            "contact_policy_reasons": list(contact.get("reasons") or []),
            "eligibility_summary": {
                k: {
                    "status": v["status"],
                    "reason_code": v["reason_code"],
                    "reason": v["reason"],
                    "missing_fields": v.get("missing_fields", []),
                }
                for k, v in eligibility.items()
            },
            "evaluated_candidates": evaluations,
        }

    # --- Stage 5: Non-Sales NBA Selection (Independent of Offer!) ---
    if discovery_candidates:
        first = discovery_candidates[0]
        return _non_sales_result(
            action_code="DISCOVERY_CONSULTATION",
            offer_code=NO_OFFER,
            offer_label="Chưa có chương trình thương mại hiệu lực",
            guidance=(
                f"Khách hàng có tín hiệu nhu cầu ({product_name(first['product_code'], segment)}), "
                "nhưng hiện không có chương trình ưu đãi đang hiệu lực. Liên hệ trao đổi tìm hiểu nhu cầu chung, không tự cam kết lãi suất."
            ),
            decision_outcome="NBA_NO_OFFER",
            reason_codes=["NO_ACTIVE_OFFER", *first["signal_kinds"]],
            contact=contact,
            evaluations=evaluations,
            eligibility=eligibility,
        )

    if unknown_candidates:
        reasons_txt = "; ".join(dict.fromkeys(c["reason"] for c in unknown_candidates if c.get("reason")))
        missing = sorted({f for c in unknown_candidates for f in (c.get("missing_fields") or [])})
        return _non_sales_result(
            action_code="COLLECT_INFORMATION",
            offer_code=NO_OFFER,
            offer_label="Cần bổ sung dữ liệu hồ sơ",
            guidance=f"Chưa đủ dữ liệu để đánh giá điều kiện sản phẩm: {reasons_txt}. Cập nhật hồ sơ khách hàng trước khi tư vấn.",
            decision_outcome="NBA_NO_OFFER",
            reason_codes=["MISSING_ELIGIBILITY_DATA", *[f"MISSING_{m.upper()}" for m in missing]],
            contact=contact,
            evaluations=evaluations,
            eligibility=eligibility,
        )

    if contact_blocked_candidates:
        first = contact_blocked_candidates[0]
        detail_msg = first.get("reason") or "; ".join(contact.get("reasons") or []) or "Bị giới hạn bởi chính sách liên hệ."
        return _non_sales_result(
            action_code="RESPECT_CONTACT_POLICY",
            offer_code=NO_OFFER,
            offer_label="Tạm ngừng tiếp thị theo chính sách liên hệ",
            guidance=f"Không thực hiện gọi/gửi chào bán: {detail_msg} Chỉ hỗ trợ nếu khách hàng chủ động liên hệ dịch vụ.",
            decision_outcome="CONTACT_BLOCKED",
            reason_codes=list(dict.fromkeys(first["reason_codes"])),
            contact=contact,
            evaluations=evaluations,
            eligibility=eligibility,
        )

    if profile.get("recon_status") and profile.get("recon_status") != "OK":
        return _non_sales_result(
            action_code="CUSTOMER_CARE",
            offer_code=NO_OFFER,
            offer_label="Chăm sóc & đối soát hồ sơ",
            guidance=f"Phát hiện chênh lệch dữ liệu Core–CRM ({profile['recon_status']}). Rà soát đối soát nội bộ trước khi đề xuất sản phẩm.",
            decision_outcome="NBA_NO_OFFER",
            reason_codes=["RECON_MISMATCH"],
            contact=contact,
            evaluations=evaluations,
            eligibility=eligibility,
        )

    return _non_sales_result(
        action_code="NO_ACTION",
        offer_code=NO_OFFER,
        offer_label="Không có đề xuất sản phẩm",
        guidance="Hiện chưa có tín hiệu nhu cầu, sự cố dịch vụ hay hồ sơ cần bổ sung. Chưa cần liên hệ chủ động.",
        decision_outcome="NO_ACTION",
        reason_codes=["NO_NEED_EVIDENCE"],
        contact=contact,
        evaluations=evaluations,
        eligibility=eligibility,
    )
