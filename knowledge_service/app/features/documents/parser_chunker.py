"""Document Parser (PDF/DOCX/XLSX/TXT + Scan OCR), Auto-Metadata & 2-Mode Hybrid Chunker."""

from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor
import io
import re
import time
import xml.etree.ElementTree as ET
import zipfile
from typing import Any, Dict, List, Optional, Tuple

import httpx
import openpyxl
import pymupdf as fitz
from docx import Document as DocxDocument

from app.settings import get_settings

W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

# Explicit legal/banking structural keywords (always strong heading signals)
STRUCTURAL_HEADING_RE = re.compile(
    r"^\s*("
    r"(?:CHƯƠNG|Chương)\s+[IVXLC\d]+[^\n]*"
    r"|(?:PHẦN|Phần)\s+[IVXLC\d]+[^\n]*"
    r"|(?:ĐIỀU|Điều)\s+\d+[\.\:\-\s][^\n]*"
    r"|(?:MỤC|Mục)\s+[IVXLC\d]+[\.\:\-\s]?[^\n]*"
    r"|(?:PHỤ\s+LỤC|Phụ\s+lục)\s*[\dIVXLCA-Z]*[^\n]*"
    r")$"
)

# Numbered section headings: I. Tổng quan | 1. Mục đích | 2.1. Phạm vi áp dụng | A. Quy định chung
NUMBERED_HEADING_RE = re.compile(
    r"^\s*("
    r"[IVXLC]{1,5}\.\s+\S[^\n]*"
    r"|\d{1,2}\.\s+[A-ZĐÂĂÊÔƠƯ][^\n]*"
    r"|\d{1,2}\.\d{1,2}\.?\s+[A-ZĐÂĂÊÔƠƯ][^\n]*"
    r"|[A-Z]\.\s+[A-ZĐÂĂÊÔƠƯ][^\n]*"
    r")$"
)

# Standalone number line in PDFs where Word exported number + title onto consecutive lines
STANDALONE_NUM_RE = re.compile(r"^\s*([IVXLC]{1,5}\.|\d{1,2}\.|\d{1,2}\.\d{1,2}\.?)\s*$")

# Fake Table-of-Contents lines ending with dotted leader + page number ("... 12" or "\t12")
TOC_LINE_RE = re.compile(r"(?:\.{3,}|…{2,}|\t)\s*\d{1,4}\s*$")
DUMMY_PDF_TOC_RE = re.compile(r"^(?:page|trang|slide|sheet)\s*\d+$", re.IGNORECASE)
KEY_VALUE_LINE_RE = re.compile(
    r"^(?:đơn vị|mục đích|category|ghi chú|lưu ý|ngày ban hành|số hiệu|số|kính gửi|nơi nhận)\s*:",
    re.IGNORECASE,
)

# Backward-compatible export for any caller referencing HEADING_RE
HEADING_RE = re.compile(
    r"^\s*((?:CHƯƠNG|Chương|PHẦN|Phần)\s+[IVXLC\d]+[^\n]*"
    r"|(?:ĐIỀU|Điều)\s+\d+[\.\:\-\s][^\n]*"
    r"|(?:MỤC|Mục)\s+[IVXLC\d]+[^\n]*"
    r"|(?:PHỤ\s+LỤC|Phụ\s+lục)\s*[\dIVXLCA-Z]*[^\n]*"
    r"|[IVXLC]{1,5}\.\s+\S[^\n]*"
    r"|\d{1,2}(?:\.\d{1,2})?\.\s+[A-ZĐÂĂÊÔƠƯ][^\n]*)",
    re.MULTILINE,
)

DOC_CODE_RE = re.compile(r"\b(\d{1,5}[\/\.\-]\d{4}[\/\.\-][A-ZĐÂĂÊÔƠƯ0-9\-\.]{2,20})\b")
DATE_RE = re.compile(r"\b(\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{4})\b")

VI_DIACRITICS = set(
    "àáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđ"
    "ÀÁẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬÈÉẺẼẸÊẾỀỂỄỆÌÍỈĨỊÒÓỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢÙÚỦŨỤƯỨỪỬỮỰỲÝỶỸỴĐ"
)
ALLOWED_NON_ASCII = VI_DIACRITICS | set(
    "–—•“”‘’…°§±×÷≥≤€£¥©®™\u00a0\u200b\uf0b7\uf0a7\uf0d8\u2013\u2014\u2022\u25aa\u25ab\u25cf\u25cb\uf076\uf0fc\uf02d"
)


def _is_garbled_pdf_text(text: str) -> bool:
    """Detect corrupt PDF ToUnicode encoding (Cyrillic/mojibake) or broken legacy OCR layers."""
    s = (text or "").strip()
    if len(s) < 25:
        return True
    weird = sum(1 for c in s if ord(c) > 127 and c not in ALLOWED_NON_ASCII)
    weird_ratio = weird / max(1, len(s))
    if weird >= 5 and weird_ratio >= 0.015:
        return True

    letters = sum(1 for c in s if c.isalpha())
    vi_cnt = sum(1 for c in s if c in VI_DIACRITICS)
    vi_ratio = vi_cnt / max(1, letters)
    words = s.split()
    mid_corrupt = sum(
        1 for w in words if re.search(r"[a-z][A-Z][a-z]|[a-z][0-9][a-zA-Z]|[A-Z][0-9][A-Z]", w)
    )
    mid_ratio = mid_corrupt / max(1, len(words))
    # Broken OCR of Vietnamese docs: mid-word case/digit corruption + almost no valid Vietnamese diacritics
    if mid_corrupt >= 3 and mid_ratio >= 0.02 and vi_ratio < 0.06:
        return True
    return False


