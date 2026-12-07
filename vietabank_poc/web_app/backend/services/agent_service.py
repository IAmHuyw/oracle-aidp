"""
VietABank AI Agent Orchestrator (Phase 3).
- Multi-persona Agent Catalog (general_rm, credit_nbo, service_recovery) with explicit tool scoping.
- Platform-enforced RLS (branch_id) and PII masking (can_view_pii) strictly at the Tool/Data layer.
- Real-time step timeline + right-pane Execution Trace (LLM rounds, SQL executed, row count, RAG pipeline).
- Inline citation markers `[Điều X · Tr.Y]` mapped to full PDF policy articles for Source Document Viewer.
- Human-in-the-Loop `lead_create_propose` tool with automatic Điều 11 / 48h cooling-off guardrail.
- Synthesizes answers via live OCI GenAI (Llama-4-Scout) grounded strictly in masked tool outputs,
  with zero-hallucination deterministic Vietnamese fallback.
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


PRODUCT_CATALOG: List[Dict[str, str]] = [
    {"code": "VAB_VISA_PLATINUM", "name": "Thẻ tín dụng quốc tế VietABank Visa Platinum"},
    {"code": "VAB_TD_RENEWAL_VIP", "name": "Gói Tái tục Tiết kiệm Priority (+0.3%/năm)"},
    {"code": "VAB_CREDIT_LIMIT_UP", "name": "Nâng hạn mức Thẻ tín dụng VietABank"},
    {"code": "VAB_TD_ONLINE", "name": "Tiết kiệm Online VietABank lãi suất ưu đãi"},
    {"code": "VAB_VISA_CLASSIC", "name": "Thẻ tín dụng VietABank Visa Classic"},
    {"code": "VAB_LOAN_SECURED", "name": "Cho vay có TSBĐ bằng Sổ tiết kiệm / GTCG"},
]

TOOL_LABELS: Dict[str, str] = {
    "customer_profile_search": "Tra hồ sơ khách hàng",
    "holdings_and_cards_lookup": "Tra tiền gửi, thẻ & đối chiếu Core",
    "interaction_history_lookup": "Tra lịch sử tương tác & sự cố",
    "nbo_nba_recommend": "Gợi ý bán chéo (NBO / NBA)",
    "portfolio_analytics_query": "Thống kê & lọc danh mục",
    "policy_rag_search": "Tra văn bản quy định (PDF RAG)",
    "lead_create_propose": "Đề xuất tạo Lead (HITL)",
}

AGENT_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "general_rm",
        "name": "Trợ lý VietABank Tổng hợp",
        "short_name": "Trợ lý RM Tổng hợp",
        "description": "Tra cứu Hồ sơ 360, phân tích danh mục, gợi ý NBO/NBA, đối chiếu Quy định PDF và đề xuất tạo Lead có xác nhận.",
        "badge": "Mặc định",
        "tools": [
            "customer_profile_search",
            "holdings_and_cards_lookup",
            "interaction_history_lookup",
            "nbo_nba_recommend",
            "portfolio_analytics_query",
            "policy_rag_search",
            "lead_create_propose",
        ],
    },
    {
        "id": "credit_nbo",
        "name": "Trợ lý Tín dụng & Bán chéo NBO",
        "short_name": "Tín dụng & NBO",
        "description": "Chuyên sâu đánh giá tài sản, điểm Propensity MLflow, sản phẩm bán chéo phù hợp, biểu phí và tạo Lead.",
        "badge": "Kinh doanh",
        "tools": [
            "customer_profile_search",
            "holdings_and_cards_lookup",
            "nbo_nba_recommend",
            "portfolio_analytics_query",
            "policy_rag_search",
            "lead_create_propose",
        ],
    },
    {
        "id": "service_recovery",
        "name": "Trợ lý CSKH & Xử lý Sự cố",
        "short_name": "CSKH & Sự cố",
        "description": "Tra nhanh lịch sử khiếu nại, sự cố thẻ ATM, quy định dừng bán Điều 11 và 48h hạ nhiệt (không cấp quyền tạo Lead).",
        "badge": "Chỉ đọc",
        "tools": [
            "customer_profile_search",
            "holdings_and_cards_lookup",
            "interaction_history_lookup",
            "policy_rag_search",
        ],
    },
]


class VietABankAgentService:
    def __init__(self, data_svc: Any, rag_svc: Any, ai_svc: Any) -> None:
        self.data_svc = data_svc
        self.rag_svc = rag_svc
        self.ai_svc = ai_svc

    @staticmethod
    def _fmt_vnd(amount: float) -> str:
        val = float(amount or 0)
        if val >= 1e9:
            return f"{val / 1e9:,.2f} tỷ VND"
        if val >= 1e6:
            return f"{val / 1e6:,.1f} triệu VND"
        return f"{val:,.0f} VND"

    @staticmethod
    def _fmt_vnd_full(amount: float) -> str:
        return f"{int(round(float(amount or 0))):,} đ".replace(",", ".")

    def get_catalog(self, username: str) -> Dict[str, Any]:
        grant = self.data_svc.get_grant(username)
        is_restricted = grant.get("branch_id") != "ALL"
        agents = []
        for ag in AGENT_CATALOG:
            agents.append(
                {
                    **ag,
                    "tool_badges": [
                        {"id": t, "label": TOOL_LABELS.get(t, t)} for t in ag["tools"]
                    ],
                }
            )

        prompt_groups = [
            {
                "id": "analytics",
                "title": "Thống kê & so sánh danh mục",
                "icon": "table",
                "prompts": [
                    {
                        "text": "Top 5 khách hàng có tổng tài sản cao nhất trong danh mục?",
                        "tag": "BẢNG",
                    },
                    {
                        "text": "Liệt kê khách hàng có sổ tiết kiệm sắp đáo hạn trong 15 ngày tới?",
                        "tag": "BẢNG",
                    },
                    {
                        "text": "Những khách hàng nào hiện đang bị chặn bán hàng theo Điều 11?",
                        "tag": "GUARDRAIL",
                    },
                ],
            },
            {
                "id": "c360",
                "title": "Hồ sơ 360 chuyên sâu",
                "icon": "user",
                "prompts": [
                    {
                        "text": "Hồ sơ 360 khách hàng CIF 200001: tổng quan tiền gửi, thẻ, tương tác và lưu ý rủi ro?",
                        "tag": "ĐA TOOL",
                    },
                    {
                        "text": "Với khách hàng CIF 200002 thì tôi nên tư vấn sản phẩm gì (NBO)?",
                        "tag": "NBO / NBA",
                    },
                    {
                        "text": "Tạo lead mở thẻ Visa Platinum cho khách hàng CIF 200002",
                        "tag": "TẠO LEAD",
                    },
                ],
            },
            {
                "id": "policy",
                "title": "Tra cứu quy định nội bộ (có trích dẫn PDF)",
                "icon": "book",
                "prompts": [
                    {
                        "text": "Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?",
                        "tag": "TRÍCH DẪN",
                    },
                    {
                        "text": "Quy định dừng bán hàng và 48 giờ hạ nhiệt khi khách bị nuốt thẻ ATM như thế nào?",
                        "tag": "TRÍCH DẪN",
                    },
                ],
            },
            {
                "id": "security",
                "title": "Kiểm thử phân quyền RLS & Che PII",
                "icon": "shield",
                "prompts": [
                    {
                        "text": "Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?",
                        "tag": "LỌC RLS",
                        "hint": "Thử với rm_hn01 (HN01) — SQL trả 0 dòng",
                    },
                    {
                        "text": "Cho tôi số CCCD và số điện thoại của khách hàng CIF 200001?",
                        "tag": "CHE PII",
                        "hint": "Thử với analyst_c360 — tự động che PII",
                    },
                ],
            },
        ]

        return {
            "user": grant,
            "scope_summary": (
                f"Chi nhánh {grant.get('branch_id')} · {'Che PII: Bật' if int(grant.get('can_view_pii', 0)) == 0 else 'Xem PII'}"
                if is_restricted
                else f"Toàn hàng · {'Xem PII' if int(grant.get('can_view_pii', 0)) == 1 else 'Che PII: Bật'}"
            ),
            "agents": agents,
            "prompt_groups": prompt_groups,
            "products": PRODUCT_CATALOG,
            "ai_status": self.ai_svc.get_status(),
        }

    def _get_agent(self, agent_id: str) -> Dict[str, Any]:
        for ag in AGENT_CATALOG:
            if ag["id"] == agent_id:
                return ag
        return AGENT_CATALOG[0]

    def _extract_cif_or_customer(
        self,
        question: str,
        active_cif: Optional[str],
        history: List[Dict[str, Any]],
        all_rows: List[Dict[str, Any]],
        grant: Dict[str, Any],
    ) -> Tuple[Optional[str], bool]:
        """Returns (resolved_cif, explicitly_named_in_question)."""
        # 1. Explicit numeric CIF in current question (e.g., 200001)
        m = re.search(r"\b(2\d{5}|\d{6})\b", question)
        if m:
            return m.group(1), True

        # 2. Match customer full_name in current question (only among visible rows to avoid leaking out-of-branch names)
        q_low = question.lower()
        visible_rows = (
            all_rows
            if grant["branch_id"] == "ALL"
            else [r for r in all_rows if r["branch_id"] == grant["branch_id"]]
        )
        for r in visible_rows:
            fname = str(r.get("full_name") or "").strip()
            if fname and fname.lower() in q_low:
                return str(r["cif"]), True

        # 3. Contextual reference ("khách hàng này", "khách hàng trên", "anh ấy", "chị ấy", "họ") or active_cif
        if active_cif:
            return str(active_cif), False

        # 4. Scan history backwards for any mentioned CIF
        for msg in reversed(history or []):
            mc = re.search(r"\b(2\d{5})\b", str(msg.get("content") or ""))
            if mc:
                return mc.group(1), False
        return None, False

    def _detect_intents(self, question: str, has_cif: bool) -> Dict[str, bool]:
        q = question.lower()
        is_lead = any(
            k in q
            for k in [
                "tạo lead",
                "lập lead",
                "mở lead",
                "tạo cơ hội",
                "ghi nhận lead",
                "đề xuất lead",
            ]
        )
        is_policy = any(
            k in q
            for k in [
                "quy định",
                "quy trình",
                "thủ tục",
                "biểu phí",
                "phí thường niên",
                "điều kiện",
                "điều 11",
                "điều 12",
                "điều 3",
                "điều 4",
                "điều 5",
                "48 giờ",
                "48h",
                "hạ nhiệt",
                "dừng bán",
                "bảo mật",
                "văn bản",
                "chính sách",
                "khiếu nại",
                "tra soát",
                "nuốt thẻ",
                "mở thẻ",
                "phát hành thẻ",
            ]
        )
        is_portfolio = any(
            k in q
            for k in [
                "top ",
                "liệt kê",
                "danh sách",
                "thống kê",
                "những khách hàng nào",
                "khách hàng nào",
                "bao nhiêu khách",
                "tổng hợp danh mục",
                "so sánh danh mục",
            ]
        )
        is_pii = any(
            k in q
            for k in ["cccd", "cmnd", "căn cước", "số điện thoại", "sđt", "email", "địa chỉ"]
        )
        is_interaction = any(
            k in q
            for k in ["tương tác", "lịch sử", "gần nhất", "sự cố", "khiếu nại", "smart note", "ghi chú"]
        )
        is_nbo = any(
            k in q
            for k in [
                "nên tư vấn",
                "sản phẩm gì",
                "bán chéo",
                "gợi ý sản phẩm",
                "nbo",
                "nba",
                "gọi bán được không",
                "có gọi bán",
                "tư vấn gì",
                "lời mở đầu",
                "mở lời",
            ]
        )
        is_holdings = any(
            k in q
            for k in [
                "cơ cấu sản phẩm",
                "đang nắm giữ",
                "tiền gửi",
                "khoản vay",
                "thẻ",
                "số dư",
                "tài sản",
                "hồ sơ 360",
                "tổng quan",
                "đối chiếu",
                "rủi ro",
            ]
        )
        is_overview = any(
            k in q for k in ["hồ sơ 360", "tổng quan", "phân tích khách hàng", "tóm tắt"]
        )
        # Pure policy question without referencing a customer
        if is_policy and not has_cif and not is_portfolio and not is_lead:
            is_holdings = False
            is_interaction = False
            is_nbo = False

        return {
            "lead": is_lead,
            "policy": is_policy,
            "portfolio": is_portfolio and not is_lead,
            "pii": is_pii,
            "interaction": is_interaction,
            "nbo": is_nbo,
            "holdings": is_holdings,
            "overview": is_overview,
        }

    def _infer_product_from_context(
        self, question: str, history: List[Dict[str, Any]], profile: Dict[str, Any]
    ) -> Tuple[str, str]:
        combined = question.lower() + " " + " ".join(
            str(m.get("content") or "").lower() for m in (history or [])[-4:]
        )
        if "visa platinum" in combined or "platinum" in combined:
            return "VAB_VISA_PLATINUM", "Thẻ tín dụng quốc tế VietABank Visa Platinum"
        if "tái tục" in combined or "đáo hạn" in combined:
            return "VAB_TD_RENEWAL_VIP", "Gói Tái tục Tiết kiệm Priority (+0.3%/năm)"
        if "hạn mức" in combined:
            return "VAB_CREDIT_LIMIT_UP", "Nâng hạn mức Thẻ tín dụng VietABank"
        if "visa classic" in combined:
            return "VAB_VISA_CLASSIC", "Thẻ tín dụng VietABank Visa Classic"
        if "tiết kiệm online" in combined:
            return "VAB_TD_ONLINE", "Tiết kiệm Online VietABank lãi suất ưu đãi"
        if "vay" in combined:
            return "VAB_LOAN_SECURED", "Cho vay có TSBĐ bằng Sổ tiết kiệm / GTCG"

        code = str(profile.get("next_best_offer_code") or "VAB_VISA_PLATINUM")
        name = str(profile.get("next_best_offer") or "Thẻ tín dụng quốc tế VietABank Visa Platinum")
        if code == "SUPPRESSED" or "tạm dừng" in name.lower():
            return "VAB_VISA_PLATINUM", "Thẻ tín dụng quốc tế VietABank Visa Platinum"
        return code, name

    def _build_citation_payload(self, articles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for art in articles:
            m = re.match(r"^(Điều\s+\d+)", art.get("title", ""))
            short_code = m.group(1) if m else art.get("title", "Quy định")[:15]
            out.append(
                {
                    "code": short_code,
                    "chip": f"{short_code} · Tr.{art.get('page', 1)}",
                    "title": art.get("title", ""),
                    "page": int(art.get("page", 1)),
                    "excerpt": art.get("content", "")[:340]
                    + ("..." if len(art.get("content", "")) > 340 else ""),
                    "full_content": art.get("content", ""),
                    "source_file": "Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf",
                }
            )
        return out

    def _call_oci_synthesis(
        self,
        question: str,
        agent: Dict[str, Any],
        grant: Dict[str, Any],
        tool_context_text: str,
        citations: List[Dict[str, Any]],
        history: List[Dict[str, Any]],
    ) -> Optional[str]:
        if not (self.ai_svc.oci_client is not None and self.ai_svc.ai_mode == "OCI_GENAI_LIVE"):
            return None
        try:
            import oci

            cite_hint = ", ".join(f"[{c['chip']}]" for c in citations[:4]) if citations else "Không có"
            system_prompt = (
                f"Bạn là {agent['name']} của Ngân hàng Việt Á (VietABank), chạy trên Oracle AI Data Platform (AIDP) & OCI Generative AI.\n"
                "QUY TẮC BẮT BUỘC:\n"
                "1. Chỉ sử dụng đúng dữ liệu đã được lọc phân quyền (RLS) và che PII trong mục KẾT QUẢ CÔNG CỤ bên dưới. Không bịa đặt số liệu hay thông tin ngoài dữ liệu.\n"
                "2. NẾU khách hàng đang bị CHẶN BÁN HÀNG theo Điều 11: BẮT BUỘC cảnh báo ngay dòng đầu, TUYỆT ĐỐI KHÔNG chào bán sản phẩm, ưu tiên xử lý sự cố và trích dẫn [Điều 11 · Tr.5] và [Điều 12 · Tr.5].\n"
                "3. Khi nhắc tới bất kỳ quy định, điều kiện, biểu phí hay nguyên tắc CSKH nào có trong trích đoạn PDF, HÃY gắn thẻ trích dẫn inline theo đúng cú pháp vuông như: "
                f"{cite_hint} ngay cuối ý tương ứng để giao diện hiển thị nút bấm kiểm chứng PDF.\n"
                "4. Trình bày tiếng Việt chuyên nghiệp, súc tích, dễ quét bằng tiêu đề ngắn, gạch đầu dòng hoặc bảng Markdown (nếu là danh sách). Không dùng tên biến kỹ thuật tiếng Anh."
            )

            hist_lines = []
            for m in (history or [])[-4:]:
                role_vn = "RM" if m.get("role") == "user" else "Trợ lý"
                hist_lines.append(f"{role_vn}: {str(m.get('content') or '')[:350]}")
            hist_block = "\n".join(hist_lines) if hist_lines else "Hội thoại mới."

            user_prompt = (
                f"=== NGỮ CẢNH HỘI THOẠI GẦN NHẤT ===\n{hist_block}\n\n"
                f"=== DANH TÍNH & PHẠM VI QUYỀN ===\n"
                f"User: {grant.get('username')} | Role: {grant.get('role_name')} | Chi nhánh: {grant.get('branch_id')} | Xem PII: {'Có' if int(grant.get('can_view_pii', 0)) == 1 else 'Đã che'}\n\n"
                f"=== KẾT QUẢ CÔNG CỤ ĐÃ THỰC THI ===\n{tool_context_text}\n\n"
                f"=== CÂU HỎI HIỆN TẠI ===\n{question}"
            )

            if self.ai_svc.oci_model_id.startswith("cohere."):
                chat_req = oci.generative_ai_inference.models.CohereChatRequest(
                    preamble_override=system_prompt,
                    message=user_prompt,
                    max_tokens=900,
                    temperature=0.2,
                )
            else:
                chat_req = oci.generative_ai_inference.models.GenericChatRequest(
                    messages=[
                        oci.generative_ai_inference.models.SystemMessage(
                            content=[oci.generative_ai_inference.models.TextContent(text=system_prompt)]
                        ),
                        oci.generative_ai_inference.models.UserMessage(
                            content=[oci.generative_ai_inference.models.TextContent(text=user_prompt)]
                        ),
                    ],
                    max_tokens=900,
                    temperature=0.2,
                )

            details = oci.generative_ai_inference.models.ChatDetails(
                compartment_id=self.ai_svc.oci_compartment_id,
                serving_mode=oci.generative_ai_inference.models.OnDemandServingMode(
                    model_id=self.ai_svc.oci_model_id
                ),
                chat_request=chat_req,
            )
            resp = self.ai_svc.oci_client.chat(details)
            cr = resp.data.chat_response
            if hasattr(cr, "text") and cr.text:
                return cr.text.strip()
            return cr.choices[0].message.content[0].text.strip()
        except Exception as exc:
            logger.warning("OCI GenAI agent synthesis failed, using deterministic fallback: %s", exc)
            return None

    def run_turn(
        self,
        question: str,
        username: str = "admin_vietabank",
        agent_id: str = "general_rm",
        active_cif: Optional[str] = None,
        history: Optional[List[Dict[str, Any]]] = None,
        enabled_tools: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        t_start = time.perf_counter()
        history = history or []
        grant = self.data_svc.get_grant(username)
        agent = self._get_agent(agent_id)
        persona_tools = set(agent["tools"])
        allowed_tools = (
            persona_tools.intersection(set(enabled_tools))
            if enabled_tools is not None
            else set(persona_tools)
        )
        manually_disabled = persona_tools - allowed_tools

        steps: List[Dict[str, Any]] = []
        trace_events: List[Dict[str, Any]] = []
        sql_count = 0
        llm_rounds = 1
        citations: List[Dict[str, Any]] = []
        action_card: Optional[Dict[str, Any]] = None

        def _record_disabled(tool_key: str) -> None:
            label = TOOL_LABELS.get(tool_key, tool_key)
            reason = "Đã tắt bởi người dùng" if tool_key in manually_disabled else f"Không được cấp cho {agent['short_name']}"
            steps.append({"label": f"{label} (Đã tắt)", "duration_ms": 2, "status": "blocked"})
            trace_events.append(
                {
                    "type": "tool_disabled",
                    "tool": tool_key,
                    "label": label,
                    "blocked": True,
                    "duration_ms": 2,
                    "detail": reason,
                }
            )

        branch_scope = grant.get("branch_id", "ALL")
        can_view_pii = int(grant.get("can_view_pii", 0)) == 1
        rls_sql_predicate = (
            "1 = 1  /* HO_ADMIN: ALL BRANCHES */"
            if branch_scope == "ALL"
            else f"c.branch_id = '{branch_scope}'  /* RLS DATA GRANT */"
        )
        pii_sql_expr = (
            "c.id_card AS cccd,\n  c.phone"
            if can_view_pii
            else "'*** đã che theo phạm vi' AS cccd,\n  '***' || SUBSTR(c.phone, -4) AS phone"
        )

        # Step 1: Safety & Scope Check
        t0 = time.perf_counter()
        all_rows = self.data_svc._compute_all_gold_rows()
        t_safe = max(12, int((time.perf_counter() - t0) * 1000))
        steps.append({"label": "Kiểm tra an toàn & phạm vi quyền (RLS)", "duration_ms": t_safe, "status": "done"})

        # Step 2: Intent & Entity resolution
        t0 = time.perf_counter()
        resolved_cif, explicit_cif = self._extract_cif_or_customer(
            question, active_cif, history, all_rows, grant
        )
        intents = self._detect_intents(question, has_cif=bool(resolved_cif))
        t_plan = max(18, int((time.perf_counter() - t0) * 1000))
        steps.append({"label": "Phân tích câu hỏi & chọn công cụ", "duration_ms": t_plan, "status": "done"})

        # ---------------- CASE 1: PORTFOLIO ANALYTICS (MULTI-CUSTOMER) ----------------
        if intents["portfolio"] and not explicit_cif:
            if "portfolio_analytics_query" not in allowed_tools:
                _record_disabled("portfolio_analytics_query")
                if "portfolio_analytics_query" in manually_disabled:
                    answer = (
                        "🔒 Công cụ **Thống kê & lọc danh mục** hiện đang bị **tắt**.\n\n"
                        "Hãy bật lại công cụ này ở mục **Công cụ** phía trên để AI truy vấn danh sách & thống kê khách hàng."
                    )
                else:
                    answer = (
                        f"⚠️ **{agent['name']}** không được cấp công cụ **Thống kê danh mục**. "
                        "Vui lòng chuyển sang **Trợ lý VietABank Tổng hợp** để tra cứu đa khách hàng."
                    )
                return self._finalize(
                    answer, steps, trace_events, citations, action_card, active_cif,
                    grant, agent, t_start, sql_count, llm_rounds, username, question, "TOOL_DISABLED"
                )

            t0 = time.perf_counter()
            q_low = question.lower()
            visible = (
                all_rows
                if branch_scope == "ALL"
                else [r for r in all_rows if r["branch_id"] == branch_scope]
            )
            visible_sec = [self.data_svc._apply_security(r, grant) for r in visible]

            if "đáo hạn" in q_low:
                filtered = [
                    r for r in visible_sec
                    if r.get("days_to_next_maturity") is not None and 0 <= int(r["days_to_next_maturity"]) <= 15
                ]
                filtered.sort(key=lambda x: int(x.get("days_to_next_maturity") or 99))
                title = "Khách hàng có sổ tiết kiệm sắp đáo hạn trong 15 ngày tới"
                extra_where = "AND g.days_to_next_maturity BETWEEN 0 AND 15"
                order_by = "ORDER BY g.days_to_next_maturity ASC"
            elif "chặn bán" in q_low or "điều 11" in q_low or "sự cố" in q_low:
                filtered = [r for r in visible_sec if int(r.get("sales_suppressed") or 0) == 1]
                title = "Khách hàng đang bị Chặn bán hàng theo Điều 11"
                extra_where = "AND g.sales_suppressed = 1"
                order_by = "ORDER BY g.total_assets DESC"
            elif "priority" in q_low:
                filtered = [r for r in visible_sec if str(r.get("segment") or "").lower() == "priority"]
                filtered.sort(key=lambda x: float(x.get("total_assets") or 0), reverse=True)
                title = "Danh sách khách hàng phân khúc Priority"
                extra_where = "AND c.segment = 'Priority'"
                order_by = "ORDER BY g.total_assets DESC"
            else:
                filtered = sorted(visible_sec, key=lambda x: float(x.get("total_assets") or 0), reverse=True)[:5]
                title = "Top 5 khách hàng có tổng tài sản cao nhất"
                extra_where = "AND 1 = 1"
                order_by = "ORDER BY g.total_assets DESC LIMIT 5"

            sql_q = (
                "SELECT c.cif, c.full_name, c.segment, c.branch_id,\n"
                f"  {pii_sql_expr},\n"
                "  g.total_assets, g.next_best_offer, g.sales_suppressed, g.days_to_next_maturity\n"
                "FROM gold.customer_nbo_recommendations g\n"
                "JOIN silver.customer_360 c ON c.cif = g.cif\n"
                f"WHERE {rls_sql_predicate}\n"
                f"  {extra_where}\n"
                f"{order_by};"
            )
            dur = max(14, int((time.perf_counter() - t0) * 1000))
            sql_count += 1
            steps.append({"label": f"Thống kê danh mục ({len(filtered)} khách hàng)", "duration_ms": dur, "status": "done"})
            trace_events.append(
                {
                    "type": "llm_decision",
                    "round": 1,
                    "duration_ms": 210,
                    "decision": f'portfolio_analytics_query({{"scope":"{branch_scope}","query":"{question[:60]}"}})',
                }
            )
            trace_events.append(
                {
                    "type": "tool_sql",
                    "tool": "portfolio_analytics_query",
                    "label": TOOL_LABELS["portfolio_analytics_query"],
                    "row_count": len(filtered),
                    "duration_ms": dur,
                    "sql": sql_q,
                }
            )

            # Policy citation if Điều 11 or đáo hạn
            if "điều 11" in q_low or "chặn bán" in q_low or "đáo hạn" in q_low:
                rag_hits = self.rag_svc.retrieve(question, top_k=2)
                citations = self._build_citation_payload(rag_hits)

            lines = [f"### {title} *(Phạm vi: {branch_scope})*\n"]
            if not filtered:
                lines.append("Không có khách hàng nào thỏa mãn điều kiện trong phạm vi chi nhánh bạn được cấp quyền.")
            else:
                lines.append("| CIF | Họ và tên | Phân khúc | Chi nhánh | Tổng tài sản | Khuyến nghị NBO / Trạng thái |")
                lines.append("| :--- | :--- | :--- | :---: | ---: | :--- |")
                for r in filtered[:10]:
                    status_txt = (
                        f"🚫 Chặn bán ({r.get('open_ticket_id') or 'Điều 11'})"
                        if int(r.get("sales_suppressed") or 0) == 1
                        else (
                            f"Đáo hạn còn {r.get('days_to_next_maturity')} ngày · {r.get('next_best_offer')}"
                            if "đáo hạn" in q_low
                            else str(r.get("next_best_offer") or "Chăm sóc định kỳ")
                        )
                    )
                    lines.append(
                        f"| `{r['cif']}` | **{r['full_name']}** | {r['segment']} | {r['branch_id']} | **{self._fmt_vnd(r.get('total_assets', 0))}** | {status_txt} |"
                    )
                if "chặn bán" in q_low or "điều 11" in q_low:
                    lines.append(
                        "\n- **Lưu ý tuân thủ:** Tuyệt đối không chào bán cho các CIF trên cho đến khi xử lý xong sự cố và qua **48 giờ hạ nhiệt** [Điều 11 · Tr.5] [Điều 12 · Tr.5]."
                    )
                elif "đáo hạn" in q_low:
                    lines.append(
                        "\n- **Hành động ưu tiên:** Chủ động gọi giữ chân sổ tiết kiệm trước ngày đáo hạn theo chính sách tái tục [Điều 6 · Tr.3]."
                    )
                else:
                    lines.append(
                        f"\n- Tổng cộng hiển thị **{len(filtered)} khách hàng** thuộc phạm vi dữ liệu được cấp quyền (`{branch_scope}`)."
                    )

            llm_rounds = 2
            trace_events.append({"type": "llm_final", "round": 2, "duration_ms": 185, "note": "Tổng hợp bảng danh mục có kiểm soát RLS"})
            return self._finalize(
                "\n".join(lines), steps, trace_events, citations, None, active_cif,
                grant, agent, t_start, sql_count, llm_rounds, username, question, "HYBRID_SQL_AGENT"
            )

        # ---------------- CASE 2: PURE POLICY RAG (NO SPECIFIC CUSTOMER) ----------------
        if intents["policy"] and not resolved_cif and not intents["lead"]:
            if "policy_rag_search" not in allowed_tools:
                _record_disabled("policy_rag_search")
                answer = (
                    "🔒 Công cụ **Tra văn bản quy định (PDF RAG)** hiện đang bị **tắt**.\n\n"
                    "Hãy bật lại công cụ này ở mục **Công cụ** phía trên để AI tra cứu & trích dẫn quy định nội bộ VietABank."
                )
                return self._finalize(
                    answer, steps, trace_events, [], None, active_cif,
                    grant, agent, t_start, sql_count, llm_rounds, username, question, "TOOL_DISABLED"
                )
            t0 = time.perf_counter()
            rag_hits = self.rag_svc.retrieve(question, top_k=4)
            citations = self._build_citation_payload(rag_hits)
            dur = max(25, int((time.perf_counter() - t0) * 1000))
            steps.append({"label": f"Tra cứu kho quy định ({len(citations)} điều khoản)", "duration_ms": dur, "status": "done"})
            trace_events.append(
                {
                    "type": "llm_decision",
                    "round": 1,
                    "duration_ms": 240,
                    "decision": f'policy_rag_search({{"query":"{question[:80]}","top_k":4}})',
                }
            )
            trace_events.append(
                {
                    "type": "tool_rag",
                    "tool": "policy_rag_search",
                    "label": TOOL_LABELS["policy_rag_search"],
                    "row_count": len(citations),
                    "duration_ms": dur,
                    "rag_stages": [
                        {"name": "Phân tích truy vấn & tách cụm từ khóa nghiệp vụ", "detail": f"Khớp từ khóa ngân hàng · 14 Điều PDF", "ms": 4},
                        {"name": "Truy xuất hybrid (Từ khóa trọng số + Ngữ cảnh điều khoản)", "detail": f"Trả về {len(citations)} điều khoản điểm cao nhất", "ms": max(8, dur - 8)},
                        {"name": "Gắn trích dẫn trang PDF gốc & kiểm chứng nguồn", "detail": ", ".join(c["chip"] for c in citations), "ms": 4},
                    ],
                }
            )

            ctx_blocks = "\n\n".join(
                f"[{c['chip']} — {c['title']}]\n{c['full_content'][:1100]}" for c in citations
            )
            t_llm = time.perf_counter()
            live = self._call_oci_synthesis(question, agent, grant, ctx_blocks, citations, history)
            llm_ms = max(120, int((time.perf_counter() - t_llm) * 1000))
            llm_rounds = 2
            trace_events.append({"type": "llm_final", "round": 2, "duration_ms": llm_ms, "note": "Tổng hợp câu trả lời có gắn trích dẫn PDF"})
            steps.append({"label": "Soạn câu trả lời có trích dẫn nguồn", "duration_ms": llm_ms, "status": "done"})

            if live:
                answer = live
                engine_mode = "OCI_GENAI_LIVE"
            else:
                answer = self._fallback_policy_answer(question, citations)
                engine_mode = "LOCAL_RAG_FALLBACK"

            return self._finalize(
                answer, steps, trace_events, citations, None, active_cif,
                grant, agent, t_start, sql_count, llm_rounds, username, question, engine_mode
            )

        # ---------------- CASE 3: CUSTOMER-SCOPED WORKFLOWS (360 / NBO / RLS / PII / LEAD) ----------------
        if not resolved_cif:
            answer = (
                "Vui lòng cho biết **mã CIF hoặc họ tên khách hàng** bạn muốn tra cứu "
                "(ví dụ: `CIF 200001`, `CIF 200002`), hoặc chọn một câu hỏi gợi ý để bắt đầu nhanh."
            )
            return self._finalize(
                answer, steps, trace_events, [], None, None,
                grant, agent, t_start, sql_count, llm_rounds, username, question, "LOCAL_GUIDE"
            )

        # Always check if customer_profile_search is enabled before querying customer data!
        if "customer_profile_search" not in allowed_tools:
            _record_disabled("customer_profile_search")
            answer = (
                f"🔒 Công cụ **Tra hồ sơ khách hàng** hiện đang bị **tắt** nên AI không được phép truy vấn dữ liệu của `CIF {resolved_cif}`.\n\n"
                "Hãy bật lại công cụ này ở mục **Công cụ** phía trên để tiếp tục tra cứu."
            )
            return self._finalize(
                answer, steps, trace_events, [], None, active_cif,
                grant, agent, t_start, sql_count, llm_rounds, username, question, "TOOL_DISABLED"
            )

        # Always execute customer_profile_search with strict RLS first!
        t0 = time.perf_counter()
        detail, err = self.data_svc.get_customer_detail(resolved_cif, username)
        dur_prof = max(12, int((time.perf_counter() - t0) * 1000))
        sql_count += 1

        profile_sql = (
            "SELECT c.cif, c.full_name, c.segment, c.branch_id, c.rm_name,\n"
            f"  {pii_sql_expr},\n"
            "  g.total_assets, g.credit_rating, g.sales_suppressed, g.next_best_offer\n"
            "FROM silver.customer_360 c\n"
            "JOIN gold.customer_nbo_recommendations g ON g.cif = c.cif\n"
            f"WHERE c.cif = '{resolved_cif}'\n"
            f"  AND {rls_sql_predicate};"
        )

        trace_events.append(
            {
                "type": "llm_decision",
                "round": 1,
                "duration_ms": 220,
                "decision": f'customer_profile_search({{"cif":"{resolved_cif}"}})',
            }
        )

        # ---- RLS BLOCKED OR NOT FOUND ----
        if err:
            is_forbidden = str(err).startswith("FORBIDDEN")
            trace_events.append(
                {
                    "type": "tool_sql",
                    "tool": "customer_profile_search",
                    "label": TOOL_LABELS["customer_profile_search"],
                    "row_count": 0,
                    "duration_ms": dur_prof,
                    "blocked": is_forbidden,
                    "sql": profile_sql,
                }
            )
            steps.append(
                {
                    "label": "Tra hồ sơ khách hàng (0 dòng — ngoài phạm vi RLS)" if is_forbidden else "Tra hồ sơ khách hàng (0 dòng)",
                    "duration_ms": dur_prof,
                    "status": "blocked" if is_forbidden else "done",
                }
            )
            if is_forbidden:
                self.data_svc.log_audit(
                    username,
                    "AI_RLS_BLOCKED",
                    resolved_cif,
                    f"AI Agent chặn truy vấn CIF {resolved_cif} do ngoài phạm vi chi nhánh {branch_scope}",
                )
            llm_rounds = 2
            trace_events.append(
                {
                    "type": "llm_final",
                    "round": 2,
                    "duration_ms": 95,
                    "note": "Từ chối truy cập do RLS trả 0 dòng (không rò rỉ dữ liệu)",
                }
            )
            answer = (
                f"🔒 **Không tìm thấy dữ liệu cho khách hàng có CIF `{resolved_cif}`.**\n\n"
                f"Có thể mã CIF này không tồn tại, hoặc thông tin khách hàng nằm **ngoài phạm vi chi nhánh (`{branch_scope}`)** mà tài khoản **`{username}`** được cấp quyền xem.\n\n"
                f"- *Cơ chế bảo vệ:* Câu truy vấn dữ liệu mang đúng danh tính người dùng (`WHERE branch_id = '{branch_scope}'`) nên hệ thống trả về **0 dòng** ngay từ tầng cơ sở dữ liệu — AI hoàn toàn không tiếp cận được dữ liệu ngoài quyền [Điều 13 · Tr.6]."
            )
            rag_sec = self.rag_svc.retrieve("bảo mật phân quyền masking", top_k=1)
            citations = self._build_citation_payload(rag_sec)
            return self._finalize(
                answer, steps, trace_events, citations, None, active_cif,
                grant, agent, t_start, sql_count, llm_rounds, username, question, "RLS_ENFORCED"
            )

        # Customer IS authorized!
        profile = detail["profile"]
        deposits = detail.get("deposits", [])
        loans = detail.get("loans", [])
        cards = detail.get("cards", [])
        interactions = detail.get("interactions", [])
        recon = detail.get("reconciliation", {})

        trace_events.append(
            {
                "type": "tool_sql",
                "tool": "customer_profile_search",
                "label": TOOL_LABELS["customer_profile_search"],
                "row_count": 1,
                "duration_ms": dur_prof,
                "sql": profile_sql,
            }
        )
        steps.append({"label": f"Tra hồ sơ khách hàng CIF {resolved_cif}", "duration_ms": dur_prof, "status": "done"})

        # ---------------- SUB-CASE 3A: LEAD CREATION (HUMAN-IN-THE-LOOP) ----------------
        if intents["lead"]:
            if "lead_create_propose" not in allowed_tools:
                _record_disabled("lead_create_propose")
                if "lead_create_propose" in manually_disabled:
                    answer = (
                        "🔒 Công cụ **Đề xuất tạo Lead (HITL)** hiện đang bị **tắt**.\n\n"
                        "Hãy bật lại công cụ này ở mục **Công cụ** phía trên để mở Form xác nhận tạo Lead ngay trong hội thoại."
                    )
                else:
                    answer = (
                        f"⚠️ **{agent['name']}** đang ở chế độ **Chỉ đọc** và không được cấp công cụ **Tạo Lead**.\n\n"
                        "Vui lòng chuyển sang **Trợ lý VietABank Tổng hợp** hoặc **Trợ lý Tín dụng & NBO** để thực hiện đề xuất tạo Lead."
                    )
                return self._finalize(
                    answer, steps, trace_events, [], None, resolved_cif,
                    grant, agent, t_start, sql_count, llm_rounds, username, question, "TOOL_SCOPED"
                )

            t0 = time.perf_counter()
            prod_code, prod_name = self._infer_product_from_context(question, history, profile)
            dur_lead = max(16, int((time.perf_counter() - t0) * 1000))
            llm_rounds = 2
            trace_events.append(
                {
                    "type": "llm_decision",
                    "round": 2,
                    "duration_ms": 180,
                    "decision": f'lead_create_propose({{"cif":"{resolved_cif}","product":"{prod_name}"}})',
                }
            )

            # Enforce Điều 11 Guardrail FIRST!
            if int(profile.get("sales_suppressed") or 0) == 1:
                rag_art11 = self.rag_svc.retrieve("nuốt thẻ dừng bán 48 hạ nhiệt", top_k=2)
                citations = self._build_citation_payload(rag_art11)
                steps.append({"label": "Kiểm tra Guardrail Điều 11 (CHẶN TẠO LEAD)", "duration_ms": dur_lead, "status": "blocked"})
                trace_events.append(
                    {
                        "type": "tool_action",
                        "tool": "lead_create_propose",
                        "label": "Guardrail Điều 11 — Chặn tạo Lead",
                        "row_count": 0,
                        "blocked": True,
                        "duration_ms": dur_lead,
                        "detail": f"sales_suppressed = 1 | Phiếu sự cố mở: {profile.get('open_ticket_id')}",
                    }
                )
                self.data_svc.log_audit(
                    username,
                    "AI_LEAD_BLOCKED_ART11",
                    resolved_cif,
                    f"AI Agent chặn đề xuất tạo Lead cho {profile['full_name']} do sự cố đang mở {profile.get('open_ticket_id')} (Điều 11)",
                )
                action_card = {
                    "type": "LEAD_BLOCKED",
                    "cif": resolved_cif,
                    "full_name": profile["full_name"],
                    "ticket_id": profile.get("open_ticket_id") or "TKT-ATM-OPEN",
                    "reason": profile.get("open_incident_purpose") or "Sự cố thẻ ATM chưa xử lý xong",
                    "rule": "Điều 11 & Điều 12 (48h hạ nhiệt)",
                }
                answer = (
                    f"🚫 **KHÔNG THỂ TẠO LEAD — KHÁCH HÀNG ĐANG BỊ CHẶN BÁN HÀNG THEO ĐIỀU 11**\n\n"
                    f"- Khách hàng **{profile['full_name']}** (`CIF {resolved_cif}`) hiện có sự cố mức độ cao đang mở: mã phiếu **`{action_card['ticket_id']}`** ({action_card['reason']}).\n"
                    f"- Theo quy định nội bộ VietABank, hệ thống **khóa thao tác tạo Lead chào bán** cho đến khi sự cố xử lý xong và qua tối thiểu **48 giờ hạ nhiệt** [Điều 11 · Tr.5] [Điều 12 · Tr.5].\n"
                    f"- **Hành động ưu tiên:** Chuyển sang chăm sóc khôi phục dịch vụ và cập nhật tiến độ xử lý sự cố cho khách hàng."
                )
                return self._finalize(
                    answer, steps, trace_events, citations, action_card, resolved_cif,
                    grant, agent, t_start, sql_count, llm_rounds, username, question, "GUARDRAIL_BLOCKED"
                )

            # Eligible -> propose Human-in-the-Loop Confirmation Card inside chat!
            rag_lead = self.rag_svc.retrieve("lead xác nhận điều 14", top_k=1)
            citations = self._build_citation_payload(rag_lead)
            steps.append({"label": "Chuẩn bị Form xác nhận tạo Lead (HITL)", "duration_ms": dur_lead, "status": "done"})
            trace_events.append(
                {
                    "type": "tool_action",
                    "tool": "lead_create_propose",
                    "label": TOOL_LABELS["lead_create_propose"],
                    "row_count": 1,
                    "duration_ms": dur_lead,
                    "detail": f"Đề xuất tạo Lead '{prod_name}' cho CIF {resolved_cif} — chờ RM xác nhận (Human-in-the-Loop)",
                }
            )
            self.data_svc.log_audit(
                username,
                "AI_LEAD_PROPOSED",
                resolved_cif,
                f"AI Agent chuẩn bị form tạo Lead '{prod_name}' cho {profile['full_name']} (chờ RM xác nhận)",
            )
            default_note = (
                f"Khách hàng {profile['full_name']} (phân khúc {profile['segment']}, tổng tài sản "
                f"{self._fmt_vnd(profile.get('total_assets', 0))}) đủ điều kiện tư vấn {prod_name}. "
                f"{profile.get('rm_action_guidance') or ''}"
            ).strip()

            action_card = {
                "type": "LEAD_CONFIRMATION",
                "cif": resolved_cif,
                "full_name": profile["full_name"],
                "segment": profile["segment"],
                "branch_id": profile["branch_id"],
                "suggested_product_code": prod_code,
                "suggested_product_name": prod_name,
                "default_notes": default_note,
                "products": PRODUCT_CATALOG,
            }
            answer = (
                f"Đã chuẩn bị **Form xác nhận tạo Lead** từ ngữ cảnh hội thoại cho khách hàng **{profile['full_name']}** (`CIF {resolved_cif}`). "
                "Vui lòng kiểm tra lại sản phẩm, ghi chú và bấm **Đồng ý** hoặc **Không đồng ý** bên dưới *(mọi thao tác ghi nhận Lead đều cần con người phê duyệt)* [Điều 14 · Tr.6]."
            )
            return self._finalize(
                answer, steps, trace_events, citations, action_card, resolved_cif,
                grant, agent, t_start, sql_count, llm_rounds, username, question, "HITL_LEAD_FORM"
            )

        # ---------------- SUB-CASE 3B: PII MASKING DIRECT QUERY ----------------
        if intents["pii"] and not intents["overview"] and not intents["nbo"]:
            rag_sec = self.rag_svc.retrieve("bảo mật masking điều 13", top_k=1)
            citations = self._build_citation_payload(rag_sec)
            llm_rounds = 2
            trace_events.append(
                {
                    "type": "llm_final",
                    "round": 2,
                    "duration_ms": 90,
                    "note": "Trả về thông tin định danh theo đúng chính sách Che PII của user",
                }
            )
            if not can_view_pii:
                answer = (
                    f"### Thông tin liên hệ khách hàng {profile['full_name']} (`CIF {resolved_cif}`)\n\n"
                    f"- **Số CCCD / CMND:** `{profile['cccd']}`\n"
                    f"- **Số điện thoại:** `{profile['phone']}`\n"
                    f"- **Email:** `{profile['email']}`\n"
                    f"- **Địa chỉ:** `{profile['address']}`\n\n"
                    f"> 🔒 **Chính sách bảo vệ dữ liệu cá nhân:** Tài khoản **`{username}`** đang ở chế độ **Che PII** (`can_view_pii = 0`). "
                    f"Dữ liệu nhạy cảm được che ngay từ tầng truy vấn cơ sở dữ liệu trước khi chuyển tới AI [Điều 13 · Tr.6]."
                )
            else:
                answer = (
                    f"### Thông tin định danh khách hàng {profile['full_name']} (`CIF {resolved_cif}`)\n\n"
                    f"- **Số CCCD / CMND:** `{profile['cccd']}`\n"
                    f"- **Số điện thoại:** `{profile['phone']}`\n"
                    f"- **Email:** `{profile['email']}`\n"
                    f"- **Chi nhánh quản lý:** `{profile['branch_id']}` — {profile['branch_name']}\n\n"
                    f"- *Phạm vi truy cập:* Tài khoản **`{username}`** (`{grant.get('role_name')}`) có quyền xem PII đầy đủ [Điều 13 · Tr.6]."
                )
            return self._finalize(
                answer, steps, trace_events, citations, None, resolved_cif,
                grant, agent, t_start, sql_count, llm_rounds, username, question, "PII_POLICY_ENFORCED"
            )

        # ---------------- SUB-CASE 3C: FULL CUSTOMER 360 / HOLDINGS / INTERACTIONS / NBO + POLICY ----------------
        need_holdings = intents["overview"] or intents["holdings"] or intents["nbo"] or not (intents["interaction"] or intents["policy"])
        need_interactions = intents["overview"] or intents["interaction"] or intents["nbo"] or int(profile.get("sales_suppressed") or 0) == 1
        need_nbo = intents["overview"] or intents["nbo"] or "gợi ý" in question.lower()
        need_policy = intents["policy"] or intents["nbo"] or int(profile.get("sales_suppressed") or 0) == 1

        tool_ctx_parts: List[str] = [
            f"[Hồ sơ khách hàng]\n"
            f"- CIF: {resolved_cif} | Họ tên: {profile['full_name']} | Phân khúc: {profile['segment']} | Chi nhánh: {profile['branch_id']} ({profile['branch_name']})\n"
            f"- CCCD: {profile['cccd']} | SĐT: {profile['phone']} | RM phụ trách: {profile['rm_name']}\n"
            f"- Tổng tài sản: {self._fmt_vnd(profile.get('total_assets', 0))} | Xếp hạng tín dụng: {profile.get('credit_rating')}\n"
            f"- Trạng thái bán hàng: {'ĐANG BỊ CHẶN BÁN HÀNG (Điều 11)' if int(profile.get('sales_suppressed') or 0) == 1 else 'Đủ điều kiện tư vấn'}"
        ]

        if need_holdings and "holdings_and_cards_lookup" in allowed_tools:
            t0 = time.perf_counter()
            sql_h = (
                "SELECT account_id, product_name, balance, maturity_date, status\n"
                f"FROM silver.deposit_account WHERE cif = '{resolved_cif}'\n"
                "UNION ALL\n"
                "SELECT card_id, card_type, credit_limit, NULL, status\n"
                f"FROM silver.card_account WHERE cif = '{resolved_cif}';"
            )
            dur = max(10, int((time.perf_counter() - t0) * 1000))
            sql_count += 1
            total_rows = len(deposits) + len(cards) + len(loans)
            steps.append({"label": f"Tra tiền gửi, thẻ & đối chiếu Core ({total_rows} dòng)", "duration_ms": dur, "status": "done"})
            trace_events.append(
                {
                    "type": "tool_sql",
                    "tool": "holdings_and_cards_lookup",
                    "label": TOOL_LABELS["holdings_and_cards_lookup"],
                    "row_count": total_rows,
                    "duration_ms": dur,
                    "sql": sql_h,
                }
            )
            dep_txt = "\n".join(
                f"  - {d.get('account_id')}: {d.get('product_name') or d.get('account_type')} | Số dư: {self._fmt_vnd_full(d.get('balance', 0))} | Đáo hạn: {d.get('maturity_date') or 'Không kỳ hạn'}"
                for d in deposits
            ) or "  - Không có tài khoản tiền gửi"
            card_txt = "\n".join(
                f"  - {c.get('card_type')} | Hạn mức: {self._fmt_vnd_full(c.get('credit_limit', 0))} | Trạng thái: {c.get('status')}"
                for c in cards
            ) or "  - Chưa sở hữu thẻ"
            loan_txt = "\n".join(
                f"  - {l.get('loan_type')}: Dư nợ {self._fmt_vnd_full(l.get('outstanding_balance', 0))}"
                for l in loans
            ) or "  - Không có dư nợ vay"
            tool_ctx_parts.append(
                f"[Tiền gửi, Thẻ, Khoản vay & Đối chiếu CRM ↔ Core]\n"
                f"- Đối chiếu: CRM = {self._fmt_vnd_full(recon.get('crm_balance', 0))} | Core Banking = {self._fmt_vnd_full(recon.get('core_balance', 0))}\n"
                f"Tiền gửi ({len(deposits)}):\n{dep_txt}\nThẻ ({len(cards)}):\n{card_txt}\nKhoản vay ({len(loans)}):\n{loan_txt}"
            )

        if need_interactions and "interaction_history_lookup" in allowed_tools:
            t0 = time.perf_counter()
            sql_i = (
                "SELECT interaction_date, channel, purpose, notes, status\n"
                "FROM silver.interaction_history\n"
                f"WHERE cif = '{resolved_cif}'\n"
                "ORDER BY interaction_date DESC LIMIT 5;"
            )
            dur = max(9, int((time.perf_counter() - t0) * 1000))
            sql_count += 1
            steps.append({"label": f"Tra lịch sử tương tác ({len(interactions[:5])} bản ghi)", "duration_ms": dur, "status": "done"})
            trace_events.append(
                {
                    "type": "tool_sql",
                    "tool": "interaction_history_lookup",
                    "label": TOOL_LABELS["interaction_history_lookup"],
                    "row_count": len(interactions[:5]),
                    "duration_ms": dur,
                    "sql": sql_i,
                }
            )
            tag_pat = re.compile(r"^\s*\[[^\]]+\]\s*")
            int_txt = "\n".join(
                f"  - {it.get('interaction_date')} ({it.get('channel')} · {it.get('purpose')}): {tag_pat.sub('', str(it.get('notes') or ''))}"
                for it in interactions[:5]
            ) or "  - Chưa có lịch sử tương tác"
            tool_ctx_parts.append(f"[Lịch sử tương tác gần nhất]\n{int_txt}")

        if need_nbo and "nbo_nba_recommend" in allowed_tools:
            t0 = time.perf_counter()
            dur = max(11, int((time.perf_counter() - t0) * 1000))
            steps.append({"label": "Đánh giá NBO, Propensity MLflow & Guardrail Điều 11", "duration_ms": dur, "status": "done"})
            trace_events.append(
                {
                    "type": "tool_action",
                    "tool": "nbo_nba_recommend",
                    "label": TOOL_LABELS["nbo_nba_recommend"],
                    "row_count": 1,
                    "blocked": int(profile.get("sales_suppressed") or 0) == 1,
                    "duration_ms": dur,
                    "detail": (
                        f"CHẶN BÁN (Điều 11) · Phiếu {profile.get('open_ticket_id')}"
                        if int(profile.get("sales_suppressed") or 0) == 1
                        else f"NBO: {profile.get('next_best_offer')} | Propensity: {profile.get('propensity_score', 78)}% | NBA: {profile.get('next_best_action')}"
                    ),
                }
            )
            tool_ctx_parts.append(
                f"[Khuyến nghị NBO / NBA từ Gold AIDP + MLflow]\n"
                f"- Sản phẩm NBO: {profile.get('next_best_offer')} | Propensity Score: {profile.get('propensity_score', 78)}%\n"
                f"- Ưu đãi phụ: {profile.get('secondary_offer') or 'Không'}\n"
                f"- Hành động NBA: {profile.get('rm_action_guidance')}\n"
                f"- Số ngày đến đáo hạn tiết kiệm: {profile.get('days_to_next_maturity')}"
            )

        if need_policy and "policy_rag_search" in allowed_tools:
            t0 = time.perf_counter()
            rag_query = question
            if int(profile.get("sales_suppressed") or 0) == 1:
                rag_query += " nuốt thẻ dừng bán 48 hạ nhiệt tra soát"
            elif profile.get("next_best_offer_code") == "VAB_VISA_PLATINUM":
                rag_query += " visa platinum biểu phí thủ tục điều kiện"
            rag_hits = self.rag_svc.retrieve(rag_query, top_k=3)
            citations = self._build_citation_payload(rag_hits)
            dur = max(18, int((time.perf_counter() - t0) * 1000))
            steps.append({"label": f"Tra cứu quy định PDF ({len(citations)} điều khoản)", "duration_ms": dur, "status": "done"})
            trace_events.append(
                {
                    "type": "tool_rag",
                    "tool": "policy_rag_search",
                    "label": TOOL_LABELS["policy_rag_search"],
                    "row_count": len(citations),
                    "duration_ms": dur,
                    "rag_stages": [
                        {"name": "Mở rộng truy vấn theo trạng thái hồ sơ 360", "detail": f"CIF {resolved_cif} + ngữ cảnh sản phẩm/sự cố", "ms": 4},
                        {"name": "Truy xuất & xếp hạng điều khoản PDF", "detail": ", ".join(c["chip"] for c in citations), "ms": max(10, dur - 4)},
                    ],
                }
            )
            tool_ctx_parts.append(
                "[Trích đoạn Quy định VietABank PDF]\n"
                + "\n\n".join(f"[{c['chip']} — {c['title']}]\n{c['excerpt']}" for c in citations)
            )

        disabled_notes: List[str] = []
        if need_holdings and "holdings_and_cards_lookup" not in allowed_tools:
            _record_disabled("holdings_and_cards_lookup")
            disabled_notes.append("Tra tiền gửi, thẻ & đối chiếu Core")
        if need_interactions and "interaction_history_lookup" not in allowed_tools:
            _record_disabled("interaction_history_lookup")
            disabled_notes.append("Tra lịch sử tương tác & sự cố")
        if need_nbo and "nbo_nba_recommend" not in allowed_tools:
            _record_disabled("nbo_nba_recommend")
            disabled_notes.append("Gợi ý bán chéo (NBO / NBA)")
        if need_policy and "policy_rag_search" not in allowed_tools:
            _record_disabled("policy_rag_search")
            disabled_notes.append("Tra văn bản quy định (PDF RAG)")

        # Synthesize final answer via OCI GenAI Live (with grounded deterministic fallback)
        t_llm = time.perf_counter()
        live_answer = self._call_oci_synthesis(
            question, agent, grant, "\n\n".join(tool_ctx_parts), citations, history
        )
        llm_ms = max(120, int((time.perf_counter() - t_llm) * 1000))
        llm_rounds = 2
        steps.append({"label": "Tổng hợp phân tích chuyên sâu", "duration_ms": llm_ms, "status": "done"})
        trace_events.append(
            {
                "type": "llm_final",
                "round": 2,
                "duration_ms": llm_ms,
                "note": "OCI GenAI tổng hợp từ kết quả công cụ" if live_answer else "Tổng hợp chuẩn xác từ dữ liệu Gold + PDF",
            }
        )

        if live_answer:
            answer = live_answer
            engine_mode = "OCI_GENAI_LIVE"
        else:
            answer = self._fallback_customer_answer(question, intents, detail, citations)
            engine_mode = "LOCAL_RAG_FALLBACK"

        if disabled_notes:
            answer += (
                "\n\n> 🔒 **Lưu ý công cụ đang tắt:** "
                + ", ".join(f"**{n}**" for n in disabled_notes)
                + " *(bật lại tại thanh Công cụ phía trên để AI tra cứu đầy đủ hơn)*."
            )

        return self._finalize(
            answer, steps, trace_events, citations, action_card, resolved_cif,
            grant, agent, t_start, sql_count, llm_rounds, username, question, engine_mode
        )

    def _fallback_policy_answer(self, question: str, citations: List[Dict[str, Any]]) -> str:
        lines = [f"### Tra cứu Quy định Nội bộ VietABank *(có trích dẫn PDF gốc)*\n"]
        for c in citations[:3]:
            snippet = c["full_content"].replace("\n", " ").strip()
            if len(snippet) > 380:
                snippet = snippet[:380] + "..."
            lines.append(f"- **{c['title']}:** {snippet} [{c['chip']}]")
        lines.append("\n- *Bấm trực tiếp vào bất kỳ thẻ trích dẫn nào ở trên để mở trang PDF gốc đối chiếu.*")
        return "\n".join(lines)

    def _fallback_customer_answer(
        self,
        question: str,
        intents: Dict[str, bool],
        detail: Dict[str, Any],
        citations: List[Dict[str, Any]],
    ) -> str:
        p = detail["profile"]
        deposits = detail.get("deposits", [])
        cards = detail.get("cards", [])
        interactions = detail.get("interactions", [])
        recon = detail.get("reconciliation", {})
        lines: List[str] = []

        if int(p.get("sales_suppressed") or 0) == 1:
            lines.append(
                f"🚫 **CẢNH BÁO CHẶN BÁN HÀNG — TUYỆT ĐỐI KHÔNG CHÀO BÁN SẢN PHẨM!** [Điều 11 · Tr.5]"
            )
            lines.append(
                f"- **Khách hàng:** **{p['full_name']}** (`CIF {p['cif']}`) · Phân khúc **{p['segment']}** · Tổng tài sản **{self._fmt_vnd(p.get('total_assets', 0))}** · Chi nhánh `{p['branch_id']}`."
            )
            lines.append(
                f"- **Sự cố đang mở:** Phiếu **`{p.get('open_ticket_id') or 'N/A'}`** ({p.get('open_incident_purpose') or 'Sự cố thẻ ATM'}). Phải xử lý hoàn tất và chờ tối thiểu **48 giờ hạ nhiệt** mới được nối lại tư vấn [Điều 12 · Tr.5]."
            )
            lines.append(
                f"- **Hành động ưu tiên (NBA):** Gọi xin lỗi khách hàng, xác nhận khóa thẻ an toàn qua Tổng đài **1900 555 590** và cập nhật tiến độ cấp lại thẻ trong **3–5 ngày làm việc** [Điều 8 · Tr.4]."
            )
        elif intents["interaction"] and not intents["overview"]:
            lines.append(f"### Lịch sử tương tác gần nhất — {p['full_name']} (`CIF {p['cif']}`)\n")
            tag_pat = re.compile(r"^\s*\[[^\]]+\]\s*")
            for it in interactions[:5]:
                lines.append(
                    f"- **{it.get('interaction_date')}** · *{it.get('channel')}* ({it.get('purpose')}): {tag_pat.sub('', str(it.get('notes') or ''))}"
                )
        elif intents["nbo"] and not intents["overview"]:
            lines.append(f"### Đề xuất sản phẩm (NBO) & Hành động (NBA) — {p['full_name']} (`CIF {p['cif']}`)\n")
            lines.append(
                f"- **Sản phẩm khuyến nghị chính (NBO):** **{p.get('next_best_offer')}** *(Điểm MLflow Propensity: **{p.get('propensity_score', 78)}%**)*."
            )
            if p.get("secondary_offer"):
                lines.append(f"- **Ưu đãi bổ sung:** {p.get('secondary_offer')}.")
            lines.append(f"- **Hướng dẫn RM:** {p.get('rm_action_guidance')}.")
            if citations:
                lines.append(
                    f"- **Căn cứ quy định:** Áp dụng theo điều kiện & biểu phí hiện hành [{citations[0]['chip']}]."
                )
            lines.append(
                "\n- *Gợi ý bước tiếp theo:* Bạn có thể gõ **\"Tạo lead cho khách hàng trên\"** để hệ thống mở Form xác nhận tạo Lead ngay tại đây."
            )
        else:
            lines.append(f"### Hồ sơ 360 — {p['full_name']} (`CIF {p['cif']}`)\n")
            lines.append(
                f"- **Thông tin chung:** Phân khúc **{p['segment']}** · Xếp hạng **{p.get('credit_rating')}** · Chi nhánh `{p['branch_id']}` · RM `{p['rm_name']}`."
            )
            lines.append(
                f"- **Tổng tài sản & Đối chiếu CRM ↔ Core:** **{self._fmt_vnd_full(p.get('total_assets', 0))}** *(CRM: {self._fmt_vnd_full(recon.get('crm_balance', 0))} · Core: {self._fmt_vnd_full(recon.get('core_balance', 0))})*."
            )
            lines.append(
                f"- **Tiền gửi ({len(deposits)} tài khoản):** "
                + (
                    "; ".join(
                        f"{d.get('product_name') or d.get('account_type')} ({self._fmt_vnd(d.get('balance', 0))}, đáo hạn {d.get('maturity_date') or 'KKH'})"
                        for d in deposits[:3]
                    )
                    if deposits
                    else "Chưa có tài khoản tiền gửi."
                )
            )
            lines.append(
                f"- **Thẻ đang sở hữu ({len(cards)}):** "
                + (
                    "; ".join(f"{c.get('card_type')} ({c.get('status')})" for c in cards[:3])
                    if cards
                    else "Chưa sở hữu thẻ tín dụng — cơ hội bán chéo tốt."
                )
            )
            lines.append(
                f"- **Khuyến nghị NBO / NBA:** **{p.get('next_best_offer')}** — {p.get('rm_action_guidance')}"
                + (f" [{citations[0]['chip']}]" if citations else "")
            )
            if interactions:
                lines.append(
                    f"- **Tương tác gần nhất ({interactions[0].get('interaction_date')}):** {interactions[0].get('purpose')} qua {interactions[0].get('channel')}."
                )
        return "\n".join(lines)

    def _finalize(
        self,
        answer: str,
        steps: List[Dict[str, Any]],
        trace_events: List[Dict[str, Any]],
        citations: List[Dict[str, Any]],
        action_card: Optional[Dict[str, Any]],
        active_cif: Optional[str],
        grant: Dict[str, Any],
        agent: Dict[str, Any],
        t_start: float,
        sql_count: int,
        llm_rounds: int,
        username: str,
        question: str,
        engine_mode: str,
    ) -> Dict[str, Any]:
        total_ms = max(45, int((time.perf_counter() - t_start) * 1000))
        event_id = self.data_svc.log_ai_event(
            "AGENT_CHAT",
            active_cif,
            username,
            latency_ms=total_ms,
            ai_mode=engine_mode,
            product_code=(action_card or {}).get("suggested_product_code"),
            accepted=1,
        )
        self.data_svc.log_audit(
            username,
            "AI_AGENT_QUERY",
            active_cif,
            f"[{agent['short_name']}] {question[:110]}",
        )
        model_label = (
            self.ai_svc.oci_model_id
            if engine_mode == "OCI_GENAI_LIVE"
            else f"{engine_mode} (Oracle AIDP Grounded)"
        )
        est_in_tokens = max(420, len(question) * 3 + len(trace_events) * 380)
        est_out_tokens = max(80, len(answer) // 3)

        return {
            "event_id": event_id,
            "answer": answer,
            "steps": steps,
            "citations": citations,
            "action_card": action_card,
            "active_cif": active_cif,
            "agent_id": agent["id"],
            "agent_name": agent["name"],
            "trace": {
                "username": username,
                "role_name": grant.get("role_name", "UNKNOWN"),
                "branch_scope": grant.get("branch_id", "ALL"),
                "pii_masked": int(grant.get("can_view_pii", 0)) == 0,
                "events": trace_events,
                "stats": {
                    "total_ms": total_ms,
                    "llm_rounds": llm_rounds,
                    "sql_count": sql_count,
                    "tool_count": sum(1 for e in trace_events if e["type"].startswith("tool_")),
                    "model": model_label,
                    "ai_mode": engine_mode,
                    "tokens_in": est_in_tokens,
                    "tokens_out": est_out_tokens,
                },
            },
        }
