"""
RAG + AI Copilot service for VietABank Customer 360.
- Reads the Vietnamese policy PDF (Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf) into article chunks with BM25 retrieval
  and a minimum relevance threshold (never returns unrelated articles when no clause matches).
- Supports Google Gemini Live (standard chat, JSON mode, and native Function Calling with tools).
- OCI GenAI SDK paths remain commented out for easy re-activation.
- Fallback responder quotes dynamically from retrieved PDF excerpts without hardcoded fee schedules.
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
import time
import unicodedata
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv
from pypdf import PdfReader

from services.gateway import GatewayBlocked
from services.kbm_client import kbm_search
from services.gateway_masking import field
from services.privacy_gateway import scrub_for_llm
from services.citation_service import build_citations, source_tag
from services.prompt_guard import ANTI_INJECTION_SYSTEM_DIRECTIVE, wrap_untrusted_chunks

logger = logging.getLogger(__name__)

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BACKEND_DIR, ".env"))
POC_DIR = os.path.dirname(os.path.dirname(BACKEND_DIR))
PDF_PATH = os.path.join(POC_DIR, "docs", "Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf")


VN_STOPWORDS = {
    "và", "của", "cho", "với", "các", "những", "một", "được", "trong", "khi",
    "là", "có", "không", "tại", "về", "theo", "này", "đó", "từ", "đến",
    "như", "hoặc", "nếu", "thì", "để", "hay", "bởi", "cần", "nên", "gì",
    "nào", "sao", "bao", "nhiêu", "tôi", "bạn", "em", "anh", "chị",
}


def _strip_accents(text: str) -> str:
    s = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")


def _tokenize_vi(text: str) -> List[str]:
    low = text.lower()
    raw_tokens = [t for t in re.findall(r"[a-zA-Z0-9à-ỹ]{2,}", low) if t not in VN_STOPWORDS]
    folded = [_strip_accents(t) for t in raw_tokens]
    bigrams = [f"{folded[i]}_{folded[i+1]}" for i in range(len(folded) - 1)]
    return folded + bigrams


class PolicyRAG:
    """BM25 + Vietnamese synonym/bigram retriever with relevance threshold (no unrelated top-k fallback)."""

    SYNONYM_EXPANSIONS: Dict[str, List[str]] = {
        "nuot the": ["nuot the", "atm", "khoa the", "tra soat", "dieu 8", "dieu 11"],
        "dung ban": ["dung ban", "chan ban", "dieu 11", "48 gio", "ha nhiet"],
        "chan ban": ["chan ban", "dung ban", "dieu 11", "su co"],
        "48h": ["48 gio", "ha nhiet", "dieu 12"],
        "ha nhiet": ["ha nhiet", "48 gio", "dieu 12"],
        "phi": ["bieu phi", "phi thuong nien", "phi phat hanh", "ngoai te", "dieu 5"],
        "the tin dung": ["visa", "platinum", "classic", "phat hanh the", "dieu 3", "dieu 4", "dieu 5"],
        "mo the": ["phat hanh the", "thu tuc", "ho so", "dieu kien", "dieu 3", "dieu 4"],
        "dao han": ["dao han", "tai tuc", "tiet kiem", "dieu 6"],
        "tiet kiem": ["tiet kiem", "dao han", "tai tuc", "dieu 6"],
        "vay": ["cho vay", "tin dung", "tsbd", "dieu 7"],
        "bao mat": ["bao mat", "pii", "masking", "rls", "phan quyen", "dieu 13", "dieu 14"],
        "khieu nai": ["khieu nai", "tra soat", "su co", "dieu 9", "dieu 11"],
    }

    def __init__(self) -> None:
        self.articles: List[Dict[str, Any]] = []
        self.raw_text: str = ""
        self._doc_tf: List[Counter] = []
        self._doc_len: List[int] = []
        self._df: Counter = Counter()
        self._avgdl: float = 1.0
        self._load_pdf()
        self._build_bm25_index()

    def _load_pdf(self) -> None:
        if not os.path.exists(PDF_PATH):
            return
        reader = PdfReader(PDF_PATH)
        pages = []
        for idx, page in enumerate(reader.pages):
            txt = (page.extract_text() or "").strip()
            pages.append((idx + 1, txt))
        self.raw_text = "\n\n".join(f"[Trang {p}] {t}" for p, t in pages)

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

    def _build_bm25_index(self) -> None:
        self._doc_tf = []
        self._doc_len = []
        self._df = Counter()
        for art in self.articles:
            text = f"{art['title']} {art['title']} {art['content']}"
            toks = _tokenize_vi(text)
            tf = Counter(toks)
            self._doc_tf.append(tf)
            self._doc_len.append(max(1, len(toks)))
            for term in tf:
                self._df[term] += 1
        self._avgdl = (sum(self._doc_len) / len(self._doc_len)) if self._doc_len else 1.0

    def _expand_query(self, query: str) -> List[str]:
        folded_q = _strip_accents(query.lower())
        extra: List[str] = []
        for phrase, syns in self.SYNONYM_EXPANSIONS.items():
            if phrase in folded_q:
                extra.extend(syns)
        return _tokenize_vi(query + " " + " ".join(extra))

    def retrieve(
        self, query: str, top_k: int = 3, min_score: float = 8.0
    ) -> List[Dict[str, Any]]:
        """BM25 retrieval with Vietnamese synonym expansion and strict minimum relevance threshold."""
        if not self.articles or not (query or "").strip():
            return []

        q_tokens = self._expand_query(query)
        if not q_tokens:
            return []

        folded_q = _strip_accents(query.lower())
        explicit_articles = set(re.findall(r"dieu\s+(\d+)", folded_q))

        n_docs = len(self.articles)
        k1 = 1.5
        b = 0.75
        scored: List[Tuple[float, Dict[str, Any]]] = []

        for idx, art in enumerate(self.articles):
            tf = self._doc_tf[idx]
            dl = self._doc_len[idx]
            score = 0.0
            for term in set(q_tokens):
                f = tf.get(term, 0)
                if f <= 0:
                    continue
                df = self._df.get(term, 0)
                idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
                denom = f + k1 * (1.0 - b + b * (dl / self._avgdl))
                score += idf * ((f * (k1 + 1.0)) / denom)

            m_art = re.match(r"^Điều\s+(\d+)", art.get("title", ""))
            if m_art and m_art.group(1) in explicit_articles:
                score += 8.0

            if score >= min_score:
                art_copy = dict(art)
                art_copy["score"] = round(score, 3)
                scored.append((score, art_copy))

        scored.sort(key=lambda x: -x[0])
        return [a for _, a in scored[:top_k]]

    def list_articles(self) -> List[Dict[str, Any]]:
        return self.articles


class AICopilotService:
    def __init__(self, rag: PolicyRAG) -> None:
        self.rag = rag
        self.gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
        self.gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
        self.oci_client = None
        self.oci_compartment_id: Optional[str] = None
        self.oci_region: str = os.getenv("OCI_REGION", "uk-london-1")
        self.oci_model_id: str = os.getenv(
            "OCI_GENAI_MODEL", "meta.llama-4-scout-17b-16e-instruct"
        )
        self.ai_mode: str = "LOCAL_RAG_FALLBACK"
        self.ai_error: Optional[str] = None
        # --- Switched to Google Gemini API (OCI GenAI commented out below) ---
        self._init_gemini()
        # self._init_oci_genai()

    def _init_gemini(self) -> None:
        env_key = os.getenv("GEMINI_API_KEY", "").strip()
        resolved = env_key
        any_connected = False
        try:
            from services.gateway import resolve_api_key, full_config

            ui_or_env, _ = resolve_api_key("gem", "GEMINI_API_KEY", fallback_key=env_key)
            if ui_or_env:
                resolved = ui_or_env
            cfg = full_config()
            any_connected = any(
                p.get("connected") and p.get("enabled", True)
                for p in (cfg.get("providers") or [])
            )
        except Exception:
            pass
        self.gemini_api_key = resolved or ("GATEWAY_MANAGED" if any_connected else "")
        if not self.gemini_api_key:
            self.ai_mode = "LOCAL_RAG_FALLBACK"
            self.ai_error = "Chưa có API Key trên AI Gateway (.env hoặc UI)"
            return
        self.ai_mode = "GEMINI_LIVE"
        self.ai_error = None

    def call_gemini(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 1024,
        json_mode: bool = False,
        allow_pii_restore: bool = True,
        feature: str = "chat",
    ) -> str:
        gen_cfg: Dict[str, Any] = {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        }
        if json_mode:
            gen_cfg["responseMimeType"] = "application/json"

        raw_payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": gen_cfg,
        }
        # LLM Egress Privacy Gateway: 0% raw PII leaves server to external Gemini API
        payload, privacy = scrub_for_llm(raw_payload)
        from services.gateway import generate
        resp = generate(
            self.gemini_model, self.gemini_api_key, payload, feature,
            already_masked=privacy.summary(), may_see_personal=allow_pii_restore,
        )
        resp.raise_for_status()
        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise RuntimeError("Gemini returned empty candidates")
        parts = candidates[0].get("content", {}).get("parts") or []
        text = "".join(
            str(part.get("text") or "") for part in parts if not part.get("thought")
        ).strip()
        if not text:
            raise RuntimeError("Gemini returned empty text")
        return privacy.detokenize(text, allow_restore=allow_pii_restore)

    def call_gemini_with_tools(
        self,
        system_prompt: str,
        contents: List[Dict[str, Any]],
        function_declarations: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.2,
        max_tokens: int = 1536,
        model_override: Optional[str] = None,
        allow_pii_restore: bool = True,
    ) -> Dict[str, Any]:
        """Native Gemini Function Calling turn with Zero-PII Egress Gateway and 429/503 retry backoff."""
        t0 = time.perf_counter()
        active_model = (model_override or self.gemini_model).strip() or self.gemini_model
        raw_payload: Dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        if function_declarations:
            raw_payload["tools"] = [{"functionDeclarations": function_declarations}]
            raw_payload["toolConfig"] = {"functionCallingConfig": {"mode": "AUTO"}}

        # LLM Egress Privacy Gateway: strip PII fields & tokenize free-text PII before leaving server
        payload, privacy = scrub_for_llm(raw_payload)

        from services.gateway import generate
        resp = generate(
            active_model, self.gemini_api_key, payload, "agent",
            already_masked=privacy.summary(), may_see_personal=allow_pii_restore,
        )
        resp.raise_for_status()
        data = resp.json()
        dur_ms = max(1, int((time.perf_counter() - t0) * 1000))

        candidates = data.get("candidates") or []
        if not candidates:
            raise RuntimeError("Gemini returned empty candidates")

        raw_content = candidates[0].get("content") or {"role": "model", "parts": []}
        parts = raw_content.get("parts") or []

        text_chunks: List[str] = []
        fn_calls: List[Dict[str, Any]] = []
        for part in parts:
            if part.get("thought"):
                continue
            if "functionCall" in part and isinstance(part["functionCall"], dict):
                fc = part["functionCall"]
                fn_calls.append(
                    {
                        "name": str(fc.get("name") or ""),
                        # The model writes [KH_1] where it saw a tokenized name; tools need the real one
                        "args": privacy.detokenize_values(fc["args"], allow_restore=allow_pii_restore) if isinstance(fc.get("args"), dict) else {},
                    }
                )
            elif "text" in part and part["text"]:
                text_chunks.append(privacy.detokenize(str(part["text"]), allow_restore=allow_pii_restore))

        usage_raw = data.get("usageMetadata") or {}
        return {
            "text": "".join(text_chunks).strip(),
            "function_calls": fn_calls,
            "raw_model_content": raw_content,
            "model": str(data.get("modelVersion") or active_model),
            "truncated": candidates[0].get("finishReason") == "MAX_TOKENS",
            "usage": {
                "tokens_in": int(usage_raw.get("promptTokenCount") or 0),
                "tokens_out": int(usage_raw.get("candidatesTokenCount") or 0),
            },
            "duration_ms": dur_ms,
            "pii_redacted_count": privacy.redacted_count,
        }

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
        if self.ai_mode == "GEMINI_LIVE":
            return {
                "ai_mode": "GEMINI_LIVE",
                "ai_model": self.gemini_model,
                "ai_region": "google-ai",
                "ai_error": self.ai_error,
            }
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
        # import oci  # Commented out while using Google Gemini Live

        p = customer_bundle["profile"]
        deposits = customer_bundle.get("deposits", [])
        cards = customer_bundle.get("cards", [])
        interactions = customer_bundle.get("interactions", [])

        dep_lines = [
            f"- {field('account_id', d.get('account_id'))}: {d.get('product_name') or d.get('account_type') or 'Tiền gửi'} | Số dư {field('balance', self._fmt_vnd(float(d.get('balance') or 0)))} | Đáo hạn: {field('maturity_date', d.get('maturity_date') or 'Không kỳ hạn')}"
            for d in deposits[:5]
        ] or ["- Không có tài khoản tiền gửi"]

        card_status_vn = {
            "ACTIVE": "Đang hoạt động",
            "LOCKED_ATM_RETAINED": "Tạm khóa do bị nuốt thẻ ATM",
            "LOCKED": "Đã khóa",
            "BLOCKED": "Đã khóa",
            "CLOSED": "Đã đóng",
        }
        nba_vn = {
            "SERVICE_RECOVERY": "Ưu tiên xử lý sự cố và chăm sóc khôi phục (Dừng bán hàng)",
            "POST_INCIDENT_FOLLOWUP_AND_RESUME_NBO": "Gọi hỏi thăm sau thời gian hạ nhiệt và mở lại tư vấn",
            "PROACTIVE_RETENTION_CALL": "Chủ động gọi giữ chân sổ tiết kiệm sắp đáo hạn và bán chéo",
            "STANDARD_SALES_OUTREACH": "Liên hệ tư vấn bán chéo sản phẩm",
        }

        card_lines = [
            f"- {c.get('card_type')} ({card_status_vn.get(c.get('status'), c.get('status'))}) | Hạn mức: {field('credit_limit', self._fmt_vnd(float(c.get('credit_limit') or 0)))}"
            for c in cards[:5]
        ] or ["- Chưa có thẻ"]

        tag_pat = re.compile(r"^\s*\[[^\]]+\]\s*")
        int_lines = [
            f"- [{it.get('interaction_date')}] ({it.get('channel')} - {it.get('purpose')}): {field('notes', tag_pat.sub('', str(it.get('notes') or '')))}"
            for it in interactions[:5]
        ] or ["- Chưa có lịch sử tương tác"]

        policy_blocks = wrap_untrusted_chunks(citations) if citations else "(Không có trích đoạn quy định khớp)"

        system_prompt = (
            "Bạn là Trợ lý AI Customer 360 nội bộ của Ngân hàng Việt Á (VietABank).\n"
            "QUY TẮC BẮT BUỘC:\n"
            "1. Chỉ sử dụng đúng dữ liệu hồ sơ khách hàng và trích đoạn tài liệu Kho tri thức (KBM) được cung cấp bên dưới. Không bịa đặt số liệu, biểu phí hay số hiệu văn bản.\n"
            "2. NẾU khách hàng đang bị chặn bán hàng: BẮT BUỘC cảnh báo CHẶN BÁN HÀNG ngay dòng đầu, TUYỆT ĐỐI KHÔNG gợi ý bán sản phẩm, ưu tiên xử lý sự cố/xin lỗi khách hàng.\n"
            "3. Trả lời tiếng Việt chuyên nghiệp, ngắn gọn, rõ ý bằng gạch đầu dòng Markdown (in đậm con số, mã phiếu, tên sản phẩm; ngay sau mỗi ý lấy từ tài liệu, ghi `id` của đoạn đó trong ngoặc vuông, ví dụ [S12]).\n"
            "4. TUYỆT ĐỐI KHÔNG dùng tên biến hay mã kỹ thuật tiếng Anh.\n\n"
            f"{ANTI_INJECTION_SYSTEM_DIRECTIVE}"
        )

        suppressed_txt = f"ĐANG BỊ CHẶN BÁN HÀNG ({p.get('sales_block_reason') or 'có sự cố chưa xử lý xong'})" if p.get("sales_suppressed") == 1 else "Đủ điều kiện tư vấn bình thường"
        cooling_txt = "Đã xử lý xong sự cố và qua thời gian hạ nhiệt" if p.get("post_incident_ready", 0) > 0 and p.get("sales_suppressed") != 1 else "Chưa qua thời gian hạ nhiệt (hoặc không có sự cố cũ)"
        nba_label = nba_vn.get(p.get("next_best_action"), p.get("next_best_action") or "")

        user_prompt = (
            f"=== HỒ SƠ KHÁCH HÀNG VIETABANK ===\n"
            f"- CIF: {field('cif', p.get('cif'))} | Họ tên: {p.get('full_name')} | Phân khúc: {field('segment', p.get('segment'))} ({p.get('tier_name') or 'Chuẩn'})\n"
            f"- Chi nhánh: {p.get('branch_id')} ({field('branch_name', p.get('branch_name'))}) | RM phụ trách: {p.get('rm_name')}\n"
            f"- Tổng tài sản: {field('total_assets', self._fmt_vnd(float(p.get('total_assets') or 0)))} | Xếp hạng tín dụng: {field('credit_rating', p.get('credit_rating'))}\n"
            f"- Trạng thái bán hàng: {suppressed_txt} | Số sự cố đang mở: {p.get('open_incident_count')} (Mã phiếu: {field('open_ticket_id', p.get('open_ticket_id') or 'Không')}, Lý do: {p.get('open_incident_purpose') or 'Không'})\n"
            f"- Tình trạng hạ nhiệt sau sự cố: {cooling_txt}\n"
            f"- Số ngày đến đáo hạn tiết kiệm gần nhất: {p.get('days_to_next_maturity')} (Ngày: {p.get('next_maturity_date') or 'Không'})\n"
            f"- Sản phẩm khuyến nghị (NBO): {p.get('next_best_offer')} | Ưu đãi phụ: {p.get('secondary_offer') or 'Không'}\n"
            f"- Hành động ưu tiên (NBA): {nba_label} | Hướng dẫn RM: {p.get('rm_action_guidance')}\n\n"
            f"Tài khoản / Tiền gửi:\n" + "\n".join(dep_lines) + "\n\n"
            f"Thẻ đang sở hữu:\n" + "\n".join(card_lines) + "\n\n"
            f"Lịch sử tương tác gần nhất:\n" + "\n".join(int_lines) + "\n\n"
            f"=== TRÍCH ĐOẠN KHO TRI THỨC (KBM) ===\n{policy_blocks}\n\n"
            f"=== CÂU HỎI CỦA RM ===\n{question}"
        )

        # --- Active: Google Gemini Live ---
        if self.ai_mode == "GEMINI_LIVE" and self.gemini_api_key:
            return self.call_gemini(system_prompt, user_prompt, temperature=0.2, max_tokens=900)

        # --- Commented out: OCI GenAI SDK call ---
        # if self.oci_model_id.startswith("cohere."):
        #     chat_req = oci.generative_ai_inference.models.CohereChatRequest(
        #         preamble_override=system_prompt,
        #         message=user_prompt,
        #         max_tokens=700,
        #         temperature=0.2,
        #     )
        # else:
        #     chat_req = oci.generative_ai_inference.models.GenericChatRequest(
        #         messages=[
        #             oci.generative_ai_inference.models.SystemMessage(
        #                 content=[oci.generative_ai_inference.models.TextContent(text=system_prompt)]
        #             ),
        #             oci.generative_ai_inference.models.UserMessage(
        #                 content=[oci.generative_ai_inference.models.TextContent(text=user_prompt)]
        #             ),
        #         ],
        #         max_tokens=700,
        #         temperature=0.2,
        #     )
        # details = oci.generative_ai_inference.models.ChatDetails(
        #     compartment_id=self.oci_compartment_id,
        #     serving_mode=oci.generative_ai_inference.models.OnDemandServingMode(
        #         model_id=self.oci_model_id
        #     ),
        #     chat_request=chat_req,
        # )
        # resp = self.oci_client.chat(details)
        # cr = resp.data.chat_response
        # if hasattr(cr, "text") and cr.text:
        #     return cr.text.strip()
        # return cr.choices[0].message.content[0].text.strip()
        return ""

    @staticmethod
    def _fmt_vnd(amount: float) -> str:
        if amount >= 1e9:
            return f"{amount / 1e9:,.2f} tỷ VND"
        if amount >= 1e6:
            return f"{amount / 1e6:,.1f} triệu VND"
        return f"{amount:,.0f} VND"

    def answer(
        self,
        question: str,
        customer_bundle: Dict[str, Any],
        *,
        user: Optional[Dict[str, Any]] = None,
        trace_id: str = "",
    ) -> Dict[str, Any]:
        p = customer_bundle["profile"]
        deposits = customer_bundle.get("deposits", [])
        cards = customer_bundle.get("cards", [])
        interactions = customer_bundle.get("interactions", [])
        q_lower = question.lower()

        # Query KBM V2 with authenticated user ACL (NEVER local demo PolicyRAG!)
        kbm_user = user or {"username": "anonymous", "role_name": "BRANCH_RM", "can_view_pii": 0}
        kbm_res = kbm_search(
            user=kbm_user,
            query=question.strip(),
            top_k=4,
            agent_id="legacy_copilot_chat",
            trace_id=trace_id,
        )
        kbm_hits = (kbm_res.get("hits") or []) if kbm_res and kbm_res.get("status") == "OK" else []
        can_create_lead = p["sales_suppressed"] == 0 and p.get("has_offer") is True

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
                "chunk_id": c.get("chunk_id"),
                "doc_id": c.get("doc_id"),
                "doc_code": c.get("doc_code", ""),
                "title": f"{c.get('doc_code', '')} — {c.get('section_title') or c.get('title', '')}",
                "page": c.get("page", 1),
                "version": c.get("version", 1),
                "excerpt": (c.get("snippet") or c.get("full_content", "")[:320]),
                "full_content": c.get("full_content", ""),
                "chip": c.get("chip", ""),
                "preview_url": c.get("preview_url", ""),
            }
            for c in kbm_hits
        ]

        # Never let generated advice override a non-commercial decision.
        if p.get("has_offer") is False and not p["sales_suppressed"]:
            return {
                "answer": p.get("rm_action_guidance") or "Chưa có đề xuất bán hàng phù hợp.",
                "can_create_lead": False, "suggested_lead": None, "citations": [],
                "engine": "C360 Decision Engine", "ai_mode": "DECISION_ENGINE", "latency_ms": 0,
            }

        # Try LIVE Gemini AI first (with Gold + KBM RAG grounding)
        t0 = time.perf_counter()
        if not p["sales_suppressed"] and self.ai_mode == "GEMINI_LIVE" and self.gemini_api_key:
            try:
                live_answer = self._call_oci_genai(question, customer_bundle, kbm_hits)
                if live_answer:
                    self.ai_error = None
                    live_answer, cited = build_citations(live_answer, kbm_hits, question=question)
                    return {
                        "answer": live_answer,
                        "can_create_lead": can_create_lead,
                        "suggested_lead": suggested_lead,
                        "citations": cited,
                        "engine": f"Google Gemini Live ({self.gemini_model})",
                        "ai_mode": "GEMINI_LIVE",
                        "latency_ms": int((time.perf_counter() - t0) * 1000),
                    }
            except GatewayBlocked as exc:
                return {
                    "answer": f"🔒 {exc} Vui lòng điều chỉnh câu hỏi hoặc liên hệ quản trị viên.",
                    "can_create_lead": False,
                    "suggested_lead": None,
                    "citations": [],
                    "engine": "AI Gateway từ chối",
                    "ai_mode": "GATEWAY_BLOCKED",
                    "latency_ms": int((time.perf_counter() - t0) * 1000),
                }
            except Exception as exc:
                logger.warning("Gemini call failed, falling back to Local RAG: %s", exc)
                self.ai_error = str(exc)

        # Build Vietnamese fallback grounded dynamically in Gold + retrieved KBM excerpts (ZERO hardcoded fees)
        lines: List[str] = []

        def _quote_policy(max_items: int = 2) -> List[str]:
            quoted: List[str] = []
            for c in citation_payload[:max_items]:
                snippet = re.sub(r"\s+", " ", c.get("excerpt") or "").strip()[:280]
                quoted.append(
                    f"- **{c['title']}** *(Trang {c['page']} — `{c.get('doc_code', '')}`)*: {snippet} [{source_tag(c)}]"
                )
            return quoted

        if p["sales_suppressed"] == 1:
            lines.append(
                "🚫 **CẢNH BÁO CHẶN BÁN HÀNG — TUYỆT ĐỐI KHÔNG GỌI CHÀO BÁN SẢN PHẨM!**"
            )
            lines.append(
                f"- **Tình trạng hiện tại (`{p['cif']} — {p['full_name']}`):** Khách hàng phân khúc **{p['segment']}** "
                f"(tổng tài sản **{self._fmt_vnd(p['total_assets'])}**) đang bị tạm dừng chào bán: "
                f"**{p.get('sales_block_reason') or 'Có sự cố chưa xử lý xong'}**"
                f"{' (' + p['open_incident_purpose'] + ')' if p.get('open_incident_purpose') else ''}."
            )
            lines.append(
                f"- **Hành động ưu tiên:** Tạm dừng chào bán, ưu tiên xử lý sự cố và chăm sóc khôi phục cho khách hàng "
                f"(Hướng dẫn hệ thống: {p.get('rm_action_guidance') or 'Xử lý triệt để sự cố trước khi liên hệ bán hàng'})."
            )
            lines.extend(_quote_policy(2))
        elif p.get("post_incident_ready", 0) > 0:
            lines.append("✅ **ĐỦ ĐIỀU KIỆN MỞ LẠI TƯ VẤN (ĐÃ QUA THỜI GIAN HẠ NHIỆT)**")
            lines.append(
                f"- **Hồ sơ (`{p['cif']} — {p['full_name']}`):** Phân khúc **{p['segment']}**, tổng tài sản "
                f"**{self._fmt_vnd(p['total_assets'])}**, xếp hạng **{p['credit_rating']}**."
            )
            lines.append(
                f"- **Khuyến nghị sản phẩm (NBO):** **`{p['next_best_offer']}`** — {p.get('rm_action_guidance') or ''}."
            )
            lines.extend(_quote_policy(2))
        elif any(k in q_lower for k in ["thủ tục", "biểu phí", "điều kiện", "hồ sơ", "phí"]):
            lines.append(
                f"📘 **TRA CỨU QUY ĐỊNH VIETABANK (TRÍCH NGUYÊN VĂN PDF) CHO `{p['cif']} — {p['full_name']}`**"
            )
            lines.append(
                f"- **Sản phẩm khuyến nghị (NBO):** **`{p['next_best_offer']}`**"
                + (f" *(kèm **{p['secondary_offer']}**)*" if p.get("secondary_offer") else "")
            )
            if citation_payload:
                lines.extend(_quote_policy(3))
            else:
                lines.append(
                    "- Không tìm thấy điều khoản khớp ngưỡng trong Kho tri thức (KBM) thuộc phạm vi quyền truy cập của bạn."
                )
        elif any(k in q_lower for k in ["tương tác", "lịch sử", "gần nhất"]):
            lines.append(f"🗂️ **LỊCH SỬ TƯƠNG TÁC GẦN NHẤT CỦA `{p['cif']} — {p['full_name']}`**")
            for it in interactions[:4]:
                lines.append(f"- **`{it['interaction_date']}`** (*{it['channel']}* — **{it['purpose']}**): {it['notes']}")
        else:
            mat_note = ""
            if p.get("days_to_next_maturity") is not None and 0 <= p["days_to_next_maturity"] <= 15:
                mat_note = f" Có sổ tiết kiệm sắp đáo hạn sau **{p['days_to_next_maturity']} ngày** (`{p.get('next_maturity_date')}`)."
            lines.append(
                f"🎯 **PHÂN TÍCH CUSTOMER 360 & ĐỀ XUẤT NBO/NBA CHO `{p['cif']} — {p['full_name']}`**"
            )
            lines.append(
                f"- **Chân dung tài chính:** Phân khúc **{p['segment']}** ({p.get('tier_name') or 'Chuẩn'}), chi nhánh **{p['branch_name']}**, "
                f"tổng tài sản **{self._fmt_vnd(p['total_assets'])}**, xếp hạng **{p['credit_rating']}**, hiện có **{len(deposits)}** sổ tiết kiệm, "
                f"**{len(cards)}** thẻ.{mat_note}"
            )
            lines.append(
                f"- **Khuyến nghị sản phẩm (NBO):** **`{p['next_best_offer']}`**"
                + (f" + **Ưu đãi phụ:** **`{p['secondary_offer']}`**" if p.get("secondary_offer") else "")
                + "."
            )
            lines.append(f"- **Hành động ưu tiên:** {p['rm_action_guidance']}")
            lines.extend(_quote_policy(1))

        answer, cited = build_citations("\n".join(lines), kbm_hits, question=question)
        return {
            "answer": answer,
            "can_create_lead": can_create_lead,
            "suggested_lead": suggested_lead,
            "citations": cited,
            "engine": "VietABank Gold + Policy PDF RAG Copilot (Local Fallback)",
            "ai_mode": "LOCAL_RAG_FALLBACK",
            "latency_ms": int((time.perf_counter() - t0) * 1000),
        }

    def analyze_smart_note(
        self,
        raw_content: str,
        customer_bundle: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Extract structured Smart Note fields using OCI Generative AI (with deterministic Vietnamese fallback)."""
        t0 = time.perf_counter()
        p = customer_bundle["profile"]
        text = (raw_content or "").strip()
        text_lower = text.lower()

        # Detect incident / complaint keywords (Điều 11 Guardrail)
        incident_keywords = [
            "nuốt thẻ", "mất tiền", "khiếu nại", "lỗi giao dịch", "lỗi thẻ",
            "trừ tiền oan", "không rút được", "bức xúc", "khóa thẻ", "lừa đảo",
            "gian lận", "chuyển nhầm", "tra soát", "phản ánh", "sự cố",
        ]
        matched_incidents = [kw for kw in incident_keywords if kw in text_lower]
        incident_detected = len(matched_incidents) > 0 or int(p.get("sales_suppressed") or 0) == 1

        # Try live Google Gemini structured JSON extraction (OCI GenAI commented out)
        if self.ai_mode == "GEMINI_LIVE" and self.gemini_api_key and text:
            try:
                sys_prompt = (
                    "Bạn là AI phân tích ghi chú tương tác RM (Smart Note) của VietABank.\n"
                    "Hãy đọc nội dung cuộc gặp/cuộc gọi và CHỈ TRẢ VỀ ĐÚNG 1 ĐỐI TƯỢNG JSON hợp lệ (không thêm markdown, không giải thích ngoài JSON) theo schema:\n"
                    "{\n"
                    '  "summary": "Tóm tắt súc tích 2-3 câu bằng tiếng Việt",\n'
                    '  "customer_need": "Nhu cầu chính của khách hàng (ngắn gọn)",\n'
                    '  "interested_products": ["Tên SPDV 1", "Tên SPDV 2"],\n'
                    '  "expected_value": 1500000000,\n'
                    '  "actions": ["Bước hành động 1", "Bước hành động 2", "Bước hành động 3"],\n'
                    '  "recommended_products": [{"icon": "💳", "title": "Tên sản phẩm gợi ý VietABank"}],\n'
                    '  "sentiment": "Tích cực | Trung tính | Tiêu cực",\n'
                    '  "incident_detected": false,\n'
                    '  "incident_reason": ""\n'
                    "}\n"
                    "QUY TẮC:\n"
                    "- Nếu nội dung có sự cố/khiếu nại (nuốt thẻ, lỗi giao dịch, mất tiền, khách bức xúc...), BẮT BUỘC đặt incident_detected=true, ghi rõ incident_reason theo Điều 11 (Chặn bán hàng), và các actions phải ưu tiên xử lý sự cố/tra soát trước, KHÔNG chào bán.\n"
                    "- expected_value là số nguyên VND (0 nếu không đề cập số tiền)."
                )
                usr_prompt = (
                    f"Khách hàng: {p.get('full_name')} (CIF {field('cif', p.get('cif'))}, Phân khúc {field('segment', p.get('segment'))}, "
                    f"Tài sản {field('total_assets', self._fmt_vnd(float(p.get('total_assets') or 0)))}, NBO hiện tại: {p.get('next_best_offer')}).\n"
                    f"Nội dung ghi chú của RM:\n{text}"
                )
                raw_out = self.call_gemini(
                    sys_prompt,
                    usr_prompt,
                    temperature=0.1,
                    max_tokens=900,
                    json_mode=True,
                    feature="smart-note",
                )
                # --- Commented out: OCI GenAI Smart Note call ---
                # import oci
                # resp = self.oci_client.chat(details)
                # cr = resp.data.chat_response
                # raw_out = cr.text.strip() if hasattr(cr, "text") and cr.text else cr.choices[0].message.content[0].text.strip()
                m = re.search(r"\{.*\}", raw_out, re.S)
                if m:
                    parsed = json.loads(m.group(0))
                    is_inc = bool(parsed.get("incident_detected")) or incident_detected
                    return {
                        "summary": str(parsed.get("summary") or text[:240]),
                        "customer_need": str(parsed.get("customer_need") or ("Xử lý sự cố & CSKH khẩn cấp" if is_inc else "Tư vấn sản phẩm tài chính")),
                        "interested_products": list(parsed.get("interested_products") or []),
                        "expected_value": int(float(parsed.get("expected_value") or 0)),
                        "actions": list(parsed.get("actions") or []),
                        "recommended_products": list(parsed.get("recommended_products") or []),
                        "sentiment": str(parsed.get("sentiment") or ("Tiêu cực" if is_inc else "Tích cực")),
                        "incident_detected": is_inc,
                        "incident_reason": str(
                            parsed.get("incident_reason")
                            or (f"Phát hiện dấu hiệu sự cố ({', '.join(matched_incidents)}) — Áp dụng Điều 11 tạm dừng chào bán." if is_inc else "")
                        ),
                        "ai_mode": "GEMINI_LIVE",
                        "engine": f"Google Gemini Live ({self.gemini_model})",
                        "latency_ms": int((time.perf_counter() - t0) * 1000),
                    }
            except Exception as exc:
                logger.warning("Gemini Smart Note analyze failed, using deterministic fallback: %s", exc)

        # Deterministic smart fallback (rich Vietnamese extraction)
        expected_value = 0
        m_ty = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:tỷ|ty)", text_lower)
        m_tr = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:triệu|trieu|tr\b)", text_lower)
        if m_ty:
            expected_value = int(float(m_ty.group(1).replace(",", ".")) * 1_000_000_000)
        elif m_tr:
            expected_value = int(float(m_tr.group(1).replace(",", ".")) * 1_000_000)

        interested: List[str] = []
        rec_products: List[Dict[str, str]] = []
        if any(k in text_lower for k in ["vay", "mua nhà", "thế chấp", "tín chấp", "giải ngân"]):
            interested.append("Vay mua nhà / Tín dụng")
            rec_products.append({"icon": "🏠", "title": "Gói Vay mua nhà VietABank Ưu đãi lãi suất cố định"})
        if any(k in text_lower for k in ["thẻ", "visa", "platinum", "hạn mức", "du lịch", "hoàn tiền"]):
            interested.append("Thẻ tín dụng")
            rec_products.append({"icon": "💳", "title": "Thẻ tín dụng Quốc tế VietABank Visa Platinum"})
        if any(k in text_lower for k in ["tiết kiệm", "đáo hạn", "tái tục", "gửi tiền", "lãi suất", "casa"]):
            interested.append("Tiền gửi & Tiết kiệm")
            rec_products.append({"icon": "💰", "title": "Gói Tái tục Tiết kiệm Ưu đãi Priority"})
        if any(k in text_lower for k in ["bảo hiểm", "banca", "sức khỏe", "nhân thọ"]):
            interested.append("Bảo hiểm Bancassurance")
            rec_products.append({"icon": "🛡️", "title": "Gói Bảo hiểm Bảo vệ Tài chính VietABank"})
        if any(k in text_lower for k in ["đầu tư", "quỹ", "trái phiếu", "wealth"]):
            interested.append("Đầu tư & Quản lý gia sản")
            rec_products.append({"icon": "📈", "title": "Gói Quản lý Tài sản VietABank Priority"})

        if not interested and not incident_detected:
            interested = [p.get("next_best_offer") or "Thẻ tín dụng VietABank"]
            rec_products = [{"icon": "⭐", "title": p.get("next_best_offer") or "Gói sản phẩm VietABank Priority"}]

        if incident_detected:
            customer_need = "Xử lý sự cố & Chăm sóc khôi phục (Điều 11)"
            summary = (
                f"Khách hàng {p['full_name']} (CIF {p['cif']}) phản ánh sự cố liên quan tới "
                f"{', '.join(matched_incidents) if matched_incidents else 'dịch vụ ngân hàng'}. "
                f"Hệ thống tự động khuyến nghị kích hoạt cơ chế Chặn bán hàng theo Điều 11 và ưu tiên giải quyết triệt để trước khi tư vấn sản phẩm."
            )
            actions = [
                "Gọi xin lỗi khách hàng và xác nhận tiếp nhận phiếu tra soát ngay trong 2 giờ",
                "Phối hợp Trung tâm Thẻ / Vận hành xử lý khẩn (miễn phí cấp lại nếu lỗi kỹ thuật theo Điều 8)",
                "Bật cờ Chặn bán hàng (Điều 11) — chỉ nối lại tư vấn sau khi đóng sự cố và qua thời gian hạ nhiệt (Điều 12)",
            ]
            rec_products = [{"icon": "🛡️", "title": "TẠM DỪNG CHÀO BÁN (Ưu tiên CSKH theo Điều 11)"}]
            sentiment = "Tiêu cực"
            incident_reason = (
                f"Phát hiện từ khóa sự cố ({', '.join(matched_incidents) if matched_incidents else 'Sự cố mở'}) — "
                "Đề xuất kích hoạt Chặn bán hàng theo Điều 11 Quy định VAB-CSKH-C360-2026-01."
            )
        else:
            customer_need = ", ".join(interested[:2])
            val_txt = f" với giá trị dự kiến {self._fmt_vnd(expected_value)}" if expected_value > 0 else ""
            summary = (
                f"Khách hàng {p['full_name']} ({p['segment']}) trao đổi nhu cầu về {customer_need.lower()}{val_txt}. "
                f"Tâm lý tích cực, sẵn sàng nhận bảng minh họa chi tiết và lịch hẹn tư vấn trong tuần."
            )
            actions = [
                f"Gửi email bảng minh họa ưu đãi {rec_products[0]['title']} trong 24 giờ",
                "Đặt lịch hẹn tư vấn trực tiếp tại chi nhánh trong 3 ngày tới",
                "Cập nhật tiến độ vào CRM & theo dõi biến động số dư CASA hàng tuần",
            ]
            sentiment = "Tích cực"
            incident_reason = ""

        return {
            "summary": summary,
            "customer_need": customer_need,
            "interested_products": interested,
            "expected_value": expected_value,
            "actions": actions,
            "recommended_products": rec_products,
            "sentiment": sentiment,
            "incident_detected": incident_detected,
            "incident_reason": incident_reason,
            "ai_mode": "LOCAL_RAG_FALLBACK",
            "engine": "VietABank Smart Note AI (Deterministic Fallback)",
            "latency_ms": int((time.perf_counter() - t0) * 1000),
        }
