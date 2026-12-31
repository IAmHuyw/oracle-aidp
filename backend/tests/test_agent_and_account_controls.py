"""Controls set by an administrator must hold when an agent runs and when a session is reused."""

import json

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import main
from services import gateway, operations
from services.agent_service import VietABankAgentService
from services.db import pg_connect
from services.tool_registry import ToolPolicyGate

PASSWORD = "Test@12345"


def sql(query, *args):
    with pg_connect(bypass_rls=True) as db:
        db.execute(query, args)
        db.commit()


@pytest.fixture()
def accounts():
    made = []

    def make(name, **fields):
        body = {"target_username": name, "password": PASSWORD, "display_name": "Người kiểm thử", "role_name": "BRANCH_RM", "branch_id": "HN01", **fields}
        user, err = main.auth_svc.user_admin.create_user(body, "admin_vietabank")
        if user:
            made.append(name)
        return user, err

    yield make
    for name in made:
        sql("DELETE FROM app_users WHERE username=%s", name)
        sql("DELETE FROM data_grant WHERE username=%s", name)


@pytest.fixture()
def tool_roles():
    def save(**roles):
        value = {"overrides": {code: {"roles": r} for code, r in roles.items()}, "custom": []}
        sql("INSERT INTO ai_settings VALUES ('tool_registry_ext',%s) ON CONFLICT(key) DO UPDATE SET value=excluded.value", json.dumps(value))

    yield save
    sql("DELETE FROM ai_settings WHERE key='tool_registry_ext'")


def test_one_paused_tool_does_not_stop_the_agent():
    agent = {"id": "t", "status": "PUBLISHED", "tools": ["customer_profile_search", "policy_rag_search"]}
    operations.check_agent(agent, "u", "BRANCH_RM", {"policy_rag_search"})
    with pytest.raises(HTTPException) as stopped:
        operations.check_agent(agent, "u", "BRANCH_RM", set(agent["tools"]))
    assert stopped.value.status_code == 409


def test_tool_role_setting_is_enforced(tool_roles):
    tool_roles(customer_profile_search=["HO_ADMIN"])
    gate = ToolPolicyGate(main.data_svc, main.rag_svc)

    def run(username):
        return gate.execute(
            "customer_profile_search", {"cif": "200001"}, username, main.data_svc.get_grant(username),
            {"customer_profile_search"}, set(), {"id": "a", "short_name": "A"},
        )

    assert run("admin_vietabank")["ok"]
    refused = run("rm_hn01")
    assert not refused["ok"] and "Vai trò" in refused["result"]["message"]


def test_gateway_refusal_is_not_answered_from_the_database(monkeypatch):
    def refuse(*_, **__):
        raise gateway.GatewayBlocked("AI Gateway đã chặn câu hỏi.")

    monkeypatch.setattr(gateway, "generate", refuse)
    monkeypatch.setattr(main.ai_svc, "ai_mode", "GEMINI_LIVE")
    monkeypatch.setattr(main.ai_svc, "gemini_api_key", "fixture")
    result = VietABankAgentService(main.data_svc, main.rag_svc, main.ai_svc).run_turn("Hồ sơ khách CIF 200001", username="admin_vietabank", agent_id="general_rm")
    assert "AI Gateway đã chặn" in result["answer"]
    assert result["trace"]["stats"]["ai_mode"] == "GATEWAY_BLOCKED"
    assert not result["ui_cards"] and not result["action_card"] and not result["citations"]


def test_cut_off_answer_is_reported(monkeypatch):
    reply = {"candidates": [{"content": {"parts": [{"text": "1. Khách A\n2."}]}, "finishReason": "MAX_TOKENS"}]}
    monkeypatch.setattr(gateway, "generate", lambda *_, **__: httpx.Response(200, json=reply, request=httpx.Request("POST", "http://x")))
    monkeypatch.setattr(main.ai_svc, "ai_mode", "GEMINI_LIVE")
    monkeypatch.setattr(main.ai_svc, "gemini_api_key", "fixture")
    result = VietABankAgentService(main.data_svc, main.rag_svc, main.ai_svc).run_turn("Xin chào", username="admin_vietabank", agent_id="general_rm")
    assert "bị cắt" in result["answer"]
    assert result["steps"][-1]["status"] == "warn"


def test_tool_arguments_get_real_names_back(monkeypatch):
    reply = {"candidates": [{"content": {"parts": [{"functionCall": {"name": "lead_create_propose", "args": {"cif": "1", "notes": "Gọi cho [KH_1]"}}}]}}]}
    monkeypatch.setattr(gateway, "generate", lambda *_, **__: httpx.Response(200, json=reply, request=httpx.Request("POST", "http://x")))
    history = [{"role": "user", "parts": [{"functionResponse": {"name": "t", "response": {"full_name": "Trần Thị Bình"}}}]}]
    out = main.ai_svc.call_gemini_with_tools("", history, allow_pii_restore=False)
    assert out["function_calls"][0]["args"]["notes"] == "Gọi cho Trần Thị Bình"


def test_editing_a_user_keeps_units_and_confidential_right(accounts):
    accounts("kt_don_vi", org_unit_codes=["KCNTT"], can_read_confidential=True)
    updated, err = main.auth_svc.user_admin.update_user("kt_don_vi", {"display_name": "Tên mới"}, "admin_vietabank")
    assert not err
    assert (updated["org_unit_codes"], updated["can_read_confidential"]) == (["KCNTT"], True)


def test_branch_roles_need_a_branch(accounts):
    user, err = accounts("kt_toan_hang", branch_id="ALL")
    assert user is None and "chi nhánh cụ thể" in err


def test_password_reset_ends_open_sessions(accounts):
    accounts("kt_phien")
    token = main.auth_svc.authenticate("kt_phien", PASSWORD)["access_token"]
    assert main.auth_svc.verify_token(token)
    main.auth_svc.user_admin.reset_password("kt_phien", "Moi@12345", "admin_vietabank")
    assert main.auth_svc.verify_token(token) is None
    assert main.auth_svc.verify_token(main.auth_svc.authenticate("kt_phien", "Moi@12345")["access_token"])


def test_rm_cannot_reset_demo_data_over_http(accounts):
    accounts("kt_reset")
    token = main.auth_svc.authenticate("kt_reset", PASSWORD)["access_token"]
    client = TestClient(main.app)
    assert client.post("/api/kbm/reset-demo", headers={"Authorization": f"Bearer {token}"}).status_code == 403
