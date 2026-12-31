"""LLM Egress Privacy Gateway (2-Layer Zero-PII Protection + 2-Way Name Tokenization).

Layer 1 — Structured PII Field Removal & 2-Way Identity Tokenization:
  - Permanently drops hard PII columns (`phone`, `email`, `national_id`, `address`,
    `card_number`, `date_of_birth`, `password_hash`) from outbound payloads.
  - Reversibly tokenizes identity fields (`full_name` / `customer_name` -> `[KH_1]`,
    `rm_name` -> `[RM_1]`) across BOTH structured fields and free-text strings so
    external LLMs (Gemini) never see real customer or RM names paired with balances.

Layer 2 — Free-Text PII Tokenizer / Detokenizer:
  - Replaces Vietnamese phone numbers -> `[PHONE_1]`, emails -> `[EMAIL_1]`,
    12-digit CCCD -> `[ID_1]`, 16-digit card numbers -> `[CARD_1]`.
  - When the LLM replies, `detokenize(text, allow_restore=...)` ALWAYS restores
    `[KH_N]` / `[RM_N]` for readable RM chat, and restores contact/ID tokens ONLY
    when `allow_restore=True` (`can_view_pii == 1`), keeping `***` otherwise.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Tuple

PII_FIELD_KEYS = frozenset(
    {
        "phone",
        "phone_number",
        "mobile",
        "email",
        "national_id",
        "id_card",
        "cccd",
        "cmnd",
        "id_number",
        "passport",
        "address",
        "home_address",
        "card_number",
        "pan",
        "date_of_birth",
        "dob",
        "password_hash",
    }
)

CUSTOMER_NAME_KEYS = frozenset({"full_name", "customer_name"})
RM_NAME_KEYS = frozenset({"rm_name"})

_RE_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_RE_CARD16 = re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b")
_RE_CCCD12 = re.compile(r"(?<!\d)(?:0\d{11})(?!\d)")
_RE_VN_PHONE = re.compile(r"(?<!\d)(?:\+84|84|0)(?:3|5|7|8|9)\d{8}(?!\d)")


_KIND_LABELS = {
    "PHONE": "Số điện thoại", "EMAIL": "Email", "ID": "CCCD", "CARD": "Số thẻ", "KH": "Tên khách hàng", "RM": "Tên RM",
}


class PrivacySession:
    """Request-scoped reversible PII & Identity tokenizer/detokenizer."""

    def __init__(self) -> None:
        self._val_to_tok: Dict[str, str] = {}
        self._tok_to_val: Dict[str, str] = {}
        self._name_tokens: Dict[str, str] = {}  # [KH_1] / [RM_1] -> real name (always restored in UI)
        self._counters: Dict[str, int] = {"PHONE": 0, "EMAIL": 0, "ID": 0, "CARD": 0, "KH": 0, "RM": 0}
        self.redacted_count: int = 0

    def summary(self) -> Dict[str, int]:
        """How many values of each kind were hidden, for the gateway log."""
        out = {_KIND_LABELS[kind]: n for kind, n in self._counters.items() if n}
        removed = self.redacted_count - sum(self._counters.values())
        return {**out, "Trường liên hệ bị bỏ": removed} if removed > 0 else out

    def _register(self, kind: str, raw_val: str, is_name: bool = False) -> str:
        clean_val = raw_val.strip()
        if not clean_val:
            return raw_val
        if clean_val in self._val_to_tok:
            return self._val_to_tok[clean_val]
        self._counters[kind] = self._counters.get(kind, 0) + 1
        tok = f"[{kind}_{self._counters[kind]}]"
        self._val_to_tok[clean_val] = tok
        self._tok_to_val[tok] = clean_val
        if is_name:
            self._name_tokens[tok] = clean_val
        self.redacted_count += 1
        return tok

    def _collect_names(self, obj: Any) -> None:
        """Pass 1: discover all customer_name/full_name and rm_name values in structured tool outputs."""
        if isinstance(obj, dict):
            for k, v in obj.items():
                kl = str(k).lower()
                if kl in CUSTOMER_NAME_KEYS and isinstance(v, str) and len(v.strip()) >= 3 and not v.strip().startswith("["):
                    self._register("KH", v.strip(), is_name=True)
                elif kl in RM_NAME_KEYS and isinstance(v, str) and len(v.strip()) >= 3 and not v.strip().startswith("["):
                    val = v.strip()
                    if val.lower() not in ("chưa phân công", "all"):
                        self._register("RM", val, is_name=True)
                else:
                    self._collect_names(v)
        elif isinstance(obj, list):
            for item in obj:
                self._collect_names(item)

    def scrub_text(self, text: str) -> str:
        if not text:
            return text
        out = str(text)
        # Replace known customer/RM names longest-first inside free-text strings
        if self._name_tokens:
            for real_name, tok in sorted(
                ((v, k) for k, v in self._name_tokens.items()),
                key=lambda pair: -len(pair[0]),
            ):
                if real_name in out:
                    out = out.replace(real_name, tok)
        out = _RE_EMAIL.sub(lambda m: self._register("EMAIL", m.group(0)), out)
        out = _RE_CARD16.sub(lambda m: self._register("CARD", m.group(0)), out)
        out = _RE_CCCD12.sub(lambda m: self._register("ID", m.group(0)), out)
        out = _RE_VN_PHONE.sub(lambda m: self._register("PHONE", m.group(0)), out)
        return out

    def _scrub_walk(self, obj: Any) -> Any:
        if isinstance(obj, dict):
            cleaned: Dict[str, Any] = {}
            for k, v in obj.items():
                kl = str(k).lower()
                if kl in PII_FIELD_KEYS:
                    if isinstance(v, str) and v.strip() and "*" not in v:
                        self.redacted_count += 1
                    continue
                if kl in CUSTOMER_NAME_KEYS and isinstance(v, str) and v.strip() in self._val_to_tok:
                    cleaned[k] = self._val_to_tok[v.strip()]
                    continue
                if kl in RM_NAME_KEYS and isinstance(v, str) and v.strip() in self._val_to_tok:
                    cleaned[k] = self._val_to_tok[v.strip()]
                    continue
                cleaned[k] = self._scrub_walk(v)
            return cleaned
        if isinstance(obj, list):
            return [self._scrub_walk(item) for item in obj]
        if isinstance(obj, str):
            return self.scrub_text(obj)
        return obj

    def scrub_payload(self, obj: Any) -> Any:
        """2-pass scrub: collect identity names -> drop PII fields & tokenize names + free-text PII."""
        self._collect_names(obj)
        return self._scrub_walk(obj)

    def detokenize(self, text: str, allow_restore: bool = True) -> str:
        if not text or not self._tok_to_val:
            return text
        out = str(text)
        # Always restore [KH_N] and [RM_N] so RM/staff see readable names in chat
        for tok, real_name in self._name_tokens.items():
            if tok in out:
                out = out.replace(tok, real_name)
        # Restore contact/ID PII only when caller has can_view_pii=1
        for tok, val in self._tok_to_val.items():
            if tok in self._name_tokens:
                continue
            if tok in out:
                if allow_restore:
                    out = out.replace(tok, val)
                else:
                    out = out.replace(tok, "*** (đã che PII)")
        return out

    def detokenize_values(self, obj: Any, allow_restore: bool = True) -> Any:
        """Detokenize every string inside nested tool-call arguments."""
        if isinstance(obj, dict):
            return {k: self.detokenize_values(v, allow_restore) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self.detokenize_values(v, allow_restore) for v in obj]
        return self.detokenize(obj, allow_restore) if isinstance(obj, str) else obj


def scrub_for_llm(payload: Any) -> Tuple[Any, PrivacySession]:
    """Convenience helper returning (scrubbed_payload, session) for one LLM call."""
    sess = PrivacySession()
    return sess.scrub_payload(payload), sess
