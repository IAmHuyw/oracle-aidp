"""The eight agent tools: what they return, what they refuse, and what they show on screen."""

import json
from datetime import date, datetime, timedelta
from unittest.mock import Mock

import pytest

import main
import support
from app.modules.customers.sales_block import evaluate
from routers import operations as operations_routes
from services import kbm_client, operations
from services.agent_registry_service import AgentRegistryService
from services.agent_service import VietABankAgentService
from services.db import pg_connect
from services.tool_registry import (
    PRODUCT_CATALOG,
    TOOL_LABELS,
    ToolPolicyGate,
    get_gemini_function_declarations,
    resolve_product,
)
from support import new_customer  # noqa: F401

ADMIN = "admin_vietabank"
AGENT = {"id": "general_rm", "agent_id": "general_rm", "short_name": "RM", "kb_scope": "ALL"}
CIF = "990001"
svc = main.data_svc


def call(tool, args, user=ADMIN):
    gate = ToolPolicyGate(svc, None)
    return gate.execute(tool, args, user, svc.get_grant(user), set(TOOL_LABELS), set(), AGENT)


def run_sql(sql, *args):
    with pg_connect(bypass_rls=True) as db:
        cur = db.execute(sql, args or None)
        rows = cur.fetchall() if cur.description else []
        db.commit()
    return rows


def remove_customer():
    for table in ("c360_reeval_events", "c360_current_decisions", "customer_consent", "lead_events", "leads", "interaction_history", "deposit_account", "core_customer", "customer_master"):
        run_sql(f"DELETE FROM {table} WHERE cif = %s", CIF)
    run_sql("DELETE FROM ai_proposals WHERE cif = %s", CIF)


@pytest.fixture
def customer(monkeypatch):
    """A clean SME customer of HN01, removed afterwards."""
    monkeypatch.setattr("services.tool_registry.kbm_search", lambda **_: {"status": "OK", "hits": []})
    remove_customer()
    run_sql(
        """INSERT INTO customer_master (cif, full_name, age, branch_id, branch_name, segment, rm_name, total_assets)
           VALUES (%s, 'Khách kiểm thử', 40, 'HN01', 'Hà Nội', 'SME', 'RM', 900000000)""",
        CIF,
    )
    run_sql(
        """INSERT INTO core_customer (cif, credit_rating, branch_id, total_balance)
           VALUES (%s, 'A', 'HN01', 900000000)""",
        CIF,
    )
    run_sql(
        """INSERT INTO customer_consent (consent_id, cif, branch_id, purpose, channel, status, source, updated_by)
           VALUES ('CNS-AGENT-990001', %s, 'HN01', 'MARKETING', 'ALL', 'GRANTED', 'TEST_FIXTURE', 'pytest')""",
        CIF,
    )
    yield CIF
    remove_customer()


def add_incident(notes, id_=990001):
    run_sql(
        """INSERT INTO interaction_history (interaction_id, cif, interaction_date, channel, purpose, notes)
           VALUES (%s, %s, CURRENT_DATE, 'CRM', 'Nuốt thẻ', %s)""",
        id_, CIF, notes,
    )


def add_deposit(id_, days):
    run_sql(
        """INSERT INTO deposit_account (account_id, cif, product_name, balance, maturity_date, status)
           VALUES (%s, %s, 'Tiết kiệm', 100000000, %s, 'ACTIVE')""",
        id_, CIF, date.today() + timedelta(days=days),
    )


# --- 48 hours after an incident, then a call to the customer

