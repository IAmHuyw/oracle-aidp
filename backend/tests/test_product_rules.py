"""One set of product conditions for offers, opportunities and Leads (QA-06, QA-15, QA-20, BA-03, BA-11, BA-12)."""

import pytest

from app.modules.sales.opportunities import extract_customer_opportunities
from support import RM, add_card, add_deposit, client_as, lead_row, new_customer, run_sql, svc  # noqa: F401

CARDS = ("VAB_VISA_PLATINUM", "VAB_VISA_CLASSIC", "VAB_CREDIT_LIMIT_UP")
CREDIT = CARDS + ("VAB_LOAN_FLEX", "VAB_LOAN_SECURED")


def offer(cif):
    return svc.gold.row(cif)["next_best_offer_code"]


def create(cif, code, **body):
    return client_as(RM).post("/api/leads", json={"cif": cif, "product_code": code, **body})


def opportunities(cif):
    return {o["product_kpi"]: o["product_code"] for o in extract_customer_opportunities(svc.gold.row(cif))}


# --- credit products need a known rating (Điều 3, BA-03)

@pytest.mark.parametrize("rating", [None, "UNKNOWN", ""])
def test_without_a_rating_no_credit_product(new_customer, rating):
    cif = new_customer(segment="Priority", assets=2_500_000_000, rating=rating)
    row = svc.gold.row(cif)
    assert row["next_best_offer_code"] not in CREDIT
    assert "Thiếu xếp hạng tín dụng" in row["rm_action_guidance"]
    assert not {"Thẻ", "Vay"} & opportunities(cif).keys()
    for code in CREDIT:
        res = create(cif, code)
        if code == "VAB_CREDIT_LIMIT_UP":
            # T06 (F01): definite INELIGIBLE (no active card) takes precedence over UNKNOWN (missing rating)
            assert res.status_code == 400 and "thẻ tín dụng đang hoạt động" in res.json()["detail"], (code, res.text)
        else:
            assert res.status_code == 400 and "Thiếu xếp hạng tín dụng" in res.json()["detail"], (code, res.text)
    assert not run_sql("SELECT 1 FROM leads WHERE cif = %s", cif)


@pytest.mark.parametrize("rating,said", [(None, "Chưa có xếp hạng tín dụng"), ("AA", "nợ xấu chưa có dữ liệu")])
def test_the_reasons_do_not_claim_what_was_not_checked(new_customer, rating, said):
    cif = new_customer(segment="Priority", assets=2_500_000_000, rating=rating)
    res = client_as(RM).get(f"/api/customers/{cif}")
    assert said in res.text
    assert "đủ điều kiện Điều 3" not in res.text and "Đủ ĐK Visa" not in res.text


@pytest.mark.parametrize("rating", ["B", "C", "D", "E"])
def test_a_card_needs_at_least_bb(new_customer, rating):
    cif = new_customer(segment="Priority", assets=2_500_000_000, rating=rating)
    assert offer(cif) not in CARDS
    for code in CARDS[:2]:
        res = create(cif, code)
        assert res.status_code == 400 and "BB" in res.json()["detail"]


def test_a_bb_customer_still_gets_visa_classic(new_customer):
    cif = new_customer(segment="Mass", assets=372_000_000, age=54, rating="BB")
    assert offer(cif) == "VAB_VISA_CLASSIC"
    res = create(cif, "VAB_VISA_CLASSIC")
    assert res.status_code == 200, res.text


@pytest.mark.parametrize("age", [17, None])
def test_credit_needs_a_known_adult(new_customer, age):
    cif = new_customer(segment="Priority", assets=2_500_000_000, rating="AA", age=age)
    assert offer(cif) not in CREDIT and "Vay" not in opportunities(cif)
    for code in ("VAB_VISA_PLATINUM", "VAB_LOAN_SECURED"):
        res = create(cif, code)
        assert res.status_code == 400 and ("18 tuổi" if age else "ngày sinh") in res.json()["detail"]


@pytest.mark.parametrize("rating,assets,expected", [
    ("AA", 1_000_000_000, "VAB_VISA_PLATINUM"),
    ("A", 1_000_000_000, "VAB_VISA_PLATINUM"),
    ("AA", 999_999_999, "VAB_VISA_CLASSIC"),
    ("BB", 2_500_000_000, "VAB_VISA_CLASSIC"),
])
def test_platinum_needs_aa_or_a_and_one_billion(new_customer, rating, assets, expected):
    cif = new_customer(segment="Priority", assets=assets, rating=rating)
    assert offer(cif) == expected
    assert (create(cif, "VAB_VISA_PLATINUM").status_code == 200) is (expected == "VAB_VISA_PLATINUM")


# --- what the customer already has (BA-11, QA-20)

def test_a_card_the_customer_has_is_not_offered_again(new_customer):
    cif = new_customer(segment="Priority", assets=2_500_000_000, rating="AA")
    add_card(cif, "Thẻ tín dụng VietABank Visa Platinum")
    assert offer(cif) not in CARDS
    res = create(cif, "VAB_VISA_PLATINUM")
    assert res.status_code == 409 and "Visa Platinum" in res.json()["detail"]


