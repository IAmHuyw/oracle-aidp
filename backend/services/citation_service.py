"""Turn the source tags in an AI answer into citations the reader can check.

The LLM only says *which* passage it used, by writing its tag: "... trong 30 ngày [S812]".
This module finds *where* in that passage the statement comes from. The quote is cut from the
source by code, never written by the LLM, so it always exists word for word in the document.
A statement tagged with the wrong passage is moved to the retrieved passage that supports it.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from typing import Any, Dict, List, Optional, Set, Tuple

BRACKET_RE = re.compile(r"\[([^\[\]\n]{1,240})\](?!\()")
_TAGS_RE = re.compile(r"\s*S\d+(?:[\s,;]+S\d+)*\s*")
_OTHER_BRACKETS_RE = re.compile(r"[(【]\s*(S\d+(?:[\s,;]+S\d+)*)\s*[)】]|\[(\[[^\[\]\n]+\])\]")
_CUT_OFF_TAG_RE = re.compile(r"\[S?\d*$")
_CODE_RE = re.compile(r"`[^`]*`")
_BOLD_WITH_MARK_RE = re.compile(r"\*\*([^*\n]*\[\d{1,2}\][^*\n]*)\*\*")
_MARK_RE = re.compile(r"\[\d{1,2}\]")
_PAGES_RE = re.compile(r"tr\w*\.?\s*(\d+(?:\s*,\s*\d+)*)", re.IGNORECASE)
_DATE_RE = re.compile(r"\b(?:(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})|(\d{4})-(\d{2})-(\d{2}))\b")
_QUANTITY_RE = re.compile(
    r"(\d+(?:[.,]\d+)*)\s*(%|(?:nghìn|ngàn|triệu|tỷ|tỉ|đồng|vnđ|vnd|usd|ngày|tháng|năm|giờ|phút|tuần|quý|lần|tuổi)\b)?", re.IGNORECASE
)
_SCALES = {"nghìn": 1e3, "ngàn": 1e3, "triệu": 1e6, "tỷ": 1e9, "tỉ": 1e9}
_MONEY = {*_SCALES, "đồng", "vnđ", "vnd"}
# Numbers that order or count things in the answer itself: "Bước 2:", "gồm 3 loại"
_COUNTING_RE = re.compile(
    r"\b(?:bước|ý|phần|mục)\s+\d+|\b\d{1,2}\s+(?:loại|bước|điều kiện|trường hợp|yêu cầu|nội dung|tiêu chí|hình thức|nguyên tắc|điểm|mục|nhóm chính)\b",
    re.IGNORECASE,
)
_NEGATION_RE = re.compile(r"\b(?:không|chưa|chẳng|cấm)\s+(?:(?:được|phải|cần|thể|phép|có)\s+)*([^\W\d_]+)", re.IGNORECASE)
# "không quá 30 ngày", "không kỳ hạn": part of a limit or a name, not a denial
_NOT_DENIAL = set("quá vượt ít nhiều kỳ chỉ giới dưới trên thấp cao tài".split())
_WORD_RE = re.compile(r"[^\W\d_]+")
# NHBL-1003/2026 or 39/2016/TT-NHNN, but not a date or "300/giao dịch"
_DOC_CODE_RE = re.compile(r"\b[A-ZĐ]{2,}[\w-]*/\d{4}[\w/-]*|\b\d+/\d{4}/[A-ZĐ][\w-]*")
_ITEM_START_RE = re.compile(r"\s*(?:[-+*•–]|\d{1,2}(?:\.\d{1,2})*[.)]|[a-zđ]\)|Điều\s+\d)", re.IGNORECASE)
_LIST_MARK_RE = re.compile(r"^\s*(?:[-*•>#]+\s*|\d{1,2}[.)]\s+)+")
_STOPWORDS = set(
    "và của là có được các cho với trong khi thì tại về theo từ đến này đó một những để do bởi hoặc nếu phải sẽ đã đang "
    "không trên dưới bị ra vào như cũng mà việc".split()
)

# The search service appends neighbouring passages after this line; a quote never runs across it
NEIGHBOUR_MARK = "[Ngữ cảnh đoạn liền kề]"
# Words around a document name that say nothing about its content: "Văn bản áp dụng: ... có hiệu lực từ ngày ..."
_DOCUMENT_WORDS = set("van ban ap dung can cu nguon tai lieu theo ma so co hieu luc tu ngay cua va".split())
MAX_QUOTE_UNITS = 3
MAX_QUOTE_CHARS = 700
# Share of the statement's wording found in the quote for it to count as verified. Measured on real agent
# answers: statements reached 0.43 or more in their own document, and 0.40 at most in any other one.
MIN_SUPPORT = 0.4
MIN_LOCATED = 0.15  # below this no sentence of the passage can honestly be shown as the source
AUTO_ATTACH = 0.6  # needed to cite a statement the LLM left untagged


def source_tag(hit: Dict[str, Any]) -> str:
    """The short tag the LLM copies to cite a passage; unique across searches in one answer."""
    return f"S{hit.get('chunk_id')}"


def _quantities(text: str) -> Set[Tuple[str, str]]:
    """Figures as (value, unit) written one way: "1 triệu" = "1.000.000 đồng", "7,50%" = "7.5%", 05/06/2026 = 2026-06-05."""
    found = set()

    def date(m: re.Match[str]) -> str:
        day, month, year = (m[1], m[2], m[3]) if m[3] else (m[6], m[5], m[4])
        found.add((f"{year}-{int(month):02d}-{int(day):02d}", "date"))
        return " "

    for m in _QUANTITY_RE.finditer(_DATE_RE.sub(date, text)):
        parts = re.sub(r"[.,](?=\d{3}(?:\D|$))", "", m[1]).replace(",", ".").split(".")
        unit = (m[2] or "").lower()
        value = float(".".join(parts[:2])) * _SCALES.get(unit, 1)
        found.add((f"{value:.12g}", "đồng" if unit in _MONEY else unit))
    return found


def _missing_figures(claim: str, source: str) -> Set[Tuple[str, str]]:
    """Figures of the claim that the source does not state, or states with another unit."""
    stated = _quantities(source)
    values = {value for value, unit in stated if not unit}
    # A table may give the scale once, in its header: "Hạn mức (triệu đồng) | 300"
    scales = [factor for word, factor in _SCALES.items() if word in source.lower()]
    missing = set()
    for value, unit in _quantities(claim):
        if (value, unit) in stated or value in values or (not unit and any(value == v for v, _ in stated)):
            continue
        if unit == "đồng" and any(f"{float(value) / factor:.12g}" in values for factor in scales):
            continue
        missing.add((value, unit))
    return missing


def _features(text: str) -> List[str]:
    words = _WORD_RE.findall(text.lower())
    pairs = [f"{a} {b}" for a, b in zip(words, words[1:])]
    return [w for w in words if w not in _STOPWORDS] + pairs + [f"#{value}" for value, _ in _quantities(text)]


def _units(text: str) -> List[Tuple[int, int]]:
    """Sentences, list items and table rows of a passage; a line wrapped mid-sentence is not split."""
    lengths = sorted(len(line) for line in text.split("\n") if line.strip())
    full_line = max(45, 0.75 * lengths[int(len(lengths) * 0.9)]) if len(lengths) > 3 else math.inf
    cuts, line_start = [0], 0
    for m in re.finditer(r"\n+|(?<=[.;!?])[ \t]+", text):
        if m.group().startswith("\n"):
            line = text[line_start : m.start()]
            open_ended = line[-1:] not in ".;:!?" and " | " not in line  # a table row is complete
            goes_on = text[m.end() : m.end() + 1].islower() or m.start() - line_start >= full_line
            line_start = m.end()
            if len(m.group()) == 1 and open_ended and goes_on and not _ITEM_START_RE.match(text, m.end()):
                continue
        cuts.append(m.end())
    cuts.append(len(text))
    return [(a, b) for a, b in zip(cuts, cuts[1:]) if text[a:b].strip()]


def _best_quote(claim: str, passage: str) -> Tuple[float, List[Tuple[int, int]]]:
    """Where the passage says the claim: (share of the claim covered 0..1, spans to quote).

    The first span is the shortest run of sentences covering most of the claim. A figure of the claim
    missing from it, typically in another cell of the same table row, adds the nearest span holding it.
    """
    units = _units(passage)
    wanted = set(_features(claim))
    if not units or not wanted:
        return 0.0, []
    found = [wanted & set(_features(passage[a:b])) for a, b in units]
    frequency = Counter(f for unit in found for f in unit)
    # Wording that is rare in the passage locates the statement; figures matter most
    weight = {f: (3.0 if f[0] == "#" else 1.0) * (0.3 + math.log(1 + len(units) / (1 + frequency[f]))) for f in wanted}
    total = sum(weight.values())
    marks = [NEIGHBOUR_MARK in passage[a:b] for a, b in units]
    # Cells holding a figure. A bare number is in many places, so another word of the claim must stand next to it
    holders = {f: [k for k, unit in enumerate(found) if f in unit and not marks[k] and any(o[0] != "#" for o in unit)] for f in wanted if f[0] == "#"}

    best: Tuple[float, float, List[Tuple[int, int]]] = (0.0, 0.0, [])
    for i in range(len(units)):
        window: Set[str] = set()
        for j in range(i, min(len(units), i + MAX_QUOTE_UNITS)):
            if marks[j] or (j > i and units[j][1] - units[i][0] > MAX_QUOTE_CHARS):
                break
            window |= found[j]
            covered, spans, distance = set(window), [(i, j)], 0
            for figure in sorted(holders.keys() - window):
                if figure in covered or not holders[figure] or len(spans) == MAX_QUOTE_UNITS:
                    continue
                k = min(holders[figure], key=lambda k: abs(k - j))
                spans.append((k, k))
                covered |= found[k]
                distance += abs(k - j)
            coverage = sum(weight[f] for f in covered) / total
            # Prefer short quotes, and figures from the same table row over the same figure further away
            score = coverage - 0.06 * (j - i) - 0.015 * distance
            if sum(weight[f] for f in window) / total >= MIN_LOCATED and score > best[0]:
                best = (score, coverage, sorted(spans))
    _, coverage, spans = best
    return coverage, [(units[i][0], units[j][1]) for i, j in spans]


def _resolve(inner: str, hits: List[Dict[str, Any]], bare_numbers: bool) -> Optional[List[Dict[str, Any]]]:
    """Passages a bracket refers to; None when the bracket is not a citation at all."""
    if _TAGS_RE.fullmatch(inner):
        tags = re.findall(r"\d+", inner)
        return [h for h in hits if str(h.get("chunk_id")) in tags]
    if inner.strip().isdigit():
        n = int(inner)
        return [hits[n - 1]] if bare_numbers and 1 <= n <= len(hits) else None
    # The LLM sometimes writes the document code and page instead of the tag
    named = [h for h in hits if h.get("doc_code") and str(h["doc_code"]).lower() in inner.lower()]
    pages = {int(n) for group in _PAGES_RE.findall(inner) for n in group.split(",")}
    return [h for h in named if int(h.get("page") or 1) in pages] or named or None


def _claim(text: str) -> str:
    text = _DOC_CODE_RE.sub(" ", BRACKET_RE.sub(" ", text))
    return _LIST_MARK_RE.sub("", re.sub(r"[*_`|]+", " ", text)).strip(" .:;,")


def _dates(hit: Dict[str, Any]) -> str:
    return f"{hit.get('effective_from')} {hit.get('effective_to')}"


def _plain_words(text: str) -> List[str]:
    """Words without accents: document titles made from file names have none."""
    plain = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return _WORD_RE.findall("".join(ch for ch in plain if not unicodedata.combining(ch)))


def _title_words(hit: Dict[str, Any]) -> Set[str]:
    return set(_plain_words(f"{hit.get('doc_title')} {hit.get('title')}"))


def _names_document(claim: str, hit: Dict[str, Any]) -> bool:
    """Whether the statement only introduces the document: "Theo quy trình phê duyệt trước thẻ tín dụng..."."""
    said = set(_plain_words(claim)) - _DOCUMENT_WORDS
    return not _missing_figures(claim, _dates(hit)) and len(said) >= 4 and len(said & _title_words(hit)) >= 0.7 * len(said)


def _without_title(claim: str, hit: Dict[str, Any]) -> str:
    """The claim without a long mention of the document's name, which the passage itself does not repeat."""
    title = _title_words(hit)
    words = claim.split()
    in_title = [bool(set(_plain_words(w)) & title) for w in words]
    start = 0
    for k in range(len(words) + 1):
        if k < len(words) and in_title[k]:
            continue
        if k - start >= 6:
            return " ".join(words[:start] + words[k:])
        start = k + 1
    return claim


