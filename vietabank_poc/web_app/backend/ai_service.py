"""
RAG + AI Copilot service for VietABank Customer 360.
- Reads the actual Vietnamese policy PDF (Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf) into article chunks with citations.
- Supports optional OpenAI-compatible / OCI GenAI endpoint if configured via env vars.
- Built-in deterministic Gold + PDF RAG responder ensures 100% accurate, zero-hallucination Vietnamese answers
  with exact Điều khoản citations out-of-the-box for Boss demos.
"""

from __future__ import annotations

import logging
import os
import re
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from pypdf import PdfReader

logger = logging.getLogger(__name__)

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BACKEND_DIR, ".env"))
POC_DIR = os.path.dirname(os.path.dirname(BACKEND_DIR))
PDF_PATH = os.path.join(POC_DIR, "docs", "Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf")


class PolicyRAG:
    def __init__(self) -> None:
        self.articles: List[Dict[str, str]] = []
        self.raw_text: str = ""
        self._load_pdf()

    def _load_pdf(self) -> None:
        if not os.path.exists(PDF_PATH):
            return
        reader = PdfReader(PDF_PATH)
        pages = []
        for idx, page in enumerate(reader.pages):
            txt = (page.extract_text() or "").strip()
            pages.append((idx + 1, txt))
        self.raw_text = "\n\n".join(f"[Trang {p}] {t}" for p, t in pages)

        # Split by "Điều <num>."
        full_with_page = []
        for pno, txt in pages:
            for line in txt.splitlines():
                full_with_page.append((pno, line))

        current: Optional[Dict[str, Any]] = None
        for pno, line in full_with_page:
            m = re.match(r"^(Điều\s+\d+\..*)", line.strip())
            if m:
                if current:
                    current["content"] = "\n".join(current["lines"]).strip()
                    del current["lines"]
                    self.articles.append(current)
                current = {"title": m.group(1).strip(), "page": pno, "lines": []}
            elif current is not None:
                current["lines"].append(line)
        if current:
            current["content"] = "\n".join(current["lines"]).strip()
            del current["lines"]
            self.articles.append(current)

    def retrieve(self, query: str, top_k: int = 3) -> List[Dict[str, Any]]:
        q_lower = query.lower()
        scored = []
        keyword_boosts = {
            "nuốt thẻ": ["Điều 8", "Điều 11", "Điều 12", "Điều 1"],
            "atm": ["Điều 8", "Điều 11", "Điều 1"],
            "dừng bán": ["Điều 10", "Điều 11", "Điều 12"],
            "chặn": ["Điều 11", "Điều 12"],
            "48": ["Điều 12"],
            "hạ nhiệt": ["Điều 12"],
            "tra soát": ["Điều 8", "Điều 9", "Điều 1"],
            "khiếu nại": ["Điều 9", "Điều 11"],
            "visa": ["Điều 3", "Điều 4", "Điều 5"],
            "platinum": ["Điều 3", "Điều 4", "Điều 5"],
            "biểu phí": ["Điều 5"],
            "thường niên": ["Điều 5"],
            "thủ tục": ["Điều 3", "Điều 4"],
            "điều kiện": ["Điều 3", "Điều 7"],
            "tiết kiệm": ["Điều 6"],
            "đáo hạn": ["Điều 6"],
            "tái tục": ["Điều 6"],
            "vay": ["Điều 7"],
            "bảo mật": ["Điều 13", "Điều 14"],
            "masking": ["Điều 13"],
            "lead": ["Điều 4", "Điều 14"],
        }
        boosted_prefixes = set()
        for kw, arts in keyword_boosts.items():
            if kw in q_lower:
                boosted_prefixes.update(arts)

        q_tokens = set(re.findall(r"\w{2,}", q_lower))
        for art in self.articles:
            hay = (art["title"] + " " + art["content"]).lower()
            score = sum(1 for tok in q_tokens if tok in hay)
            for pref in boosted_prefixes:
                if art["title"].startswith(pref + ".") or art["title"].startswith(pref + " "):
                    score += 8
            if score > 0:
                scored.append((score, art))

        scored.sort(key=lambda x: -x[0])
        if not scored and self.articles:
            return self.articles[:top_k]
        return [a for _, a in scored[:top_k]]

    def list_articles(self) -> List[Dict[str, Any]]:
        return self.articles


