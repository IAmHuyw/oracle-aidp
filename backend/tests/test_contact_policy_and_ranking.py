"""T02, T03, T04, T07, T09: Non-sales NBA, AIDP/local parity, Contact Policy, Feedback Loop, Scoring & Ranking."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from app.modules.customers.aidp_adapter import candidate_index, candidate_index_with_diagnostics
from app.modules.customers.contact_policy import evaluate_contact_policy
from app.modules.customers.decision import decide
from app.modules.customers.offer_catalog import default_offers
from app.modules.customers.product_rules import product_eligibility, refused_products
from app.modules.customers.scoring import rank_candidates

NOW = datetime(2026, 12, 30, 9, 0, tzinfo=timezone.utc)
TODAY = date(2026, 12, 30)


def _profile(consent_status="GRANTED", **overrides):
    base = dict(
        cif="K1",
        segment="Mass",
        age=35,
        dob="1991-05-10",
        total_assets=0,
        casa_balance=0,
        credit_rating=None,
        has_deposit=False,
        days_to_next_maturity=None,
        max_card_utilization=0.0,
        cards=[],
        won={},
        open_lead_by_need={},
        recon_status="OK",
        insurance_known=False,
        insurance_million=None,
        sales_suppressed=0,
        sales_block_kind=None,
        sales_block_reason=None,
        offers_catalog=default_offers(),
        evaluation_date=TODAY,
    )
    base.update(overrides)
    base["eligibility"] = product_eligibility(base, today=TODAY)
    base["refused_products"] = refused_products(base, today=TODAY)
    if "contact_policy" not in overrides:
        consent_rows = []
        if consent_status in ("GRANTED", "REVOKED"):
            consent_rows = [{"purpose": "MARKETING", "channel": "ALL", "status": consent_status}]
        base["contact_policy"] = evaluate_contact_policy(
            consent_rows=consent_rows,
            feedback_rows=[],
            recent_outbound_count=0,
            open_lead_count=len(base["open_lead_by_need"]),
            channel="CALL",
            now=NOW,
        )
    return base


def _v1_pool(*pairs, score=None, model_version=None):
    rows = []
    for idx, (rank, code) in enumerate(pairs, start=1):
        row = dict(
            contract_version="v1",
            cif="K1",
            as_of=NOW.isoformat(),
            expires_at=(NOW + timedelta(hours=24)).isoformat(),
            dq_status="PASS",
            candidate_id=f"{idx:064x}",
            priority=rank,
            product_code=code,
        )
        if score is not None and idx == 1:
            row["propensity_score"] = score
            row["model_version"] = model_version or "ml-v2"
            row["score_target"] = "positive_response"
        rows.append(row)
    return candidate_index(rows, NOW).get("K1", [])


# --- B01 / T02: Empty customer gets NO_ACTION / NO_OFFER (both local and AIDP v1)

def test_b01_empty_customer_never_gets_default_online_in_local_or_aidp():
    p = _profile(segment="Mass", total_assets=0, credit_rating=None)
    pool = _v1_pool((3, "VAB_VISA_CLASSIC"), (4, "VAB_TD_ONLINE"))

    local = decide(p, False, None)
    aidp_res = decide(p, False, pool)

    for res in (local, aidp_res):
        assert res["next_best_action"] == "NO_ACTION"
        assert res["next_best_offer_code"] == "NO_OFFER"
        assert res["has_offer"] is False
        assert res["offer_id"] is None
        assert res["sales_suppressed"] == 0 if "sales_suppressed" in res else True
        assert res["decision_outcome"] == "NO_ACTION"
        assert res["propensity_score"] is None
        assert res["allowed_actions"] == []
        assert "NO_NEED_EVIDENCE" in res["reason_codes"]


# --- C01 / T03: Same rules across local and AIDP at 50M, 99.999.999, 100M, 100.000.001

@pytest.mark.parametrize("assets,expect_offer", [
    (50_000_000, "NO_OFFER"),
    (99_999_999, "NO_OFFER"),
    (100_000_000, "VAB_VISA_CLASSIC"),
    (100_000_001, "VAB_VISA_CLASSIC"),
])
def test_c01_local_and_aidp_agree_at_classic_threshold_boundaries(assets, expect_offer):
    p = _profile(segment="Mass", total_assets=assets, credit_rating="A")
    pool = _v1_pool((3, "VAB_VISA_CLASSIC"), (4, "VAB_TD_ONLINE"))

    local = decide(p, False, None)
    aidp_res = decide(p, False, pool)

    assert local["next_best_offer_code"] == expect_offer
    assert aidp_res["next_best_offer_code"] == expect_offer
    assert local["next_best_action"] == aidp_res["next_best_action"]
    assert local["propensity_score"] == aidp_res["propensity_score"]


# --- B02 / T02: High assets but ALREADY has card & no approved demand signal -> NO_ACTION (not ONLINE)

def test_b02_high_assets_without_demand_signal_returns_no_action():
    p = _profile(
        segment="Priority",
        total_assets=3_000_000_000,
        casa_balance=2_000_000_000,
        credit_rating="AA",
        cards=[{"id": "C1", "type": "Thẻ tín dụng Visa Platinum", "status": "ACTIVE"}],
    )
    res = decide(p, True, _v1_pool((4, "VAB_TD_ONLINE")))
    assert res["next_best_action"] == "NO_ACTION"
    assert res["next_best_offer_code"] == "NO_OFFER"
    assert res["has_offer"] is False
    assert res["propensity_score"] is None


# --- T02 + T06: High-value unrated customer with card potential -> COLLECT_INFORMATION (not ONLINE!)

def test_missing_credit_rating_for_card_potential_returns_collect_information():
    p = _profile(segment="Priority", total_assets=2_500_000_000, credit_rating=None)
    res = decide(p, False, _v1_pool((1, "VAB_VISA_PLATINUM"), (4, "VAB_TD_ONLINE")))
    assert res["next_best_action"] == "COLLECT_INFORMATION"
    assert res["next_best_offer_code"] == "NO_OFFER"
    assert res["has_offer"] is False
    assert "Thiếu xếp hạng tín dụng" in res["rm_action_guidance"]


# --- T07 / F02: All commercial offers expired -> DISCOVERY_CONSULTATION (no fabricated offer/rate)

def test_f02_expired_offers_switch_to_discovery_without_fake_offer():
    expired = [dict(o, effective_to="2026-01-01") for o in default_offers()]
    p = _profile(
        segment="Priority",
        total_assets=2_200_000_000,
        credit_rating="A",
        has_deposit=True,
        days_to_next_maturity=8,
        offers_catalog=expired,
    )
    res = decide(p, False, None)
    assert res["next_best_action"] == "DISCOVERY_CONSULTATION"
    assert res["next_best_offer_code"] == "NO_OFFER"
    assert res["has_offer"] is False
    assert res["offer_id"] is None


# --- C03: Adapter rejects missing dq_status and reports diagnostic reasons

def test_c03_adapter_rejects_missing_dq_status_and_reports_diagnostics():
    no_dq = dict(
        contract_version="v1",
        cif="K1",
        as_of=NOW.isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
        candidate_id="a" * 64,
        priority=1,
        product_code="VAB_VISA_PLATINUM",
    )
    idx, diag = candidate_index_with_diagnostics([no_dq], NOW)
    assert not idx
    assert diag["rejected_reasons"].get("MISSING_OR_FAILED_DQ", 0) == 1


# --- D01 / D02 / D03: Contact Policy & 4-way Feedback separation

def test_d01_d02_d03_contact_policy_missing_revoked_channel_and_service_override():
    # Missing consent record -> UNKNOWN (never assumed GRANTED!)
    cp_unknown = evaluate_contact_policy([], [], 0, 0, channel="CALL", now=NOW)
    assert cp_unknown["marketing_status"] == "UNKNOWN"
    assert cp_unknown["allowed_for_marketing"] is False
    assert cp_unknown["allowed_for_service"] is True

    # Channel-specific opt-out blocks CALL, does not silently grant SMS if SMS has no grant
    cp_call_revoked = evaluate_contact_policy(
        [
            {"purpose": "MARKETING", "channel": "ALL", "status": "GRANTED"},
            {"purpose": "MARKETING", "channel": "CALL", "status": "REVOKED"},
        ],
        [],
        0,
        0,
        channel="CALL",
        now=NOW,
    )
    assert cp_call_revoked["marketing_status"] == "REVOKED"
    assert cp_call_revoked["allowed_for_marketing"] is False

    # Decision under marketing opt-out blocks proactive sales (RESPECT_CONTACT_POLICY)
    p_blocked = _profile(
        consent_status="REVOKED",
        segment="Priority",
        total_assets=2_200_000_000,
        credit_rating="A",
        has_deposit=True,
        days_to_next_maturity=8,
    )
    res_blocked = decide(p_blocked, False)
    assert res_blocked["next_best_action"] == "RESPECT_CONTACT_POLICY"
    assert res_blocked["next_best_offer_code"] == "NO_OFFER"
    assert res_blocked["has_offer"] is False
    assert res_blocked["decision_outcome"] == "CONTACT_BLOCKED"

    # D03: Marketing opt-out NEVER blocks service recovery when an incident is open
    p_service = _profile(
        consent_status="REVOKED",
        segment="Priority",
        total_assets=2_200_000_000,
        credit_rating="A",
        sales_suppressed=1,
        sales_block_kind="incident",
        sales_block_reason="Sự cố đang mở TS-9",
    )
    res_svc = decide(p_service, False)
    assert res_svc["next_best_action"] == "SERVICE_RECOVERY"
    assert res_svc["decision_outcome"] == "SERVICE_BLOCK"


def test_d01_feedback_separates_rm_dismiss_customer_product_reject_and_followup():
    consent = [{"purpose": "MARKETING", "channel": "ALL", "status": "GRANTED"}]
    feedbacks = [
        # RM dismissed a recommendation -> does NOT suppress customer product or revoke consent
        {
            "actor_type": "RM",
            "action_type": "REJECTED",
            "feedback_scope": "RECOMMENDATION",
            "product_code": "VAB_VISA_PLATINUM",
            "decision_id": "DEC-OLD",
            "created_at": "2026-12-29 10:00:00",
        },
        # Customer rejected Visa Classic -> suppresses only Classic during cooldown, NOT Platinum
        {
            "actor_type": "CUSTOMER",
            "action_type": "REJECTED",
            "feedback_scope": "PRODUCT",
            "product_code": "VAB_VISA_CLASSIC",
            "created_at": "2026-12-28 10:00:00",
            "cooldown_until": "2027-01-27 10:00:00",
        },
        # Customer scheduled callback for future date -> suppresses premature re-pitch until due
        {
            "actor_type": "CUSTOMER",
            "action_type": "FOLLOW_UP",
            "feedback_scope": "SCHEDULED_CALLBACK",
            "product_code": "VAB_TD_RENEWAL_VIP",
            "followup_date": "2027-01-05",
            "created_at": "2026-12-29 10:00:00",
        },
    ]
    cp = evaluate_contact_policy(consent, feedbacks, 0, 0, channel="CALL", now=NOW)
    assert cp["allowed_for_marketing"] is True
    assert "VAB_VISA_CLASSIC" in cp["suppressed_products"]
    assert "VAB_TD_RENEWAL_VIP" in cp["suppressed_products"]
    assert "VAB_VISA_PLATINUM" not in cp["suppressed_products"]
    assert ("DEC-OLD", "VAB_VISA_PLATINUM") in cp["rm_dismissed_decisions"]

    # When Platinum + Renewal are both candidates, Renewal is deferred by future callback -> Platinum wins
    p = _profile(
        segment="Priority",
        total_assets=2_200_000_000,
        credit_rating="A",
        has_deposit=True,
        days_to_next_maturity=8,
        contact_policy=cp,
    )
    res = decide(p, False)
    assert res["next_best_offer_code"] == "VAB_VISA_PLATINUM"


# --- C04 & F04: Order-independent ranking and zero score leakage across products

def test_c04_f04_order_independent_ranking_and_no_score_transfer():
    p = _profile(
        segment="Priority",
        total_assets=2_200_000_000,
        credit_rating="A",
        has_deposit=True,
        days_to_next_maturity=8,
    )
    # Candidate 1 (ineligible LOAN with high ML score 98 — customer has open loan or wrong credit; here let's make Platinum ineligible via ALREADY_OWNED)
    p_owned_plat = _profile(
        segment="Priority",
        total_assets=2_200_000_000,
        credit_rating="A",
        has_deposit=True,
        days_to_next_maturity=8,
        cards=[{"id": "C1", "type": "Thẻ tín dụng Visa Platinum", "status": "ACTIVE"}],
    )
    c_plat_ineligible = dict(
        contract_version="v1", cif="K1", as_of=NOW.isoformat(),
        expires_at=(NOW + timedelta(hours=24)).isoformat(), dq_status="PASS",
        candidate_id="1" * 64, priority=1, product_code="VAB_VISA_PLATINUM",
        propensity_score=98, model_version="ml-v2", score_target="positive_response",
    )
    c_renewal = dict(
        contract_version="v1", cif="K1", as_of=NOW.isoformat(),
        expires_at=(NOW + timedelta(hours=24)).isoformat(), dq_status="PASS",
        candidate_id="2" * 64, priority=2, product_code="VAB_TD_RENEWAL_VIP",
    )
    forward = decide(p_owned_plat, True, candidate_index([c_plat_ineligible, c_renewal], NOW)["K1"])
    reversed_res = decide(p_owned_plat, True, candidate_index([c_renewal, c_plat_ineligible], NOW)["K1"])

    assert forward["next_best_offer_code"] == "VAB_TD_RENEWAL_VIP"
    assert reversed_res["next_best_offer_code"] == "VAB_TD_RENEWAL_VIP"
    assert forward["propensity_score"] == reversed_res["propensity_score"]
    # 98 from ineligible Platinum MUST NOT leak onto Renewal!
    assert forward["propensity_score"] != 98
    assert forward["score_source"] == "RULES"
    assert forward["model_version"] is None
