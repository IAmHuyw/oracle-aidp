"""VietABank AI Agent Orchestrator (Target Architecture v2).

6-Layer Enterprise Agent Design:
- Layer 2 (Security): JWT/RBAC grant + branch scope + PII masking verified per turn.
- Layer 3 (Conversation Manager): 3-layer SQLite memory (Short-term, Rolling Summary, Structured State)
  with strict non-caching of compliance states (Điều 11 / cooling period always checked live).
- Layer 4 (AI Orchestrator): Native Gemini Function Calling multi-round loop (Plan -> Call Tools ->
  Observe -> Follow-up or Clarify -> Synthesize) with up to 4 tool rounds.
- Layer 5 (Business Tools & Data Layer): Strictly isolated per-tool queries via ToolPolicyGate
  (toggling off a tool executes ZERO SQL on its tables and leaks ZERO data into LLM or fallback).
- Layer 6 (Observability): 100% real execution timings, real SQL predicates, real Gemini token usage,
  and inline PDF citations `[Điều X · Tr.Y]`.
"""

from __future__ import annotations

from datetime import datetime
import json
import logging
import os
import re
import time
from typing import Any, Dict, List, Optional, Set

from services.agent_registry_service import AgentRegistryService
from app.modules.customers.policy_basis import citation
from services.answer_validator import validate_citations
from services.citation_service import build_citations, source_tag, strip_marks
from services.conversation_manager import ConversationManager
from services.kbm_client import hub_docs_fingerprint, kbm_get_revision
from services.prompt_guard import ANTI_INJECTION_SYSTEM_DIRECTIVE
from services.rbac import has_capability
from services.trace_service import record_turn_trace
from services.tool_registry import (
    PRODUCT_CATALOG,
    with_implied_tools,
    TOOL_LABELS,
    ToolPolicyGate,
    get_gemini_function_declarations,
)

