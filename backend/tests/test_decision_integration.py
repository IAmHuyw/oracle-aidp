"""PostgreSQL regressions across Gold, RM, Agent and the Lead write boundary."""

from app.modules.customers.decision import PLATINUM, RENEWAL
from app.modules.sales.opportunities import aggregate_opportunity_groups
from services.tool_registry import TOOL_LABELS, ToolPolicyGate, resolve_product
from support import RM, add_deposit, add_interaction, client_as, lead_row, new_customer, svc  # noqa: F401


def agent(tool, cif, **args):
    return ToolPolicyGate(svc, None).execute(
        tool, {"cif": cif, **args}, RM, svc.get_grant(RM), set(TOOL_LABELS), set(), {"id": "general_rm"}
    )


def test_select_secondary_product_keeps_its_own_action(new_customer):
    cif = new_customer(segment="Priority", assets=2_200_000_000)
    add_deposit(cif, days=8)
    row = svc.gold.row(cif)
    assert (row["next_best_offer_code"], row["secondary_offer_code"]) == (RENEWAL, PLATINUM)
    assert row["next_best_action"] == "PROACTIVE_RETENTION_CALL"
    tasks, _ = aggregate_opportunity_groups([row])
    assert len([task for task in tasks if task["product_code"] == RENEWAL]) == 1
    proposal = agent("lead_create_propose", cif, product_code=PLATINUM)
    assert "Platinum" in proposal["action_card"]["default_notes"]
    res = client_as(RM).post("/api/leads", json={"cif": cif, "product_code": PLATINUM})
    assert res.status_code == 200
    lead = res.json()["lead"]
    assert lead["action_type"] == "STANDARD_SALES_OUTREACH"
    assert "Platinum" in lead["notes"] and "tái tục" not in lead["notes"]
    assert svc.gold.row(cif)["secondary_offer"] is None


def test_open_lead_changes_action_not_permissions(new_customer):
    cif = new_customer(segment="Priority", assets=2_200_000_000)
    add_deposit(cif, days=8)
    existing = lead_row(cif, RENEWAL)
    result = agent("nbo_nba_recommend", cif)
    assert result["recommended_product"] is None
    assert result["result"]["next_best_action"] == "FOLLOW_EXISTING_LEAD"
    assert existing in result["result"]["rm_action_guidance"]
    profile = client_as(RM).get(f"/api/customers/{cif}").json()["profile"]
    assert profile["next_best_action"] == "FOLLOW_EXISTING_LEAD"
    assert "open_lead_by_need" not in profile
    tasks, _ = aggregate_opportunity_groups([svc.gold.row(cif)])
    assert not any(task["product_code"] == RENEWAL for task in tasks)
    assert client_as(RM).post("/api/leads", json={"cif": cif, "product_code": RENEWAL}).status_code == 409
    add_interaction(cif, "[TICKET:INC-1 | STATUS:OPEN] lỗi")
    assert svc.gold.row(cif)["next_best_action"] == "SERVICE_RECOVERY"


def test_agent_uses_block_basis_even_without_retrieval(new_customer, monkeypatch):
    cif = new_customer()
    add_interaction(cif, "[TICKET:INC-2 | STATUS:CLOSED | COOLING_OFF_PASSED:TRUE] lỗi")
    def unexpected_search(**kwargs):
        raise AssertionError("Decision evidence must come from the blocking rule")
    monkeypatch.setattr("services.tool_registry.kbm_search", unexpected_search)
    result = agent("lead_create_propose", cif)
    assert result["blocked"] and not result["citations"]
    assert result["result"]["policy_basis"]["is_demo"]
    assert "Điều 12 khoản 2, trang 4" in result["action_card"]["rule"]
    assert "Điều 11" not in result["result"]["message"]


def test_agent_never_invents_a_default_product():
    assert resolve_product(None, None, {}) is None
    assert resolve_product(None, None, {"next_best_offer_code": "SUPPRESSED_NO_OFFER"}) is None


def test_feedback_uses_the_selected_product_name(new_customer):
    cif = new_customer(segment="Priority", assets=2_200_000_000)
    add_deposit(cif, days=8)
    response = client_as(RM).post("/api/recommendations/feedback", json={
        "cif": cif, "action_type": "ACCEPTED", "product_code": PLATINUM,
    })
    assert response.status_code == 200
    feedback = response.json()["feedback"]
    assert feedback["product_code"] == PLATINUM
    assert "Platinum" in feedback["product_name"]