def _to_roman(n: int) -> str:
    if n <= 0 or n >= 4000:
        return str(n)
    vals = [
        (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
        (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
        (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
    ]
    out: List[str] = []
    for v, sym in vals:
        while n >= v:
            out.append(sym)
            n -= v
    return "".join(out)


def _format_num_value(n: int, num_fmt: str) -> str:
    fmt = (num_fmt or "decimal").lower()
    if fmt == "upperroman":
        return _to_roman(n)
    if fmt == "lowerroman":
        return _to_roman(n).lower()
    if fmt == "upperletter":
        return chr(ord("A") + ((n - 1) % 26)) if n >= 1 else str(n)
    if fmt == "lowerletter":
        return chr(ord("a") + ((n - 1) % 26)) if n >= 1 else str(n)
    return str(n)


class _DocxNumberingTracker:
    """Resolve Word OOXML <w:numPr> automatic numbering (1., 1.1., I., Điều 1.)."""

    def __init__(self, docx_bytes: bytes) -> None:
        self.num_to_abstract: Dict[str, str] = {}
        self.abstract_lvls: Dict[str, Dict[int, Dict[str, Any]]] = {}
        self.overrides: Dict[str, Dict[int, int]] = {}
        self.counters: Dict[str, Dict[int, int]] = {}
        self._parse(docx_bytes)

    def _parse(self, docx_bytes: bytes) -> None:
        try:
            with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
                if "word/numbering.xml" not in zf.namelist():
                    return
                root = ET.fromstring(zf.read("word/numbering.xml"))
        except Exception:
            return

        for ab in root.findall(f"{W_NS}abstractNum"):
            ab_id = ab.get(f"{W_NS}abstractNumId")
            if ab_id is None:
                continue
            lvls: Dict[int, Dict[str, Any]] = {}
            for lvl in ab.findall(f"{W_NS}lvl"):
                ilvl_raw = lvl.get(f"{W_NS}ilvl")
                if ilvl_raw is None:
                    continue
                ilvl = int(ilvl_raw)
                fmt_el = lvl.find(f"{W_NS}numFmt")
                txt_el = lvl.find(f"{W_NS}lvlText")
                start_el = lvl.find(f"{W_NS}start")
                lvls[ilvl] = {
                    "numFmt": fmt_el.get(f"{W_NS}val", "decimal") if fmt_el is not None else "decimal",
                    "lvlText": txt_el.get(f"{W_NS}val", "") if txt_el is not None else "",
                    "start": int(start_el.get(f"{W_NS}val", "1")) if start_el is not None else 1,
                }
            self.abstract_lvls[ab_id] = lvls

        for num in root.findall(f"{W_NS}num"):
            num_id = num.get(f"{W_NS}numId")
            ab_el = num.find(f"{W_NS}abstractNumId")
            if num_id is None or ab_el is None:
                continue
            ab_id = ab_el.get(f"{W_NS}val")
            if ab_id is not None:
                self.num_to_abstract[num_id] = ab_id
            for ov in num.findall(f"{W_NS}lvlOverride"):
                ilvl_raw = ov.get(f"{W_NS}ilvl")
                st_el = ov.find(f"{W_NS}startOverride")
                if ilvl_raw is not None and st_el is not None:
                    try:
                        self.overrides.setdefault(num_id, {})[int(ilvl_raw)] = int(st_el.get(f"{W_NS}val", "1"))
                    except ValueError:
                        pass

    def next_label(self, num_id: str, ilvl: int) -> Tuple[Optional[str], str]:
        """Return (rendered_prefix, num_fmt). Returns (None, 'bullet') for bullets/none."""
        ab_id = self.num_to_abstract.get(num_id)
        if ab_id is None:
            return None, ""
        lvls = self.abstract_lvls.get(ab_id, {})
        spec = lvls.get(ilvl)
        if not spec:
            return None, ""

        num_fmt = str(spec.get("numFmt") or "").lower()
        if num_fmt in ("bullet", "none", ""):
            return None, num_fmt

        state = self.counters.setdefault(num_id, {})
        # Reset deeper levels whenever a parent level advances
        for k in list(state.keys()):
            if k > ilvl:
                del state[k]

        if ilvl not in state:
            start_val = self.overrides.get(num_id, {}).get(ilvl, spec.get("start", 1))
            state[ilvl] = start_val
        else:
            state[ilvl] += 1

        # Ensure parent levels exist for multi-level templates like %1.%2.
        for parent_lvl in range(ilvl):
            if parent_lvl not in state:
                p_spec = lvls.get(parent_lvl, {})
                state[parent_lvl] = self.overrides.get(num_id, {}).get(parent_lvl, p_spec.get("start", 1))

        template = str(spec.get("lvlText") or f"%{ilvl + 1}.")

        def _replace_placeholder(m: re.Match[str]) -> str:
            idx = int(m.group(1)) - 1
            val = state.get(idx, 1)
            fmt = lvls.get(idx, {}).get("numFmt", "decimal")
            return _format_num_value(val, fmt)

        rendered = re.sub(r"%(\d+)", _replace_placeholder, template).strip()
        return (rendered or None), num_fmt


def _clean_text(text: str) -> str:
    return re.sub(r"[ \t\u00a0]+", " ", (text or "").replace("\r", "")).strip()


def _is_toc_line(text: str, style_name: str = "") -> bool:
    if "toc" in (style_name or "").lower():
        return True
    if TOC_LINE_RE.search(text or ""):
        return True
    # Form fill-in blanks like "A. Số liệu Ngân hàng ……" or "_____"
    if re.search(r"(?:…|\.{3,}|_{3,})\s*$", text or "") or "……" in (text or "") or "___" in (text or ""):
        return True
    return False


def _is_definition_bullet(text: str) -> bool:
    """Reject glossary/definition clauses like '1. Độ tuổi: Chủ thẻ chính từ đủ 18 tuổi...'."""
    s = text.strip()
    if ":" not in s:
        return False
    before, after = s.split(":", 1)
    if after.strip() and len(before) <= 55 and len(s) >= 48:
        # Allow explicit structural headings like "CHƯƠNG I: THÔNG TIN CHUNG" or "Phụ lục 1: Biểu mẫu"
        if STRUCTURAL_HEADING_RE.match(s):
            return False
        return True
    return False


def _looks_like_prose_sentence(text: str) -> bool:
    """Reject body sentences mistakenly styled as headings or starting with '1.1. Quy định này...'."""
    s = text.strip()
    if len(s) > 135:
        return True
    # Sentences ending with period/semicolon that are relatively long are prose, not titles
    if s.endswith((".", ";")) and len(s) > 65:
        return True
    # Multiple sentences in one line
    if ". " in s and len(s) > 80 and not re.match(r"^(?:Điều|Chương|Mục|Phần|Phụ lục|\d+(?:\.\d+)*|[IVXLC]+)\.\s", s, re.IGNORECASE):
        return True
    return False


def _classify_text_heading(text: str) -> Tuple[bool, int]:
    """Classify a plain line of text as (is_heading, level: 1..3)."""
    s = _clean_text(text)
    if not s or len(s) < 3 or len(s) > 165:
        return False, 0
    if _is_toc_line(s):
        return False, 0
    if s.startswith(("-", "+", "•", "–", "*", "o ")):
        return False, 0
    if KEY_VALUE_LINE_RE.match(s):
        return False, 0

    if STRUCTURAL_HEADING_RE.match(s):
        low = s.lower()
        if low.startswith(("chương", "phần", "phụ lục")):
            return True, 1
        return True, 2

    if NUMBERED_HEADING_RE.match(s):
        if _looks_like_prose_sentence(s) or _is_definition_bullet(s):
            return False, 0
        # Reject plain date or version numbers like "2026. ..."
        if re.match(r"^\d{3,}\.", s):
            return False, 0
        if re.match(r"^[IVXLC]+\.\s+", s):
            return True, 1
        if re.match(r"^\d{1,2}\.\d{1,2}", s):
            return True, 3
        return True, 2

    return False, 0


def _read_docx_app_pages(docx_bytes: bytes) -> int:
    try:
        with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
            if "docProps/app.xml" in zf.namelist():
                root = ET.fromstring(zf.read("docProps/app.xml"))
                for el in root.iter():
                    if el.tag.endswith("Pages") and el.text and el.text.strip().isdigit():
                        return max(1, int(el.text.strip()))
    except Exception:
        pass
    return 0


def _paragraph_has_page_break(p_el: Any) -> bool:
    ppr = p_el.find(f"{W_NS}pPr")
    if ppr is not None and ppr.find(f"{W_NS}pageBreakBefore") is not None:
        return True
    for el in p_el.iter():
        if el.tag == f"{W_NS}lastRenderedPageBreak":
            return True
        if el.tag == f"{W_NS}br" and el.get(f"{W_NS}type") == "page":
            return True
    return False


def _paragraph_has_section_break(p_el: Any) -> bool:
    ppr = p_el.find(f"{W_NS}pPr")
    return ppr is not None and ppr.find(f"{W_NS}sectPr") is not None


def _row_has_page_break(tr_el: Any) -> bool:
    for el in tr_el.iter():
        if el.tag == f"{W_NS}lastRenderedPageBreak":
            return True
        if el.tag == f"{W_NS}br" and el.get(f"{W_NS}type") == "page":
            return True
    return False


def _paragraph_is_bold(p_el: Any, style_name: str, bold_styles: set[str]) -> bool:
    if style_name in bold_styles or "bold" in style_name.lower():
        return True
    runs = p_el.findall(f".//{W_NS}r")
    non_empty_runs = 0
    bold_runs = 0
    for r in runs:
        t = "".join(x.text or "" for x in r.findall(f"{W_NS}t"))
        if not t.strip():
            continue
        non_empty_runs += 1
        rpr = r.find(f"{W_NS}rPr")
        if rpr is not None:
            b = rpr.find(f"{W_NS}b")
            if b is not None and b.get(f"{W_NS}val", "true").lower() not in ("0", "false"):
                bold_runs += 1
    return non_empty_runs > 0 and bold_runs == non_empty_runs


def _collect_bold_styles(doc: DocxDocument) -> set[str]:
    bold_styles: set[str] = set()
    try:
        for st in doc.styles:
            if not getattr(st, "name", None):
                continue
            font = getattr(st, "font", None)
            if font is not None and font.bold is True:
                bold_styles.add(st.name)
    except Exception:
        pass
    return bold_styles


def _extract_xml_text(el: Any) -> str:
    """Extract text from OOXML element, preserving <w:tab/> and soft <w:br/> as spaces."""
    parts: List[str] = []
    for node in el.iter():
        if node.tag == f"{W_NS}t" and node.text:
            parts.append(node.text)
        elif node.tag == f"{W_NS}tab":
            parts.append(" ")
        elif node.tag == f"{W_NS}br" and node.get(f"{W_NS}type") != "page":
            parts.append(" ")
    return "".join(parts)


def _extract_docx_pages(data: bytes) -> List[Dict[str, Any]]:
    doc = DocxDocument(io.BytesIO(data))
    numbering = _DocxNumberingTracker(data)
    bold_styles = _collect_bold_styles(doc)
    app_pages = _read_docx_app_pages(data)

    # Map style_id -> style_name for fast lookup on raw XML <w:p>
    style_id_to_name: Dict[str, str] = {}
    try:
        for st in doc.styles:
            if getattr(st, "style_id", None) and getattr(st, "name", None):
                style_id_to_name[st.style_id] = st.name
    except Exception:
        pass

    blocks: List[Dict[str, Any]] = []
    current_page = 1
    seen_content = False

    for child in doc.element.body:
        tag = child.tag

        if tag == f"{W_NS}p":
            if seen_content and _paragraph_has_page_break(child):
                current_page += 1

            raw_text = _extract_xml_text(child)
            text = _clean_text(raw_text)
            if not text:
                if seen_content and _paragraph_has_section_break(child):
                    current_page += 1
                continue

            seen_content = True
            ppr = child.find(f"{W_NS}pPr")
            style_name = ""
            num_id: Optional[str] = None
            ilvl: Optional[int] = None
            outline_lvl: Optional[int] = None

            if ppr is not None:
                pst = ppr.find(f"{W_NS}pStyle")
                if pst is not None:
                    sid = pst.get(f"{W_NS}val", "")
                    style_name = style_id_to_name.get(sid, sid)
                ol_el = ppr.find(f"{W_NS}outlineLvl")
                if ol_el is not None:
                    try:
                        outline_lvl = int(ol_el.get(f"{W_NS}val", "9"))
                    except ValueError:
                        outline_lvl = None
                npr = ppr.find(f"{W_NS}numPr")
                if npr is not None:
                    nid_el = npr.find(f"{W_NS}numId")
                    ilvl_el = npr.find(f"{W_NS}ilvl")
                    if nid_el is not None:
                        num_id = nid_el.get(f"{W_NS}val")
                    if ilvl_el is not None:
                        try:
                            ilvl = int(ilvl_el.get(f"{W_NS}val", "0"))
                        except ValueError:
                            ilvl = 0
                    elif num_id is not None:
                        ilvl = 0

            num_prefix: Optional[str] = None
            num_fmt = ""
            if num_id and num_id != "0" and ilvl is not None:
                num_prefix, num_fmt = numbering.next_label(num_id, ilvl)

            display_text = text
            if num_prefix and not text.lower().startswith(num_prefix.lower()):
                display_text = f"{num_prefix} {text}".strip()

            # Heading classification (Style + outlineLvl + Numbering + Structural Regex + Guards)
            is_heading = False
            level = 0
            st_low = style_name.lower()

            if not _is_toc_line(raw_text, style_name):
                is_bold = _paragraph_is_bold(child, style_name, bold_styles)
                text_h, text_lvl = _classify_text_heading(display_text)

                if STRUCTURAL_HEADING_RE.match(display_text) and len(display_text) <= 165:
                    is_heading, level = True, text_lvl
                elif re.match(r"^heading\s*[1-4]$|^title$", st_low):
                    m_lvl = re.search(r"(\d)", st_low)
                    h_lvl = min(3, int(m_lvl.group(1))) if m_lvl else 1
                    if (
                        len(display_text) <= 145
                        and not _looks_like_prose_sentence(display_text)
                        and not KEY_VALUE_LINE_RE.match(text)
                        # Allow explicit Heading 1/2 titles containing ':' (e.g. "PL05...: Hướng dẫn...")
                        and (h_lvl <= 2 or not _is_definition_bullet(display_text))
                    ):
                        is_heading = True
                        level = h_lvl
                elif (
                    outline_lvl is not None
                    and outline_lvl <= 2
                    and (is_bold or text_h)
                    and len(display_text) <= 115
                    and not display_text.startswith(("-", "+", "•", "–", "*"))
                    and not _looks_like_prose_sentence(display_text)
                    and not _is_definition_bullet(display_text)
                    and not KEY_VALUE_LINE_RE.match(text)
                    and not text.endswith((":", ".", ";"))
                ):
                    is_heading = True
                    level = min(3, outline_lvl + 1)
                elif num_prefix and num_fmt in ("decimal", "upperroman", "upperletter") and ilvl is not None:
                    # Top-level (ilvl 0) or bold/short sub-level (ilvl 1) numbered headings
                    if (
                        (ilvl == 0 or (ilvl == 1 and (is_bold or len(text) <= 75)))
                        and len(display_text) <= 115
                        and not _looks_like_prose_sentence(display_text)
                        and not _is_definition_bullet(display_text)
                        and not KEY_VALUE_LINE_RE.match(text)
                        and not text.endswith((":", ".", ";"))
                    ):
                        is_heading = True
                        level = 1 if num_fmt == "upperroman" else (2 if ilvl == 0 else 3)
                elif text_h and (is_bold or text_lvl == 1):
                    is_heading, level = True, text_lvl

            blocks.append({
                "page": current_page,
                "text": display_text,
                "is_heading": is_heading,
                "level": level,
            })

            if _paragraph_has_section_break(child):
                current_page += 1

        elif tag == f"{W_NS}tbl":
            all_rows = child.findall(f"{W_NS}tr")
            is_spec_table = False
            if len(all_rows) >= 6:
                hdr_cells = [_clean_text(_extract_xml_text(tc)).lower() for tc in all_rows[0].findall(f"{W_NS}tc")]
                if hdr_cells and hdr_cells[0] in ("stt", "tt", "mục") and len(hdr_cells) >= 3:
                    is_spec_table = True

            for tr in all_rows:
                if seen_content and _row_has_page_break(tr):
                    current_page += 1
                tcs = tr.findall(f"{W_NS}tc")
                cells: List[str] = []
                prev_cell_txt = None
                for tc in tcs:
                    cell_txt = _clean_text(_extract_xml_text(tc))
                    if cell_txt and cell_txt != prev_cell_txt:
                        cells.append(cell_txt)
                    prev_cell_txt = cell_txt
                if cells:
                    seen_content = True
                    # Detect merged section banner rows inside large banking spec tables: e.g. ["3", "Cam kết bảo lãnh"]
                    tbl_is_heading = False
                    tbl_level = 0
                    row_text = " | ".join(cells)
                    if (
                        is_spec_table
                        and len(cells) == 2
                        and re.match(r"^(?:\d{1,2}|[IVXLC]{1,5})$", cells[0])
                        and 2 <= len(cells[1]) <= 110
                        and not _looks_like_prose_sentence(cells[1])
                    ):
                        # Verify merged/spanning cells (more XML cols or gridSpan > 1) or bold topic cell
                        has_span = any(
                            tc.find(f"{W_NS}tcPr/{W_NS}gridSpan") is not None for tc in tcs
                        ) or len(tcs) > len(cells)
                        second_tc = tcs[1] if len(tcs) >= 2 else None
                        second_bold = bool(
                            second_tc is not None
                            and any(
                                _paragraph_is_bold(p_el, "", bold_styles)
                                for p_el in second_tc.findall(f"{W_NS}p")
                                if _clean_text(_extract_xml_text(p_el))
                            )
                        )
                        if has_span or second_bold:
                            tbl_is_heading = True
                            tbl_level = 2
                            row_text = f"{cells[0]}. {cells[1]}"
                    blocks.append({
                        "page": current_page,
                        "text": row_text,
                        "is_heading": tbl_is_heading,
                        "level": tbl_level,
                    })

    if not blocks:
        return [{"page": 1, "text": "", "blocks": []}]

    # If Word didn't persist page breaks at all (max_page == 1 for a multi-page doc), estimate by words
    max_detected_page = max(b["page"] for b in blocks)
    total_words = sum(len(b["text"].split()) for b in blocks)
    if max_detected_page == 1 and (app_pages > 1 or total_words > 500):
        target_pages = app_pages if app_pages > 1 else max(1, (total_words + 419) // 420)
        words_per_page = max(120, total_words / max(1, target_pages))
        running_words = 0
        for b in blocks:
            b["page"] = min(target_pages, int(running_words // words_per_page) + 1)
            running_words += len(b["text"].split())
    elif app_pages >= 5 and max_detected_page > int(app_pages * 1.12):
        # Rescale over-counted lastRenderedPageBreak (e.g. inside dense tables) to Word's real page count
        scale = (app_pages - 1) / max(1, max_detected_page - 1)
        for b in blocks:
            b["page"] = min(app_pages, max(1, int(round((b["page"] - 1) * scale)) + 1))

    pages_map: Dict[int, List[Dict[str, Any]]] = {}
    for b in blocks:
        pages_map.setdefault(b["page"], []).append(b)

    pages: List[Dict[str, Any]] = []
    for pno in sorted(pages_map.keys()):
        p_blocks = pages_map[pno]
        pages.append({
            "page": pno,
            "text": "\n".join(b["text"] for b in p_blocks),
            "blocks": p_blocks,
        })
    return pages


def _merge_pdf_standalone_numbers(lines: List[Tuple[str, bool]]) -> List[Tuple[str, bool]]:
    """Join lines like ('1.', True) + ('Phạm vi điều chỉnh', True) into ('1. Phạm vi điều chỉnh', True)."""
    merged: List[Tuple[str, bool]] = []
    i = 0
    while i < len(lines):
        cur, cur_bold = _clean_text(lines[i][0]), lines[i][1]
        if not cur:
            i += 1
            continue
        if STANDALONE_NUM_RE.match(cur) and i + 1 < len(lines):
            nxt, nxt_bold = _clean_text(lines[i + 1][0]), lines[i + 1][1]
            if (
                nxt
                and len(nxt) <= 130
                and not nxt.startswith(("-", "+", "•", "–"))
                and not STANDALONE_NUM_RE.match(nxt)
                and not re.match(r"^\d+$", nxt)
            ):
                merged.append((f"{cur} {nxt}", cur_bold or nxt_bold))
                i += 2
                continue
        merged.append((cur, cur_bold))
        i += 1
    return merged


def _extract_pdf_page_lines_with_bold(page: Any) -> Tuple[List[Tuple[str, bool]], bool]:
    """Extract (line_text, is_bold) pairs from a PyMuPDF page, plus whether page had any bold metadata."""
    lines_out: List[Tuple[str, bool]] = []
    has_any_bold = False
    try:
        pdict = page.get_text("dict")
        for b in pdict.get("blocks", []):
            if b.get("type") != 0:
                continue
            for ln in b.get("lines", []):
                spans = ln.get("spans", [])
                txt = _clean_text("".join(s.get("text", "") for s in spans))
                if not txt:
                    continue
                non_empty = [s for s in spans if (s.get("text") or "").strip()]
                is_bold = bool(non_empty) and all(
                    bool(int(s.get("flags", 0)) & 16) or ("bold" in str(s.get("font", "")).lower())
                    for s in non_empty
                )
                if is_bold:
                    has_any_bold = True
                lines_out.append((txt, is_bold))
    except Exception:
        raw = (page.get_text("text") or "").strip()
        lines_out = [(_clean_text(l), False) for l in raw.splitlines() if _clean_text(l)]
    return lines_out, has_any_bold


def _ocr_page_with_gemini(png_bytes: bytes) -> str:
    settings = get_settings()
    api_key = settings.gemini_api_key.strip()
    if not api_key:
        return ""
    ocr_model = (settings.kbm_ocr_model or "gemini-3.5-flash-lite").strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{ocr_model}:generateContent?key={api_key}"
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": (
                            "Trích xuất chính xác toàn bộ nội dung văn bản tiếng Việt có dấu từ trang tài liệu này. "
                            "Giữ nguyên cấu trúc Chương, Mục, Điều, Khoản, tiêu đề đánh số (1., 1.1., I.) trên dòng riêng và bảng biểu rõ ràng. "
                            "Không giải thích thêm, không bọc markdown."
                        )
                    },
                    {
                        "inline_data": {
                            "mime_type": "image/png",
                            "data": base64.b64encode(png_bytes).decode("ascii"),
                        }
                    },
                ]
            }
        ],
        "generationConfig": {"temperature": 0.0, "maxOutputTokens": 4096},
    }
    for attempt in range(4):
        try:
            with httpx.Client(timeout=50.0) as client:
                r = client.post(url, json=payload)
                if r.status_code == 200:
                    parts = r.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
                    out = "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
                    out = re.sub(r"^```[a-zA-Z]*\n|\n```$", "", out).strip()
                    return out
                if r.status_code in (429, 500, 502, 503, 504) and attempt < 3:
                    retry_after = float(r.headers.get("Retry-After") or (4.0 * (attempt + 1)))
                    time.sleep(min(20.0, max(2.0, retry_after)))
                    continue
                break
        except Exception:
            if attempt < 3:
                time.sleep(2.5 * (attempt + 1))
                continue
            break
    return ""


