"""The user is always the one who logged in, whatever the request body or its Content-Type says (QA-01)."""

import json

import pytest

import main
from services.agent_service import VietABankAgentService
from support import ADMIN, ANALYST, RM, client_as, last_audit, new_customer, run_sql  # noqa: F401

JSON_VARIANTS = [
    ("application/json", "utf-8"),
    ("application/vnd.api+json", "utf-8"),
    ("application/problem+json; charset=utf-8", "utf-8"),
    ("application/json; charset=utf-16", "utf-16"),
]


def send(user, method, path, body, content_type="application/vnd.api+json", encoding="utf-8"):
    data = json.dumps({**body, "username": ADMIN}).encode(encoding)
    return client_as(user).request(method, path, content=data, headers={"Content-Type": content_type})


@pytest.mark.parametrize("content_type,encoding", JSON_VARIANTS)
@pytest.mark.parametrize("path,body", [
    ("/api/customers/bulk-note", {"note": "QA [STATUS:OPEN]"}),
    ("/api/customers/bulk-assign-rm", {"rm_name": "Người khác"}),
    ("/api/customers/{cif}/care-plan", {"title": "x", "steps": ["y"]}),
])
def test_read_only_user_cannot_borrow_the_admin_name(new_customer, path, body, content_type, encoding):
    cif = new_customer()
    res = send(ANALYST, "POST", path.format(cif=cif), {"cifs": [cif], **body}, content_type, encoding)
    assert res.status_code == 403, res.text
    assert not run_sql("SELECT 1 FROM interaction_history WHERE cif = %s", cif)


def test_rm_cannot_reassign_customers_as_admin(new_customer):
    cif = new_customer()
    assert send(RM, "POST", "/api/customers/bulk-assign-rm", {"cifs": [cif], "rm_name": "Người khác"}).status_code == 403
    assert run_sql("SELECT rm_name FROM customer_master WHERE cif = %s", cif)[0]["rm_name"] == "Nguyễn Thu Hà"


def test_audit_log_names_the_real_user(new_customer):
    cif = new_customer()
    assert send(RM, "POST", "/api/customers/bulk-note", {"cifs": [cif], "note": "Gọi hỏi thăm"}).status_code == 200
    row = last_audit("BULK_NOTE", cif)
    assert (row["username"], row["role_name"]) == (RM, "BRANCH_RM")


def test_agent_belongs_to_the_session_user():
    res = send(RM, "POST", "/api/agent/agents", {"name": "Agent kiểm thử danh tính", "system_prompt": "Trả lời ngắn gọn.", "tools": ["policy_rag_search"]})
    assert res.status_code == 200, res.text
    agent_id = res.json()["agent"]["agent_id"]
    try:
        assert run_sql("SELECT created_by FROM ai_agents WHERE agent_id = %s", agent_id)[0]["created_by"] == RM
    finally:
        run_sql("DELETE FROM ai_agents WHERE agent_id = %s", agent_id)


def test_chat_and_feedback_run_as_the_session_user(monkeypatch):
    seen = []
    monkeypatch.setattr(VietABankAgentService, "run_turn", lambda self, **kw: seen.append(kw["username"]) or {"answer": ""})
    monkeypatch.setattr(main.data_svc.audit, "record_ai_feedback", lambda event_id, rating, username: seen.append(username) or {})
    monkeypatch.setattr(main.data_svc, "record_ai_feedback", main.data_svc.audit.record_ai_feedback, raising=False)
    send(ANALYST, "POST", "/api/agent/chat", {"question": "xin chào"})
    send(ANALYST, "POST", "/api/agent/feedback", {"event_id": 1, "rating": 1})
    assert seen == [ANALYST, ANALYST]


def test_only_login_accepts_a_username():
    """An endpoint added later must not read the acting user from the request either."""
    spec = main.app.openapi()
    offenders = []
    for path, operations in spec["paths"].items():
        for method, op in operations.items():
            fields = {p["name"] for p in op.get("parameters", [])}
            for media in op.get("requestBody", {}).get("content", {}).values():
                name = media["schema"].get("$ref", "").rsplit("/", 1)[-1]
                fields |= set(spec["components"]["schemas"].get(name, media["schema"]).get("properties", {}))
            if "username" in fields:
                offenders.append(f"{method.upper()} {path}")
    assert offenders == ["POST /api/auth/login"]
