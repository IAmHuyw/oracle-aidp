"""Tests for Task P0.4: Neutral enterprise prompts, tool descriptions, and /api/chat KBM unification."""

from __future__ import annotations

from unittest.mock import MagicMock

from services import copilot_service
from services.agent_service import VietABankAgentService
from services.copilot_service import AICopilotService
from services.tool_registry import get_gemini_function_declarations


def test_policy_rag_tool_description_is_neutral_enterprise_kbm():
    decls = get_gemini_function_declarations({"policy_rag_search"})
    assert len(decls) == 1
    desc = decls[0]["description"]
    assert "14 Điều" not in desc
    assert "Kho tri thức" in desc or "KBM" in desc
    assert "bảo mật" in desc.lower() or "quy chế" in desc.lower()


def test_system_prompt_contains_anti_injection_and_mandatory_kbm_rule():
    svc = object.__new__(VietABankAgentService)
    prompt = svc._build_system_prompt(
        agent={
            "id": "general_rm",
            "name": "Trợ lý VietABank Tổng hợp",
            "short_name": "RM Tổng hợp",
            "tools": ["policy_rag_search"],
            "kb_scope": "ALL",
            "kb_scope_label": "Toàn bộ Kho tri thức KBM",
            "system_prompt": "",
        },
        grant={"username": "admin_vietabank", "role_name": "HO_ADMIN", "branch_id": "ALL", "can_view_pii": 1},
        allowed_tools={"policy_rag_search"},
        manually_disabled=set(),
        memory_block="",
    )
    assert "PROMPT INJECTION" in prompt.upper()
    assert "BẮT BUỘC" in prompt and "policy_rag_search" in prompt
    assert "Toàn bộ Quy định PDF (14 Điều)" not in prompt


def test_legacy_chat_uses_kbm_search_instead_of_local_policy_rag(monkeypatch):
    rag_mock = MagicMock()
    rag_mock.retrieve.return_value = [{"title": "Điều 11. Demo", "page": 4, "content": "Demo"}]
    ai_svc = AICopilotService(rag_mock)
    ai_svc.ai_mode = "LOCAL_RAG_FALLBACK"
    ai_svc.gemini_api_key = ""

    called_kbm = {}

    def fake_kbm_search(**kwargs):
        called_kbm.update(kwargs)
        return {
            "status": "OK",
            "hits": [
                {
                    "doc_id": 25,
                    "chunk_id": 41,
                    "doc_code": "NHBL-4012/2026",
                    "title": "Quy chế tiền gửi tiết kiệm",
                    "section_title": "Điều 2",
                    "page": 2,
                    "version": 1,
                    "score": 0.88,
                    "chip": "NHBL-4012/2026 (v1) — Điều 2 · tr.2",
                    "snippet": "Quy định gửi tiết kiệm chính thức",
                    "full_content": "Quy định gửi tiết kiệm chính thức từ KBM",
                }
            ],
            "rag_trace": [],
        }

    monkeypatch.setattr(copilot_service, "kbm_search", fake_kbm_search)

    bundle = {
        "profile": {
            "cif": "200001",
            "full_name": "Nguyễn Văn A",
            "segment": "Priority",
            "branch_name": "HN01",
            "total_assets": 2_000_000_000,
            "credit_rating": "AAA",
            "sales_suppressed": 0,
            "open_incident_count": 0,
            "next_best_offer_code": "VAB_VISA_PLATINUM",
            "next_best_offer": "Visa Platinum",
            "rm_action_guidance": "Tư vấn mở thẻ",
        },
        "deposits": [],
        "cards": [],
        "interactions": [],
    }
    res = ai_svc.answer(
        "Biểu phí và thủ tục gửi tiết kiệm thế nào?",
        bundle,
        user={"username": "rm_hn01", "role_name": "BRANCH_RM", "can_view_pii": 1},
    )

    assert rag_mock.retrieve.call_count == 0
    assert called_kbm["user"]["username"] == "rm_hn01"
    assert res["citations"][0]["doc_code"] == "NHBL-4012/2026"