def _denies(text: str, other: str) -> bool:
    """Whether `text` denies something that `other`, which denies nothing, states."""
    denied = {w.lower() for w in _NEGATION_RE.findall(text)} - _NOT_DENIAL
    if not denied or {w.lower() for w in _NEGATION_RE.findall(other)} - _NOT_DENIAL:
        return False
    # A rule and its exception, "xin ý kiến ... không cần xin": the text states the word as well
    denied -= set(_WORD_RE.findall(_NEGATION_RE.sub(" ", text).lower()))
    return bool(denied & set(_WORD_RE.findall(other.lower())))


def _issue(claim: str, hit: Dict[str, Any], body: str, spans: List[Tuple[int, int]], coverage: float, together: str, question: str) -> Optional[str]:
    """Why the source does not back the claim, worst first; None when it does."""
    counted = _COUNTING_RE.sub(" ", claim)
    source = f"{together} {body} {hit.get('title')} {hit.get('section_title')} {_dates(hit)}"
    missing = _missing_figures(counted, source)
    if missing:
        return "figure" if _missing_figures(counted, f"{source} {question}") else "question_figure"
    if coverage < MIN_SUPPORT:
        rest = _without_title(claim, hit)
        if rest != claim and len(_WORD_RE.findall(rest)) >= 5:
            coverage = _best_quote(rest, "\n".join(body[a:b] for a, b in spans))[0]
    if coverage < MIN_SUPPORT or not spans:
        return "wording"

    # The sentence of the quote that says most of the claim, figures aside
    quoted = [body[a:b] for start, end in spans for a, b in ((start + x, start + y) for x, y in _units(body[start:end]))]
    said = {f for f in _features(claim) if f[0] != "#"}
    main = max(quoted, key=lambda text: len(said & set(_features(text))))
    if _denies(claim, main) or _denies(main, claim):
        return "negation"
    # "Thẻ vàng: 300 triệu" does not back "thẻ vàng 50 triệu", even if 50 triệu stands elsewhere
    figures, here = _quantities(counted), _quantities(main)
    for value, unit in figures:
        if unit and (value, unit) not in here and any(u == unit and (v, u) not in figures for v, u in here):
            return "other_figure"
    return None


