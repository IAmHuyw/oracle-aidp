"""Decision-to-portfolio checks using synthetic rows and in-memory query results."""

from unittest.mock import MagicMock, patch

import pytest

from app.modules.analytics.dashboard import DashboardService
from app.modules.customers.decision import ONLINE, PLATINUM, RENEWAL
from app.modules.sales.opportunities import aggregate_opportunity_groups, extract_customer_opportunities
from app.modules.sales.portfolio import PortfolioService


def customer(cif="C1", **changes):
    row = dict(
        cif=cif, full_name="Test", segment="Priority", branch_id="B1", branch_name="Test", rm_name="RM",
        total_assets=2_200_000_000, deposit_balance=1_000_000_000, casa_balance=1_200_000_000,
        credit_rating="A", loan_count=1, loan_remaining_balance=0, card_count=0, recon_status="OK",
        sales_suppressed=0, sales_block_kind=None, open_incident_count=0,
        next_maturity_date="2027-01-20", days_to_next_maturity=8, propensity_score=95,
        next_best_offer_code=RENEWAL, next_best_offer="Tái tục", next_best_action="PROACTIVE_RETENTION_CALL",
    )
    return {**row, **changes}


def portfolio(rows, *, leads=(), product_filter="ALL"):
    grants, gold, lead_service = MagicMock(), MagicMock(), MagicMock()
    grants.get_grant.return_value = {"branch_id": "B1"}
    gold.rows.return_value = rows
    lead_service.compute_sla.return_value = ("ON_TRACK", "Còn 24h")
    with patch("app.modules.sales.portfolio.pg_connect") as connect:
        conn = connect.return_value.__enter__.return_value
        conn.execute.return_value.fetchall.side_effect = [[], list(leads)]
        return PortfolioService(grants, MagicMock(), gold, lead_service).get_rm_portfolio("RM", product_filter)


@pytest.mark.parametrize("code", [RENEWAL, ONLINE])
def test_renewal_visible_in_two_filters_but_only_one_item(code):
    row = customer(next_best_offer_code=code)
    overall = portfolio([row])
    assert overall["total_opportunities"] == 1
    assert len(overall["opportunity_queue"]) == 1
    item = overall["opportunity_queue"][0]
    assert item["product_code"] == code
    for group in ("Deposit", "Retention"):
        assert next(g for g in overall["business_opportunities"] if g["key"] == group)["value"] == 1
        filtered = portfolio([row], product_filter=group)["opportunity_queue"]
        assert [(o["opp_id"], o["product_kpi"]) for o in filtered] == [(item["opp_id"], group)]


def test_dashboard_and_branch_count_same_unique_tasks():
    grants, gold = MagicMock(), MagicMock()
    grants.get_grant.return_value = {"branch_id": "B1"}
    gold.rows.return_value = [customer(), customer("C2"), customer("C3", branch_id="B2")]
    with patch("app.modules.analytics.dashboard.pg_connect") as connect:
        connect.return_value.__enter__.return_value.execute.return_value.fetchall.return_value = []
        result = DashboardService(grants, MagicMock(), MagicMock(), gold, MagicMock()).get_dashboard("RM")
    assert result["kpis"]["total_opportunities"] == 2
    assert result["branch_summary"][0]["opportunities"] == 2
    assert result["top_rms"][0]["opportunities"] == 2
    assert sum(x["value"] for x in result["opportunity_dist"]) == 2


def test_service_block_before_high_score_sales_in_both_queues():
    blocked = customer("C2", sales_suppressed=1, sales_block_kind="incident", open_incident_count=1,
                       next_best_offer_code="SUPPRESSED_NO_OFFER", sales_block_reason="Ticket open", propensity_score=0)
    pf = portfolio([customer(), blocked])
    assert [(o["cif"], o["can_create_lead"]) for o in pf["opportunity_queue"]] == [("C2", False), ("C1", True)]
    assert [w["type"] for w in pf["today"]["work_queue"]] == ["service", "maturity"]


def test_follow_primary_lead_once_and_hide_other_open_needs():
    row = customer(open_lead_by_need={RENEWAL: "L1", "LOAN": "L2", "VAB_CASA_GROWTH": "L3"},
                   next_best_action="FOLLOW_EXISTING_LEAD", loan_count=0, casa_balance=0)
    lead = {"cif": "C1", "lead_id": "L1", "status": "CONTACTED", "product_name": "Tái tục"}
    pf = portfolio([row], leads=[lead])
    assert not pf["opportunity_queue"]
    assert [w["item_key"] for w in pf["today"]["work_queue"]] == ["today:lead:L1"]


@pytest.mark.parametrize("amount", [0, 42, None])
def test_unknown_insurance_never_becomes_opportunity_or_portfolio_total(amount):
    pf = portfolio([customer(insurance_million=amount, insurance_known=False)])
    assert not any(o["product_code"] == "VAB_BANCASSURANCE" for o in pf["opportunity_queue"])
    assert not any(k["key"] == "insurance" for k in pf["kpi_targets"])


def test_aidp_score_for_deposit_does_not_follow_secondary_platinum():
    row = customer(score_source="AIDP", propensity_score=0, secondary_offer_code=PLATINUM)
    tasks, groups = aggregate_opportunity_groups([row])
    assert len(tasks) == sum(g["value"] for g in groups) == 2
    dep, card = tasks
    assert dep["score"] == 0 and card["score"] > 0
    assert card["product_code"] == PLATINUM and "đáo hạn" not in card["driver"]
    row["open_lead_by_need"] = {PLATINUM: "L1"}
    assert all(o["product_code"] != PLATINUM for o in extract_customer_opportunities(row))
