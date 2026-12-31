"""Pure decision checks. Run with python -m pytest --noconftest tests/test_customer_decision.py."""

import pytest

from app.modules.customers.decision import action_for_offer, decide
from app.modules.customers.product_rules import product_name, refused_products


def customer(**changes):
    row = dict(
        cif="TEST", age=35, total_assets=2_200_000_000, credit_rating="A",
        segment="Priority", days_to_next_maturity=8, cards=[], has_deposit=True, won={},
    )
    row.update(changes)
    row["refused_products"] = refused_products(row)
    return row


PLATINUM = "VAB_VISA_PLATINUM"
RENEWAL = "VAB_TD_RENEWAL_VIP"
AIDP = dict(
    cif="TEST", next_best_offer_code=PLATINUM, next_best_offer="Platinum từ AIDP", propensity_score=98,
    next_best_action="SERVICE_RECOVERY", secondary_offer="Unverified", policy_citation="Outdated",
)


def _outcome(res):
    """Compare decision outcome fields independently of per-candidate audit trace source tags."""
    return {k: v for k, v in res.items() if k != "evaluated_candidates"}


@pytest.mark.parametrize("days", [0, 8, 15])
@pytest.mark.parametrize("segment", ["Priority", "Affluent"])
def test_renewal_ahead_of_platinum_during_maturity_window(segment, days):
    row = customer(segment=segment, days_to_next_maturity=days)
    result = decide(row, False, AIDP)
    assert _outcome(result) == _outcome(decide(row, False))
    assert result["next_best_offer_code"] == RENEWAL
    assert result["secondary_offer"] == product_name(PLATINUM)
    assert result["secondary_offer_code"] == PLATINUM
    assert result["next_best_action"] == "PROACTIVE_RETENTION_CALL"
    assert "Điều 6" in result["policy_citation"]
    assert "Platinum" not in result["rm_action_guidance"]


@pytest.mark.parametrize("days", [16, -1, None])
def test_no_stale_renewal_outside_window(days):
    row = customer(days_to_next_maturity=days)
    result = decide(row, False, dict(AIDP, next_best_offer_code=RENEWAL))
    assert result["next_best_offer_code"] == PLATINUM
    assert result["next_best_action"] == "STANDARD_SALES_OUTREACH"
    assert result["score_source"] == "RULES"


def test_other_segment_still_gets_online_retention():
    result = decide(customer(segment="Mass"), False)
    assert result["next_best_offer_code"] == "VAB_TD_ONLINE"
    assert result["next_best_action"] == "PROACTIVE_RETENTION_CALL"


def test_product_specific_action_when_rm_selects_alternative():
    row = customer()
    card = action_for_offer(row, PLATINUM)
    assert card["next_best_action"] == "STANDARD_SALES_OUTREACH"
    assert "Platinum" in card["rm_action_guidance"] and "nợ xấu" in card["rm_action_guidance"]
    assert "Điều 3" in card["policy_citation"]
    loan = action_for_offer(row, "VAB_LOAN_FLEX")
    assert "Điều 7" in loan["policy_citation"]
    assert not action_for_offer(row, "VAB_BANCASSURANCE")["policy_citation"]


def test_aidp_supplies_matching_score_but_not_decision_text():
    row = customer(days_to_next_maturity=None)
    result = decide(row, False, AIDP)
    assert (result["propensity_score"], result["score_source"]) == (98, "AIDP")
    assert result["next_best_offer"] == AIDP["next_best_offer"]
    assert result["secondary_offer"] is None
    assert result["next_best_action"] == "STANDARD_SALES_OUTREACH"
    assert "Điều 3" in result["policy_citation"]
    assert decide(row, False, dict(AIDP, propensity_score="nan"))["score_source"] == "RULES"
    assert decide(row, False, dict(AIDP, cif="OTHER")) == decide(row, False)


def test_no_aidp_score_or_text_for_rejected_product():
    row = customer(credit_rating=None, days_to_next_maturity=None)
    result = decide(row, False, AIDP)
    assert _outcome(result) == _outcome(decide(row, False))
    # T02 + T06: missing credit rating for card potential returns COLLECT_INFORMATION / NO_OFFER (never default ONLINE)
    assert result["next_best_action"] == "COLLECT_INFORMATION"
    assert result["next_best_offer_code"] == "NO_OFFER"
    assert "Thiếu xếp hạng tín dụng" in result["rm_action_guidance"]
    assert result["propensity_score"] is None


@pytest.mark.parametrize("kind", ["incident", "cooling", "card", "followup"])
def test_block_has_precedence_over_aidp_and_open_lead(kind):
    row = customer(sales_block_kind=kind, sales_block_reason="test", sales_suppressed=1, open_lead_by_need={RENEWAL: "L1"})
    result = decide(row, False, AIDP)
    assert result["next_best_offer_code"] == "SUPPRESSED_NO_OFFER"
    assert result["secondary_offer"] is None
    assert (result["propensity_score"], result["score_source"]) == (0, "SUPPRESSED")
    assert result["next_best_action"] == ("POST_INCIDENT_FOLLOWUP_AND_RESUME_NBO" if kind == "followup" else "SERVICE_RECOVERY")


def test_open_lead_replaces_outreach_and_hides_secondary():
    result = decide(customer(open_lead_by_need={RENEWAL: "L1"}), False)
    assert result["next_best_offer_code"] == RENEWAL
    assert result["next_best_action"] == "FOLLOW_EXISTING_LEAD"
    assert "L1" in result["rm_action_guidance"]
    assert result["secondary_offer"] is None
    assert decide(customer(open_lead_by_need={PLATINUM: "L2"}), False)["secondary_offer"] is None
    assert "L3" in action_for_offer({"open_lead_by_need": {"LOAN": "L3"}}, "VAB_LOAN_SECURED")["rm_action_guidance"]


def test_unknown_insurance_never_creates_an_aidp_insurance_opportunity():
    row = customer(days_to_next_maturity=None, insurance_million=0)
    assert _outcome(decide(row, False, dict(AIDP, next_best_offer_code="VAB_BANCASSURANCE"))) == _outcome(decide(row, False))
