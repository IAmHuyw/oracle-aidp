"""Citations must point at the exact words of the source that support each statement."""

import unicodedata

import pytest

from services.citation_service import build_citations, strip_marks

FEES = {
    "chunk_id": 11, "doc_id": 1, "doc_code": "KC-1/2026", "title": "Biểu phí", "section_title": "Điều 4", "page": 2,
    "full_content": "Điều 4. Phí chuyển tiền\nMiễn phí chuyển tiền dưới 1.000.000 đồng.\n"
    "Giao dịch từ 1.000.000 đồng trở lên thu phí 0,05% số tiền, tối đa 500.000 đồng.\nKhách hàng ưu tiên được hoàn phí.",
}
CLAIMS = {
    "chunk_id": 12, "doc_id": 2, "doc_code": "KC-2/2026", "title": "Khiếu nại", "section_title": "Điều 9", "page": 7,
    "full_content": "Điều 9. Tra soát\nThời hạn tra soát giao dịch nhầm lẫn là 30 ngày làm việc kể từ ngày\ntiếp nhận yêu cầu của khách hàng.\nĐơn vị xử lý: Trung tâm thẻ.",
}
HITS = [FEES, CLAIMS]


def test_quote_is_the_verbatim_sentence_behind_each_statement():
    text, cites = build_citations(
        "- Từ 1 triệu trở lên thu phí **0,05%**, tối đa 500,000 đồng [S11].\n- Tra soát trong 30 ngày làm việc [S12].", HITS
    )
    assert text == "- Từ 1 triệu trở lên thu phí **0,05%**, tối đa 500,000 đồng[1].\n- Tra soát trong 30 ngày làm việc[2]."
    assert cites[0]["quote"] == "Giao dịch từ 1.000.000 đồng trở lên thu phí 0,05% số tiền, tối đa 500.000 đồng."
    assert cites[1]["quote"].startswith("Thời hạn tra soát") and "khách hàng." in cites[1]["quote"]  # wrapped line kept whole
    assert all(c["quote"] in h["full_content"] for c, h in zip(cites, HITS))
    assert cites[0]["verified"] and cites[1]["verified"] and cites[1]["page"] == 7


def test_wrong_source_is_moved_to_the_passage_that_supports_the_statement():
    _, cites = build_citations("Thời hạn tra soát giao dịch nhầm lẫn là 30 ngày làm việc [S11].", HITS)
    assert [c["chunk_id"] for c in cites] == [12] and cites[0]["verified"]


def test_figure_missing_from_every_source_is_flagged():
    _, cites = build_citations("Thời hạn tra soát giao dịch nhầm lẫn là 45 ngày làm việc [S12].", HITS)
    assert cites[0]["verified"] is False and cites[0]["issue"] == "figure"
    _, cites = build_citations("Cán bộ nên chủ động gọi điện chăm sóc khách hàng thân thiết [S12].", HITS)
    assert cites[0]["verified"] is False and cites[0]["issue"] == "wording"  # advice, not a wrong figure


def test_same_sentence_keeps_one_number_and_unknown_tags_disappear():
    text, cites = build_citations("Tra soát trong 30 ngày làm việc [S12].\nHạn tra soát 30 ngày làm việc [S12]. Ghi chú [S99].", HITS)
    assert text.count("[1]") == 2 and len(cites) == 1 and "S99" not in text


def test_document_code_form_table_rows_and_links():
    text, cites = build_citations(
        "| Mục | Giá trị |\n|---|---|\n| Thời hạn tra soát | 30 ngày làm việc | [KC-2/2026 (v1) · tr.7]\nXem [trang web](https://a.vn) và [ghi chú].",
        HITS,
    )
    assert cites[0]["chunk_id"] == 12 and "[trang web](https://a.vn)" in text and "[ghi chú]" in text


def test_untagged_statement_is_attributed_but_refusal_is_not():
    text, cites = build_citations("Thời hạn tra soát giao dịch nhầm lẫn là 30 ngày làm việc.", HITS)
    assert text.endswith("[1]") and cites[0]["chunk_id"] == 12
    assert build_citations("Tài liệu được cung cấp chưa đủ thông tin để trả lời câu hỏi này.", HITS)[1] == []
    assert build_citations("Xin chào [1]", []) == ("Xin chào [1]", [])


def test_quote_does_not_run_into_the_neighbouring_passage():
    hit = {**CLAIMS, "full_content": "Phí tra soát là 20.000 đồng.\n\n[Ngữ cảnh đoạn liền kề]\nThời hạn tra soát là 30 ngày."}
    _, cites = build_citations("Phí tra soát là 20.000 đồng, thời hạn tra soát 30 ngày [S12].", [hit])
    assert "Ngữ cảnh" not in cites[0]["quote"]


def test_marks_are_removed_for_memory():
    assert strip_marks("Phí 0,05%[1][2]. Hạn 30 ngày[3].") == "Phí 0,05%. Hạn 30 ngày."