def _extract_pdf_pages(data: bytes) -> Tuple[List[Dict[str, Any]], bool]:
    doc = fitz.open(stream=data, filetype="pdf")
    ocr_used = False
    raw_pages: List[Tuple[int, List[Tuple[str, bool]], bool]] = []
    doc_has_bold_info = False

    try:
        # Read embedded PDF bookmarks/TOC, discarding useless "Page 1" placeholders
        toc_by_page: Dict[int, List[Tuple[int, str]]] = {}
        try:
            for item in doc.get_toc(simple=True) or []:
                if len(item) >= 3:
                    lvl, title, pno = int(item[0]), _clean_text(str(item[1])), int(item[2])
                    if title and not DUMMY_PDF_TOC_RE.match(title) and pno >= 1:
                        toc_by_page.setdefault(pno, []).append((min(3, max(1, lvl)), title))
        except Exception:
            pass

        # Pre-scan text quality so a document with broken legacy OCR/font map OCRs cleanly end-to-end
        initial_pages: List[Tuple[int, List[Tuple[str, bool]], bool, bool]] = []
        garbled_count = 0
        for idx, page in enumerate(doc, start=1):
            raw_lines, page_has_bold = _extract_pdf_page_lines_with_bold(page)
            joined_txt = "\n".join(t for t, _ in raw_lines)
            is_bad = _is_garbled_pdf_text(joined_txt)
            if is_bad:
                garbled_count += 1
            initial_pages.append((idx, raw_lines, page_has_bold, is_bad))

        doc_layer_corrupt = len(initial_pages) >= 3 and (garbled_count / len(initial_pages)) >= 0.45
        if doc_layer_corrupt:
            # Discard corrupt embedded TOC if the PDF's own text/font layer is broken
            toc_by_page = {}

        # Render PNGs for any pages needing OCR (PyMuPDF doc isn't thread-safe, so render serially then OCR in parallel)
        ocr_targets: Dict[int, bytes] = {}
        for idx, _raw_lines, _page_has_bold, is_bad in initial_pages:
            if is_bad or doc_layer_corrupt:
                try:
                    pix = doc[idx - 1].get_pixmap(dpi=165)
                    ocr_targets[idx] = pix.tobytes("png")
                except Exception:
                    pass

        ocr_results: Dict[int, str] = {}
        if ocr_targets:
            with ThreadPoolExecutor(max_workers=2) as pool:
                futs = {idx: pool.submit(_ocr_page_with_gemini, png) for idx, png in ocr_targets.items()}
                for idx, fut in futs.items():
                    try:
                        ocr_results[idx] = fut.result() or ""
                    except Exception:
                        ocr_results[idx] = ""

        for idx, raw_lines, page_has_bold, is_bad in initial_pages:
            ocr_text = ocr_results.get(idx, "")
            if ocr_text:
                raw_lines = [(_clean_text(l), False) for l in ocr_text.splitlines() if _clean_text(l)]
                page_has_bold = False
                ocr_used = True
            if page_has_bold:
                doc_has_bold_info = True
            merged_lines = _merge_pdf_standalone_numbers(raw_lines)
            raw_pages.append((idx, merged_lines, page_has_bold))
    finally:
        doc.close()

    # Detect repeated running header (first line repeating on >= 3 pages)
    first_line_counts: Dict[str, int] = {}
    for _, lines, _ in raw_pages:
        if lines:
            key = lines[0][0].lower()
            first_line_counts[key] = first_line_counts.get(key, 0) + 1
    running_headers = {k for k, cnt in first_line_counts.items() if cnt >= 3 and len(raw_pages) >= 4}

    pages: List[Dict[str, Any]] = []
    for pno, lines, page_has_bold in raw_pages:
        p_toc = toc_by_page.get(pno, [])
        p_toc_norm = [(lvl, title, title.lower()) for lvl, title in p_toc]
        matched_toc_idx: set[int] = set()
        blocks: List[Dict[str, Any]] = []

        for l_idx, (line, is_bold) in enumerate(lines):
            low = line.lower()
            if l_idx == 0 and low in running_headers:
                blocks.append({"page": pno, "text": line, "is_heading": False, "level": 0})
                continue

            is_h = False
            lvl = 0
            # Priority 1: Match embedded PDF TOC bookmark on this page
            for t_idx, (t_lvl, t_title, t_low) in enumerate(p_toc_norm):
                if t_idx not in matched_toc_idx and (low == t_low or (len(t_low) >= 6 and t_low in low)):
                    is_h, lvl = True, t_lvl
                    matched_toc_idx.add(t_idx)
                    break

            # Priority 2: Expanded structural/numbered heading regex (use per-page bold signal when available)
            if not is_h:
                cand_h, cand_lvl = _classify_text_heading(line)
                if cand_h:
                    if STRUCTURAL_HEADING_RE.match(line):
                        is_h, lvl = True, cand_lvl
                    elif page_has_bold:
                        # Native PDF page with font metadata: require bold for numbered headings so prose clauses aren't misclassified
                        if is_bold:
                            is_h, lvl = True, cand_lvl
                    else:
                        # Scanned/OCR page without bold metadata: keep top-level numbered headings (I., 1., 2.)
                        if cand_lvl <= 2 and len(line) <= 105 and not line.endswith((":", ".", ";")):
                            is_h, lvl = True, cand_lvl

            blocks.append({"page": pno, "text": line, "is_heading": is_h, "level": lvl})

        # If PDF had embedded bookmarks on this page that didn't match an exact line, prepend anchor
        unmatched = [
            {"page": pno, "text": title, "is_heading": True, "level": lvl}
            for t_idx, (lvl, title, _) in enumerate(p_toc_norm)
            if t_idx not in matched_toc_idx
        ]
        if unmatched:
            blocks = unmatched + blocks

        pages.append({
            "page": pno,
            "text": "\n".join(line for line, _ in lines),
            "blocks": blocks,
        })

    return pages, ocr_used