def test_a_won_card_lead_counts_until_it_is_reversed(new_customer):
    cif = new_customer(segment="Priority", assets=2_500_000_000, rating="AA")
    lead_id = lead_row(cif, "VAB_VISA_PLATINUM", "CONVERTED")
    assert offer(cif) not in CARDS
    res = create(cif, "VAB_VISA_PLATINUM")
    assert res.status_code == 409 and lead_id in res.json()["detail"]
    run_sql("UPDATE leads SET status = 'REVERSED' WHERE lead_id = %s", lead_id)
    assert offer(cif) == "VAB_VISA_PLATINUM"


def test_a_closed_card_is_not_held_any_more(new_customer):
    cif = new_customer(segment="Mass", assets=300_000_000, rating="A")
    add_card(cif, status="CLOSED", limit=50_000_000, used=45_000_000)
    assert offer(cif) == "VAB_VISA_CLASSIC"  # before: a higher limit for the closed card
    assert create(cif, "VAB_CREDIT_LIMIT_UP").status_code == 400


def test_a_higher_limit_needs_a_card_in_use(new_customer):
    cif = new_customer(segment="Mass", assets=300_000_000, rating="BB")
    add_card(cif, limit=50_000_000, used=45_000_000)
    assert offer(cif) == "VAB_CREDIT_LIMIT_UP"
    assert create(cif, "VAB_CREDIT_LIMIT_UP").status_code == 200


# --- the Priority renewal package (Điều 6)

@pytest.mark.parametrize("segment,expected", [
    ("Priority", "VAB_TD_RENEWAL_VIP"), ("Affluent", "VAB_TD_RENEWAL_VIP"), ("Mass", "VAB_TD_ONLINE"), ("SME", "VAB_TD_ONLINE"),
])
def test_the_renewal_package_is_for_priority_and_affluent(new_customer, segment, expected):
    cif = new_customer(segment=segment, assets=800_000_000, rating="BB")
    add_deposit(cif, days=10)
    row = svc.gold.row(cif)
    assert (row["next_best_offer_code"], row["next_best_action"]) == (expected, "PROACTIVE_RETENTION_CALL")
    found = opportunities(cif)
    assert found["Deposit"] == found["Retention"] == expected
    assert create(cif, "VAB_TD_RENEWAL_VIP").status_code == (200 if expected == "VAB_TD_RENEWAL_VIP" else 400)


def test_nothing_to_renew(new_customer):
    res = create(new_customer(segment="Priority"), "VAB_TD_RENEWAL_VIP")
    assert res.status_code == 400 and "sổ tiết kiệm" in res.json()["detail"]


# --- one product list (QA-15, BA-12)

def test_an_unknown_product_is_refused(new_customer):
    cif = new_customer()
    res = create(cif, "SAN_PHAM_KHONG_CO", product_name="Kim cương")
    assert res.status_code == 400 and "danh mục" in res.json()["detail"]
    assert not run_sql("SELECT 1 FROM leads WHERE cif = %s", cif)


def test_the_code_decides_the_stored_name(new_customer):
    """A Classic Lead must not be named Platinum: the conditions were checked for Classic."""
    res = create(new_customer(rating="BB"), "vab_visa_classic", product_name="Visa Platinum")
    assert res.status_code == 200, res.text
    assert (res.json()["lead"]["product_code"], res.json()["lead"]["product_name"]) == (
        "VAB_VISA_CLASSIC", "Thẻ tín dụng Quốc tế VietABank Visa Classic",
    )


def test_two_loan_codes_are_one_need(new_customer):
    cif = new_customer()
    assert create(cif, "VAB_LOAN_FLEX").status_code == 200
    assert create(cif, "VAB_LOAN_SECURED").status_code == 409


# --- every source of offers (BA-15)

def test_an_aidp_offer_passes_the_same_conditions(new_customer, monkeypatch):
    allowed, refused = new_customer(segment="Priority", assets=2_500_000_000, rating="AA"), new_customer(rating=None)
    monkeypatch.setattr(svc.aidp, "recommendations", [
        {"cif": cif, "sales_suppressed": 0, "next_best_offer_code": "VAB_VISA_PLATINUM", "next_best_offer": "Platinum từ AIDP"}
        for cif in (allowed, refused)
    ])
    assert svc.gold.row(allowed)["next_best_offer"] == "Platinum từ AIDP"
    assert offer(refused) not in CREDIT


def test_the_offer_can_always_become_a_lead():
    """Whatever product the screen offers, the Lead check accepts (or a Lead is already open)."""
    checked = 0
    no_offer_seen = 0
    for row in svc.gold.rows():
        if row["sales_suppressed"]:
            continue
        codes = {o["product_code"] for o in extract_customer_opportunities(row) if o.get("can_create_lead")}
        if row.get("has_offer") and row["next_best_offer_code"] not in ("NO_OFFER", "SUPPRESSED_NO_OFFER"):
            codes.add(row["next_best_offer_code"])
        else:
            no_offer_seen += 1
        for code in codes:
            result = svc.check_lead_eligibility(row["cif"], code, "admin_vietabank")
            assert result["code"] in ("OK", "DUPLICATE_OPEN_LEAD", "CONTACT_POLICY_LIMIT"), (row["cif"], code, result["message"])
            checked += 1
    assert checked > 30
    assert no_offer_seen >= 1
