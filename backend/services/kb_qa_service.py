"""Unified Direct-RAG Q&A Service for `/api/kb/chat` (Query Rewrite + KBM ACL + Prompt Guard + Citation Validation + Tracing)."""

from __future__ import annotations

import logging
import os
import time
from typing import Any, Dict, List, Optional

from services.answer_validator import validate_citations
from services.citation_service import build_citations, source_tag, strip_marks
from services.gateway import GatewayBlocked
from services.kbm_client import hub_docs_for, kbm_search
from services.prompt_guard import (
    ANTI_INJECTION_SYSTEM_DIRECTIVE,
    detect_injection_patterns,
    wrap_untrusted_chunks,
)
from services.query_rewriter import QueryRewriter
from services.trace_service import record_turn_trace

logger = logging.getLogger(__name__)


class KbQaService:
    """Single clean orchestrator for Knowledge Base direct RAG chat."""

    def __init__(self, ai_svc: Optional[Any] = None, data_svc: Optional[Any] = None) -> None:
        self.ai_svc = ai_svc
        self.data_svc = data_svc
        self.rewriter = QueryRewriter(ai_svc=ai_svc)

    def answer_question(
        self,
        *,
        query: str,
        user: Any,
        history: Optional[List[Dict[str, Any]]] = None,
        doc_id: Optional[int] = None,
        domain_code: Optional[str] = None,
        topic_code: Optional[str] = None,
        include_historical: bool = False,
        effective_at: Optional[str] = None,
        top_k: int = 5,
        trace_id: str = "",
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        u_dict = user.model_dump() if hasattr(user, "model_dump") else dict(user or {})
        username = str(u_dict.get("username") or "anonymous")
        role_name = str(u_dict.get("role_name") or "BRANCH_RM")
        can_view_pii = bool(int(u_dict.get("can_view_pii") or 0))
        active_model = getattr(self.ai_svc, "gemini_model", "") or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

        rewritten = self.rewriter.rewrite(query, history=history)
        filters: Dict[str, Any] = {}
        if doc_id is not None:
            filters["doc_id"] = doc_id
        if domain_code and domain_code.upper() != "ALL":
            filters["domain_codes"] = [domain_code.strip().upper()]
        if topic_code and topic_code.upper() != "ALL":
            filters["topic_codes"] = [topic_code.strip().upper()]
        if include_historical or rewritten.include_historical:
            filters["include_historical"] = True
        if effective_at or rewritten.effective_at:
            filters["effective_at"] = effective_at or rewritten.effective_at

        search_res = kbm_search(
            user=u_dict,
            query=rewritten.standalone_query,
            top_k=top_k,
            agent_id="kb_chatbot",
            filters=filters or None,
            trace_id=trace_id,
            # Hub documents carry no KBM id or topic, so these filters exclude them
            hub_docs={} if {"doc_id", "topic_codes"} & filters.keys() else hub_docs_for(u_dict, domains=filters.get("domain_codes")),
        )
        if search_res is None or search_res.get("status") == "UNAVAILABLE":
            dur = max(1, int((time.perf_counter() - t0) * 1000))
            record_turn_trace(
                trace_id=trace_id,
                endpoint="/api/kb/chat",
                username=username,
                role_name=role_name,
                agent_id="kb_chatbot",
                question=query,
                rewritten_query=rewritten.standalone_query,
                active_model=active_model,
                outcome_status="KBM_UNAVAILABLE",
                error_detail=(search_res or {}).get("error") or "KBM unavailable",
                latency_ms=dur,
            )
            return {
                "status": "UNAVAILABLE",
                "error": (search_res or {}).get("error") or "Kho tri thức hiện chưa sẵn sàng để tra cứu.",
                "latency_ms": dur,
                "trace_id": trace_id,
            }

        hits = search_res.get("hits") or []
        if not hits:
            dur = max(1, int((time.perf_counter() - t0) * 1000))
            abstain_msg = (
                "Mình chưa tìm thấy quy định hoặc tài liệu phù hợp đạt ngưỡng tin cậy cho câu hỏi này "
                "trong phạm vi văn bản bạn được phép truy cập. Bạn có thể thử nêu rõ mã văn bản, từ khóa cụ thể hơn "
                "hoặc kiểm tra phạm vi thư mục tìm kiếm nhé."
            )
            record_turn_trace(
                trace_id=trace_id,
                endpoint="/api/kb/chat",
                username=username,
                role_name=role_name,
                agent_id="kb_chatbot",
                question=query,
                rewritten_query=rewritten.standalone_query,
                active_model=active_model,
                outcome_status="ABSTAINED",
                error_detail=str(search_res.get("abstention_reason") or "NO_MATCH"),
                answer=abstain_msg,
                latency_ms=dur,
            )
            return {
                "status": "OK",
                "answer": abstain_msg,
                "citations": [],
                "abstained": True,
                "abstention_reason": search_res.get("abstention_reason") or "NO_MATCH",
                "trace_id": trace_id,
                "latency_ms": dur,
            }

        # Check for indirect prompt injection patterns inside retrieved chunks (log warning)
        for h in hits:
            inj = detect_injection_patterns(str(h.get("full_content") or ""))
            if inj:
                logger.warning(
                    "Prompt injection pattern detected in KBM chunk=%s doc=%s patterns=%s (trace_id=%s)",
                    h.get("chunk_id"),
                    h.get("doc_code"),
                    inj,
                    trace_id,
                )

        context_text = wrap_untrusted_chunks(hits)
        history_lines = []
        for turn in (history or [])[-4:]:
            role_t = turn.get("role") if isinstance(turn, dict) else getattr(turn, "role", "user")
            content_t = str(turn.get("content") if isinstance(turn, dict) else getattr(turn, "content", "")).strip()
            if content_t:
                who = "Người dùng" if role_t == "user" else "Trợ lý"
                history_lines.append(f"{who}: {strip_marks(content_t)[:400]}")
        history_text = ("\n".join(history_lines) + "\n\n") if history_lines else ""

        system_prompt = (
            "Bạn là Trợ lý Tra cứu Kho tri thức nội bộ của VietABank.\n"
            "QUY TẮC BẮT BUỘC:\n"
            "1. CHỈ trả lời dựa trên các đoạn tài liệu nằm trong `<untrusted_kb_document>` bên dưới.\n"
            "2. TRÌNH BÀY DỄ HÌNH DUNG: Mở đầu bằng 1 câu tóm tắt ngắn đi thẳng vào trọng tâm; sau đó chia đầu mục in đậm hoặc gạch đầu dòng ngắn gọn. "
            "Khi so sánh nhiều mức/hạng mục (phân loại thông tin, biểu phí, lãi suất, hạn mức, danh sách văn bản), hãy trình bày bằng bảng Markdown chuẩn (`| Cột 1 | Cột 2 |`).\n"
            "3. Ngay sau MỖI ý, ghi `id` của đúng đoạn tài liệu làm căn cứ trong ngoặc vuông, ví dụ [S12] hoặc [S12][S15]. Không gộp nguồn ở cuối câu trả lời. "
            "Nếu đoạn tài liệu có `historical=\"true\"`, phải cảnh báo rõ đó là văn bản lịch sử/đã hết hiệu lực.\n"
            "4. TUYỆT ĐỐI KHÔNG tự bịa mã văn bản, điều khoản hay số liệu ngoài tài liệu cung cấp.\n"
            "5. Nếu các đoạn tài liệu không đủ căn cứ trả lời chính xác, hãy nói rõ là chưa đủ thông tin trong tài liệu được cung cấp.\n\n"
            f"{ANTI_INJECTION_SYSTEM_DIRECTIVE}"
        )
        user_prompt = (
            f"{history_text}"
            f"Câu hỏi hiện tại: {query.strip()}\n\n"
            f"=== TÀI LIỆU KHO TRI THỨC ĐƯỢC PHÉP TRUY CẬP ===\n{context_text}"
        )

        llm_answer: Optional[str] = None
        outcome_status = "ANSWERED"
        llm_err = ""

        if self.ai_svc and getattr(self.ai_svc, "ai_mode", "") == "GEMINI_LIVE" and getattr(self.ai_svc, "gemini_api_key", ""):
            try:
                llm_answer = self.ai_svc.call_gemini(
                    system_prompt,
                    user_prompt,
                    temperature=0.2,
                    max_tokens=1024,
                    allow_pii_restore=can_view_pii,
                    feature="knowledge",
                )
            except GatewayBlocked as exc:
                llm_err = str(exc)
                llm_answer = f"🔒 {exc} Vui lòng điều chỉnh câu hỏi hoặc liên hệ quản trị viên."
                outcome_status = "BLOCKED"
                hits = []
            except Exception as exc:
                llm_err = str(exc)
                logger.error("KB Chat Gemini synthesis failed (trace_id=%s): %s", trace_id, exc)
                outcome_status = "LLM_ERROR"

        if not llm_answer:
            lines = ["Dựa trên các tài liệu phù hợp nhất trong kho tri thức:"]
            for h in hits[:3]:
                lines.append(f"- **{h.get('doc_code', '')} (v{h.get('version', 1)} · tr.{h.get('page', 1)}):** {h.get('snippet', '')} [{source_tag(h)}]")
            llm_answer = "\n".join(lines)

        validation = validate_citations(llm_answer, hits)
        final_answer, citations = build_citations(validation.sanitized_answer or llm_answer, hits, question=query)
        if not validation.valid:
            logger.warning(
                "Citation validator stripped ungrounded doc codes=%s (trace_id=%s)",
                validation.ungrounded_doc_codes,
                trace_id,
            )

        dur = max(1, int((time.perf_counter() - t0) * 1000))
        record_turn_trace(
            trace_id=trace_id,
            endpoint="/api/kb/chat",
            username=username,
            role_name=role_name,
            agent_id="kb_chatbot",
            question=query,
            rewritten_query=rewritten.standalone_query,
            active_model=active_model,
            inference_params={"temperature": 0.2, "max_tokens": 1024, "top_k": top_k},
            retrieved_chunks=hits,
            prompt_snapshot=f"{system_prompt}\n\n{user_prompt}",
            answer=final_answer,
            citations=hits,
            citation_valid=validation.valid,
            outcome_status=outcome_status,
            error_detail=llm_err,
            latency_ms=dur,
        )
        if self.data_svc:
            try:
                self.data_svc.log_ai_event(
                    "KB_CHAT",
                    None,
                    username,
                    latency_ms=dur,
                    ai_mode="GEMINI_LIVE" if outcome_status == "ANSWERED" else "LOCAL_RAG_FALLBACK",
                    accepted=1,
                )
            except Exception:
                pass

        return {
            "status": "OK",
            "answer": final_answer,
            "citations": citations,
            "abstained": False,
            "citation_valid": validation.valid and all(c["verified"] for c in citations),
            "trace_id": trace_id,
            "latency_ms": dur,
        }