def test_figure_in_another_table_cell_is_quoted_with_its_row():
    body = (
        "Phòng thẩm định\n- Cán bộ của Phòng thẩm định kiểm tra và phản hồi qua hệ thống trình ký cho\n"
        "Phòng KDT&NHS hoặc chuyển bước trên hệ thống nếu Danh sách thỏa điều kiện.\n"
        "- Không chịu trách nhiệm đối với các nội dung không có trong hồ sơ, chứng từ đối chiếu.\n- Lưu hồ sơ theo quy định.\n- Chuyển bước 5.\n02 ngày làm việc\nPhê duyệt danh sách"
    )
    _, cites = build_citations("Phòng thẩm định kiểm tra và phản hồi qua hệ thống trình ký trong 02 ngày làm việc [S5].", [{"chunk_id": 5, "full_content": body}])
    first, second = cites[0]["quote_parts"]
    assert first["text"].endswith("trình ký cho\nPhòng KDT&NHS hoặc chuyển bước trên hệ thống nếu Danh sách thỏa điều kiện.")
    assert second["text"] == "02 ngày làm việc" and cites[0]["verified"]
    assert all(body[p["start"] :].startswith(p["text"]) for p in cites[0]["quote_parts"])


def test_statement_that_only_names_the_document_is_not_flagged():
    hit = {**CLAIMS, "doc_title": "Quy dinh tra soat khieu nai giao dich the"}
    _, cites = build_citations("Quy định tra soát khiếu nại giao dịch thẻ [S12]: ", [hit])
    assert cites[0]["verified"] and cites[0]["chunk_id"] == 12
    hit["effective_from"] = "2026-06-05"
    text = "Văn bản áp dụng: Quy định tra soát khiếu nại giao dịch thẻ, có hiệu lực từ ngày {} [S12]."
    assert build_citations(text.format("05/06/2026"), [hit])[1][0]["verified"]
    assert not build_citations(text.format("09/07/2026"), [hit])[1][0]["verified"]


def test_table_rows_are_quoted_one_by_one():
    rows = "\n".join(f"Dịch vụ chuyển tiền quốc tế số {i} | {i}000 đồng mỗi lần | Áp dụng nhóm khách hàng {i}" for i in range(30, 50))
    _, cites = build_citations("Dịch vụ chuyển tiền quốc tế số 45 có phí 45000 đồng [S6].", [{"chunk_id": 6, "full_content": rows}])
    assert cites[0]["quote"] == "Dịch vụ chuyển tiền quốc tế số 45 | 45000 đồng mỗi lần | Áp dụng nhóm khách hàng 45"


CARDS = "Hạn mức tín dụng của thẻ vàng là 300 triệu đồng.\nHạn mức tín dụng của thẻ chuẩn là 50 triệu đồng."


@pytest.mark.parametrize(
    "source, claim, issue",
    [
        ("Khách hàng không được phép rút tiền mặt tại quầy.", "Khách hàng được phép rút tiền mặt tại quầy", "negation"),
        ("Khách hàng được phép rút tiền mặt tại quầy.", "Khách hàng không được phép rút tiền mặt tại quầy", "negation"),
        (CARDS, "Hạn mức tín dụng của thẻ vàng là 300 tỷ đồng", "figure"),
        (CARDS, "Hạn mức tín dụng của thẻ vàng là 50 triệu đồng", "other_figure"),
        (CARDS, "Hạn mức tín dụng của thẻ vàng là 300 triệu đồng", None),
        ("Thời hạn trả nợ là 60 ngày kể từ ngày sao kê.", "Thời hạn trả nợ là 60 tháng kể từ ngày sao kê", "figure"),
        ("Quy định có hiệu lực từ ngày 05/06/2026.", "Quy định có hiệu lực từ ngày 06/05/2026", "figure"),
        ("Quy định có hiệu lực từ ngày 05/06/2026.", "Quy định có hiệu lực từ ngày 5/6/2026", None),
        ("Miễn phí chuyển tiền dưới 1.000.000 đồng.", "Miễn phí chuyển tiền dưới 1 triệu đồng", None),
        ("Lãi suất tiết kiệm kỳ hạn dài là 7,5%/năm.", "Lãi suất tiết kiệm kỳ hạn dài là 7,50%/năm", None),
        ("Hồ sơ gồm giấy đề nghị, căn cước công dân, sao kê lương.", "Hồ sơ gồm 3 loại: giấy đề nghị, căn cước công dân, sao kê lương", None),
        ("Chuyên viên kiểm tra hồ sơ của khách hàng.", "Bước 2: Chuyên viên kiểm tra hồ sơ của khách hàng", None),
        ("Hạng thẻ | Hạn mức (triệu đồng)\nThẻ vàng | 300", "Hạn mức thẻ vàng 300 triệu đồng", None),
        ("Thời hạn hiệu lực danh sách tối đa 30 ngày.", "Thời hạn hiệu lực danh sách không quá 30 ngày", None),
    ],
)
def test_statement_is_checked_for_figures_units_and_denials(source, claim, issue):
    _, cites = build_citations(f"{claim} [S1].", [{"chunk_id": 1, "full_content": source}])
    assert cites[0]["issue"] == issue and cites[0]["verified"] is (issue is None)


