"""Hides contact data in free text from users who may not see it (Điều 13): 0912***678, 0010****5678, ***@domain."""

from __future__ import annotations

import re
from typing import Any, Dict

_GAP = r"[ .\-()]{0,3}"  # how people group digits: 0912 345 678, (024) 3826-1234
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
_CARD = re.compile(r"(?<!\d)(?:\d{4}[ -]?){3}\d{4}(?!\d)")
_CCCD = re.compile(rf"(?<!\d)0(?:{_GAP}\d){{11}}(?!\d)")
_CMND = re.compile(r"((?:CMND|CMT|chứng minh)\D{0,20}?)(\d(?:[ .]?\d){8})(?!\d)", re.I)  # 9 digits alone may be an amount
_PHONE = re.compile(
    rf"(?<!\d)\(?(?:\+84{_GAP}0?|0{_GAP})(?:[35789](?:{_GAP}\d){{8}}|2(?:{_GAP}\d){{9}})(?!\d)"
    r"|(?<!\d)84[35789]\d{8}(?!\d)"  # without "+" only when written together: 84.912.345.678 is an amount
)
_DATE = re.compile(r"\d{1,2}[ .-]+\d{1,2}[ .-]+(?:19|20)\d\d(?!\d)")  # "05-12-2026 08:30" also has ten digits
_CODE_KEY = re.compile(r"(^|_)(id|cif|code)$")


def _digits(text: str) -> str:
    return re.sub(r"\D", "", text)


def _hide_phone(match: re.Match) -> str:
    found = match.group(0)
    if _DATE.match(found):
        return found
    number = _digits(found)
    if number.startswith("84"):
        number = "0" + number[2:].lstrip("0")
    opening = "(" if found.startswith("(") and ")" not in found else ""  # "(0987654321)" keeps its brackets
    return f"{opening}{number[:4]}***{number[-3:]}"


def _hide_cccd(match: re.Match) -> str:
    found, number = match.group(0), _digits(match.group(0))
    return found if _DATE.match(found) else f"{number[:4]}****{number[-4:]}"


def mask_text(text: str) -> str:
    text = _EMAIL.sub(r"***@\1", text)
    text = _CARD.sub(lambda m: f"{m.group(0)[:4]}****{m.group(0)[-4:]}", text)
    text = _CCCD.sub(_hide_cccd, text)
    text = _CMND.sub(lambda m: f"{m.group(1)}****{_digits(m.group(2))[-3:]}", text)
    return _PHONE.sub(_hide_phone, text)


def can_view_pii(grant: Dict[str, Any]) -> bool:
    return int(grant.get("can_view_pii") or 0) == 1


def for_viewer(value: Any, grant: Dict[str, Any]) -> Any:
    """The same data for a user with PII access; for anyone else every text in it is masked, except IDs and codes."""
    return value if can_view_pii(grant) else _mask(value)


def _mask(value: Any) -> Any:
    if isinstance(value, str):
        return mask_text(value)
    if isinstance(value, list):
        return [_mask(item) for item in value]
    if isinstance(value, dict):
        return {key: item if _CODE_KEY.search(str(key)) else _mask(item) for key, item in value.items()}
    return value