def extract_pages(filename: str, data: bytes) -> Tuple[List[Dict[str, Any]], bool]:
    lower = filename.lower()

    if lower.endswith(".pdf"):
        return _extract_pdf_pages(data)

    if lower.endswith(".docx"):
        return _extract_docx_pages(data), False

    if lower.endswith(".xlsx") or lower.endswith(".xlsm"):
        wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
        pages: List[Dict[str, Any]] = []
        for idx, sheet_name in enumerate(wb.sheetnames, start=1):
            ws = wb[sheet_name]
            title_line = f"Mục {idx}: {sheet_name}"
            blocks = [{"page": idx, "text": title_line, "is_heading": True, "level": 1}]
            lines = [title_line]
            for row in ws.iter_rows(values_only=True):
                vals = [str(v).strip() for v in row if v is not None and str(v).strip()]
                if vals:
                    row_line = " | ".join(vals)
                    lines.append(row_line)
                    blocks.append({"page": idx, "text": row_line, "is_heading": False, "level": 0})
            pages.append({"page": idx, "text": "\n".join(lines), "blocks": blocks})
        return pages, False

    text = data.decode("utf-8", errors="replace").strip()
    lines = [_clean_text(l) for l in text.splitlines() if _clean_text(l)]
    blocks = []
    for l in lines:
        is_h, lvl = _classify_text_heading(l)
        blocks.append({"page": 1, "text": l, "is_heading": is_h, "level": lvl})
    return [{"page": 1, "text": text, "blocks": blocks}], False


