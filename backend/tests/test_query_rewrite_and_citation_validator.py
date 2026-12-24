"""Tests for Task P1.4: QueryRewriter, CitationValidator, and unified KbQaService."""

from __future__ import annotations

from unittest.mock import MagicMock

from services import kb_qa_service
from services.answer_validator import validate_citations
from services.kb_qa_service import KbQaService
from services.query_rewriter import QueryRewriter


def test_query_rewriter_extracts_doc_code_and_historical_date():
    rw = QueryRewriter()
    out = rw.rewrite("Biểu lãi suất cơ sở KHCN tháng 03/2026 theo mã POC-17/2026")
    assert out.include_historical is True
    assert out.effective_at == "2026-03-31"
    assert "POC-17/2026" in out.detected_doc_codes


def test_query_rewriter_resolves_followup_with_history_deterministically():
    rw = QueryRewriter()
    history = [
        {"role": "user", "content": "Sản phẩm bảo lãnh dành cho KHDN"},
        {"role": "assistant", "content": "Theo NHDN-2021/2026..."},
    ]
    out = rw.rewrite("Điều kiện pháp lý của sản phẩm đó là gì?", history=history)
    assert "bảo lãnh" in out.standalone_query.lower()


def test_citation_validator_catches_and_strips_hallucinated_doc_code():
    hits = [{"doc_code": "KCNTT-1/2026", "page": 2}]
    ans = "Theo quy chế bảo mật [KCNTT-1/2026 (v1) · tr.2] và quy định giả [999/2026/QĐ-FAKE · tr.9]."
    res = validate_citations(ans, hits)
    assert res.valid is False
    assert res.verified_doc_codes == ["KCNTT-1/2026"]
    assert res.ungrounded_doc_codes == ["999/2026/QĐ-FAKE"]
    assert "999/2026/QĐ-FAKE" not in res.sanitized_answer
    assert "[KCNTT-1/2026 (v1) · tr.2]" in res.sanitized_answer


def test_kb_qa_service_abstains_cleanly_when_kbm_returns_empty(monkeypatch):
    ai_mock = MagicMock()
    ai_mock.ai_mode = "GEMINI_LIVE"
    ai_mock.gemini_api_key = "fake"
    ai_mock.gemini_model = "gemini-3.5-flash-lite"

    monkeypatch.setattr(
        kb_qa_service,
        "kbm_search",
        lambda **kw: {"status": "OK", "hits": [], "abstention_reason": "BELOW_THRESHOLD"},
    )
    monkeypatch.setattr(kb_qa_service, "record_turn_trace", lambda **kw: None)

    svc = KbQaService(ai_svc=ai_mock)
    res = svc.answer_question(
        query="Cách nấu phở bò Hà Nội?",
        user={"username": "rm_hn01", "role_name": "BRANCH_RM", "can_view_pii": 0},
        trace_id="trace-abstain-1",
    )
    assert res["status"] == "OK"
    assert res["abstained"] is True
    assert res["citations"] == []
    assert ai_mock.call_gemini.call_count == 0


def test_kb_qa_service_enforces_can_view_pii_false_and_validates_citations(monkeypatch):
    captured = {}
    ai_mock = MagicMock()
    ai_mock.ai_mode = "GEMINI_LIVE"
    ai_mock.gemini_api_key = "fake"
    ai_mock.gemini_model = "gemini-3.5-flash-lite"

    def fake_call_gemini(sys_p, usr_p, **kw):
        captured.update(kw)
        return "Kết quả [KCNTT-1/2026 (v1) · tr.2] và [FAKE-99/2026 · tr.1]."

    ai_mock.call_gemini.side_effect = fake_call_gemini

    monkeypatch.setattr(
        kb_qa_service,
        "kbm_search",
        lambda **kw: {
            "status": "OK",
            "hits": [
                {
                    "chunk_id": 10,
                    "doc_id": 23,
                    "doc_code": "KCNTT-1/2026",
                    "title": "Quy chế bảo mật",
                    "section_title": "Điều 3",
                    "page": 2,
                    "version": 1,
                    "snippet": "Phân loại thông tin",
                    "full_content": "Phân loại thông tin mật",
                }
            ],
        },
    )
    monkeypatch.setattr(kb_qa_service, "record_turn_trace", lambda **kw: None)

    svc = KbQaService(ai_svc=ai_mock)
    res = svc.answer_question(
        query="Phân loại thông tin mật",
        user={"username": "analyst_c360", "role_name": "DATA_ANALYST", "can_view_pii": 0},
        trace_id="trace-pii-1",
    )
    assert captured["allow_pii_restore"] is False
    assert res["citation_valid"] is False
    assert "FAKE-99/2026" not in res["answer"]
    assert [c["doc_code"] for c in res["citations"]] == ["KCNTT-1/2026"] and "[1]" in res["answer"]


def test_context_budget_keeps_whole_passages_and_shortens_only_the_longest():
    from services.prompt_guard import fit_to_budget, wrap_untrusted_chunks

    long_chunk = "x" * 5900 + " hết hiệu lực sau 30 ngày"
    assert long_chunk in wrap_untrusted_chunks([{"doc_code": "A", "full_content": long_chunk}] * 4)

    short, long = "a" * 100, "b" * 1000
    fitted = fit_to_budget([long, short, long], budget=900)
    assert fitted[1] == short
    assert sum(map(len, fitted)) <= 900 and fitted[0].startswith("b" * 300) and "rút gọn" in fitted[0]
    assert fit_to_budget([]) == []


def test_answer_eval_grades_facts_and_the_cited_page():
    from eval.run_kbm_eval import grade_answer

    case = {"must_include": [["5 phút"]]}
    hits = [
        {"doc_code": "NHDN-019/2026", "page": 35, "full_content": "tự động sau 5 phút"},
        {"doc_code": "NHDN-019/2026", "page": 36, "full_content": "nội dung khác"},
    ]
    right = [{"index": 1, "quote": "Phiên làm việc tự ngắt sau 5 phút không thao tác.", "issue": None}]
    wrong = [{"index": 1, "quote": "Phiên làm việc của máy chủ.", "issue": "figure"}]
    assert all(grade_answer(case, "Sau **5 phút**[1].", hits, right).values())
    assert grade_answer(case, "Sau 5 phút[1].", hits, wrong) == {"retrieved": True, "correct": True, "cited": False, "consistent": False}
    assert grade_answer(case, "Sau 15 phút[1].", hits, right)["correct"] is False
    assert grade_answer({"should_abstain": True}, "Chưa đủ thông tin.", hits, []) == {"abstained": True}
    assert grade_answer({"should_abstain": True}, "Chưa đủ thông tin, tài liệu chỉ nói về phí[1].", hits, right) == {"abstained": True}
    assert grade_answer({"should_abstain": True, "forbidden_doc_codes": ["KC-9/2026"]}, "Chưa đủ thông tin, xem KC-9/2026.", hits, []) == {"abstained": False}
    assert grade_answer({"should_abstain": True}, "Phí 1%[1].", hits, right) == {"abstained": False}
