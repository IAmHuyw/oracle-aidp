"""Tests for Tasks P2.1 & P2.2: kb_list_documents tool, active_model logging, and kb_revision cache invalidation."""

from __future__ import annotations

from unittest.mock import MagicMock

from services import agent_service, tool_registry
from services.agent_service import VietABankAgentService
from services.tool_registry import ToolPolicyGate


def test_kb_list_documents_tool_executes_with_acl(monkeypatch):
    gate = ToolPolicyGate(MagicMock(), MagicMock())
    monkeypatch.setattr(
        tool_registry,
        "kbm_list_documents",
        lambda **kw: {
            "status": "OK",
            "total": 2,
            "documents": [
                {"doc_id": 23, "doc_code": "KCNTT-1/2026", "title": "Quy chế bảo mật"},
                {"doc_id": 27, "doc_code": "NHDN-2021/2026", "title": "Sản phẩm bảo lãnh KHDN"},
            ],
        },
    )
    res = gate.execute(
        tool_name="kb_list_documents",
        args={"q": "bảo mật"},
        username="admin_vietabank",
        grant={"username": "admin_vietabank", "role_name": "HO_ADMIN", "branch_id": "ALL", "can_view_pii": 1, "_trace_id": "tr-1"},
        allowed_tools={"kb_list_documents"},
        manually_disabled=set(),
        agent={"id": "general_rm", "short_name": "RM", "kb_scope": "ALL"},
    )
    assert res["ok"] is True
    assert res["result"]["total"] == 2


def test_agent_logs_active_model_and_invalidates_cache_on_kb_revision_bump(monkeypatch):
    data_svc = MagicMock()
    data_svc.get_grant.return_value = {"username": "admin_vietabank", "role_name": "HO_ADMIN", "branch_id": "ALL", "can_view_pii": 1}
    data_svc.list_visible_customer_index.return_value = []
    data_svc.log_ai_event.return_value = 99

    ai_svc = MagicMock()
    ai_svc.ai_mode = "GEMINI_LIVE"
    ai_svc.gemini_api_key = "fake"
    ai_svc.gemini_model = "gemini-3.5-flash-lite"

    call_counter = {"n": 0}

    def fake_gemini_tools(**kw):
        call_counter["n"] += 1
        # Round 1 -> call kb_list_documents; Round 2 -> final answer
        if len(kw["contents"]) == 1:
            return {
                "text": "",
                "function_calls": [{"name": "kb_list_documents", "args": {"q": "bảo mật"}}],
                "raw_model_content": {"role": "model", "parts": [{"functionCall": {"name": "kb_list_documents", "args": {"q": "bảo mật"}}}]},
                "usage": {"tokens_in": 100, "tokens_out": 20},
                "duration_ms": 50,
                "pii_redacted_count": 0,
            }
        return {
            "text": "Hiện có văn bản KCNTT-1/2026.",
            "function_calls": [],
            "raw_model_content": {"role": "model", "parts": [{"text": "Hiện có văn bản KCNTT-1/2026."}]},
            "usage": {"tokens_in": 150, "tokens_out": 30},
            "duration_ms": 60,
            "pii_redacted_count": 0,
        }

    ai_svc.call_gemini_with_tools.side_effect = fake_gemini_tools

    svc = object.__new__(VietABankAgentService)
    svc.data_svc = data_svc
    svc.rag_svc = MagicMock()
    svc.ai_svc = ai_svc
    svc.registry = MagicMock()
    svc.registry.get_agent.return_value = {
        "id": "custom_pro",
        "agent_id": "custom_pro",
        "name": "Pro Agent",
        "short_name": "Pro",
        "tools": ["policy_rag_search"],
        "model_name": "gemini-3.5-flash",
        "memory_enabled": False,
        "kb_scope": "ALL",
        "kb_scope_label": "Toàn bộ KBM",
        "system_prompt": "",
    }
    svc.conv_mgr = MagicMock()
    svc.conv_mgr._clean_state.return_value = {}
    svc.conv_mgr.resolve_context.return_value = {"resolved_cif": None, "source": "none"}
    svc.tool_gate = ToolPolicyGate(data_svc, svc.rag_svc)
    svc._response_cache = {}
    svc._cache_ttl_sec = 180.0
    svc._cache_max_entries = 128

    monkeypatch.setattr(
        tool_registry,
        "kbm_list_documents",
        lambda **kw: {"status": "OK", "total": 1, "documents": [{"doc_code": "KCNTT-1/2026", "title": "Quy chế bảo mật"}]},
    )
    monkeypatch.setattr(agent_service, "record_turn_trace", lambda **kw: None)

    rev_state = {"rev": 10}
    monkeypatch.setattr(agent_service, "kbm_get_revision", lambda: rev_state["rev"])

    r1 = svc.run_turn("Có những tài liệu bảo mật nào?", username="admin_vietabank", agent_id="custom_pro", trace_id="tr-a")
    assert "gemini-3.5-flash" in r1["trace"]["stats"]["model"]
    assert r1["trace"]["trace_id"] == "tr-a"
    assert call_counter["n"] == 2

    # Same revision -> cache hit (0 new LLM calls)
    r2 = svc.run_turn("Có những tài liệu bảo mật nào?", username="admin_vietabank", agent_id="custom_pro", trace_id="tr-b")
    assert r2["trace"]["stats"]["ai_mode"] == "GEMINI_CACHE_HIT"
    assert call_counter["n"] == 2

    # Bump KBM revision -> cache invalidated, runs LLM again!
    rev_state["rev"] = 11
    r3 = svc.run_turn("Có những tài liệu bảo mật nào?", username="admin_vietabank", agent_id="custom_pro", trace_id="tr-c")
    assert r3["trace"]["stats"]["ai_mode"] == "GEMINI_LIVE"
    assert call_counter["n"] == 4


def test_policy_question_still_gets_quotes_when_gemini_is_down():
    from services.agent_service import VietABankAgentService

    hit = {"title": "NHBL-1003/2026 — Điều 5", "chip": "NHBL-1003/2026 (v1) · tr.8", "snippet": "hiệu lực 30 ngày", "full_content": "hiệu lực 30 ngày"}

    class Gate:
        def execute(self, *args, **kwargs):
            return {"ok": True, "citations": [hit], "step": {}, "trace_event": {}}

    agent = object.__new__(VietABankAgentService)
    agent.tool_gate = Gate()
    res = agent._safe_isolated_fallback(
        question="Quy định phê duyệt trước có hiệu lực bao lâu?", resolved_cif=None, username="rm_hn01", grant={"role_name": "BRANCH_RM", "branch_id": "HN01", "can_view_pii": 0},
        allowed_tools={"policy_rag_search"}, manually_disabled=set(), agent={}, steps=[], trace_events=[], citations=[],
    )
    assert "hiệu lực 30 ngày" in res["answer"]