def test_figure_taken_from_the_question_is_not_verified():
    hits = [{"chunk_id": 1, "full_content": CARDS}]
    answer = "Hạn mức tín dụng của thẻ vàng là 500 triệu đồng [S1]."
    _, cites = build_citations(answer, hits, question="Hạn mức thẻ vàng có phải 500 triệu không?")
    assert cites[0]["issue"] == "question_figure" and not cites[0]["verified"]


def test_wrong_statement_does_not_flag_the_right_one_from_the_same_sentence():
    text, cites = build_citations(
        "Hạn mức tín dụng của thẻ vàng là 300 triệu đồng [S1].\nHạn mức tín dụng của thẻ vàng là 900 triệu đồng [S1].", [{"chunk_id": 1, "full_content": CARDS}]
    )
    assert "[1]" in text and "[2]" in text and [c["verified"] for c in cites] == [True, False]


def test_each_table_cell_is_checked_on_its_own():
    hits = [
        {"chunk_id": 4, "full_content": "Hạn mức mỗi ngày của thẻ vàng là 70 triệu đồng."},
        {"chunk_id": 5, "full_content": "Hạn mức mỗi ngày của thẻ chuẩn là 50 triệu đồng."},
    ]
    _, cites = build_citations("| Hạn mức mỗi ngày | 50 triệu [S5] | 70 triệu [S4] |", hits)
    assert [(c["chunk_id"], c["verified"]) for c in cites] == [(5, True), (4, True)]


def test_marks_leave_bold_text_and_code_alone():
    text, _ = build_citations("**Phí chuyển tiền 0,05% [S11], tối đa 500.000 đồng.** Xem `a[1]` và khoản [1] của hợp đồng.", HITS)
    assert text == "**Phí chuyển tiền 0,05%, tối đa 500.000 đồng.**[1] Xem `a[1]` và khoản [1] của hợp đồng."


def test_other_tag_spellings():
    for tag in ("(S12)", "【S12】", "[[S12]]", "[S12, S12]"):
        text, cites = build_citations(f"Thời hạn tra soát là 30 ngày làm việc {tag}.", HITS)
        assert text == "Thời hạn tra soát là 30 ngày làm việc[1]." and cites[0]["chunk_id"] == 12
    assert build_citations("Điện thoại [Samsung S24] trả góp [S1", HITS)[0] == "Điện thoại [Samsung S24] trả góp"


def test_decomposed_unicode_source_is_matched_and_offsets_fit_the_returned_text():
    hit = {**CLAIMS, "full_content": unicodedata.normalize("NFD", CLAIMS["full_content"])}
    _, cites = build_citations("Thời hạn tra soát là 30 ngày làm việc [S12].", [hit])
    part = cites[0]["quote_parts"][0]
    assert cites[0]["verified"] and cites[0]["full_content"][part["start"] :].startswith(part["text"])


def test_long_document_name_in_front_does_not_flag_the_statement():
    hit = {**CLAIMS, "doc_title": "Quy dinh tra soat khieu nai giao dich the danh cho khach hang ca nhan"}
    claim = "Trong quy định tra soát khiếu nại giao dịch thẻ dành cho khách hàng cá nhân, đơn vị xử lý là {} [S12]."
    assert build_citations(claim.format("Trung tâm thẻ"), [hit])[1][0]["verified"]
    assert not build_citations(claim.format("Phòng pháp chế tại Hội sở"), [hit])[1][0]["verified"]


def test_forgotten_tag_on_a_figure_is_added_in_reading_order():
    text, cites = build_citations(
        "| Mục | Mức |\n|---|---|\n| Phí giao dịch từ 1.000.000 đồng trở lên | 0,05% số tiền |\n\nTra soát trong 30 ngày làm việc [S12].\nKhách hàng có số dư 7.000.000 đồng tại chi nhánh Hà Nội.", HITS
    )
    assert "| 0,05% số tiền[1] |" in text and text.count("[2]") == 1 and "Hà Nội." in text
    assert [(c["index"], c["chunk_id"]) for c in cites] == [(1, 11), (2, 12)]


def test_rule_with_its_exception_is_not_a_denial():
    source = "ĐVKD xin ý kiến tư vấn của Phòng Pháp chế trước khi phát hành (trường hợp theo mẫu thì không cần xin tư vấn)."
    _, cites = build_citations("ĐVKD phải xin ý kiến tư vấn của Phòng Pháp chế trước khi phát hành [S1].", [{"chunk_id": 1, "full_content": source}])
    assert cites[0]["verified"]