def auto_extract_metadata(pages: List[Dict[str, Any]], filename: str) -> Dict[str, Any]:
    sample = "\n".join(p["text"] for p in pages[:3])[:4000]
    lower = (sample + " " + filename).lower()

    doc_type = "Quy định"
    if "quy trình" in lower:
        doc_type = "Quy trình"
    elif "thông báo" in lower:
        doc_type = "Thông báo"
    elif "quyết định" in lower or "qđ-" in lower:
        doc_type = "Quyết định"
    elif "hướng dẫn" in lower:
        doc_type = "Hướng dẫn"
    elif "biểu phí" in lower or "biểu mẫu" in lower:
        doc_type = "Biểu phí / Biểu mẫu"
    elif "quy chế" in lower:
        doc_type = "Quy chế"

    vi_markers = ("điều", "khoản", "quy định", "ngân hàng", "khách hàng", "hiệu lực")
    language = "vi" if any(m in lower for m in vi_markers) else "en"

    dates = DATE_RE.findall(sample)
    issued_date = dates[0] if len(dates) >= 1 else ""
    effective_date = dates[1] if len(dates) >= 2 else issued_date

    code_m = DOC_CODE_RE.search(sample)
    detected_code = code_m.group(1) if code_m else ""

    return {
        "doc_type": doc_type,
        "language": language,
        "issued_date": issued_date,
        "effective_date": effective_date,
        "detected_code": detected_code,
    }