def test_closed_incident_blocks_sales_until_the_customer_is_satisfied(customer):
    add_incident("[TICKET:TS-1 | STATUS:OPEN] lỗi")
    assert call("lead_create_propose", {"cif": CIF})["result"]["status"] == "BLOCKED_ARTICLE_11"

    done, err = svc.close_incident(CIF, "TS-1", "đã xong", False, ADMIN)
    assert not err and done["sla_resumed"] is False
    blocked = call("lead_create_propose", {"cif": CIF})
    assert blocked["result"]["status"] == "BLOCKED_ARTICLE_11"
    assert "48 giờ" in blocked["result"]["sales_block_reason"]
    nbo = call("nbo_nba_recommend", {"cif": CIF})["result"]
    assert nbo["sales_suppressed"] == 1 and nbo["propensity_score"] == 0
    assert call("customer_profile_search", {"cif": CIF})["result"]["sales_suppressed"] == 1
    lead, err = svc.create_lead(CIF, ADMIN, "VAB_TD_ONLINE", "Tiết kiệm", "")
    assert lead is None and "48 giờ" in err

    past = (datetime.now() - timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M")
    run_sql("UPDATE interaction_history SET notes = regexp_replace(notes, 'UNTIL:.{16}', %s) WHERE cif = %s", f"UNTIL:{past}", CIF)
    waiting = call("lead_create_propose", {"cif": CIF})  # 48 hours alone are not enough any more (decision 4)
    assert waiting["result"]["status"] == "BLOCKED_ARTICLE_11" and "gọi hỏi thăm" in waiting["result"]["sales_block_reason"]
    profile = call("customer_profile_search", {"cif": CIF})["result"]
    assert (profile["sales_suppressed"], profile["post_incident_ready"]) == (1, 1)
    assert svc.record_followup(CIF, True, "Khách hài lòng", ADMIN)[1] is None
    assert call("lead_create_propose", {"cif": CIF})["ok"]
    profile = call("customer_profile_search", {"cif": CIF})["result"]
    assert (profile["sales_suppressed"], profile["post_incident_ready"]) == (0, 0)


def test_the_wait_cannot_be_skipped(customer):
    """Điều 12 has no exception (QA-02). Before, this reopened sales at once."""
    add_incident("[TICKET:TS-1 | STATUS:OPEN] lỗi")
    done, err = svc.close_incident(CIF, "TS-1", "đã xong", True, ADMIN)
    assert done is None and "48 giờ" in err
    assert call("lead_create_propose", {"cif": CIF})["result"]["status"] == "BLOCKED_ARTICLE_11"


def test_open_lead_cannot_advance_while_waiting(customer):
    lead, err = svc.create_lead(CIF, ADMIN, "VAB_TD_ONLINE", "Tiết kiệm", "")
    assert not err
    add_incident(f"[TICKET:TS-1 | STATUS:CLOSED | COOLING_OFF_UNTIL:{datetime.now() + timedelta(hours=5):%Y-%m-%d %H:%M}]")
    moved, err = svc.update_lead_status(lead["lead_id"], "CONTACTED", "rm_hn01")
    assert moved is None and "48 giờ" in err
    row = next(x for x in svc.list_leads(ADMIN) if x["lead_id"] == lead["lead_id"])
    assert row["is_suppressed"] and row["sla_status"] == "PAUSED"


def test_the_customer_list_and_the_live_check_agree():
    listed = {r["cif"] for r in svc.gold.rows() if r["sales_suppressed"]}
    live = {
        r["cif"] for r in run_sql("SELECT cif FROM customer_master")
        if svc.tool_check_live_compliance(r["cif"], ADMIN)[0]["sales_suppressed"]
    }
    assert listed == live and listed


def test_an_open_incident_outranks_a_wait():
    now = datetime(2026, 12, 25, 9)
    rows = [
        {"notes": "[TICKET:A | STATUS:CLOSED | COOLING_OFF_UNTIL:2026-12-26 09:00]", "purpose": "x"},
        {"notes": "[TICKET:B | STATUS:OPEN]", "purpose": "y"},
    ]
    assert evaluate(rows, False, now)["open_ticket_id"] == "B"
    assert evaluate(rows[:1], False, now)["cooling_off_until"] == "2026-12-26 09:00"
    assert evaluate(rows[:1], False, now + timedelta(days=1))["sales_block_kind"] == "followup"
    assert evaluate([], True, now)["sales_block_reason"] == "Thẻ còn bị giữ tại ATM"


def test_chat_card_shows_the_block_whatever_tool_was_used(customer):
    add_incident(f"[TICKET:TS-1 | STATUS:CLOSED | COOLING_OFF_UNTIL:{datetime.now() + timedelta(hours=5):%Y-%m-%d %H:%M}]")
    state = svc.tool_check_live_compliance(CIF, ADMIN)[0]
    holdings = call("holdings_and_cards_lookup", {"cif": CIF})["result"]
    for outputs, info in (({"holdings_and_cards_lookup": holdings}, None), ({}, {"cif": CIF, "full_name": "Khách"})):
        cards, _ = VietABankAgentService._build_ui_cards_and_followups(outputs, info, None, None, state)
        by_type = {c["type"]: c for c in cards}
        assert by_type.get("customer_summary", {"sales_suppressed": True})["sales_suppressed"] is True
        assert [s["state"] for s in by_type["incident_stepper"]["steps"]] == ["done", "active", "pending"]


# --- maturity dates

def test_maturity_counts_from_today_and_skips_past_dates(customer):
    add_deposit("T-PAST", -3)
    assert call("nbo_nba_recommend", {"cif": CIF})["result"]["days_to_next_maturity"] is None
    add_deposit("T-NEXT", 6)
    assert call("nbo_nba_recommend", {"cif": CIF})["result"]["days_to_next_maturity"] == 6
    rows = call("portfolio_analytics_query", {"filter_type": "maturing_15d", "segment": "SME", "limit": 25})["result"]["rows"]
    assert {r["cif"]: r["days_to_next_maturity"] for r in rows}[CIF] == 6


# --- lead proposal

@pytest.mark.parametrize("code", [p["code"] for p in PRODUCT_CATALOG])
def test_every_product_can_be_confirmed(new_customer, code):  # noqa: F811
    """The card, the stored proposal and the confirmation must carry the same product name."""
    cif = new_customer(segment="Priority", assets=2_500_000_000, rating="AA")  # qualifies for the whole catalogue
    support.add_card(cif, "VietABank Credit Nội địa Chuẩn")
    support.add_deposit(cif, days=60)
    card = call("lead_create_propose", {"cif": cif, "product_code": code})["action_card"]
    agent = AgentRegistryService(svc).get_agent("general_rm")
    operations.propose(card, agent, ADMIN)
    chosen = next(p for p in card["products"] if p["code"] == card["suggested_product_code"])
    lead, err = svc.create_lead(cif, ADMIN, chosen["code"], chosen["name"], "", request_id=card["request_id"])
    assert not err and lead["product_code"] == code


@pytest.mark.parametrize("nbo", ["VAB_VISA_PLATINUM", "VAB_VISA_CLASSIC", "VAB_TD_RENEWAL_VIP", "VAB_TD_ONLINE", "VAB_CREDIT_LIMIT_UP"])
def test_default_product_uses_the_catalog_name(nbo):
    picked = resolve_product(None, None, {"next_best_offer_code": nbo, "next_best_offer": "tên khác"})
    assert picked in PRODUCT_CATALOG


def test_product_name_decides_the_code():
    assert resolve_product("", "Thẻ Visa Classic", {"next_best_offer_code": "VAB_VISA_PLATINUM"})["code"] == "VAB_VISA_CLASSIC"
    assert resolve_product("VAB_TD_ONLINE", "Visa Platinum", {})["name"] == "Tiết kiệm Online VietABank lãi suất ưu đãi"
    assert resolve_product("", "Visa Platinum hoặc Classic", {}) is None


def test_unknown_product_is_refused_with_the_valid_codes(customer):
    res = call("lead_create_propose", {"cif": CIF, "product_code": "VAB_KHONG_CO"})
    assert not res["ok"] and not res.get("action_card")
    assert "VAB_VISA_CLASSIC" in res["result"]["message"]


# --- arguments

@pytest.mark.parametrize("tool,args", [
    ("interaction_history_lookup", {"cif": "200001", "limit": "tất cả"}),
    ("portfolio_analytics_query", {"limit": "mười"}),
    ("portfolio_analytics_query", {"filter_type": "lowest"}),
    ("portfolio_analytics_query", {"segment": "VIP"}),
    ("policy_rag_search", {"query": "thẻ", "top_k": "năm"}),
])
def test_bad_arguments_are_reported_not_raised(tool, args):
    assert call(tool, args)["result"]["error"] == "INVALID_PARAMETERS"


def test_portfolio_accepts_text_numbers_and_false():
    data = call("portfolio_analytics_query", {"limit": "3", "ascending": "false", "segment": "sme"})["result"]
    assets = [float(r["total_assets"]) for r in data["rows"]]
    assert len(assets) == 3 and assets == sorted(assets, reverse=True)
    assert {r["segment"] for r in data["rows"]} == {"SME"}


def test_portfolio_declares_every_segment_in_the_data():
    params = get_gemini_function_declarations({"portfolio_analytics_query"})[0]["parameters"]["properties"]
    assert {r["segment"] for r in run_sql("SELECT DISTINCT segment FROM customer_master")} <= set(params["segment"]["enum"])


@pytest.mark.parametrize("tool,args", [
    ("customer_profile_search", {"cif": "200001"}),
    ("holdings_and_cards_lookup", {"cif": "200001"}),
    ("interaction_history_lookup", {"cif": "200001"}),
    ("portfolio_analytics_query", {"limit": 5}),
    ("portfolio_analytics_query", {"filter_type": "maturing_15d", "segment": "SME"}),
    ("portfolio_analytics_query", {"filter_type": "suppressed", "branch_filter": "HN01"}),
])
@pytest.mark.parametrize("user", [ADMIN, "rm_hn01"])
def test_sql_shown_to_the_user_runs_and_matches(tool, args, user):
    res = call(tool, args, user)
    rows = run_sql(res["trace_event"]["sql"])
    if tool == "portfolio_analytics_query":
        assert sorted(r["cif"] for r in rows) == sorted(r["cif"] for r in res["result"]["rows"])


# --- document list and registry screen

def test_document_list_ignores_accents(monkeypatch):
    docs = [
        {"doc_id": 1, "doc_code": "A-1", "title": "quy trinh the tin dung"},
        {"doc_id": 2, "doc_code": "A-2", "title": "Quy định thẻ tín dụng"},
        {"doc_id": 3, "doc_code": "A-3", "title": "Lãi suất theo kỳ hạn", "tags": ["tiền gửi"]},
    ]
    http = Mock()
    http.get.return_value = Mock(status_code=200, json=lambda: {"documents": docs})
    monkeypatch.setattr(kbm_client, "_get_kbm_client", lambda: http)
    monkeypatch.setattr(kbm_client, "hub_docs_for", lambda *_: {})

    def found(q):
        return [d["doc_id"] for d in kbm_client.kbm_list_documents(user={"username": ADMIN, "role_name": "HO_ADMIN"}, q=q)["documents"]]

    assert found("thẻ") == found("the") == found("tín dụng") == [1, 2]
    assert found("A-3") == found("tiền gửi") == [3]
    assert found("") == [1, 2, 3] and found("bảo mật") == []


def test_registry_lists_agents_that_get_the_document_list_with_search():
    tools = {t["code"]: t for t in operations_routes.tools(user=None)}
    with_search = {
        a["name"] for a in run_sql("SELECT name, tools_json FROM ai_agents") if "policy_rag_search" in json.loads(a["tools_json"])
    }
    assert set(tools["kb_list_documents"]["agents"]) == with_search and with_search
