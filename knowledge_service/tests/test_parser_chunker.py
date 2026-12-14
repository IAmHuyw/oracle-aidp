"""Unit tests for upgraded DOCX/PDF parser, heading extraction, page tracking, and Hybrid chunker."""

from __future__ import annotations

import io
import zipfile

import pymupdf as fitz
from docx import Document as DocxDocument
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from app.features.documents.parser_chunker import _is_garbled_pdf_text, chunk_pages, extract_pages


def _build_sample_docx() -> bytes:
    doc = DocxDocument()
    # Cover / TOC fake line that MUST be ignored as a heading
    p_toc = doc.add_paragraph("1. Mục đích ............ 1")
    p_toc.style = "Normal"

    # Heading 1 style
    doc.add_heading("Chương I: Quy định chung", level=1)
    doc.add_paragraph("Nội dung giới thiệu tổng quan về phạm vi áp dụng quy định ngân hàng.")

    # Heading 2 style + bold numbered heading + page break
    p_h2 = doc.add_heading("Điều 1. Phạm vi áp dụng", level=2)
    doc.add_paragraph("Áp dụng cho toàn hệ thống chi nhánh và phòng giao dịch VietABank.")

    # Interleaved table
    tbl = doc.add_table(rows=2, cols=2)
    tbl.cell(0, 0).text = "Chỉ tiêu"
    tbl.cell(0, 1).text = "Giá trị"
    tbl.cell(1, 0).text = "Hạn mức"
    tbl.cell(1, 1).text = "500 triệu VND"

    # Explicit Word page break before next heading
    p_break = doc.add_paragraph()
    r_br = p_break.add_run()
    br = OxmlElement("w:br")
    br.set(qn("w:type"), "page")
    r_br._r.append(br)

    # Numbered bold heading with <w:tab/> (mimicking real Vietnamese Word docs)
    p_num = doc.add_paragraph()
    r1 = p_num.add_run("I.")
    r1.bold = True
    r_tab = p_num.add_run()
    r_tab._r.append(OxmlElement("w:tab"))
    r2 = p_num.add_run("Tổng quan sản phẩm bảo lãnh")
    r2.bold = True
    doc.add_paragraph("Mô tả chi tiết điều kiện bảo lãnh dành cho khách hàng doanh nghiệp.")

    # Form fill-in blank that MUST NOT be a heading
    p_blank = doc.add_paragraph()
    rb = p_blank.add_run("A. Số liệu Ngân hàng ……")
    rb.bold = True

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _build_sample_pdf_with_toc_and_split_numbers() -> bytes:
    pdf = fitz.open()

    # Page 1: split number line ("1." on line 1, title on line 2) + non-bold sub-clause prose
    p1 = pdf.new_page()
    p1.insert_text((72, 72), "1.", fontname="hebo", fontsize=12)
    p1.insert_text((72, 92), "Pham vi dieu chinh", fontname="hebo", fontsize=12)
    p1.insert_text((72, 118), "1.1. Quy dinh nay ap dung cho toan bo don vi kinh doanh va chi nhanh.", fontname="helv", fontsize=11)

    # Page 2: embedded bookmark heading
    p2 = pdf.new_page()
    p2.insert_text((72, 72), "2. Nguyen tac thuc hien", fontname="hebo", fontsize=12)
    p2.insert_text((72, 98), "Moi giao dich phai duoc kiem soat hai cap theo quy dinh.", fontname="helv", fontsize=11)

    pdf.set_toc([
        [1, "1. Pham vi dieu chinh", 1],
        [1, "2. Nguyen tac thuc hien", 2],
    ])
    data = pdf.tobytes()
    pdf.close()
    return data


def test_docx_preserves_newlines_headings_tables_and_pages():
    docx_bytes = _build_sample_docx()
    pages, ocr_used = extract_pages("quy_dinh_test.docx", docx_bytes)
    assert ocr_used is False
    assert len(pages) == 2

    chunks = chunk_pages(pages, mode="HYBRID")
    titles = [c["section_title"] for c in chunks]

    # Fake TOC line & fill-in blank must NOT become headings
    assert not any("............" in t for t in titles)
    assert not any("Số liệu Ngân hàng" in t for t in titles)

    # Real headings must be extracted on their true pages
    assert any("Chương I: Quy định chung" in t for t in titles)
    dieu1 = next(c for c in chunks if "Điều 1. Phạm vi áp dụng" in c["section_title"])
    assert dieu1["page_number"] == 1
    assert "Hạn mức | 500 triệu VND" in dieu1["content"]
    assert "\n" in dieu1["content"]

    roman = next(c for c in chunks if "I. Tổng quan sản phẩm bảo lãnh" in c["section_title"])
    assert roman["page_number"] == 2