def _cite(claim: str, hit: Dict[str, Any], together: str, question: str) -> Dict[str, Any]:
    body = str(hit.get("full_content") or "")
    coverage, spans = _best_quote(claim, body)
    parts = [{"text": body[a:b].strip(), "start": a + len(body[a:b]) - len(body[a:b].lstrip())} for a, b in spans]
    issue = _issue(claim, hit, body, spans, coverage, together, question)
    if issue == "wording" and _names_document(claim, hit):
        issue, spans, parts = None, [], []
    return {
        "hit": hit,
        "coverage": coverage,
        "issue": issue,
        "spans": tuple(spans),
        "quote": "\n[…]\n".join(p["text"] for p in parts),
        "quote_parts": parts,
    }


def build_citations(answer: str, hits: List[Dict[str, Any]], question: str = "") -> Tuple[str, List[Dict[str, Any]]]:
    """Replace source tags by [1], [2]... and return the matching citations, in reading order.

    Each citation is the retrieved passage plus `index`, `quote` (verbatim, its pieces joined by "[…]"),
    `quote_parts` (the pieces and where each starts in `full_content`), `claim`, `verified` and `issue`,
    why it is not verified:
    - figure: a figure is not in the source, or has another unit there
    - question_figure: a figure comes from the user's question only
    - other_figure: the sentence that matches gives another figure
    - negation: the source says the opposite, as far as "không", "chưa", "cấm" tell
    - wording: the AI's own words or advice; `quote` is the closest sentence, or empty
    A verified citation without a quote is for a statement that only names the document.
    """
    answer = unicodedata.normalize("NFC", str(answer or "")).replace("\x00", "")
    question = unicodedata.normalize("NFC", question or "")
    # Offsets of the quote refer to this same text, which the viewer receives as `full_content`
    hits = [{**h, "full_content": unicodedata.normalize("NFC", str(h.get("full_content") or h.get("snippet") or ""))} for h in hits]
    citations: List[Dict[str, Any]] = []
    index_by_span: Dict[Tuple[Any, ...], int] = {}

    def number(claim: str, picked: Dict[str, Any]) -> int:
        hit = picked["hit"]
        key = (hit.get("chunk_id"), hit.get("doc_id"), picked["spans"], picked["issue"])
        if key not in index_by_span:
            index_by_span[key] = len(citations) + 1
            citations.append(
                {
                    **hit,
                    "index": len(citations) + 1,
                    "quote": picked["quote"],
                    "quote_parts": picked["quote_parts"],
                    "claim": claim,
                    "verified": picked["issue"] is None,
                    "issue": picked["issue"],
                }
            )
        return index_by_span[key]

    def marks(claim: str, sources: List[Dict[str, Any]]) -> str:
        together = " ".join(h["full_content"] for h in sources)
        chosen = []
        for hit in sources:
            picked = _cite(claim, hit, together, question)
            if picked["issue"]:
                others = [_cite(claim, h, "", question) for h in hits if h is not hit]
                better = max((o for o in others if not o["issue"]), key=lambda o: o["coverage"], default=None)
                if better and better["coverage"] > picked["coverage"] + 0.1:
                    picked = better
            chosen.append(number(claim, picked))
        return "".join(f"\x00{n}\x00" for n in dict.fromkeys(chosen))

    known = {source_tag(h) for h in hits}
    if hits:
        answer = _CUT_OFF_TAG_RE.sub("", answer)
        answer = _OTHER_BRACKETS_RE.sub(lambda m: f"[{m[1]}]" if m[1] and known & set(re.findall(r"S\d+", m[1])) else m[2] or m[0], answer)
    bare_numbers = not any(_TAGS_RE.fullmatch(inner) for inner in BRACKET_RE.findall(answer))

    lines, previous, in_code = [], "", False
    for line in answer.split("\n"):
        if line.lstrip().startswith("```"):
            in_code = not in_code
        code = [m.span() for m in _CODE_RE.finditer(line)]
        out, done = "", 0
        refs = [
            (m, None if in_code or any(a <= m.start() < b for a, b in code) else _resolve(m.group(1), hits, bare_numbers))
            for m in BRACKET_RE.finditer(line)
        ]
        refs = [(m, sources) for m, sources in refs if sources is not None]
        pos = 0
        while pos < len(refs):
            # Neighbouring tags support the same statement
            group = [refs[pos]]
            while pos + 1 < len(refs) and not line[group[-1][0].end() : refs[pos + 1][0].start()].strip(" ,;"):
                pos += 1
                group.append(refs[pos])
            pos += 1
            before = line[done : group[0][0].start()]
            next_start = refs[pos][0].start() if pos < len(refs) else len(line)
            claim = _claim(before)
            cells = [c for c in map(_claim, line[: group[0][0].start()].split("|")) if c]
            if line.lstrip().startswith("|") and len(refs) > 1 and len(cells) > 1:
                claim = f"{cells[0]}: {cells[-1]}"  # each cell of a table row has its own source
            elif len(claim) < 12:
                claim = _claim(line) if len(_claim(line)) >= 12 else _claim(previous) or _claim(line[group[-1][0].end() : next_start])
            sources = list({id(h): h for _, found in group for h in found}.values())
            out += before.rstrip(" ") + marks(claim, sources)
            done = group[-1][0].end()
        lines.append(out + line[done:])
        if line.strip():
            previous = line

    # The LLM forgets some tags: cite untagged figures, and everything when it tagged nothing
    untagged = not citations
    in_code = False
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            in_code = not in_code
        row = line.strip().startswith("|")
        claim = _claim(line)
        if in_code or not hits or "\x00" in line or line.lstrip().startswith("#") or len(_WORD_RE.findall(claim)) < (3 if row else 6):
            continue
        if not untagged and not any(unit for _, unit in _quantities(claim)):
            continue
        picked = max((_cite(claim, h, "", question) for h in hits), key=lambda p: (not p["issue"], p["coverage"]))
        if not picked["issue"] and picked["spans"] and picked["coverage"] >= AUTO_ATTACH:
            text, end = re.fullmatch(r"(.*?)(\s*\|?\s*)", line).groups() if row else (line.rstrip(), "")
            lines[i] = f"{text}\x00{number(claim, picked)}\x00{end}"

    # Citations are numbered in reading order
    order = list(dict.fromkeys(int(n) for n in re.findall(r"\x00(\d+)\x00", "\n".join(lines))))
    lines = [re.sub(r"\x00(\d+)\x00", lambda m: f"[{order.index(int(m[1])) + 1}]", line) for line in lines]
    # Chat windows render bold and marks separately, so a mark cannot sit inside bold text
    text = _BOLD_WITH_MARK_RE.sub(lambda m: f"**{_MARK_RE.sub('', m[1])}**{''.join(_MARK_RE.findall(m[1]))}", "\n".join(lines))
    return text.strip(), [{**citations[old - 1], "index": new} for new, old in enumerate(order, 1)]


def strip_marks(answer: str) -> str:
    """The answer without [1], [2]... for conversation memory, where the numbers mean nothing."""
    return re.sub(r"(?:\[\d{1,2}\])+", "", answer or "")