def _estimate_tokens(text: str) -> int:
    return max(1, int(len(text.split()) * 1.35))


def _split_long_lines(
    section_title: str,
    lines_with_pages: List[Tuple[int, str]],
    max_words: int = 420,
    overlap_words: int = 55,
) -> List[Dict[str, Any]]:
    """Split a section into <=max_words chunks while preserving newlines and accurate per-chunk start pages."""
    if not lines_with_pages:
        return []

    full_text = "\n".join(txt for _, txt in lines_with_pages).strip()
    if not full_text:
        return []

    total_words = sum(len(txt.split()) for _, txt in lines_with_pages)
    if total_words <= max_words:
        return [{
            "section_title": section_title,
            "page_number": lines_with_pages[0][0],
            "content": full_text,
        }]

    # Flatten into line-level units (splitting single giant lines if needed)
    units: List[Tuple[int, str, int]] = []
    for pnum, txt in lines_with_pages:
        w = txt.split()
        if len(w) <= max_words:
            units.append((pnum, txt, len(w)))
        else:
            step = max(1, max_words - overlap_words)
            for idx in range(0, len(w), step):
                seg = " ".join(w[idx : idx + max_words])
                units.append((pnum, seg, len(seg.split())))
                if idx + max_words >= len(w):
                    break

    out: List[Dict[str, Any]] = []
    cur_lines: List[Tuple[int, str, int]] = []
    cur_words = 0
    chunk_primary_page: Optional[int] = None
    part = 1

    for pnum, txt, wc in units:
        if cur_lines and cur_words + wc > max_words:
            piece = "\n".join(x[1] for x in cur_lines).strip()
            lbl = f"{section_title} (Phần {part})" if part > 1 else section_title
            out.append({
                "section_title": lbl,
                "page_number": chunk_primary_page if chunk_primary_page is not None else cur_lines[0][0],
                "content": piece,
            })
            part += 1

            # Build overlap tail from trailing lines up to overlap_words
            overlap_buf: List[Tuple[int, str, int]] = []
            ov_wc = 0
            for item in reversed(cur_lines):
                if ov_wc + item[2] > overlap_words and overlap_buf:
                    break
                overlap_buf.append(item)
                ov_wc += item[2]
                if ov_wc >= overlap_words:
                    break
            overlap_buf.reverse()
            cur_lines = overlap_buf
            cur_words = sum(x[2] for x in cur_lines)
            chunk_primary_page = None

        if chunk_primary_page is None:
            chunk_primary_page = pnum
        cur_lines.append((pnum, txt, wc))
        cur_words += wc

    if cur_lines:
        piece = "\n".join(x[1] for x in cur_lines).strip()
        lbl = f"{section_title} (Phần {part})" if part > 1 else section_title
        out.append({
            "section_title": lbl,
            "page_number": chunk_primary_page if chunk_primary_page is not None else cur_lines[0][0],
            "content": piece,
        })

    return out