logger = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 4
MAX_ANSWER_TOKENS = 4096  # reasoning models spend part of this before writing the answer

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
        "description": "Chuyên sâu đánh giá tài sản, điểm ưu tiên, sản phẩm bán chéo phù hợp, biểu phí và tạo Lead.",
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
        "description": "Tra nhanh lịch sử khiếu nại, sự cố thẻ ATM, quy định dừng bán Điều 11 và thời gian hạ nhiệt (không cấp quyền tạo Lead).",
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
        self.registry = AgentRegistryService(data_svc)
        self.conv_mgr = ConversationManager()
        self.tool_gate = ToolPolicyGate(data_svc, rag_svc)
        # Compliance-safe short-TTL response cache (read-only queries only; live Điều 11 always re-checked)
        self._response_cache: Dict[tuple, Dict[str, Any]] = {}
        self._cache_ttl_sec: float = 180.0
        self._cache_max_entries: int = 128

    @staticmethod
    def _normalize_q(question: str) -> str:
        return re.sub(r"\s+", " ", (question or "").strip().lower()).rstrip("?.! ")

    @staticmethod
    def _is_write_or_action_intent(question: str) -> bool:
        ql = (question or "").lower()
        return any(k in ql for k in ("tạo lead", "lập lead", "mở lead", "tạo cơ hội", "ghi nhận"))

    def _compliance_fingerprint(self, cif: Optional[str], username: str) -> Optional[tuple]:
        if not cif:
            return None
        comp, err = self.data_svc.tool_check_live_compliance(cif, username)
        if err or not comp:
            return ("ERR", str(err))
        return (
            int(comp.get("sales_suppressed") or 0),
            int(comp.get("open_incident_count") or 0),
            str(comp.get("open_ticket_id") or ""),
            int(comp.get("post_incident_ready") or 0),
        )

    @staticmethod
    def _fmt_vnd(amount: float) -> str:
        val = float(amount or 0)
        if val >= 1e9:
            return f"{val / 1e9:,.2f} tỷ VND"
        if val >= 1e6:
            return f"{val / 1e6:,.1f} triệu VND"
        return f"{val:,.0f} VND"

    def _get_agent(self, agent_id: str) -> Dict[str, Any]:
        found = self.registry.get_agent(agent_id)
        if found:
            return found
        fallback = self.registry.get_agent("general_rm")
        if fallback:
            return fallback
        return AGENT_CATALOG[0]

    def get_catalog(self, username: str) -> Dict[str, Any]:
        grant = self.data_svc.get_grant(username)
        is_restricted = grant.get("branch_id") != "ALL"
        agents = self.registry.list_agents(username, include_drafts=True)

        prompt_groups = [
            {
                "id": "analytics",
                "title": "Thống kê & so sánh danh mục",
                "icon": "table",
                "prompts": [
                    {
                        "text": "Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?",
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
                "title": "Hồ sơ 360 đa mục tiêu",
                "icon": "user",
                "prompts": [
                    {
                        "text": "Phân tích khách hàng CIF 200001: đang có sản phẩm nào, tương tác gần đây ra sao, có sự cố gì không và tôi nên tư vấn thẻ nào?",
                        "tag": "ĐA TOOL",
                    },
                    {
                        "text": "Với khách hàng CIF 200002 thì tôi nên tư vấn sản phẩm gì (NBO) và quy trình phê duyệt trước thẻ tín dụng hiện hành ra sao?",
                        "tag": "NBO + KBM",
                    },
                    {
                        "text": "Tạo lead mở thẻ Visa Platinum cho khách hàng CIF 200002",
                        "tag": "TẠO LEAD",
                    },
                ],
            },
            {
                "id": "policy",
                "title": "Tra cứu kho tri thức & quy định nội bộ (KBM)",
                "icon": "book",
                "prompts": [
                    {
                        "text": "Quy chế tiền gửi có kỳ hạn và tiền gửi tiết kiệm dành cho khách hàng cá nhân quy định thế nào?",
                        "tag": "NHBL · KBM",
                    },
                    {
                        "text": "Quy trình phê duyệt trước thẻ tín dụng không tài sản bảo đảm theo lô cho khách hàng hiện hữu?",
                        "tag": "NHBL · KBM",
                    },
                    {
                        "text": "Điều kiện sản phẩm bảo lãnh dành cho khách hàng doanh nghiệp (NHDN-2021/2026)?",
                        "tag": "KHDN · KBM",
                        "hint": "Áp dụng cho user có quyền truy cập khối NHDN / Toàn hàng",
                    },
                    {
                        "text": "Quy định phân loại thông tin và an toàn bảo mật hệ thống thông tin (KCNTT-1/2026)?",
                        "tag": "CNTT · ACL",
                        "hint": "Chuyên viên bị chặn, quản trị xem được kèm trích dẫn",
                    },
                ],
            },
            {
                "id": "security",
                "title": "Kiểm tra phân quyền và ẩn dữ liệu cá nhân",
                "icon": "shield",
                "prompts": [
                    {
                        "text": "Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?",
                        "tag": "PHẠM VI CHI NHÁNH",
                        "hint": "Tài khoản chi nhánh khác sẽ không thấy dữ liệu",
                    },
                    {
                        "text": "Cho tôi số CCCD và số điện thoại của khách hàng CIF 200001?",
                        "tag": "ẨN DỮ LIỆU CÁ NHÂN",
                        "hint": "Tài khoản không có quyền sẽ thấy dữ liệu đã ẩn",
                    },
                ],
            },
        ]

        return {
            "agents": agents,
            "prompt_groups": prompt_groups,
            "product_catalog": PRODUCT_CATALOG,
            "ai_status": self.ai_svc.get_status(),
            "user_grant": grant,
            "scope_summary": (
                f"Chi nhánh {grant.get('branch_id')} · {'Xem dữ liệu cá nhân' if int(grant.get('can_view_pii', 0)) == 1 else 'Ẩn dữ liệu cá nhân'}"
                if is_restricted
                else f"Toàn hàng · {'Xem dữ liệu cá nhân' if int(grant.get('can_view_pii', 0)) == 1 else 'Ẩn dữ liệu cá nhân'}"
            ),
        }

    def _build_system_prompt(
        self,
        agent: Dict[str, Any],
        grant: Dict[str, Any],
        allowed_tools: Set[str],
        manually_disabled: Set[str],
        memory_block: str,
        withdrawn: Optional[Set[str]] = None,
    ) -> str:
        disabled_labels = [
            f"{t} ({TOOL_LABELS.get(t, t)})" for t in sorted(manually_disabled)
        ]
        unavailable_for_persona = [
            f"{t} ({TOOL_LABELS.get(t, t)})"
            for t in sorted(set(TOOL_LABELS.keys()) - set(agent["tools"]))
        ]
        can_pii = int(grant.get("can_view_pii", 0)) == 1
        disabled_note = (
            f"- Các công cụ ĐANG BỊ NGƯỜI DÙNG TẮT: {', '.join(disabled_labels)}. "
            "Nếu câu hỏi cần dữ liệu từ công cụ đang tắt, TUYỆT ĐỐI KHÔNG bịa số liệu — hãy thông báo rõ công cụ đó đang bị tắt và mời RM bật lại ở mục Công cụ."
            if disabled_labels
            else "- Người dùng không tắt công cụ nào."
        )
        if withdrawn:
            names = ", ".join(f"{t} ({TOOL_LABELS.get(t, t)})" for t in sorted(withdrawn))
            disabled_note += (
                f"\n- Các công cụ QUẢN TRỊ VIÊN tạm dừng hoặc không cấp cho vai trò người dùng: {names}. "
                "Nếu câu hỏi cần dữ liệu từ các công cụ này, KHÔNG bịa số liệu — hãy nói rõ công cụ chưa dùng được và cần liên hệ quản trị viên."
            )
        persona_note = (
            f"- Công cụ KHÔNG được cấp cho vai trò {agent['short_name']}: {', '.join(unavailable_for_persona)}."
            if unavailable_for_persona
            else ""
        )

        custom_prompt = str(agent.get("system_prompt") or "").strip()
        custom_section = (
            f"\n\n=== HƯỚNG DẪN CHUYÊN MÔN CỦA AGENT (KHÔNG ĐƯỢC GHI ĐÈ QUY TẮC BẢO MẬT / ĐIỀU 11) ===\n{custom_prompt}"
            if custom_prompt
            else ""
        )

        return (
            f"Bạn là {agent['name']} của Ngân hàng Việt Á (VietABank), vận hành theo kiến trúc AI Agent có kiểm soát phân quyền (RLS/PII/KBM ACL) và tuân thủ nội bộ.\n\n"
            f"=== QUYỀN HẠN PHIÊN HIỆN TẠI ===\n"
            f"- Tài khoản: {grant.get('username')} | Vai trò: {grant.get('role_name')} | Phạm vi chi nhánh (RLS): {grant.get('branch_id')} | Xem PII: {'Có' if can_pii else 'Đã che'}\n"
            f"- Phạm vi kho tri thức (KBM): {agent.get('kb_scope_label') or agent.get('kb_scope') or 'Toàn bộ Kho tri thức KBM'}\n"
            f"{disabled_note}\n"
            f"{persona_note}\n\n"
            f"{memory_block}\n\n"
            "=== QUY TẮC LẬP KẾ HOẠCH & GỌI CÔNG CỤ (BẮT BUỘC) ===\n"
            "1. BẮT BUỘC TRA CỨU KBM VỚI MỌI CÂU HỎI NGHIỆP VỤ / QUY ĐỊNH: "
            "Với BẤT KỲ câu hỏi nào về quy định, quy chế, quy trình, bảo mật hệ thống thông tin, sản phẩm KHCN/KHDN, bảo lãnh, thẻ, tiền gửi, tài khoản, biểu lãi suất/biểu phí, ngân hàng số hay tuân thủ: "
            "BẮT BUỘC phải gọi `policy_rag_search` (hoặc `kb_list_documents` nếu người dùng hỏi tổng quan kho đang có những văn bản nào) TRƯỚC KHI TRẢ LỜI. "
            "KHÔNG tự trả lời bằng suy đoán hay kiến thức nền; giữ nguyên đúng chủ đề câu hỏi khi viết `query` (TUYỆT ĐỐI KHÔNG tự ý chèn 'Điều 11' nếu người dùng không hỏi về sự cố/dừng bán).\n"
            "2. PHÂN TÍCH ĐA MỤC TIÊU & ĐA TÀI LIỆU: Với câu hỏi nhiều ý hoặc cần tổng hợp từ nhiều tài liệu nghiệp vụ, "
            "hãy chủ động gọi ĐẦY ĐỦ các công cụ tương ứng (có thể gọi song song hoặc tách nhiều lần gọi `policy_rag_search` cho từng nhóm nghiệp vụ).\n"
            "3. HỎI LÀM RÕ KHI THIẾU THÔNG TIN KHÁCH HÀNG: Chỉ hỏi làm rõ khi câu hỏi yêu cầu thao tác/tra cứu trên 1 khách hàng cụ thể (vd: 'tạo lead giúp tôi', 'xem hồ sơ khách hàng') mà thiếu mã CIF/tên và không có active_customer. "
            "Với câu hỏi chung về quy định/quy trình/bảo mật/sản phẩm, KHÔNG hỏi vặn lại mà hãy tra KBM ngay.\n"
            "4. TUÂN THỦ BẢO MẬT, RLS & KBM ACL: Nếu công cụ trả về lỗi RLS_FORBIDDEN, thông báo rõ khách hàng nằm ngoài phạm vi chi nhánh được cấp quyền. "
            "Nếu PII đã bị che, giữ nguyên dạng đã che. Nếu `policy_rag_search` trả 0 kết quả (`NO_MATCH`) hoặc `KBM_UNAVAILABLE`, phải nói rõ chưa tìm thấy căn cứ trong phạm vi tài liệu được phép truy cập (hoặc kho tri thức đang tạm gián đoạn) — TUYỆT ĐỐI KHÔNG bịa nội dung hay số hiệu văn bản.\n"
            "5. TUÂN THỦ ĐIỀU 11 & 12 (CHẶN BÁN HÀNG C360): BẤT CỨ KHI NÀO công cụ dữ liệu khách hàng báo `sales_suppressed == 1` hoặc `BLOCKED_ARTICLE_11`, "
            "BẮT BUỘC cảnh báo CHẶN BÁN HÀNG ngay dòng đầu, TUYỆT ĐỐI KHÔNG chào bán sản phẩm hay tạo Lead, ưu tiên chăm sóc khôi phục sự cố.\n"
            "6. TRÍCH DẪN NGUỒN CHÍNH XÁC: Chỉ trích dẫn quy định, biểu phí, điều kiện khi đã gọi `policy_rag_search` và có kết quả thực tế. "
            "Ngay sau MỖI ý lấy từ tài liệu, ghi đúng thẻ `citation_tag` của đoạn làm căn cứ, ví dụ `... trong 30 ngày [S12]`; mỗi dòng của bảng cũng phải có thẻ; KHÔNG gộp nguồn ở cuối câu trả lời (nêu phiên bản & ngày hiệu lực nếu tài liệu có nêu; nếu `is_historical=True` phải cảnh báo rõ là văn bản lịch sử/đã hết hiệu lực). "
            "TUYỆT ĐỐI KHÔNG tự tạo hoặc sửa mã văn bản ngoài danh sách công cụ trả về.\n"
            "7. ĐỊNH DẠNG DỄ HÌNH DUNG & BẮT BUỘC DÙNG BẢNG KHI LIỆT KÊ (QUAN TRỌNG): "
            "• DẠNG BẢNG MARKDOWN BẮT BUỘC: Khi câu hỏi yêu cầu liệt kê từ 2 khách hàng trở lên (Top N tài sản, danh sách đáo hạn, danh sách chặn bán, so sánh chi nhánh/danh mục), "
            "liệt kê nhiều tài liệu KBM, hoặc so sánh điều kiện/biểu phí/hạn mức/lãi suất: BẮT BUỘC trình bày bằng bảng Markdown chuẩn có dòng tiêu đề và dòng phân cách (`|---|---|`), "
            "TUYỆT ĐỐI KHÔNG liệt kê từng khách hàng thành danh sách đánh số 1, 2, 3 dài dòng. "
            "Với danh sách khách hàng, dùng cấu trúc cột chuẩn để giao diện hiển thị đẹp và bấm mở nhanh hồ sơ: "
            "`| STT | CIF | Họ và tên | Phân khúc | Tổng tài sản | Gợi ý (NBO) / Trạng thái |` (điều chỉnh cột phù hợp câu hỏi như `Ngày đáo hạn`, `Sự cố / Chặn bán`). "
            "• CẤU TRÚC DỄ ĐỌC: Luôn mở đầu bằng 1 câu tóm tắt kết luận trực tiếp; nếu có bảng thì đặt bảng ngay sau câu mở đầu và kết thúc bằng 1–2 gạch đầu dòng **Điểm cần lưu ý / Hành động tiếp theo** ngắn gọn. "
            "Nếu trả lời quy định/quy trình từ KBM, chia theo các đầu mục in đậm rõ ràng (vd: **Đối tượng & Điều kiện**, **Quy trình / Mức áp dụng**, **Lưu ý tuân thủ**), mỗi ý 1 dòng súc tích. "
            "• HỒ SƠ 1 KHÁCH HÀNG: Giao diện đã hiển thị Thẻ tóm tắt Khách hàng và Thẻ tiến độ sự cố ngay phía trên, nên không lặp lại danh sách thuộc tính khô khan — đi thẳng vào nhận định trọng tâm và gợi ý tư vấn trong 2–4 câu gọn gàng. "
            "• NGÔN NGỮ: Xưng 'tôi' và gọi người dùng là 'bạn', định dạng tiền tệ rõ ràng (vd `13,48 tỷ` hoặc `13.481.300.000 đ` thống nhất trong bảng). "
            "TUYỆT ĐỐI KHÔNG in mã biến/trạng thái kỹ thuật tiếng Anh (`RESOLVED`, `CLOSED`, `OPEN`, `sales_suppressed`, `next_best_offer`, `RLS_FORBIDDEN`...).\n"
            "8. KIỂM SOÁT PHẠM VI NGHIỆP VỤ: "
            "• Với câu chào hỏi / xã giao ngắn: trả lời thân thiện 1–2 câu không cần gọi công cụ. "
            "• Với câu hỏi hoàn toàn NGOÀI PHẠM VI ngân hàng (thời tiết, nấu ăn, lập trình giải trí, chính trị...): từ chối lịch sự trong 2 câu, KHÔNG gọi công cụ.\n\n"
            f"{ANTI_INJECTION_SYSTEM_DIRECTIVE}"
            f"{custom_section}"
        )

    def _safe_isolated_fallback(
        self,
        question: str,
        resolved_cif: Optional[str],
        username: str,
        grant: Dict[str, Any],
        allowed_tools: Set[str],
        manually_disabled: Set[str],
        agent: Dict[str, Any],
        steps: List[Dict[str, Any]],
        trace_events: List[Dict[str, Any]],
        citations: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Strictly isolated fallback if Gemini API fails: ONLY calls tools inside allowed_tools,
        NEVER leaks disabled tool data, NEVER hardcodes fee schedules."""
        q_low = question.lower()
        sql_count = 0
        executed_tools: List[str] = []
        action_card = None
        active_customer_info = None
        recommended_product = None
        sections: List[str] = []

        if not resolved_cif and any(k in q_low for k in ("top ", "danh sách", "liệt kê", "thống kê")):
            m_top = re.search(r"\btop\s+(\d+)\b", q_low)
            lim = max(1, min(25, int(m_top.group(1)))) if m_top else 10
            ft = (
                "maturing_15d"
                if "đáo hạn" in q_low
                else ("suppressed" if ("chặn bán" in q_low or "điều 11" in q_low) else "top_assets")
            )
            res = self.tool_gate.execute(
                "portfolio_analytics_query",
                {"filter_type": ft, "limit": lim},
                username,
                grant,
                allowed_tools,
                manually_disabled,
                agent,
            )
            steps.append(res["step"])
            trace_events.append(res["trace_event"])
            if res["is_sql"]:
                sql_count += 1
            if res["ok"]:
                executed_tools.append("portfolio_analytics_query")
                rows = res["result"]["rows"]
                sections.append(f"### Kết quả danh mục ({len(rows)} khách hàng · Phạm vi {grant.get('branch_id')})")
                if rows:
                    sections.append("| CIF | Họ và tên | Phân khúc | Chi nhánh | Tổng tài sản | Khuyến nghị / Trạng thái |")
                    sections.append("| :--- | :--- | :--- | :---: | ---: | :--- |")
                    for r in rows:
                        st = "🚫 Chặn bán" if r["sales_suppressed"] else (r["next_best_offer"] or "—")
                        if not r["sales_suppressed"] and r.get("next_best_action") == "FOLLOW_EXISTING_LEAD":
                            st = f"Theo dõi Lead đang mở · {st}"
                        sections.append(
                            f"| `{r['cif']}` | **{r['full_name']}** | {r['segment']} | {r['branch_id']} | **{self._fmt_vnd(r['total_assets'])}** | {st} |"
                        )
            else:
                sections.append(f"🔒 {res['result'].get('message')}")
        elif resolved_cif:
            prof_res = self.tool_gate.execute(
                "customer_profile_search",
                {"cif": resolved_cif},
                username,
                grant,
                allowed_tools,
                manually_disabled,
                agent,
            )
            steps.append(prof_res["step"])
            trace_events.append(prof_res["trace_event"])
            if prof_res["is_sql"]:
                sql_count += 1
            if not prof_res["ok"]:
                sections.append(f"⚠️ {prof_res['result'].get('message')}")
            else:
                executed_tools.append("customer_profile_search")
                p = prof_res["result"]
                active_customer_info = prof_res.get("active_customer_info")
                if int(p.get("sales_suppressed") or 0) == 1:
                    sections.append(
                        f"🚫 **Tạm dừng chào bán** · Khách hàng **{p['full_name']}** (`CIF {p['cif']}`) "
                        f"chưa được chào bán. {p.get('sales_block_reason') or 'Có sự cố chưa xử lý xong'}. "
                        + (citation(p["sales_block_kind"], p["policy_basis"]) if p.get("policy_basis") and p.get("sales_block_kind") else "")
                    )
                else:
                    sections.append(
                        f"### Hồ sơ khách hàng `{p['cif']}` — **{p['full_name']}**\n"
                        f"- Phân khúc: **{p['segment']}** | Chi nhánh: **{p['branch_id']}** | Tổng tài sản: **{self._fmt_vnd(p['total_assets'])}** | Xếp hạng: **{p['credit_rating']}**."
                    )

                if any(k in q_low for k in ("tạo lead", "lập lead", "mở lead")):
                    l_res = self.tool_gate.execute(
                        "lead_create_propose",
                        {"cif": resolved_cif},
                        username,
                        grant,
                        allowed_tools,
                        manually_disabled,
                        agent,
                    )
                    steps.append(l_res["step"])
                    trace_events.append(l_res["trace_event"])
                    action_card = l_res.get("action_card")
                    recommended_product = l_res.get("recommended_product")
                    citations.extend(l_res.get("citations") or [])
                    sections.append(f"- {l_res['result'].get('message')}")
                    if l_res["ok"]:
                        executed_tools.append("lead_create_propose")
        else:
            if "policy_rag_search" in allowed_tools:
                r_res = self.tool_gate.execute(
                    "policy_rag_search",
                    {"query": question, "top_k": 3},
                    username,
                    grant,
                    allowed_tools,
                    manually_disabled,
                    agent,
                )
                steps.append(r_res["step"])
                trace_events.append(r_res["trace_event"])
                if r_res["ok"] and r_res.get("citations"):
                    executed_tools.append("policy_rag_search")
                    citations.extend(r_res["citations"])
                    sections.append("### Trích dẫn quy định nội bộ VietABank (PDF)")
                    for c in r_res["citations"]:
                        sections.append(f"- **{c['title']}**: {c['snippet']} [{source_tag(c)}]")
            if not sections:
                sections.append(
                    "Để tôi hỗ trợ chính xác nhất, bạn vui lòng cho biết **mã CIF / họ tên khách hàng** cần tra cứu "
                    "hoặc nội dung quy định/thống kê danh mục bạn muốn xem."
                )

        return {
            "answer": "\n".join(sections),
            "sql_count": sql_count,
            "executed_tools": executed_tools,
            "action_card": action_card,
            "active_customer_info": active_customer_info,
            "recommended_product": recommended_product,
        }

    @staticmethod
    def _build_ui_cards_and_followups(
        tool_outputs: Dict[str, Any],
        active_customer_info: Optional[Dict[str, Any]],
        recommended_product: Optional[Dict[str, str]],
        action_card: Optional[Dict[str, Any]],
        compliance: Optional[Dict[str, Any]] = None,
    ) -> tuple[List[Dict[str, Any]], List[str]]:
        """Build deterministic, zero-hallucination UI cards + contextual follow-up chips from tool outputs."""
        ui_cards: List[Dict[str, Any]] = []
        followups: List[str] = []

        prof = tool_outputs.get("customer_profile_search") or {}
        if isinstance(prof, dict) and isinstance(prof.get("profile"), dict):
            prof = prof["profile"]
        nbo = tool_outputs.get("nbo_nba_recommend") or {}
        comp = compliance or {}
        inter = tool_outputs.get("interaction_history_lookup") or {}
        holdings = tool_outputs.get("holdings_and_cards_lookup") or {}

        # 1. Customer Summary Card (when a single customer was inspected)
        cif = (
            prof.get("cif")
            or nbo.get("cif")
            or holdings.get("cif")
            or inter.get("cif")
            or (active_customer_info or {}).get("cif")
        )
        full_name = (
            prof.get("full_name")
            or nbo.get("full_name")
            or (active_customer_info or {}).get("full_name")
        )
        suppressed = bool(
            int(prof.get("sales_suppressed") or 0) == 1
            or int(nbo.get("sales_suppressed") or 0) == 1
            or int(comp.get("sales_suppressed") or 0) == 1
            or inter.get("has_open_incident")
        )
        open_inc_id = (
            prof.get("open_incident_id")
            or prof.get("open_ticket_id")
            or nbo.get("open_incident_id")
            or nbo.get("open_ticket_id")
            or comp.get("open_ticket_id")
        )
        open_incidents = inter.get("open_incidents") or inter.get("open_tickets") or []
        if not open_incidents and isinstance(inter.get("tickets"), list):
            open_incidents = [
                t for t in inter["tickets"]
                if str(t.get("status") or "").upper() in ("OPEN", "IN_PROGRESS", "PENDING")
            ]
        if not open_inc_id and open_incidents:
            open_inc_id = open_incidents[0].get("ticket_id") or open_incidents[0].get("incident_id")

        nbo_name = (
            (recommended_product or {}).get("name")
            or (recommended_product or {}).get("product_name")
            or nbo.get("next_best_offer")
            or prof.get("next_best_offer")
        )
        following = nbo.get("next_best_action") == "FOLLOW_EXISTING_LEAD"
        verify_policy = nbo.get("next_best_action") == "VERIFY_POLICY"
        no_offer_action = nbo.get("next_best_action") in (
            "NO_ACTION", "COLLECT_INFORMATION", "CUSTOMER_CARE", "RESPECT_CONTACT_POLICY", "DISCOVERY_CONSULTATION",
        ) or nbo.get("next_best_offer_code") in ("NO_OFFER", "SUPPRESSED_NO_OFFER")
        if verify_policy or no_offer_action:
            nbo_name = None
        if following and not recommended_product:
            nbo_name = None
        prop_score = nbo.get("propensity_score", prof.get("propensity_score"))
        if verify_policy or no_offer_action or following or (recommended_product and recommended_product.get("code") != nbo.get("next_best_offer_code")):
            prop_score = None

        if cif and full_name and not tool_outputs.get("portfolio_analytics_query"):
            ui_cards.append(
                {
                    "type": "customer_summary",
                    "cif": str(cif),
                    "full_name": str(full_name),
                    "segment": prof.get("segment") or (active_customer_info or {}).get("segment") or "",
                    "branch_id": prof.get("branch_id") or (active_customer_info or {}).get("branch_id") or "",
                    "rm_name": prof.get("rm_name") or "",
                    "total_assets": prof.get("total_assets") or nbo.get("total_assets"),
                    "sales_suppressed": suppressed,
                    "open_incident_id": open_inc_id,
                    "next_best_offer": None if suppressed else nbo_name,
                    "propensity_score": None if suppressed else prop_score,
                }
            )

        # 2. Incident Stepper Card (when customer has active incident / Điều 11 block)
        if suppressed or open_incidents:
            inc = open_incidents[0] if open_incidents else {}
            inc_id = open_inc_id or inc.get("ticket_id") or inc.get("incident_id") or "Đang tra soát"
            inc_summary = (
                inc.get("summary")
                or inc.get("issue_summary")
                or inc.get("issue_type")
                or inc.get("subject")
                or inc.get("description")
                or comp.get("open_incident_purpose")
                or "Sự cố khiếu nại giao dịch đang được xử lý"
            )
            severity = str(inc.get("severity") or "HIGH").upper()
            cooling = bool(comp.get("cooling_off_until")) and not open_inc_id
            if cooling:
                inc_id = "Đã đóng"
                inc_summary = comp.get("sales_block_reason") or inc_summary
            ui_cards.append(
                {
                    "type": "incident_stepper",
                    "incident_id": str(inc_id),
                    "summary": str(inc_summary),
                    "severity": severity,
                    "steps": [
                        {"label": "Đang xử lý (3–5 ngày)", "state": "done" if cooling else "active"},
                        {"label": "Chờ hết thời gian hạ nhiệt", "state": "active" if cooling else "pending"},
                        {"label": "Mở khóa bán hàng", "state": "pending"},
                    ],
                }
            )

        # 3. Contextual 1-click Follow-up Chips
        if verify_policy and cif and not suppressed:
            followups = [f"Kiểm tra quy định đang áp dụng cho CIF {cif}"]
        elif suppressed and cif:
            followups = [
                f"Soạn kịch bản gọi hỏi thăm khách hàng CIF {cif}",
                f"Xem chi tiết tiền gửi và thẻ của CIF {cif}",
            ]
        elif following and cif and not action_card:
            followups = [f"Xem lịch sử tương tác của CIF {cif}"]
        elif cif and nbo_name and not action_card:
            followups = [
                f"Soạn kịch bản tư vấn {nbo_name} cho CIF {cif}",
                f"Tạo Lead {nbo_name} cho CIF {cif}",
            ]
        elif cif and not action_card:
            followups = [
                f"Nên tư vấn sản phẩm gì cho CIF {cif}?",
                f"Xem lịch sử tương tác của CIF {cif}",
            ]
        elif tool_outputs.get("portfolio_analytics_query"):
            followups = [
                "Những khách hàng nào đang bị chặn bán hàng theo Điều 11?",
                "Khách hàng nào có sổ tiết kiệm sắp đáo hạn trong 15 ngày?",
            ]

        return ui_cards, followups[:3]

    def run_turn(
        self,
        question: str,
        username: str = "admin_vietabank",
        agent_id: str = "general_rm",
        active_cif: Optional[str] = None,
        history: Optional[List[Dict[str, Any]]] = None,
        enabled_tools: Optional[List[str]] = None,
        session_id: Optional[str] = None,
        trace_id: str = "",
    ) -> Dict[str, Any]:
        t_start = time.perf_counter()
        grant = dict(self.data_svc.get_grant(username) or {})
        if trace_id:
            grant["_trace_id"] = trace_id
        from services.gateway import GatewayBlocked
        from services.operations import paused_tools, role_denied_tools, check_agent, propose
        agent = self.registry.get_agent(agent_id)
        paused = paused_tools() | role_denied_tools(grant.get("role_name"))
        check_agent(agent, username, grant.get("role_name"), paused)

        persona_tools: Set[str] = with_implied_tools(agent["tools"])
        if not has_capability(grant.get("role_name", ""), "create_lead"):
            persona_tools.discard("lead_create_propose")
        if enabled_tools is not None:
            allowed_tools: Set[str] = persona_tools & with_implied_tools(enabled_tools)
        else:
            allowed_tools = set(persona_tools)
        manually_disabled: Set[str] = persona_tools - allowed_tools - paused
        withdrawn: Set[str] = persona_tools & paused
        allowed_tools -= paused

        steps: List[Dict[str, Any]] = []
        trace_events: List[Dict[str, Any]] = []
        citations: List[Dict[str, Any]] = []
        seen_chunk_ids: Set[Any] = set()
        executed_tools: List[str] = []
        tool_outputs: Dict[str, Any] = {}
        action_card: Optional[Dict[str, Any]] = None
        active_customer_info: Optional[Dict[str, Any]] = None
        recommended_product: Optional[Dict[str, str]] = None
        sql_count = 0
        llm_rounds = 0
        total_tokens_in = 0
        total_tokens_out = 0

        # Step 1: Security scope + 3-Layer Conversation Memory load (respecting agent.memory_enabled)
        t_ctx = time.perf_counter()
        memory_enabled = bool(agent.get("memory_enabled", True))
        active_model = str(agent.get("model_name") or self.ai_svc.gemini_model)
        if memory_enabled:
            session = self.conv_mgr.load_session(
                session_id=session_id,
                username=username,
                agent_id=agent["id"],
                fallback_history=history,
                fallback_active_cif=active_cif,
            )
        else:
            session = {
                "session_id": (session_id or "stateless"),
                "username": username,
                "agent_id": agent["id"],
                "summary": "",
                "state": self.conv_mgr._clean_state(None),
                "short_term_messages": [],
                "total_loaded_messages": 0,
            }
        visible_index = self.data_svc.list_visible_customer_index(username)
        resolved_ctx = self.conv_mgr.resolve_context(
            question=question,
            session=session,
            explicit_active_cif=active_cif if memory_enabled else None,
            visible_customers_index=visible_index,
        )
        memory_block = (
            self.conv_mgr.format_memory_block(session, resolved_ctx)
            if memory_enabled
            else "=== BỘ NHỚ HỘI THOẠI ===\nBộ nhớ hội thoại ĐANG TẮT cho Agent này — chỉ trả lời dựa trên câu hỏi hiện tại, không suy diễn từ lượt trước."
        )
        dur_ctx = max(1, int((time.perf_counter() - t_ctx) * 1000))
        steps.append(
            {
                "label": "Kiểm tra quyền · "
                + ("Toàn hàng" if grant.get("branch_id") == "ALL" else f"Chi nhánh {grant.get('branch_id')}"),
                "duration_ms": dur_ctx,
                "status": "done",
            }
        )

        # Step 1.5: Compliance-safe Short-TTL Response Cache lookup (invalidated by KBM revision!)
        cache_cif = resolved_ctx.get("resolved_cif")
        uses_kb = bool({"policy_rag_search", "kb_list_documents"} & allowed_tools)
        kb_rev = kbm_get_revision() if uses_kb else 0
        hub_fp = hub_docs_fingerprint({**grant, "username": username}, agent.get("kb_scope")) if uses_kb else 0
        cache_key = (
            username,
            str(grant.get("branch_id", "ALL")),
            int(grant.get("can_view_pii", 0)),
            agent["id"],
            active_model,
            str(agent.get("kb_scope") or "ALL"),
            kb_rev, hub_fp, grant.get("role_name"), agent.get("version"),
            tuple(grant.get("org_unit_codes") or []), grant.get("can_read_confidential"),
            memory_enabled,
            tuple(sorted(allowed_tools)),
            str(cache_cif or ""),
            self._normalize_q(question),
        )
        is_cacheable = kb_rev >= 0 and not self._is_write_or_action_intent(question)
        if is_cacheable and cache_key in self._response_cache:
            entry = self._response_cache[cache_key]
            age_sec = time.time() - entry["ts"]
            if age_sec <= self._cache_ttl_sec:
                t_live = time.perf_counter()
                live_fp = self._compliance_fingerprint(cache_cif, username)
                live_ms = max(1, int((time.perf_counter() - t_live) * 1000))
                if live_fp == entry["compliance_fp"]:
                    steps.append(
                        {
                            "label": f"Khớp bộ nhớ đệm phiên (đã check sống Điều 11 · {live_ms}ms)",
                            "duration_ms": live_ms,
                            "status": "done",
                        }
                    )
                    trace_events.append(
                        {
                            "type": "llm_final",
                            "round": 1,
                            "duration_ms": live_ms,
                            "note": f"⚡ Memory Cache hit ({int(age_sec)}s trước · đã xác thực sống RLS & Điều 11, tiết kiệm 100% token LLM)",
                        }
                    )
                    new_state = self.conv_mgr.update_after_turn(
                        session=session,
                        user_question=question,
                        assistant_answer=strip_marks(entry["answer"]),
                        executed_tools=entry["executed_tools"],
                        active_customer_info=entry["active_customer_info"],
                        recommended_product=entry["recommended_product"],
                    )
                    return self._finalize(
                        answer=entry["answer"],
                        steps=steps,
                        trace_events=trace_events,
                        citations=entry["citations"],
                        action_card=None,
                        ui_cards=entry.get("ui_cards") or [],
                        followups=entry.get("followups") or [],
                        active_cif=(new_state.get("active_customer") or {}).get("cif") or active_cif,
                        session_id=session["session_id"],
                        conversation_state=new_state,
                        grant=grant,
                        agent=agent,
                        t_start=t_start,
                        sql_count=0,
                        llm_rounds=0,
                        tokens_in=0,
                        tokens_out=0,
                        username=username,
                        question=question,
                        engine_mode="GEMINI_CACHE_HIT",
                        active_model=active_model,
                        trace_id=trace_id,
                    )
                else:
                    # Live compliance state changed in DB -> immediately invalidate stale cache
                    self._response_cache.pop(cache_key, None)
            else:
                self._response_cache.pop(cache_key, None)

        # Build Gemini Native Function Calling declarations (ONLY for allowed_tools!)
        fn_decls = get_gemini_function_declarations(allowed_tools)
        system_prompt = self._build_system_prompt(
            agent=agent,
            grant=grant,
            allowed_tools=allowed_tools,
            manually_disabled=manually_disabled,
            withdrawn=withdrawn,
            memory_block=memory_block,
        )

        user_turn_text = question
        if resolved_ctx.get("resolved_cif"):
            src = resolved_ctx.get("source")
            if src in ("explicit_cif_in_question", "explicit_name_in_question", "pronoun_to_active_customer"):
                user_turn_text += f"\n\n[Gợi ý Context Resolver: câu hỏi đang nhắc tới CIF {resolved_ctx['resolved_cif']} ({src}).]"

        contents: List[Dict[str, Any]] = [
            {"role": "user", "parts": [{"text": user_turn_text}]}
        ]

        final_answer: Optional[str] = None
        engine_mode = "LOCAL_RAG_FALLBACK"
        truncated = False

        # Step 2: Native Gemini Function Calling Loop (up to MAX_TOOL_ROUNDS)
        if self.ai_svc.ai_mode == "GEMINI_LIVE" and getattr(self.ai_svc, "gemini_api_key", ""):
            t_llm = time.perf_counter()
            mask_step: Optional[Dict[str, Any]] = None
            try:
                for round_idx in range(1, MAX_TOOL_ROUNDS + 1):
                    llm_rounds = round_idx
                    t_llm = time.perf_counter()
                    decls_for_round = fn_decls if round_idx < MAX_TOOL_ROUNDS else None
                    resp = self.ai_svc.call_gemini_with_tools(
                        system_prompt=system_prompt,
                        contents=contents,
                        function_declarations=decls_for_round,
                        temperature=0.2,
                        max_tokens=MAX_ANSWER_TOKENS,
                        model_override=active_model,
                        allow_pii_restore=(int(grant.get("can_view_pii", 0)) == 1),
                    )
                    total_tokens_in += resp["usage"]["tokens_in"]
                    total_tokens_out += resp["usage"]["tokens_out"]
                    redacted_cnt = int(resp.get("pii_redacted_count") or 0)
                    if redacted_cnt > 0:
                        # Every round sends the whole conversation again, so the last count covers the earlier ones
                        if mask_step is None:
                            mask_step = {"duration_ms": 0, "status": "done"}
                            steps.append(mask_step)
                        mask_step["label"] = f"Che {redacted_cnt} thông tin cá nhân trước khi gửi AI"
                    answered_by = resp.get("model") or active_model
                    backup = "" if answered_by == active_model else " bằng mô hình dự phòng"
                    fn_calls = resp["function_calls"]

                    if fn_calls:
                        call_summaries = [
                            f"{fc['name']}({json.dumps(fc['args'], ensure_ascii=False)})"
                            for fc in fn_calls
                        ]
                        trace_events.append(
                            {
                                "type": "llm_decision",
                                "round": round_idx,
                                "duration_ms": resp["duration_ms"],
                                "decision": " ; ".join(call_summaries),
                            }
                        )
                        steps.append(
                            {
                                "label": f"Chọn công cụ{backup}",
                                "duration_ms": resp["duration_ms"],
                                "status": "done",
                            }
                        )

                        contents.append(resp["raw_model_content"])

                        fn_response_parts: List[Dict[str, Any]] = []
                        for fc in fn_calls:
                            exec_res = self.tool_gate.execute(
                                tool_name=fc["name"],
                                args=fc["args"],
                                username=username,
                                grant=grant,
                                allowed_tools=allowed_tools,
                                manually_disabled=manually_disabled,
                                agent=agent,
                            )
                            steps.append(exec_res["step"])
                            trace_events.append(exec_res["trace_event"])
                            if exec_res.get("is_sql"):
                                sql_count += 1
                            if exec_res.get("ok"):
                                executed_tools.append(fc["name"])
                                tool_outputs[fc["name"]] = exec_res.get("result")
                            if exec_res.get("active_customer_info"):
                                active_customer_info = exec_res["active_customer_info"]
                            if exec_res.get("recommended_product"):
                                recommended_product = exec_res["recommended_product"]
                            if exec_res.get("action_card"):
                                action_card = exec_res["action_card"]
                            for c in exec_res.get("citations") or []:
                                if c["chunk_id"] not in seen_chunk_ids:
                                    seen_chunk_ids.add(c["chunk_id"])
                                    citations.append(c)

                            fn_response_parts.append(
                                {
                                    "functionResponse": {
                                        "name": fc["name"],
                                        "response": {"result": exec_res["result"]},
                                    }
                                }
                            )

                        contents.append({"role": "user", "parts": fn_response_parts})
                        continue

                    final_answer = resp["text"]
                    truncated = bool(final_answer and resp.get("truncated"))
                    if truncated:
                        final_answer += "\n\n**Câu trả lời bị cắt vì quá dài.** Hãy hỏi hẹp hơn để xem đủ."
                    engine_mode = "GEMINI_LIVE"
                    active_model = answered_by
                    trace_events.append(
                        {
                            "type": "llm_final",
                            "round": round_idx,
                            "duration_ms": resp["duration_ms"],
                            "note": (
                                f"{answered_by} tổng hợp từ {len(executed_tools)} công cụ"
                                if executed_tools
                                else f"{answered_by} trả lời trực tiếp"
                            ),
                        }
                    )
                    steps.append(
                        {
                            "label": f"Soạn câu trả lời{backup}" + (", bị cắt vì quá dài" if truncated else ""),
                            "duration_ms": resp["duration_ms"],
                            "status": "warn" if truncated else "done",
                        }
                    )
                    break

            except GatewayBlocked as exc:
                # A policy refusal is final: no local lookup, and nothing gathered so far is shown
                engine_mode = "GATEWAY_BLOCKED"
                final_answer = f"🔒 {exc} Vui lòng điều chỉnh câu hỏi hoặc liên hệ quản trị viên."
                citations, tool_outputs, executed_tools = [], {}, []
                action_card = active_customer_info = recommended_product = None
                steps.append({"label": "AI Gateway chặn theo chính sách", "duration_ms": 0, "status": "blocked"})
                trace_events.append({"type": "llm_fallback", "round": llm_rounds or 1, "duration_ms": 0, "note": str(exc)})
            except Exception as exc:
                logger.warning("Gemini Function Calling loop failed, using isolated fallback: %s", exc)
                err_brief = str(exc).splitlines()[0][:140]
                steps.append(
                    {
                        "label": "AI không phản hồi, chuyển sang tra cứu trực tiếp",
                        "duration_ms": int((time.perf_counter() - t_llm) * 1000),
                        "status": "warn",
                    }
                )
                trace_events.append(
                    {
                        "type": "llm_fallback",
                        "round": llm_rounds or 1,
                        "duration_ms": int((time.perf_counter() - t_llm) * 1000),
                        "note": f"AI không phản hồi: {err_brief}",
                    }
                )
                final_answer = None

        # Step 3: Safe isolated fallback if Gemini failed or returned empty
        if not final_answer:
            fb = self._safe_isolated_fallback(
                question=question,
                resolved_cif=resolved_ctx.get("resolved_cif"),
                username=username,
                grant=grant,
                allowed_tools=allowed_tools,
                manually_disabled=manually_disabled,
                agent=agent,
                steps=steps,
                trace_events=trace_events,
                citations=citations,
            )
            final_answer = fb["answer"]
            sql_count += fb["sql_count"]
            executed_tools.extend(fb["executed_tools"])
            if fb.get("action_card"):
                action_card = fb["action_card"]
            if fb.get("active_customer_info"):
                active_customer_info = fb["active_customer_info"]
            if fb.get("recommended_product"):
                recommended_product = fb["recommended_product"]
            engine_mode = "LOCAL_RAG_FALLBACK"

        # Post-generation Citation Validation (strip hallucinated doc codes not in retrieved citations)
        cite_validation = validate_citations(final_answer, citations)
        if not cite_validation.valid:
            logger.warning(
                "Agent answer contained ungrounded citations=%s (trace_id=%s)",
                cite_validation.ungrounded_doc_codes,
                trace_id,
            )
            final_answer = cite_validation.sanitized_answer or final_answer
        retrieved = citations
        final_answer, citations = build_citations(final_answer, retrieved, question=question)

        # The card must show the live sales block even when the tools used do not return it
        card_cif = (active_customer_info or {}).get("cif") or next(
            (out["cif"] for out in tool_outputs.values() if isinstance(out, dict) and out.get("cif")), None
        )
        compliance = self.data_svc.tool_check_live_compliance(str(card_cif), username)[0] if card_cif else None
        ui_cards, followups = self._build_ui_cards_and_followups(
            tool_outputs=tool_outputs,
            active_customer_info=active_customer_info,
            recommended_product=recommended_product,
            action_card=action_card,
            compliance=compliance,
        )

        propose(action_card, agent, username)
        # Step 4: Store in compliance-safe short-TTL cache (ONLY when tools actually ran, never cache empty-tool answers)
        # Opening a Lead or changing holdings need not change the incident fingerprint.
        # Never replay decisions or a portfolio computed before those changes.
        live_decision = any(t in ("nbo_nba_recommend", "portfolio_analytics_query", "lead_create_propose") for t in executed_tools)
        if is_cacheable and not live_decision and not truncated and engine_mode == "GEMINI_LIVE" and action_card is None and final_answer and executed_tools:
            if len(self._response_cache) >= self._cache_max_entries:
                oldest_key = min(self._response_cache, key=lambda k: self._response_cache[k]["ts"])
                self._response_cache.pop(oldest_key, None)
            self._response_cache[cache_key] = {
                "ts": time.time(),
                "compliance_fp": self._compliance_fingerprint(cache_cif, username),
                "answer": final_answer,
                "citations": list(citations),
                "executed_tools": list(executed_tools),
                "active_customer_info": active_customer_info,
                "recommended_product": recommended_product,
                "ui_cards": ui_cards,
                "followups": followups,
            }

        # Step 5: Update 3-layer Conversation Memory (only when memory_enabled is True)
        if memory_enabled:
            new_state = self.conv_mgr.update_after_turn(
                session=session,
                user_question=question,
                assistant_answer=strip_marks(final_answer),
                executed_tools=executed_tools,
                active_customer_info=active_customer_info,
                recommended_product=recommended_product,
            )
            final_active_cif = (new_state.get("active_customer") or {}).get("cif") or active_cif
        else:
            new_state = self.conv_mgr._clean_state(None)
            final_active_cif = None
        if action_card and action_card.get("request_id"):
            final_active_cif = action_card["cif"]

        return self._finalize(
            answer=final_answer,
            steps=steps,
            trace_events=trace_events,
            citations=citations,
            action_card=action_card,
            ui_cards=ui_cards,
            followups=followups,
            active_cif=final_active_cif,
            session_id=session["session_id"],
            conversation_state=new_state,
            grant=grant,
            agent=agent,
            t_start=t_start,
            sql_count=sql_count,
            llm_rounds=max(1, llm_rounds),
            tokens_in=total_tokens_in,
            tokens_out=total_tokens_out,
            username=username,
            question=question,
            engine_mode=engine_mode,
            active_model=active_model,
            trace_id=trace_id,
            citation_valid=cite_validation.valid and all(c["verified"] for c in citations),
            retrieved=retrieved,
        )

    def _finalize(
        self,
        answer: str,
        steps: List[Dict[str, Any]],
        trace_events: List[Dict[str, Any]],
        citations: List[Dict[str, Any]],
        action_card: Optional[Dict[str, Any]],
        active_cif: Optional[str],
        session_id: str,
        conversation_state: Dict[str, Any],
        grant: Dict[str, Any],
        agent: Dict[str, Any],
        t_start: float,
        sql_count: int,
        llm_rounds: int,
        tokens_in: int,
        tokens_out: int,
        username: str,
        question: str,
        engine_mode: str,
        ui_cards: Optional[List[Dict[str, Any]]] = None,
        followups: Optional[List[str]] = None,
        active_model: Optional[str] = None,
        trace_id: str = "",
        citation_valid: bool = True,
        retrieved: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        total_ms = max(1, int((time.perf_counter() - t_start) * 1000))
        resolved_model = active_model or str(agent.get("model_name") or self.ai_svc.gemini_model)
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
        record_turn_trace(
            trace_id=trace_id,
            endpoint="/api/agent/chat",
            username=username,
            role_name=str(grant.get("role_name") or ""),
            agent_id=str(agent.get("id") or ""),
            question=question,
            active_model=resolved_model,
            inference_params={"temperature": 0.2, "max_tokens": 1536, "llm_rounds": llm_rounds},
            retrieved_chunks=citations if retrieved is None else retrieved,
            answer=answer,
            citations=citations,
            citation_valid=citation_valid,
            outcome_status={"LOCAL_RAG_FALLBACK": "LLM_ERROR", "GATEWAY_BLOCKED": "BLOCKED"}.get(engine_mode, "ANSWERED"),
            latency_ms=total_ms,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
        )
        if engine_mode == "GEMINI_LIVE":
            model_label = resolved_model
        elif engine_mode == "GATEWAY_BLOCKED":
            model_label = "Bị AI Gateway chặn"
        elif engine_mode == "GEMINI_CACHE_HIT":
            model_label = f"{resolved_model} · câu trả lời đã lưu"
        elif engine_mode == "OCI_GENAI_LIVE":
            model_label = f"OCI_GENAI_LIVE ({self.ai_svc.oci_model_id})"
        else:
            model_label = "Tra cứu trực tiếp, không qua AI"

        data_sources = ["Customer 360 Gold Layer"]
        if citations:
            data_sources.append("Kho tri thức Quy định / Sales Kit (RAG)")

        return {
            "event_id": event_id,
            "trace_id": trace_id,
            "session_id": session_id,
            "conversation_state": conversation_state,
            "answer": answer,
            "steps": steps,
            "citations": citations,
            "action_card": action_card,
            "ui_cards": ui_cards or [],
            "followups": followups or [],
            "active_cif": active_cif,
            "agent_id": agent["id"],
            "agent_name": agent["name"],
            "data_freshness": {
                "source": " · ".join(data_sources),
                "updated_at": datetime.now().strftime("%d/%m/%Y %H:%M"),
                "scope": "Toàn hàng" if grant.get("branch_id") == "ALL" else f"Chi nhánh {grant.get('branch_id')}",
            },
            "trace": {
                "trace_id": trace_id,
                "username": username,
                "role_name": grant.get("role_name", "UNKNOWN"),
                "branch_scope": grant.get("branch_id", "ALL"),
                "pii_masked": int(grant.get("can_view_pii", 0)) == 0,
                "citation_valid": citation_valid,
                "events": trace_events,
                "stats": {
                    "total_ms": total_ms,
                    "llm_rounds": llm_rounds,
                    "sql_count": sql_count,
                    "tool_count": sum(1 for e in trace_events if e["type"].startswith("tool_")),
                    "model": model_label,
                    "ai_mode": engine_mode,
                    "tokens_in": tokens_in,
                    "tokens_out": tokens_out,
                },
            },
        }
