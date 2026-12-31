"""T00, B02-B04, C02, E03 API parity & regression tests with fixed clocks and fake CIFs."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from app.modules.customers.aidp_adapter import candidate_index
from app.modules.sales.opportunities import extract_customer_opportunities
from services.tool_registry import TOOL_LABELS, ToolPolicyGate
from support import (  # noqa: F401
    ADMIN,
    RM,
    add_card,
    add_deposit,
    client_as,
    new_customer,
    run_sql,
    svc,
)

FIXED_NOW = datetime(2026, 12, 30, 2, 0, tzinfo=timezone.utc)


def _agent(tool, cif, **args):
    return ToolPolicyGate(svc, None).execute(
        tool, {"cif": cif, **args}, RM, svc.get_grant(RM), set(TOOL_LABELS), set(), {"id": "general_rm"}
    )


def test_t00_positive_control_active_maturing_consented_customer_still_gets_valid_nba_nbo(new_customer):
    """Positive control: fixes must never over-block genuine eligible & consented opportunities."""
    cif = new_customer(segment="Priority", assets=2_200_000_000, rating="A", consent="GRANTED")
    add_deposit(cif, days=8, balance=1_500_000_000)

    row = svc.gold.row(cif)
    assert row["next_best_action"] == "PROACTIVE_RETENTION_CALL"
    assert row["next_best_offer_code"] == "VAB_TD_RENEWAL_VIP"
    assert row["has_offer"] is True
    assert row["offer_id"] is not None
    assert row["contact_policy_status"] == "ALLOWED"
    assert row["propensity_score"] is not None and row["propensity_score"] >= 80

    # Detail, List, CSV, Portfolio, and Agent all agree for the same CIF (E03)
    client = client_as(RM)
    detail = client.get(f"/api/customers/{cif}").json()["profile"]
    listed = next(c for c in client.get(f"/api/customers?search={cif}").json()["customers"] if c["cif"] == cif)
    csv_text = client.get(f"/api/customers/export?cifs={cif}").text
    agent_nbo = _agent("nbo_nba_recommend", cif)["result"]

    assert detail["next_best_action"] == listed["next_best_action"] == agent_nbo["next_best_action"] == "PROACTIVE_RETENTION_CALL"
    assert detail["next_best_offer_code"] == listed["next_best_offer_code"] == agent_nbo["next_best_offer_code"] == "VAB_TD_RENEWAL_VIP"
    assert "PROACTIVE_RETENTION_CALL" in csv_text


def test_b02_high_asset_customer_with_no_signals_never_creates_score_88_sales_work(new_customer):
    cif = new_customer(segment="Priority", assets=2_500_000_000, rating="AA", consent="GRANTED")
    # Already owns Platinum card with low utilization, no deposit maturing -> NO demand signals
    add_card(cif, card_type="Thẻ tín dụng VietABank Visa Platinum", status="ACTIVE", limit=200_000_000, used=10_000_000)
    run_sql("UPDATE core_customer SET total_balance = 2500000000 WHERE cif = %s", cif)
    run_sql("UPDATE crm_customer SET crm_balance = 2500000000 WHERE cif = %s", cif)

    row = svc.gold.row(cif)
    assert row["next_best_action"] == "NO_ACTION"
    assert row["next_best_offer_code"] == "NO_OFFER"
    assert row["has_offer"] is False
    assert row["propensity_score"] is None

    # Portfolio today queue must NOT invent a score >= 88 opportunity task
    pf = client_as(RM).get("/api/rm-portfolio").json()
    assert not [w for w in pf["today"]["work_queue"] if w["cif"] == cif and w["type"] == "opportunity"]

    # Agent must NOT invent a recommended product
    ag = _agent("nbo_nba_recommend", cif)
    assert ag["recommended_product"] is None
    assert ag["result"]["next_best_action"] == "NO_ACTION"
    assert ag["result"]["propensity_score"] is None

    # CSV must NOT show a fake sales score
    csv_lines = client_as(RM).get(f"/api/customers/export?cifs={cif}").text.strip().splitlines()
    assert len(csv_lines) == 2
    assert "NO_ACTION" in csv_lines[1]
    assert "VAB_TD_ONLINE" not in csv_lines[1]


def test_b04_closed_deposit_never_triggers_renewal_even_with_stale_aidp_candidate(new_customer, monkeypatch):
    cif = new_customer(segment="Priority", assets=2_200_000_000, rating="A", consent="GRANTED")
    add_card(cif, card_type="Thẻ tín dụng VietABank Visa Platinum", status="ACTIVE", limit=200_000_000, used=10_000_000)
    # Deposit D1 is CLOSED (already settled), D2 matures in 70 days (outside 15d window)
    run_sql(
        """INSERT INTO deposit_account (account_id, cif, product_name, balance, maturity_date, status, branch_id)
           VALUES ('D-CLOSED', %s, 'Tiết kiệm', 1000000000, %s, 'CLOSED', 'HN01'),
                  ('D-FAR', %s, 'Tiết kiệm', 1000000000, %s, 'ACTIVE', 'HN01')""",
        cif, date.today() + timedelta(days=5), cif, date.today() + timedelta(days=70),
    )
    now = datetime.now(timezone.utc)
    stale_renewal = [
        dict(
            contract_version="v1", cif=cif, as_of=now.isoformat(),
            expires_at=(now + timedelta(hours=12)).isoformat(), dq_status="PASS",
            candidate_id="9" * 64, priority=0, product_code="VAB_TD_RENEWAL_VIP",
        )
    ]
    monkeypatch.setattr(svc.aidp, "recommendations", stale_renewal)
    row = svc.gold.row(cif)
    assert row["next_best_offer_code"] != "VAB_TD_RENEWAL_VIP"
    assert row["next_best_action"] != "PROACTIVE_RETENTION_CALL"


def test_c02_debit_and_closed_cards_never_trigger_credit_limit_up(new_customer):
    cif = new_customer(segment="Mass", assets=50_000_000, rating="A", consent="GRANTED")
    # Visa Debit with high ratio + CLOSED credit card with 95% ratio + ACTIVE credit card with only 20% ratio
    add_card(cif, card_type="Thẻ Visa Debit Quốc tế", status="ACTIVE", limit=10_000_000, used=9_500_000)
    add_card(cif, card_type="Thẻ tín dụng VietABank Visa Classic", status="CLOSED", limit=50_000_000, used=48_000_000)
    add_card(cif, card_type="Thẻ tín dụng VietABank Visa Classic", status="ACTIVE", limit=50_000_000, used=10_000_000)

    row = svc.gold.row(cif)
    assert row["has_credit_card"] == 1
    assert float(row["max_card_utilization"]) == 0.2
    assert row["next_best_offer_code"] != "VAB_CREDIT_LIMIT_UP"
    assert not any(o["product_code"] == "VAB_CREDIT_LIMIT_UP" for o in extract_customer_opportunities(row))
