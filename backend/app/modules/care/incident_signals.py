"""Finds signs of a card, money or complaint incident in a free-text note.

Pure function: no AI, no database. Words match with or without Vietnamese accents, but a word typed
with the wrong accents does not match, so "thật sự có nhu cầu" is not read as "sự cố".
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, NamedTuple, Optional, Sequence, Set, Tuple

INCIDENT = "INCIDENT"
VERIFY = "VERIFY"

# In a phrase "*" stands for up to three words and "#" for a word starting with a digit.
_SIGNALS: Dict[Tuple[str, str], Sequence[str]] = {
    (INCIDENT, "card"): (
        "nuốt * thẻ", "bị * nuốt", "atm nuốt", "máy nuốt", "thẻ bị giữ", "bị giữ * thẻ", "atm giữ * thẻ", "máy giữ * thẻ",
        "thẻ bị kẹt", "kẹt thẻ",
    ),
    (INCIDENT, "money"): (
        "mất tiền", "bị mất #", "trừ tiền", "bị trừ * tiền", "bị trừ #", "trừ mất #", "trừ oan", "trừ sai",
        "không ra tiền", "không nhả tiền", "không rút được", "không nhận được tiền", "chưa nhận được tiền",
    ),
    (INCIDENT, "complaint"): (
        "khiếu nại", "lừa đảo", "gian lận", "giao dịch lạ", "bị hack", "lộ thông tin",
    ),
    (VERIFY, "card"): ("khóa thẻ", "mất thẻ", "lỗi thẻ", "thẻ bị lỗi", "thẻ lỗi"),
    (VERIFY, "money"): (
        "lỗi giao dịch", "giao dịch lỗi", "giao dịch bị lỗi", "chuyển khoản lỗi", "lỗi chuyển khoản", "chuyển nhầm",
    ),
    (VERIFY, "complaint"): (
        "sự cố", "tra soát", "bức xúc", "phản ánh", "phàn nàn", "không hài lòng", "chưa hài lòng",
    ),
}
_RESOLVED: Dict[str, Sequence[str]] = {
    "card": (
        "đã nhận lại * thẻ", "đã nhận được thẻ", "đã nhận thẻ", "đã được cấp * thẻ", "đã cấp * thẻ", "đã được trả * thẻ",
        "đã trả * thẻ", "đã lấy lại * thẻ", "đã có thẻ mới",
    ),
    "money": (
        "đã hoàn * tiền", "đã được hoàn", "đã hoàn #", "đã nhận lại * tiền", "đã nhận lại #", "đã được trả * tiền",
    ),
    "all": (
        "đã xử lý xong", "đã được xử lý xong", "đã giải quyết xong", "đã được giải quyết", "đã khắc phục",
        "đã được khắc phục", "đã xong", "đã đóng phiếu", "đã hoàn tất", "đã xử lý ổn",
    ),
}
_NEGATIONS = {"không", "ko", "k", "kh", "hông", "chưa", "chẳng", "chả", "hết"}
# Words allowed between a negation (or "đã xử lý xong") and the incident it applies to.
_FILLERS = {
    "bị", "có", "còn", "hề", "từng", "phải", "là", "phát", "sinh", "gặp", "xảy", "ra", "thêm", "bất", "kỳ", "bao", "giờ",
    "ghi", "nhận", "thấy", "vụ", "việc", "trường", "hợp", "tình", "trạng", "vấn", "đề", "một", "cái", "gì", "nào", "hay",
    "hoặc", "cũng", "lần", "atm", "máy", "thẻ", "phiếu", "sau", "khi", "từ", "về", "cho", "cũ", "do", "các", "những",
}
# Dropped after "thẻ", so "thẻ tín dụng của khách bị lỗi" reads like "thẻ bị lỗi".
_CARD_WORDS = {"atm", "tín", "dụng", "ghi", "nợ", "visa", "debit", "credit", "của", "khách", "hàng", "anh", "chị", "này"}
_LISTED_NOUNS = {"khiếu nại", "sự cố", "tra soát", "phản ánh", "gian lận", "lừa đảo", "phàn nàn"}
_PARTIAL = {"chưa", "không", "phần", "nửa", "thiếu"}  # "đã nhận lại thẻ chưa?", "đã hoàn một phần tiền"
_CLAUSE_BREAKS = {"nhưng", "tuy", "song", "mà"}
_GAP_STOPS = _CLAUSE_BREAKS | {"sau", "khi"}  # "*" does not reach across these
# Spelled without accents these read as something else: "nhà mặt tiền", "thật sự có", the name "Phan Anh".
_UNACCENTED_NOT_AFTER = {"mất tiền": {"nha", "nhà"}, "sự cố": {"that", "thật", "thuc", "thực", "nhan"}}
_UNACCENTED_NEEDS_AFTER = {"phản ánh": {"ve", "về", "rang", "rằng", "la", "là", "viec", "việc", "phi", "phí", "bi", "bị"}}

_TOKEN_RE = re.compile(r"\w+|[^\w\s]|\n")


class _Word(NamedTuple):
    text: str
    plain: str
    letters: Tuple[str, ...]


class _Hit(NamedTuple):
    start: int
    end: int
    phrase: str
    kind: str
    level: str


def _word(text: str) -> _Word:
    parts = unicodedata.normalize("NFD", text.lower().replace("đ", "d\u0335"))
    plain = "".join(c for c in parts if not unicodedata.combining(c))
    return _Word(text.lower(), plain, tuple(sorted(parts)))  # sorted: "khoá" and "khóa" are the same word


def _same(typed: _Word, wanted: _Word) -> bool:
    return typed.letters == wanted.letters or typed.text == wanted.plain


_VOCAB: Dict[str, _Word] = {}


def _wanted(text: str) -> _Word:
    if text not in _VOCAB:
        _VOCAB[text] = _word(text)
    return _VOCAB[text]


def _in(typed: _Word, words: Set[str]) -> bool:
    return any(_same(typed, _wanted(w)) for w in words)


def _is_word(token: _Word) -> bool:
    return token.text[0].isalnum()


def _match(tokens: List[_Word], at: int, phrase: Sequence[str]) -> Optional[int]:
    """End position when the phrase starts at this token."""
    if not phrase:
        return at
    if phrase[0] == "*":
        for skip in range(4):
            if any(not _is_word(t) or _in(t, _GAP_STOPS) for t in tokens[at:at + skip]):
                return None
            end = _match(tokens, at + skip, phrase[1:])
            if end is not None:
                return end
        return None
    if at >= len(tokens):
        return None
    fits = tokens[at].text[0].isdigit() if phrase[0] == "#" else _same(tokens[at], _wanted(phrase[0]))
    return _match(tokens, at + 1, phrase[1:]) if fits else None


def _find(tokens: List[_Word], phrases: Sequence[str], kind: str, level: str) -> List[_Hit]:
    hits = []
    for phrase in phrases:
        words = phrase.split()
        for i in range(len(tokens)):
            end = _match(tokens, i, words)
            if end is not None:
                hits.append(_Hit(i, end, phrase, kind, level))
    return hits


def _tokens(text: str) -> List[_Word]:
    tokens: List[_Word] = []
    after_card = False
    for token in (_word(t) for t in _TOKEN_RE.findall(unicodedata.normalize("NFC", text))):
        if after_card and _in(token, _CARD_WORDS):
            continue
        after_card = _same(token, _wanted("thẻ"))
        tokens.append(token)
    return tokens


def _misread(tokens: List[_Word], hit: _Hit) -> bool:
    typed = tokens[hit.start:hit.end]
    if any(t.text != t.plain for t in typed):
        return False
    before = tokens[hit.start - 1].text if hit.start else ""
    after = tokens[hit.end].text if hit.end < len(tokens) else ""
    if before in _UNACCENTED_NOT_AFTER.get(hit.phrase, ()):
        return True
    needed = _UNACCENTED_NEEDS_AFTER.get(hit.phrase)
    return bool(needed) and after not in needed


def _governed(tokens: List[_Word], hit: _Hit, sources: Set[int], hits: List[_Hit]) -> bool:
    """True when a negation (or a "resolved" phrase) ends right before the hit, with only filler words between."""
    i = hit.start - 1
    while i >= 0:
        if i in sources:
            return True
        token = tokens[i]
        previous = next((h for h in hits if h.end == i + 1 and h.start < hit.start), None)
        if token.text == "," and hit.phrase in _LISTED_NOUNS:
            i -= 1
        elif _in(token, {"và"}) and not _in(tokens[i + 1], {"bị"}):
            i -= 1
        elif _in(token, _FILLERS):
            i -= 1
        elif previous:
            i = previous.start - 1
        else:
            return False
    return False


def detect(text: str) -> Dict[str, Any]:
    """{"level": "INCIDENT" | "VERIFY" | None, "matched": [phrases found]} for a note."""
    tokens = _tokens(str(text or ""))
    hits: List[_Hit] = []
    for (level, kind), phrases in _SIGNALS.items():
        hits += [h for h in _find(tokens, phrases, kind, level) if not _misread(tokens, h)]
    if not hits:
        return {"level": None, "matched": []}

    inside = {i for h in hits for i in range(h.start, h.end)}
    negations = {i for i, t in enumerate(tokens) if i not in inside and _in(t, _NEGATIONS)}
    resolved = [
        r for kind, phrases in _RESOLVED.items() for r in _find(tokens, phrases, kind, "")
        if not _asked_or_denied(tokens, r)
    ]

    live = []
    for hit in hits:
        if _governed(tokens, hit, negations, hits):
            continue
        covering = [r for r in resolved if r.kind in ("all", hit.kind) or hit.kind == "complaint" and hit.level == VERIFY]
        if any(r.start >= hit.end for r in covering):
            continue
        if _governed(tokens, hit, {r.end - 1 for r in covering}, hits):
            continue
        live.append(hit)
    if not live:
        return {"level": None, "matched": []}
    matched, end = [], 0
    for hit in sorted(live, key=lambda h: (h.start, -h.end)):
        name = " ".join(w for w in hit.phrase.split() if w not in "*#")
        if hit.start >= end and name not in matched:
            matched.append(name)
        end = max(end, hit.end)
    return {"level": INCIDENT if any(h.level == INCIDENT for h in live) else VERIFY, "matched": matched}


def _asked_or_denied(tokens: List[_Word], hit: _Hit) -> bool:
    """A question, a denial or a partial refund does not count as resolved."""
    if any(_in(token, _PARTIAL) for token in tokens[hit.start:hit.end]):
        return True
    for token in tokens[hit.end:hit.end + 3]:
        if not _is_word(token) or _in(token, _CLAUSE_BREAKS):
            break
        if _in(token, _PARTIAL):
            return True
    return hit.start > 0 and _in(tokens[hit.start - 1], {"chưa", "không"})