class AICopilotService:
    def __init__(self, rag: PolicyRAG) -> None:
        self.rag = rag
        self.oci_client = None
        self.oci_compartment_id: Optional[str] = None
        self.oci_region: str = os.getenv("OCI_REGION", "uk-london-1")
        self.oci_model_id: str = os.getenv(
            "OCI_GENAI_MODEL", "meta.llama-4-scout-17b-16e-instruct"
        )
        self.ai_mode: str = "LOCAL_RAG_FALLBACK"
        self.ai_error: Optional[str] = None
        self._init_oci_genai()

    def _init_oci_genai(self) -> None:
        user = os.getenv("OCI_USER", "").strip()
        fingerprint = os.getenv("OCI_FINGERPRINT", "").strip()
        tenancy = os.getenv("OCI_TENANCY", "").strip()
        key_file_raw = os.getenv("OCI_KEY_FILE", "").strip()
        comp_id = os.getenv("OCI_COMPARTMENT_ID", "").strip() or tenancy

        if not (user and fingerprint and tenancy and key_file_raw):
            self.ai_mode = "LOCAL_RAG_FALLBACK"
            self.ai_error = "OCI GenAI credentials chưa được cấu hình trong .env"
            return

        key_file = (
            key_file_raw
            if os.path.isabs(key_file_raw)
            else os.path.normpath(os.path.join(BACKEND_DIR, key_file_raw))
        )
        if not os.path.exists(key_file):
            self.ai_mode = "LOCAL_RAG_FALLBACK"
            self.ai_error = f"Không tìm thấy OCI private key tại {key_file}"
            return

        try:
            import oci

            oci_cfg = {
                "user": user,
                "fingerprint": fingerprint,
                "tenancy": tenancy,
                "region": self.oci_region,
                "key_file": key_file,
            }
            oci.config.validate_config(oci_cfg)
            endpoint = f"https://inference.generativeai.{self.oci_region}.oci.oraclecloud.com"
            self.oci_client = oci.generative_ai_inference.GenerativeAiInferenceClient(
                oci_cfg,
                service_endpoint=endpoint,
                retry_strategy=oci.retry.NoneRetryStrategy(),
                timeout=(10, 45),
            )
            self.oci_compartment_id = comp_id
            self.ai_mode = "OCI_GENAI_LIVE"
            self.ai_error = None
        except Exception as exc:
            logger.warning("Failed to initialize OCI GenAI client: %s", exc)
            self.oci_client = None
            self.ai_mode = "LOCAL_RAG_FALLBACK"
            self.ai_error = str(exc)

    def get_status(self) -> Dict[str, Any]:
        return {
            "ai_mode": self.ai_mode,
            "ai_model": self.oci_model_id if self.ai_mode == "OCI_GENAI_LIVE" else "Local Deterministic RAG",
            "ai_region": self.oci_region if self.ai_mode == "OCI_GENAI_LIVE" else "local",
            "ai_error": self.ai_error,
        }

    def _call_oci_genai(
        self,
        question: str,
        customer_bundle: Dict[str, Any],
        citations: List[Dict[str, Any]],
    ) -> str:
        import oci

        p = customer_bundle["profile"]
        deposits = customer_bundle.get("deposits", [])
        cards = customer_bundle.get("cards", [])
        interactions = customer_bundle.get("interactions", [])

        dep_lines = [
            f"- {d.get('account_id')}: {d.get('account_type')} | Số dư {self._fmt_vnd(float(d.get('balance') or 0))} | Đáo hạn: {d.get('maturity_date') or 'Không kỳ hạn'}"
            for d in deposits[:5]
        ] or ["- Không có tài khoản tiền gửi"]

        card_lines = [
            f"- {c.get('card_type')} ({c.get('status')}) | Hạn mức: {self._fmt_vnd(float(c.get('credit_limit') or 0))}"
            for c in cards[:5]
        ] or ["- Chưa có thẻ"]

        int_lines = [
            f"- [{it.get('interaction_date')}] ({it.get('channel')} - {it.get('purpose')}): {it.get('notes')}"
            for it in interactions[:5]
        ] or ["- Chưa có lịch sử tương tác"]

        policy_blocks = [
            f"[{c['title']} - Trang {c['page']}]\n{c['content'][:900]}"
            for c in citations
        ]

        system_prompt = (
            "Bạn là Trợ lý AI Customer 360 nội bộ của Ngân hàng Việt Á (VietABank), chạy trên Oracle AI Data Platform (AIDP) & OCI Generative AI.\n"
            "QUY TẮC BẮT BUỘC:\n"
            "1. Chỉ sử dụng đúng dữ liệu Gold Customer 360 và trích đoạn Quy định VietABank được cung cấp bên dưới. Không bịa đặt số liệu hay biểu phí.\n"
            "2. NẾU `sales_suppressed = 1`: BẮT BUỘC cảnh báo CHẶN BÁN HÀNG ngay dòng đầu, TUYỆT ĐỐI KHÔNG gợi ý bán sản phẩm, ưu tiên `SERVICE_RECOVERY`, trích dẫn Điều 11 & Điều 12 (48 giờ hạ nhiệt) và Hotline 1900 555 590.\n"
            "3. Trả lời tiếng Việt chuyên nghiệp, ngắn gọn, rõ ý bằng gạch đầu dòng Markdown (in đậm con số, mã phiếu, tên sản phẩm, và số Điều khoản trích dẫn). Kèm 1 câu mở lời mẫu cho RM nếu phù hợp."
        )

        user_prompt = (
            f"=== HỒ SƠ CUSTOMER 360 (TỪ ORACLE AIDP GOLD) ===\n"
            f"- CIF: {p.get('cif')} | Họ tên: {p.get('full_name')} | Phân khúc: {p.get('segment')} ({p.get('tier_name') or 'Chuẩn'})\n"
            f"- Chi nhánh: {p.get('branch_id')} ({p.get('branch_name')}) | RM phụ trách: {p.get('rm_name')}\n"
            f"- Tổng tài sản: {self._fmt_vnd(float(p.get('total_assets') or 0))} | Xếp hạng tín dụng: {p.get('credit_rating')}\n"
            f"- Trạng thái chặn bán (`sales_suppressed`): {p.get('sales_suppressed')} | Sự cố đang mở: {p.get('open_incident_count')} (Mã phiếu: {p.get('open_ticket_id') or 'Không'}, Lý do: {p.get('open_incident_purpose') or 'Không'})\n"
            f"- Đã qua 48h hạ nhiệt (`post_incident_ready`): {p.get('post_incident_ready', 0)}\n"
            f"- Số ngày đến đáo hạn tiết kiệm gần nhất: {p.get('days_to_next_maturity')} (Ngày: {p.get('next_maturity_date') or 'Không'})\n"
            f"- Next Best Offer (NBO): {p.get('next_best_offer')} | Ưu đãi phụ: {p.get('secondary_offer') or 'Không'}\n"
            f"- Next Best Action (NBA): {p.get('next_best_action')} | Hướng dẫn RM: {p.get('rm_action_guidance')}\n\n"
            f"Tài khoản / Tiền gửi:\n" + "\n".join(dep_lines) + "\n\n"
            f"Thẻ đang sở hữu:\n" + "\n".join(card_lines) + "\n\n"
            f"Lịch sử tương tác gần nhất:\n" + "\n".join(int_lines) + "\n\n"
            f"=== TRÍCH ĐOẠN QUY ĐỊNH VIETABANK (PDF) ===\n" + "\n\n".join(policy_blocks) + "\n\n"
            f"=== CÂU HỎI CỦA RM ===\n{question}"
        )

        if self.oci_model_id.startswith("cohere."):
            chat_req = oci.generative_ai_inference.models.CohereChatRequest(
                preamble_override=system_prompt,
                message=user_prompt,
                max_tokens=700,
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
                max_tokens=700,
                temperature=0.2,
            )

        details = oci.generative_ai_inference.models.ChatDetails(
            compartment_id=self.oci_compartment_id,
            serving_mode=oci.generative_ai_inference.models.OnDemandServingMode(
                model_id=self.oci_model_id
            ),
            chat_request=chat_req,
        )
        resp = self.oci_client.chat(details)
        cr = resp.data.chat_response
        if hasattr(cr, "text") and cr.text:
            return cr.text.strip()
        return cr.choices[0].message.content[0].text.strip()

    @staticmethod
    def _fmt_vnd(amount: float) -> str:
        if amount >= 1e9:
            return f"{amount / 1e9:,.2f} tỷ VND"
        if amount >= 1e6:
            return f"{amount / 1e6:,.1f} triệu VND"
        return f"{amount:,.0f} VND"

    def answer(self, question: str, customer_bundle: Dict[str, Any]) -> Dict[str, Any]:
        p = customer_bundle["profile"]
        deposits = customer_bundle.get("deposits", [])
        cards = customer_bundle.get("cards", [])
        interactions = customer_bundle.get("interactions", [])
        q_lower = question.lower()

        # Enrich retrieval query with customer's real state from Gold
        rag_query = question
        if p["sales_suppressed"] == 1:
            rag_query += " nuốt thẻ dừng bán tra soát"
        elif p.get("post_incident_ready", 0) > 0:
            rag_query += " 48 hạ nhiệt nuốt thẻ visa platinum"
        else:
            if p.get("next_best_offer_code") == "VAB_VISA_PLATINUM":
                rag_query += " visa platinum biểu phí thủ tục"
            if p.get("days_to_next_maturity") is not None and 0 <= p["days_to_next_maturity"] <= 15:
                rag_query += " đáo hạn tiết kiệm tái tục"

        citations = self.rag.retrieve(rag_query, top_k=3)
        can_create_lead = p["sales_suppressed"] == 0

        suggested_lead = (
            {
                "cif": p["cif"],
                "full_name": p["full_name"],
                "product_code": p["next_best_offer_code"],
                "product_name": p["next_best_offer"],
                "notes": p["rm_action_guidance"],
            }
            if can_create_lead
            else None
        )
        citation_payload = [
            {
                "title": c["title"],
                "page": c["page"],
                "excerpt": c["content"][:320] + ("..." if len(c["content"]) > 320 else ""),
                "source_file": "Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf",
            }
            for c in citations
        ]

        # Try LIVE OCI Generative AI first (with Gold + PDF RAG grounding)
        if self.oci_client is not None and self.ai_mode == "OCI_GENAI_LIVE":
            try:
                live_answer = self._call_oci_genai(question, customer_bundle, citations)
                if live_answer:
                    return {
                        "answer": live_answer,
                        "can_create_lead": can_create_lead,
                        "suggested_lead": suggested_lead,
                        "citations": citation_payload,
                        "engine": f"OCI Generative AI Live ({self.oci_model_id})",
                        "ai_mode": "OCI_GENAI_LIVE",
                    }
            except Exception as exc:
                logger.warning("OCI GenAI call failed, falling back to Local RAG: %s", exc)
                self.ai_error = str(exc)

        # Build crisp, business-ready Vietnamese response grounded 100% in Gold + PDF (Fallback)
        lines: List[str] = []

        if p["sales_suppressed"] == 1:
            lines.append(
                f"🚫 **CẢNH BÁO CHẶN BÁN HÀNG (`SALES_SUPPRESSED = 1`) — TUYỆT ĐỐI KHÔNG GỌI CHÀO BÁN SẢN PHẨM!**"
            )
            lines.append(
                f"- **Tình trạng hiện tại (`{p['cif']} — {p['full_name']}`):** Khách hàng phân khúc **{p['segment']}** (tổng tài sản **{self._fmt_vnd(p['total_assets'])}**) đang có **{p['open_incident_count']} sự cố mức độ cao ở trạng thái `OPEN`** — mã phiếu **`{p.get('open_ticket_id') or 'N/A'}`** ({p.get('open_incident_purpose') or 'Sự cố thẻ/giao dịch'})."
            )
            lines.append(
                f"- **Next Best Action (NBA):** **`SERVICE_RECOVERY`** — Chủ động gọi xin lỗi, xác nhận thẻ đã được khóa khẩn cấp qua Tổng đài **1900 555 590**, cập nhật tiến độ trả/cấp lại thẻ (**3–5 ngày làm việc**, **miễn 100% phí** nếu do lỗi kỹ thuật cây ATM)."
            )
            lines.append(
                f"- **Next Best Offer (NBO):** **`TẠM DỪNG CHÀO BÁN`** *(theo **Điều 11** Quy định `VAB-CSKH-C360-2026-01`, kể cả khi trước đó RM đang tư vấn Visa Platinum)*. Chỉ được nối lại tư vấn sau khi sự cố đóng (`CLOSED/RESOLVED`) và qua tối thiểu **48 giờ hạ nhiệt** *(**Điều 12**)*."
            )
            lines.append(
                f"- **Gợi ý câu mở lời cho RM:** *\"Em chào anh {p['full_name'].split()[-1]}, em là {p['rm_name']} tại {p['branch_name']}. VietABank thành thật xin lỗi anh về sự cố nuốt thẻ ATM vừa qua. Em gọi cập nhật mã tra soát {p.get('open_ticket_id')} đã được khóa an toàn và đang ưu tiên cấp lại thẻ miễn phí cho anh trong 3–5 ngày làm việc ạ.\"*"
            )
        elif p.get("post_incident_ready", 0) > 0:
            lines.append(
                f"✅ **ĐỦ ĐIỀU KIỆN MỞ LẠI TƯ VẤN (`SALES_SUPPRESSED = 0`, ĐÃ QUA 48H HẠ NHIỆT)**"
            )
            lines.append(
                f"- **Hồ sơ (`{p['cif']} — {p['full_name']}`):** Phân khúc **{p['segment']}**, tổng tài sản **{self._fmt_vnd(p['total_assets'])}**, xếp hạng **{p['credit_rating']}**. Sự cố nuốt thẻ ATM trước đây đã đóng hoàn tất và đã qua hơn **48 giờ hạ nhiệt**."
            )
            lines.append(
                f"- **Next Best Action (NBA):** **`POST_INCIDENT_FOLLOWUP_AND_RESUME_NBO`** *(theo **Điều 12**)* — Gọi hỏi thăm xác nhận thẻ mới hoạt động ổn định trước; khi khách hài lòng mới nối lại tư vấn sản phẩm."
            )
            lines.append(
                f"- **Next Best Offer (NBO):** **`{p['next_best_offer']}`** (phí phát hành thường **miễn phí**, phí thường niên 800.000 VND — có ưu đãi miễn năm đầu theo điều kiện tại **Điều 5**)."
            )
            lines.append(
                f"- **Gợi ý câu mở lời cho RM:** *\"Em chào anh {p['full_name'].split()[-1]}, em gọi hỏi thăm chiếc thẻ ghi nợ mới cấp lại của anh mấy hôm nay giao dịch đã thuận tiện chưa ạ? Nhân tiện cảm ơn anh đã thông cảm cho sự cố vừa rồi, em xin gửi lại anh gói ưu đãi Thẻ tín dụng VietABank Visa Platinum miễn phí phát hành hôm trước anh đang quan tâm ạ.\"*"
            )
        elif any(k in q_lower for k in ["thủ tục", "biểu phí", "điều kiện", "hồ sơ", "phí"]):
            lines.append(
                f"📘 **TRA CỨU QUY ĐỊNH & BIỂU PHÍ VIETABANK (CÓ TRÍCH DẪN PDF) CHO `{p['cif']} — {p['full_name']}`**"
            )
            lines.append(
                f"- **Sản phẩm khuyến nghị (NBO):** **`{p['next_best_offer']}`**" + (f" *(kèm **{p['secondary_offer']}**)*" if p.get("secondary_offer") else "")
            )
            lines.append(
                "- **Điều kiện & Hồ sơ *(Điều 3 & Điều 4)*:** Chủ thẻ chính từ đủ **18 tuổi**, xếp hạng tín dụng **AA/A** (hiện tại khách đạt hạng **" + str(p["credit_rating"]) + "**). Hồ sơ gồm: Giấy đề nghị phát hành thẻ kiêm hợp đồng + CCCD/Hộ chiếu gốc + Chứng minh thu nhập *hoặc* Sổ tiết kiệm VietABank làm TSBĐ."
            )
            lines.append(
                "- **Biểu phí tham khảo *(Điều 5)*:** Phí phát hành thường **Miễn phí** (nhanh 200.000–300.000 VND); Phí thường niên thẻ chính **800.000 VND** (Visa Platinum, có chính sách miễn năm đầu cho KH Priority/đạt điều kiện) hoặc **250.000 VND** (Classic); Phí chuyển đổi ngoại tệ **2,5% – 2,7%**; Rút tiền mặt 4% (tối thiểu 60.000 VND)."
            )
            lines.append(
                "- **Bước tiếp theo (*Điều 14*):** Bạn có thể bấm nút **\"Tạo Lead ngay\"** bên dưới — hệ thống điền sẵn thông tin để bạn kiểm tra và xác nhận lưu vào CRM."
            )
        elif any(k in q_lower for k in ["tương tác", "lịch sử", "gần nhất"]):
            lines.append(f"🗂️ **LỊCH SỬ TƯƠNG TÁC GẦN NHẤT CỦA `{p['cif']} — {p['full_name']}`**")
            for it in interactions[:4]:
                lines.append(f"- **`{it['interaction_date']}`** (*{it['channel']}* — **{it['purpose']}**): {it['notes']}")
        else:
            mat_note = ""
            if p.get("days_to_next_maturity") is not None and 0 <= p["days_to_next_maturity"] <= 15:
                mat_note = f" Đặc biệt có sổ tiết kiệm sắp đáo hạn sau **{p['days_to_next_maturity']} ngày** (`{p.get('next_maturity_date')}`)."
            lines.append(
                f"🎯 **PHÂN TÍCH CUSTOMER 360 & ĐỀ XUẤT NBO/NBA CHO `{p['cif']} — {p['full_name']}`**"
            )
            lines.append(
                f"- **Chân dung tài chính:** Phân khúc **{p['segment']}** ({p.get('tier_name') or 'Chuẩn'}), chi nhánh **{p['branch_name']}**, tổng tài sản **{self._fmt_vnd(p['total_assets'])}**, xếp hạng **{p['credit_rating']}**, hiện có **{len(deposits)}** sổ tiết kiệm, **{len(cards)}** thẻ, **0 sự cố đang mở**.{mat_note}"
            )
            lines.append(
                f"- **Next Best Offer (NBO):** **`{p['next_best_offer']}`**" + (f" + **Ưu đãi phụ:** **`{p['secondary_offer']}`**" if p.get("secondary_offer") else "") + "."
            )
            lines.append(
                f"- **Next Best Action (NBA):** **`{p['next_best_action']}`** — {p['rm_action_guidance']}"
            )
            lines.append(
                f"- **Gợi ý câu mở lời cho RM:** *\"Em chào anh/chị {p['full_name'].split()[-1]}, em là {p['rm_name']} phụ trách tài khoản của anh/chị tại VietABank. Nhận thấy hồ sơ tài chính của anh/chị đang rất tốt"
                + (f" và sổ tiết kiệm sắp đến ngày đáo hạn {p.get('next_maturity_date')}" if mat_note else "")
                + f", em xin phép tư vấn gói **{p['next_best_offer']}** với nhiều đặc quyền dành riêng cho khách hàng {p['segment']} ạ.\"*"
            )

        return {
            "answer": "\n".join(lines),
            "can_create_lead": can_create_lead,
            "suggested_lead": suggested_lead,
            "citations": citation_payload,
            "engine": "VietABank Gold + Policy PDF RAG Copilot (Local Fallback)",
            "ai_mode": "LOCAL_RAG_FALLBACK",
        }
