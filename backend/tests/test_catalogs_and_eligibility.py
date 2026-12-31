"""T06 (B05, F01) & T07 (F02): Action Catalog, Offer Catalog (validity/expiry), and 3-state eligibility."""

from __future__ import annotations

from datetime import date

from app.modules.customers.action_catalog import ACTION_CATALOG, get_action
from app.modules.customers.offer_catalog import active_offers, default_offers
from app.modules.customers.product_rules import evaluate_product, product_eligibility


def _facts(**overrides):
    base = dict(
        cif="F01",
        segment="Priority",
        age=35,
        dob="1991-05-10",
        total_assets=2_200_000_000,
        credit_rating="A",
        has_deposit=True,
        cards=[],
        won={},
        open_lead_by_need={},
        insurance_known=False,
        insurance_million=None,
    )
    base.update(overrides)
    return base


def test_action_catalog_contains_independent_non_sales_and_sales_actions():
    required = {
        "SERVICE_RECOVERY",
        "POST_INCIDENT_FOLLOWUP_AND_RESUME_NBO",
        "VERIFY_POLICY",
        "FOLLOW_EXISTING_LEAD",
        "PROACTIVE_RETENTION_CALL",
        "STANDARD_SALES_OUTREACH",
        "DISCOVERY_CONSULTATION",
        "COLLECT_INFORMATION",
        "CUSTOMER_CARE",
        "RESPECT_CONTACT_POLICY",
        "NO_ACTION",
    }
    assert required <= set(ACTION_CATALOG.keys())
    assert get_action("NO_ACTION")["requires_offer"] is False
    assert get_action("NO_ACTION")["allowed_actions"] == []
    assert get_action("COLLECT_INFORMATION")["requires_offer"] is False
    assert get_action("SERVICE_RECOVERY")["bypasses_marketing_optout"] is True
    assert get_action("PROACTIVE_RETENTION_CALL")["requires_offer"] is True
    assert get_action("PROACTIVE_RETENTION_CALL")["bypasses_marketing_optout"] is False


def test_f01_three_state_eligibility_distinguishes_unknown_ineligible_and_eligible():
    today = date(2026, 12, 30)

    # Missing credit rating -> UNKNOWN for credit products, ELIGIBLE for deposit products
    no_rating = product_eligibility(_facts(credit_rating=None), today=today)
    assert no_rating["VAB_VISA_PLATINUM"]["status"] == "UNKNOWN"
    assert "credit_rating" in no_rating["VAB_VISA_PLATINUM"]["missing_fields"]
    assert no_rating["VAB_VISA_CLASSIC"]["status"] == "UNKNOWN"
    assert no_rating["VAB_LOAN_FLEX"]["status"] == "UNKNOWN"
    assert no_rating["VAB_TD_RENEWAL_VIP"]["status"] == "ELIGIBLE"
    assert no_rating["VAB_TD_ONLINE"]["status"] == "ELIGIBLE"

    # Missing both dob and age -> UNKNOWN for credit products
    no_age = product_eligibility(_facts(age=None, dob=None), today=today)
    assert no_age["VAB_VISA_PLATINUM"]["status"] == "UNKNOWN"
    assert "dob" in no_age["VAB_VISA_PLATINUM"]["missing_fields"]

    # Known age < 18 EVEN WITH missing credit_rating -> definite INELIGIBLE (hard violation wins over UNKNOWN)
    underage_unrated = evaluate_product("VAB_VISA_CLASSIC", _facts(age=17, dob="2009-05-10", credit_rating=None), today=today)
    assert underage_unrated["status"] == "INELIGIBLE"
    assert underage_unrated["reason_code"] == "UNDER_MIN_AGE"
    assert "credit_rating" in underage_unrated["missing_fields"]

    # Known rating D -> definite INELIGIBLE even if dob missing
    low_rating = evaluate_product("VAB_VISA_CLASSIC", _facts(age=None, dob=None, credit_rating="D"), today=today)
    assert low_rating["status"] == "INELIGIBLE"
    assert low_rating["reason_code"] == "RATING_TOO_LOW"

    # Complete valid profile -> ELIGIBLE
    valid = evaluate_product("VAB_VISA_PLATINUM", _facts(), today=today)
    assert valid["status"] == "ELIGIBLE"
    assert valid["missing_fields"] == []

    # Insurance without source evidence -> UNKNOWN (never assumed eligible)
    ins_unknown = evaluate_product("VAB_BANCASSURANCE", _facts(insurance_known=False), today=today)
    assert ins_unknown["status"] == "UNKNOWN"


def test_f02_offer_catalog_filters_expired_and_segment_and_never_fabricates_rates():
    today = date(2026, 12, 30)
    offers = [
        {
            "offer_id": "OFF_RENEWAL_OLD",
            "product_code": "VAB_TD_RENEWAL_VIP",
            "offer_name": "Ưu đãi tái tục Q3 (Hết hạn)",
            "campaign_code": "CMP-2026-Q3",
            "need": "VAB_TD_RENEWAL_VIP",
            "eligible_segments": ["Priority", "Affluent"],
            "channels": ["CALL", "BRANCH"],
            "term_months": 6,
            "benefit_summary": "Chính sách chăm sóc tiền gửi theo biểu hiện hành",
            "fee_policy": "Miễn phí tất toán đúng hạn",
            "effective_from": "2026-07-01",
            "effective_to": "2026-09-30",
            "status": "ACTIVE",
            "policy_article": "Điều 6",
            "kbm_doc_code": "VAB-CSKH-C360-2026-01",
        },
        {
            "offer_id": "OFF_RENEWAL_ACTIVE",
            "product_code": "VAB_TD_RENEWAL_VIP",
            "offer_name": "Gói Tái tục Tiết kiệm Ưu đãi Priority",
            "campaign_code": "CMP-2026-Q4",
            "need": "VAB_TD_RENEWAL_VIP",
            "eligible_segments": ["Priority", "Affluent"],
            "channels": ["CALL", "BRANCH"],
            "term_months": None,
            "benefit_summary": "Tư vấn phương án tái tục theo biểu lãi suất hiệu lực tại quầy/app",
            "fee_policy": "Theo biểu phí hiện hành",
            "effective_from": "2026-10-01",
            "effective_to": "2027-03-31",
            "status": "ACTIVE",
            "policy_article": "Điều 6",
            "kbm_doc_code": "VAB-CSKH-C360-2026-01",
        },
    ]
    found = active_offers(offers, "VAB_TD_RENEWAL_VIP", as_of=today, segment="Priority", channel="CALL")
    assert [o["offer_id"] for o in found] == ["OFF_RENEWAL_ACTIVE"]
    assert found[0]["term_months"] is None  # never fabricated

    # Wrong segment -> empty
    assert active_offers(offers, "VAB_TD_RENEWAL_VIP", as_of=today, segment="Mass", channel="CALL") == []

    # After both expire -> empty (no fake offer)
    assert active_offers(offers, "VAB_TD_RENEWAL_VIP", as_of=date(2027, 4, 1), segment="Priority", channel="CALL") == []

    # Default catalog covers active products without fabricated interest percentages
    defaults = default_offers()
    assert len(defaults) >= 7
    assert all("%/năm" not in str(o.get("benefit_summary") or "") for o in defaults)