def chunk_pages(pages: List[Dict[str, Any]], mode: str = "HYBRID") -> List[Dict[str, Any]]:
    mode = (mode or "HYBRID").upper()
    raw_chunks: List[Dict[str, Any]] = []

    if mode == "FIXED":
        word_stream: List[Tuple[str, int]] = []
        for p in pages:
            for w in p["text"].split():
                word_stream.append((w, p["page"]))
        step, overlap = 370, 45
        idx, seg = 0, 1
        while idx < len(word_stream):
            slice_items = word_stream[idx : idx + step]
            if not slice_items:
                break
            raw_chunks.append({
                "section_title": f"Đoạn {seg}",
                "page_number": slice_items[0][1],
                "content": " ".join(w for w, _ in slice_items).strip(),
            })
            if idx + step >= len(word_stream):
                break
            idx += max(1, step - overlap)
            seg += 1
    else:
        current_chapter = ""
        current_title = "Phần mở đầu"
        buf: List[Tuple[int, str]] = []

        def flush() -> None:
            nonlocal buf
            if buf:
                full_title = current_title
                if (
                    current_chapter
                    and current_title.lower().startswith("điều")
                    and current_chapter not in current_title
                ):
                    short_ch = current_chapter.split(":")[0].split("–")[0].split("-")[0].strip()
                    full_title = f"{short_ch} — {current_title}"
                raw_chunks.extend(_split_long_lines(full_title[:160], buf))
            buf = []

        for p in pages:
            pnum = int(p.get("page", 1))
            blocks = p.get("blocks")
            if blocks:
                iter_items = [
                    (int(b.get("page", pnum)), _clean_text(b.get("text", "")), bool(b.get("is_heading", False)))
                    for b in blocks
                ]
            else:
                iter_items = []
                for line in (p.get("text") or "").splitlines():
                    cleaned = _clean_text(line)
                    if not cleaned:
                        continue
                    is_h, _ = _classify_text_heading(cleaned)
                    iter_items.append((pnum, cleaned, is_h))

            for item_page, stripped, is_heading in iter_items:
                if not stripped:
                    continue
                if is_heading and len(stripped) <= 180:
                    flush()
                    if stripped.lower().startswith(("chương", "phần ")):
                        current_chapter = stripped
                    current_title = stripped
                    buf.append((item_page, stripped))
                else:
                    buf.append((item_page, stripped))
        flush()

        if not raw_chunks:
            for p in pages:
                if (p.get("text") or "").strip():
                    pnum = int(p.get("page", 1))
                    lines = [(pnum, _clean_text(l)) for l in p["text"].splitlines() if _clean_text(l)]
                    raw_chunks.extend(_split_long_lines(f"Trang {pnum}", lines))

    final_chunks: List[Dict[str, Any]] = []
    for i, c in enumerate(raw_chunks):
        content = c["content"].strip()
        if not content:
            continue
        final_chunks.append({
            "chunk_index": i,
            "section_title": c["section_title"],
            "page_number": int(c["page_number"]),
            "content": content,
            "token_count": _estimate_tokens(content),
        })
    return final_chunks
