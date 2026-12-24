"""Contextual Query Understanding & Rewriting for multi-turn RAG conversations."""

from __future__ import annotations

import calendar
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

DOC_CODE_RE = re.compile(
    r"\b([A-Z]{2,8}-\d{1,5}/\d{4}|\d{1,5}/\d{4}/[A-ZĐÂĂÊÔƠƯ0-9\-]{2,15})\b",
    re.IGNORECASE,
)
ISO_DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
VN_DATE_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(20\d{2})\b")
MONTH_YEAR_RE = re.compile(r"(?:tháng|t)\s*(\d{1,2})\s*[/\-\s](?:năm\s*)?(20\d{2})", re.IGNORECASE)

HISTORICAL_HINTS = (
    "phiên bản cũ",
    "bản cũ",
    "lịch sử",
    "trước đây",
    "đã hết hiệu lực",
    "hết hiệu lực",
    "đã thay thế",
    "bị thay thế",
    "trước khi sửa đổi",
)

FOLLOWUP_HINTS = (
    "sản phẩm đó",
    "văn bản đó",
    "quy định đó",
    "quy trình đó",
    "tài liệu đó",
    "gói đó",
    "nó ",
    "của nó",
    "trên thì sao",
    "ở trên",
    "vừa rồi",
    "thế còn",
    "còn phí",
    "phí bao nhiêu",
    "điều kiện thế nào",
    "thời hạn bao lâu",
    "ai phê duyệt",
)


@dataclass
class RewrittenQuery:
    original_query: str
    standalone_query: str
    detected_doc_codes: List[str] = field(default_factory=list)
    include_historical: bool = False
    effective_at: Optional[str] = None
    used_llm: bool = False


def _extract_effective_date(query: str) -> Optional[str]:
    m_iso = ISO_DATE_RE.search(query)
    if m_iso:
        return m_iso.group(1)
    m_vn = VN_DATE_RE.search(query)
    if m_vn:
        d, mo, y = int(m_vn.group(1)), int(m_vn.group(2)), int(m_vn.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}"
    m_my = MONTH_YEAR_RE.search(query)
    if m_my:
        mo, y = int(m_my.group(1)), int(m_my.group(2))
        if 1 <= mo <= 12:
            last_day = calendar.monthrange(y, mo)[1]
            return f"{y:04d}-{mo:02d}-{last_day:02d}"
    return None


def _needs_history_rewrite(query: str, history: List[Dict[str, str]]) -> bool:
    if not history:
        return False
    ql = (query or "").strip().lower()
    if any(h in ql for h in FOLLOWUP_HINTS):
        return True
    # Very short follow-up questions without explicit doc_code usually rely on prior turn
    if len(ql.split()) <= 6 and not DOC_CODE_RE.search(query):
        return True
    return False


class QueryRewriter:
    """Rewrites follow-up queries into standalone KBM queries and extracts temporal/doc_code hints."""

    def __init__(self, ai_svc: Optional[Any] = None) -> None:
        self.ai_svc = ai_svc

    def rewrite(
        self,
        query: str,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> RewrittenQuery:
        raw_q = " ".join((query or "").strip().split())
        hist_clean: List[Dict[str, str]] = []
        for h in (history or [])[-4:]:
            role = str(h.get("role") if isinstance(h, dict) else getattr(h, "role", "user"))
            content = str(h.get("content") if isinstance(h, dict) else getattr(h, "content", "")).strip()
            if content:
                hist_clean.append({"role": role, "content": content[:350]})

        ql = raw_q.lower()
        doc_codes = [m.upper() for m in DOC_CODE_RE.findall(raw_q)]
        eff_at = _extract_effective_date(raw_q)
        include_hist = any(h in ql for h in HISTORICAL_HINTS) or (eff_at is not None)

        standalone = raw_q
        used_llm = False

        if _needs_history_rewrite(raw_q, hist_clean):
            last_user_turns = [h["content"] for h in hist_clean if h["role"] == "user"]
            if self.ai_svc and getattr(self.ai_svc, "ai_mode", "") == "GEMINI_LIVE" and getattr(self.ai_svc, "gemini_api_key", ""):
                try:
                    hist_txt = "\n".join(
                        f"{'Người dùng' if h['role'] == 'user' else 'Trợ lý'}: {h['content']}"
                        for h in hist_clean
                    )
                    sys_p = (
                        "Bạn là bộ viết lại câu truy vấn tìm kiếm tài liệu ngân hàng. "
                        "Dựa vào lịch sử hội thoại, hãy viết lại câu hỏi hiện tại thành ĐÚNG 1 câu hỏi độc lập, ngắn gọn, đầy đủ đối tượng nghiệp vụ bằng tiếng Việt. "
                        "KHÔNG trả lời câu hỏi, KHÔNG giải thích, CHỈ in ra câu hỏi đã viết lại."
                    )
                    usr_p = f"Lịch sử:\n{hist_txt}\n\nCâu hỏi hiện tại: {raw_q}"
                    rewritten = self.ai_svc.call_gemini(
                        sys_p,
                        usr_p,
                        temperature=0.0,
                        max_tokens=120,
                        allow_pii_restore=False,
                    )
                    cleaned = " ".join((rewritten or "").strip().splitlines()).strip(' "\'')
                    if 4 <= len(cleaned) <= 260:
                        standalone = cleaned
                        used_llm = True
                except Exception as exc:
                    logger.warning("LLM query rewrite failed, using deterministic anchor: %s", exc)

            if not used_llm and last_user_turns:
                anchor = last_user_turns[-1].rstrip("?.! ")
                if anchor.lower() not in raw_q.lower():
                    standalone = f"{anchor} — {raw_q}"[:280]

        # Re-extract doc codes if rewrite recovered a referenced code
        for m in DOC_CODE_RE.findall(standalone):
            up = m.upper()
            if up not in doc_codes:
                doc_codes.append(up)

        return RewrittenQuery(
            original_query=raw_q,
            standalone_query=standalone,
            detected_doc_codes=doc_codes,
            include_historical=include_hist,
            effective_at=eff_at,
            used_llm=used_llm,
        )
