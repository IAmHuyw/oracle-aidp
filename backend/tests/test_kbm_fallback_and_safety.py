"""Unit tests for Task P0.1: KBM zero-hit / offline safety (zero fallback to local demo PolicyRAG)."""

from __future__ import annotations

from unittest.mock import MagicMock

from services import tool_registry
from services.tool_registry import ToolPolicyGate


def _make_gate():
    data_svc = MagicMock()
    rag_svc = MagicMock()
    rag_svc.retrieve.return_value = [
        {"title": "Điều 11. Demo", "page": 4, "score": 15.0, "content": "Demo PDF text"}
    ]
    return ToolPolicyGate(data_svc, rag_svc), rag_svc, data_svc


def test_policy_rag_search_zero_hits_does_not_fallback_to_local_pdf(monkeypatch):
    gate, rag_svc, _ = _make_gate()
    monkeypatch.setattr(
        tool_registry,
        "kbm_search",
        lambda **kwargs: {
            "status": "OK",
            "hits": [],
            "rag_trace": [{"step": "ACL Filter", "detail": "0 hits", "ms": 2}],
            "effective_departments": ["NHBL", "TOAN_HANG"],
            "embedding_model": "gemini-embedding-001",
            "abstention_reason": "NO_CANDIDATES",
        },
    )

    res = gate.execute(
        tool_name="policy_rag_search",
        args={"query": "Quy chế bảo mật mật KCNTT"},
        username="rm_hn01",
        grant={"username": "rm_hn01", "role_name": "BRANCH_RM", "branch_id": "HN01", "can_view_pii": 1},
        allowed_tools={"policy_rag_search"},
        manually_disabled=set(),
        agent={"id": "general_rm", "agent_id": "general_rm", "short_name": "RM", "kb_scope": "ALL"},
    )

    assert rag_svc.retrieve.call_count == 0
    assert res["ok"] is True
    assert res["citations"] == []
    assert res["result"]["matched_count"] == 0
    assert res["result"]["status"] == "NO_MATCH"


def test_policy_rag_search_kbm_offline_returns_safe_unavailable_error(monkeypatch):
    gate, rag_svc, _ = _make_gate()
    monkeypatch.setattr(
        tool_registry,
        "kbm_search",
        lambda **kwargs: {
            "status": "UNAVAILABLE",
            "error": "Connection refused",
            "hits": [],
            "rag_trace": [],
        },
    )

    res = gate.execute(
        tool_name="policy_rag_search",
        args={"query": "Quy định bảo lãnh KHDN"},
        username="admin_vietabank",
        grant={"username": "admin_vietabank", "role_name": "HO_ADMIN", "branch_id": "ALL", "can_view_pii": 1},
        allowed_tools={"policy_rag_search"},
        manually_disabled=set(),
        agent={"id": "general_rm", "agent_id": "general_rm", "short_name": "RM", "kb_scope": "ALL"},
    )

    assert rag_svc.retrieve.call_count == 0
    assert res["ok"] is False
    assert res["citations"] == []
    assert res["result"]["error"] == "KBM_UNAVAILABLE"


def test_lead_blocked_article_11_does_not_call_local_demo_pdf(monkeypatch):
    gate, rag_svc, data_svc = _make_gate()
    data_svc.tool_check_live_compliance.return_value = (
        {
            "full_name": "Nguyễn Văn A",
            "sales_suppressed": 1,
            "open_ticket_id": "INC-101",
            "open_incident_purpose": "Nuốt thẻ ATM",
        },
        None,
    )
    monkeypatch.setattr(
        tool_registry,
        "kbm_search",
        lambda **kwargs: {"status": "OK", "hits": [], "rag_trace": []},
    )

    res = gate.execute(
        tool_name="lead_create_propose",
        args={"cif": "200008"},
        username="rm_hn01",
        grant={"username": "rm_hn01", "role_name": "BRANCH_RM", "branch_id": "HN01", "can_view_pii": 1},
        allowed_tools={"lead_create_propose"},
        manually_disabled=set(),
        agent={"id": "general_rm", "agent_id": "general_rm", "short_name": "RM", "kb_scope": "ALL"},
    )

    assert rag_svc.retrieve.call_count == 0
    assert res["ok"] is False
    assert res["blocked"] is True
    assert res["result"]["status"] == "BLOCKED_ARTICLE_11"