def test_pdf_merges_split_numbers_reads_toc_and_skips_prose_clauses():
    pdf_bytes = _build_sample_pdf_with_toc_and_split_numbers()
    pages, ocr_used = extract_pages("quy_che_test.pdf", pdf_bytes)
    assert ocr_used is False
    assert len(pages) == 2

    chunks = chunk_pages(pages, mode="HYBRID")
    titles = [c["section_title"] for c in chunks]

    assert any("1. Pham vi dieu chinh" in t for t in titles)
    sec2 = next(c for c in chunks if "2. Nguyen tac thuc hien" in c["section_title"])
    assert sec2["page_number"] == 2
    # Non-bold prose clause 1.1 must stay inside section 1, not split as a fake heading
    assert not any(t.startswith("1.1.") for t in titles)


def test_hybrid_chunker_tracks_page_number_across_long_multi_page_section():
    p1_words = " ".join(f"tu{i}" for i in range(320))
    p2_words = " ".join(f"sau{i}" for i in range(320))
    pages = [
        {"page": 1, "text": f"Điều 1. Quy định dài\n{p1_words}"},
        {"page": 2, "text": p2_words},
    ]
    chunks = chunk_pages(pages, mode="HYBRID")
    assert len(chunks) >= 2
    assert chunks[0]["section_title"] == "Điều 1. Quy định dài"
    assert chunks[0]["page_number"] == 1
    assert "(Phần 2)" in chunks[1]["section_title"]
    assert chunks[1]["page_number"] == 2


def test_docx_extracts_heading1_with_colon_outline_lvl_and_spec_table_banners():
    doc = DocxDocument()
    doc.add_heading("PL05.2021.SOL.2026(1): Hướng dẫn cấp bảo lãnh cho KH là nhà thầu liên danh", level=1)
    doc.add_paragraph("Nội dung hướng dẫn bảo lãnh cho nhà thầu liên danh.")

    # Custom paragraph with <w:outlineLvl val="1"/> and bold title
    p_ol = doc.add_paragraph()
    ppr = p_ol._p.get_or_add_pPr()
    ol = OxmlElement("w:outlineLvl")
    ol.set(qn("w:val"), "1")
    ppr.append(ol)
    r_ol = p_ol.add_run("2. Nguyên tắc phát hành bảo lãnh")
    r_ol.bold = True
    doc.add_paragraph("Phát hành bảo lãnh tuân thủ quy định của VietABank.")

    # 3-column banking spec table with merged banner rows
    tbl = doc.add_table(rows=7, cols=3)
    headers = ["STT", "Tiêu chí", "Nội dung chi tiết"]
    for ci, h in enumerate(headers):
        tbl.cell(0, ci).text = h
    # Merged banner row 1: ["1", "Cam kết bảo lãnh", "Cam kết bảo lãnh"]
    tbl.cell(1, 0).text = "1"
    merged_cell = tbl.cell(1, 1).merge(tbl.cell(1, 2))
    merged_cell.text = "Cam kết bảo lãnh"
    for r in merged_cell.paragraphs[0].runs:
        r.bold = True
    for ri in range(2, 7):
        tbl.cell(ri, 0).text = f"1.{ri - 1}"
        tbl.cell(ri, 1).text = f"Tiêu chí {ri - 1}"
        tbl.cell(ri, 2).text = f"Chi tiết áp dụng cho tiêu chí {ri - 1}."

    buf = io.BytesIO()
    doc.save(buf)

    pages, _ = extract_pages("bao_lanh_spec.docx", buf.getvalue())
    chunks = chunk_pages(pages, mode="HYBRID")
    titles = [c["section_title"] for c in chunks]

    assert any("PL05.2021.SOL.2026(1): Hướng dẫn" in t for t in titles)
    assert any("2. Nguyên tắc phát hành bảo lãnh" in t for t in titles)
    assert any("1. Cam kết bảo lãnh" in t for t in titles)


def test_garbled_pdf_text_heuristic_detects_corrupt_encoding_and_legacy_ocr():
    clean_vi = (
        "QUY CHẾ AN TOÀN, BẢO MẬT HỆ THỐNG THÔNG TIN\n"
        "Điều 1. Phạm vi điều chỉnh và đối tượng áp dụng cho toàn hệ thống Ngân hàng TMCP Việt Á."
    )
    broken_tounicode = "ĈI ӄU KI ӊN ĈI ӄU KHO ҦN PHÁT HÀNH VÀ S Ӱ D ӨNG TH Ҿ TR Ҧ TRѬ ӞC ONLINE"
    broken_legacy_ocr = (
        "LPBankev Dan vi: HOi clang Quan tr.! SO: 2216/2025/QC-HDQT "
        "Q1TY CHI AN TOAN, BAO 10.T HE THONG THONG TIN 3. Quy dinh ve phin loci &Ong tin va he thOng thOng tin"
    )

    assert _is_garbled_pdf_text(clean_vi) is False
    assert _is_garbled_pdf_text(broken_tounicode) is True
    assert _is_garbled_pdf_text(broken_legacy_ocr) is True
