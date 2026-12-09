"""VietABank AI Agent Orchestrator (Target Architecture v2).

6-Layer Enterprise Agent Design:
- Layer 2 (Security): JWT/RBAC grant + branch scope + PII masking verified per turn.
- Layer 3 (Conversation Manager): 3-layer SQLite memory (Short-term, Rolling Summary, Structured State)
  with strict non-caching of compliance states (Điều 11 / 48h cooling always checked live).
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
from services.conversation_manager import ConversationManager
from services.rbac import has_capability
from services.tool_registry import (
    PRODUCT_CATALOG,
    TOOL_LABELS,
    ToolPolicyGate,
    get_gemini_function_declarations,
)

logger = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 4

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
                "title": "Hồ sơ 360 đa mục tiêu (Multi-Tool)",
                "icon": "user",
                "prompts": [
                    {
                        "text": "Phân tích khách hàng CIF 200001: đang có sản phẩm nào, tương tác gần đây ra sao, có sự cố gì không và tôi nên tư vấn thẻ nào?",
                        "tag": "ĐA TOOL",
                    },
                    {
                        "text": "Với khách hàng CIF 200002 thì tôi nên tư vấn sản phẩm gì (NBO) và biểu phí thẻ đó ra sao?",
                        "tag": "NBO + PDF",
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
            "agents": agents,
            "prompt_groups": prompt_groups,
            "product_catalog": PRODUCT_CATALOG,
            "ai_status": self.ai_svc.get_status(),
            "user_grant": grant,
            "scope_summary": (
                f"Chi nhánh {grant.get('branch_id')} · {'Xem PII' if int(grant.get('can_view_pii', 0)) == 1 else 'Che PII'}"
                if is_restricted
                else f"Toàn hàng · {'Xem PII' if int(grant.get('can_view_pii', 0)) == 1 else 'Che PII'}"
            ),
        }

    def _build_system_prompt(
        self,
        agent: Dict[str, Any],
        grant: Dict[str, Any],
        allowed_tools: Set[str],
        manually_disabled: Set[str],
        memory_block: str,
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
            else "- Tất cả công cụ của vai trò này đang được bật."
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
            f"Bạn là {agent['name']} của Ngân hàng Việt Á (VietABank), vận hành theo kiến trúc AI Agent có kiểm soát phân quyền (RLS/PII) và tuân thủ nội bộ.\n\n"
            f"=== QUYỀN HẠN PHIÊN HIỆN TẠI ===\n"
            f"- Tài khoản: {grant.get('username')} | Vai trò: {grant.get('role_name')} | Phạm vi chi nhánh (RLS): {grant.get('branch_id')} | Xem PII: {'Có' if can_pii else 'Đã che'}\n"
            f"- Phạm vi kho tri thức (KBM): {agent.get('kb_scope_label') or agent.get('kb_scope') or 'Toàn bộ PDF'}\n"
            f"{disabled_note}\n"
            f"{persona_note}\n\n"
            f"{memory_block}\n\n"
            "=== QUY TẮC LẬP KẾ HOẠCH & GỌI CÔNG CỤ (BẮT BUỘC) ===\n"
            "1. PHÂN TÍCH ĐA MỤC TIÊU: Với câu hỏi nhiều ý (vd: xem hồ sơ + sản phẩm + lịch sử tương tác + kiểm tra sự cố + tư vấn thẻ + điều kiện/biểu phí), "
            "hãy chủ động gọi ĐẦY ĐỦ các công cụ tương ứng (có thể gọi song song nhiều công cụ trong cùng 1 vòng hoặc gọi bổ sung ở vòng tiếp theo sau khi quan sát kết quả).\n"
            "2. HỎI LÀM RÕ KHI THIẾU THÔNG TIN: Nếu câu hỏi mơ hồ hoặc thiếu thông tin quan trọng (ví dụ: RM nói 'tạo lead giúp tôi', 'xem hồ sơ khách hàng', "
            "hoặc 'so sánh hai khách hàng' mà KHÔNG có mã CIF/tên khách hàng và cũng KHÔNG có active_customer phù hợp trong bộ nhớ), ĐỪNG đoán bừa — hãy hỏi lại ngắn gọn, lịch sự tối đa 1-2 câu để RM cung cấp mã CIF hoặc tiêu chí.\n"
            "3. TUÂN THỦ BẢO MẬT & RLS: Nếu công cụ trả về lỗi RLS_FORBIDDEN, hãy thông báo rõ khách hàng nằm ngoài phạm vi chi nhánh được cấp quyền, không suy diễn dữ liệu. "
            "Nếu PII đã bị che, giữ nguyên dạng đã che.\n"
            "4. TUÂN THỦ ĐIỀU 11 & 12 (CHẶN BÁN HÀNG): BẤT CỨ KHI NÀO kết quả công cụ báo `sales_suppressed == 1` hoặc `BLOCKED_ARTICLE_11`, "
            "BẮT BUỘC cảnh báo CHẶN BÁN HÀNG ngay dòng đầu, TUYỆT ĐỐI KHÔNG chào bán sản phẩm hay tạo Lead, ưu tiên chăm sóc khôi phục sự cố và trích dẫn [Điều 11 · Tr.5] [Điều 12 · Tr.5].\n"
            "5. TRÍCH DẪN PDF CHÍNH XÁC: Chỉ trích dẫn quy định, biểu phí, điều kiện khi đã gọi `policy_rag_search` và có kết quả thực tế. Gắn thẻ trích dẫn vuông đúng định dạng `citation_tag` (vd: [Điều 5 · Tr.2], [Điều 11 · Tr.5]) ngay cuối ý tương ứng. Nếu `policy_rag_search` trả 0 điều khoản, nói rõ tài liệu quy định hiện tại không có điều khoản tương ứng — KHÔNG bịa biểu phí.\n"
            "6. TÁI SỬ DỤNG NGỮ CẢNH THÔNG MINH: Nếu dữ liệu hồ sơ/biểu phí vừa được tra ở tin nhắn ngay trước trong cùng phiên (có trong Bộ nhớ hội thoại) và RM chỉ yêu cầu tóm tắt lại, viết lời mở lời hoặc giải thích thêm (KHÔNG phải kiểm tra sự cố mới hay tạo Lead), hãy trả lời trực tiếp nhanh trong 1 vòng thay vì gọi lại các công cụ đã có kết quả.\n"
            "7. PHONG CÁCH TRẢ LỜI TỰ NHIÊN & SÚC TÍCH (QUAN TRỌNG): "
            "Giao diện đã tự hiển thị Thẻ tóm tắt Khách hàng và Thẻ tiến độ sự cố ngay phía trên, nên bạn KHÔNG cần lặp lại danh sách bullet khô khan kiểu 'Họ và tên / Chi nhánh / RM / Trạng thái'. "
            "Hãy trả lời như một đồng nghiệp ngân hàng chuyên nghiệp, đi thẳng vào câu hỏi trong 2–4 câu gọn gàng (chỉ dùng bảng Markdown khi liệt kê nhiều khách hàng hoặc so sánh). "
            "XƯNG HÔ TỰ NHIÊN: Luôn xưng 'tôi' và gọi người dùng là 'bạn' (TUYỆT ĐỐI KHÔNG dùng 'anh/chị', 'quý khách' hay 'em'). "
            "TUYỆT ĐỐI KHÔNG in mã biến/trạng thái kỹ thuật tiếng Anh (như `RESOLVED`, `CLOSED`, `OPEN`, `POST_INCIDENT_FOLLOWUP_AND_RESUME_NBO`, `sales_suppressed`, `next_best_offer`, `RLS_FORBIDDEN`...) — luôn diễn đạt tự nhiên bằng tiếng Việt (ví dụ: 'đã đóng sự cố', 'cuộc gọi chăm sóc sau xử lý'). "
            "Mỗi điều khoản quy định chỉ gắn `[Điều X · Tr.Y]` tối đa 1 lần ở cuối ý tương ứng, không lặp dày đặc trong cùng một đoạn.\n"
            "8. KIỂM SOÁT PHẠM VI NGHIỆP VỤ (TOPIC GUARDRAIL — THÂN THIỆN & TRUNG THỰC): "
            "Bạn là trợ lý chuyên biệt cho nghiệp vụ ngân hàng VietABank (Customer 360, danh mục khách hàng RM, sản phẩm tiền gửi/thẻ/vay/bảo hiểm, gợi ý NBO/NBA, quy định nội bộ, kịch bản tư vấn, chăm sóc sự cố, Lead & Smart Note). "
            "• Với câu chào hỏi / xã giao ngắn (vd: 'chào bạn', 'cảm ơn', 'bạn làm được gì?'): trả lời tự nhiên, thân thiện trong 1–2 câu và gợi ý ngắn những việc bạn hỗ trợ được cho RM (KHÔNG cần gọi công cụ). "
            "• Với câu hỏi NGOÀI PHẠM VI ngân hàng VietABank (vd: thời tiết, công thức nấu ăn, lập trình/viết code, làm thơ/giải trí, y tế, lịch trình du lịch cá nhân, giá vàng/chứng khoán/crypto ngoài sản phẩm VietABank, chính trị...): "
            "KHÔNG gọi công cụ, KHÔNG trả lời nội dung ngoài lề đó và TUYỆT ĐỐI KHÔNG bịa hay lái sang một câu trả lời không đúng ý câu hỏi. "
            "Hãy từ chối thật nhẹ nhàng, lịch sự và thân thiện trong 2 câu: nói rõ tôi là trợ lý bán hàng nội bộ của VietABank nên không hỗ trợ chủ đề đó, rồi mời bạn hỏi về khách hàng, sản phẩm hoặc quy định VietABank khi cần. "
            "• Lưu ý phân biệt ngữ cảnh: nếu câu hỏi nhắc tới du lịch/mua sắm/nhà đất gắn với nhu cầu tư vấn sản phẩm ngân hàng (vd: 'KH hay đi du lịch thì chào thẻ gì?') thì vẫn là ĐÚNG PHẠM VI và trả lời đầy đủ."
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
                        st = "🚫 Chặn bán (Điều 11)" if r["sales_suppressed"] else (r["next_best_offer"] or "—")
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
                        f"🚫 **CẢNH BÁO CHẶN BÁN HÀNG (Điều 11):** Khách hàng **{p['full_name']}** (`CIF {p['cif']}`) "
                        f"đang có sự cố mở (`{p.get('open_ticket_id') or 'N/A'}`). Tuyệt đối không chào bán [Điều 11 · Tr.5] [Điều 12 · Tr.5]."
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
                        sections.append(f"- **{c['title']}** [{c['chip']}]: {c['excerpt']}")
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
    ) -> tuple[List[Dict[str, Any]], List[str]]:
        """Build deterministic, zero-hallucination UI cards + contextual follow-up chips from tool outputs."""
        ui_cards: List[Dict[str, Any]] = []
        followups: List[str] = []

        prof = tool_outputs.get("customer_profile_search") or {}
        if isinstance(prof, dict) and isinstance(prof.get("profile"), dict):
            prof = prof["profile"]
        nbo = tool_outputs.get("nbo_nba_recommend") or {}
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
            or inter.get("has_open_incident")
        )
        open_inc_id = (
            prof.get("open_incident_id")
            or prof.get("open_ticket_id")
            or nbo.get("open_incident_id")
            or nbo.get("open_ticket_id")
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
        prop_score = nbo.get("propensity_score") or prof.get("propensity_score")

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
                or "Sự cố khiếu nại giao dịch đang được xử lý"
            )
            severity = str(inc.get("severity") or "HIGH").upper()
            ui_cards.append(
                {
                    "type": "incident_stepper",
                    "incident_id": str(inc_id),
                    "summary": str(inc_summary),
                    "severity": severity,
                    "steps": [
                        {"label": "Đang xử lý (3–5 ngày)", "state": "active"},
                        {"label": "Hạ nhiệt 48 giờ", "state": "pending"},
                        {"label": "Mở khóa bán hàng", "state": "pending"},
                    ],
                }
            )

        # 3. Contextual 1-click Follow-up Chips
        if suppressed and cif:
            followups = [
                f"Soạn kịch bản gọi hỏi thăm khách hàng CIF {cif}",
                f"Xem chi tiết tiền gửi và thẻ của CIF {cif}",
            ]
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
    ) -> Dict[str, Any]:
        t_start = time.perf_counter()
        grant = self.data_svc.get_grant(username)
        agent = self._get_agent(agent_id)

        persona_tools: Set[str] = set(agent["tools"])
        if not has_capability(grant.get("role_name", ""), "create_lead"):
            persona_tools.discard("lead_create_propose")
        allowed_tools: Set[str] = (
            persona_tools.intersection(set(enabled_tools))
            if enabled_tools is not None
            else set(persona_tools)
        )
        manually_disabled: Set[str] = persona_tools - allowed_tools

        steps: List[Dict[str, Any]] = []
        trace_events: List[Dict[str, Any]] = []
        citations: List[Dict[str, Any]] = []
        seen_citation_chips: Set[str] = set()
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
                "label": (
                    f"Xác thực RLS ({grant.get('branch_id')}) & nạp bộ nhớ 3 lớp"
                    if memory_enabled
                    else f"Xác thực RLS ({grant.get('branch_id')}) · Memory tắt"
                ),
                "duration_ms": dur_ctx,
                "status": "done",
            }
        )

        # Step 1.5: Compliance-safe Short-TTL Response Cache lookup (read-only queries only)
        cache_cif = resolved_ctx.get("resolved_cif")
        cache_key = (
            username,
            str(grant.get("branch_id", "ALL")),
            int(grant.get("can_view_pii", 0)),
            agent["id"],
            active_model,
            str(agent.get("kb_scope") or "ALL"),
            memory_enabled,
            tuple(sorted(allowed_tools)),
            str(cache_cif or ""),
            self._normalize_q(question),
        )
        is_cacheable = not self._is_write_or_action_intent(question)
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
                        assistant_answer=entry["answer"],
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

        # Step 2: Native Gemini Function Calling Loop (up to MAX_TOOL_ROUNDS)
        if self.ai_svc.ai_mode == "GEMINI_LIVE" and getattr(self.ai_svc, "gemini_api_key", ""):
            try:
                for round_idx in range(1, MAX_TOOL_ROUNDS + 1):
                    llm_rounds = round_idx
                    decls_for_round = fn_decls if round_idx < MAX_TOOL_ROUNDS else None
                    resp = self.ai_svc.call_gemini_with_tools(
                        system_prompt=system_prompt,
                        contents=contents,
                        function_declarations=decls_for_round,
                        temperature=0.2,
                        max_tokens=1536,
                        model_override=active_model,
                        allow_pii_restore=(int(grant.get("can_view_pii", 0)) == 1),
                    )
                    total_tokens_in += resp["usage"]["tokens_in"]
                    total_tokens_out += resp["usage"]["tokens_out"]
                    redacted_cnt = int(resp.get("pii_redacted_count") or 0)
                    if redacted_cnt > 0:
                        steps.append(
                            {
                                "label": f"Privacy Gateway: đã ẩn {redacted_cnt} trường định danh & PII trước khi gửi Gemini",
                                "duration_ms": 1,
                                "status": "done",
                            }
                        )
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
                                "label": f"Gemini lập kế hoạch vòng {round_idx} ({len(fn_calls)} công cụ)",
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
                                if c["chip"] not in seen_citation_chips:
                                    seen_citation_chips.add(c["chip"])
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
                    engine_mode = "GEMINI_LIVE"
                    trace_events.append(
                        {
                            "type": "llm_final",
                            "round": round_idx,
                            "duration_ms": resp["duration_ms"],
                            "note": (
                                f"Gemini ({self.ai_svc.gemini_model}) tổng hợp từ {len(executed_tools)} công cụ"
                                if executed_tools
                                else f"Gemini ({self.ai_svc.gemini_model}) phản hồi / hỏi làm rõ trực tiếp"
                            ),
                        }
                    )
                    steps.append(
                        {
                            "label": (
                                f"Gemini tổng hợp câu trả lời ({self.ai_svc.gemini_model})"
                                if executed_tools
                                else f"Gemini phản hồi trực tiếp ({self.ai_svc.gemini_model})"
                            ),
                            "duration_ms": resp["duration_ms"],
                            "status": "done",
                        }
                    )
                    break

            except Exception as exc:
                logger.warning("Gemini Function Calling loop failed, using isolated fallback: %s", exc)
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

        ui_cards, followups = self._build_ui_cards_and_followups(
            tool_outputs=tool_outputs,
            active_customer_info=active_customer_info,
            recommended_product=recommended_product,
            action_card=action_card,
        )

        # Step 4: Store in compliance-safe short-TTL cache (read-only live Gemini answers only)
        if is_cacheable and engine_mode == "GEMINI_LIVE" and action_card is None and final_answer:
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
                assistant_answer=final_answer,
                executed_tools=executed_tools,
                active_customer_info=active_customer_info,
                recommended_product=recommended_product,
            )
            final_active_cif = (new_state.get("active_customer") or {}).get("cif") or active_cif
        else:
            new_state = self.conv_mgr._clean_state(None)
            final_active_cif = None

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
    ) -> Dict[str, Any]:
        total_ms = max(1, int((time.perf_counter() - t_start) * 1000))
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
        if engine_mode == "GEMINI_LIVE":
            model_label = f"GEMINI_LIVE ({self.ai_svc.gemini_model})"
        elif engine_mode == "GEMINI_CACHE_HIT":
            model_label = f"MEMORY_CACHE ({self.ai_svc.gemini_model} · Live RLS/Đ11)"
        elif engine_mode == "OCI_GENAI_LIVE":
            model_label = f"OCI_GENAI_LIVE ({self.ai_svc.oci_model_id})"
        else:
            model_label = f"{engine_mode} (Isolated Fallback)"

        data_sources = ["Customer 360 Gold Layer"]
        if citations:
            data_sources.append("Kho tri thức Quy định / Sales Kit (RAG)")

        return {
            "event_id": event_id,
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
                    "tokens_in": tokens_in,
                    "tokens_out": tokens_out,
                },
            },
        }
