"""Post-generation Citation Validator to prevent hallucinated document codes & references."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List

# Matches document codes inside square-bracket citations like [KCNTT-1/2026 (v1) · tr.2] or [999/2026/QĐ-FAKE · tr.1]
BRACKET_CITATION_RE = re.compile(r"\[([^\[\]]{3,160})\]")
DOC_CODE_IN_CITE_RE = re.compile(
    r"\b([A-Z]{2,8}-\d{1,5}/\d{4}|\d{1,5}/\d{4}/[A-ZĐÂĂÊÔƠƯ0-9\-]{2,15})\b",
    re.IGNORECASE,
)


@dataclass
class CitationValidationResult:
    valid: bool
    verified_doc_codes: List[str] = field(default_factory=list)
    ungrounded_doc_codes: List[str] = field(default_factory=list)
    sanitized_answer: str = ""


def validate_citations(
    answer: str,
    retrieved_citations: List[Dict[str, Any]],
) -> CitationValidationResult:
    """Verify every document code cited in the LLM answer belongs to `retrieved_citations`."""
    text = str(answer or "")
    allowed_codes = {
        str(c.get("doc_code") or "").strip().upper()
        for c in (retrieved_citations or [])
        if str(c.get("doc_code") or "").strip()
    }

    verified: List[str] = []
    ungrounded: List[str] = []

    def _check_bracket(m: re.Match[str]) -> str:
        inner = m.group(1)
        codes = [c.upper() for c in DOC_CODE_IN_CITE_RE.findall(inner)]
        if not codes:
            return m.group(0)
        bad_here = [c for c in codes if c not in allowed_codes]
        good_here = [c for c in codes if c in allowed_codes]
        for c in good_here:
            if c not in verified:
                verified.append(c)
        if bad_here:
            for c in bad_here:
                if c not in ungrounded:
                    ungrounded.append(c)
            # Remove ungrounded bracketed citation so users never see fabricated doc codes
            return ""
        return m.group(0)

    sanitized = BRACKET_CITATION_RE.sub(_check_bracket, text)
    # Clean up double spaces left by stripped fake brackets
    sanitized = re.sub(r"[ \t]{2,}", " ", sanitized).strip()

    return CitationValidationResult(
        valid=(len(ungrounded) == 0),
        verified_doc_codes=verified,
        ungrounded_doc_codes=ungrounded,
        sanitized_answer=sanitized,
    )
