"""Rule-based incident detection for Smart Notes (QA-03, QA-17, BA-05, BA-08)."""

import pytest

from app.modules.care.incident_signals import detect


@pytest.mark.parametrize("text", [
    "Khách bị nuốt thẻ tại ATM, bị trừ 5 triệu, rất bức xúc",
    "Khách bị nuốt thẻ ở ATM Cầu Giấy",
    "khach bi nuot the tai ATM",
    "KHACH BI NUOT THE",
    "Thẻ của khách bị nuốt tối qua",
    "ATM trừ tiền nhưng không nhả tiền",
    "khach rut tien nhung khong ra tien",
    "Khách khiếu nại phí thường niên",
    "Khách không hiểu sao bị trừ tiền",
    "Khách không những bị nuốt thẻ mà còn bị trừ tiền",
    "Không bị nuốt thẻ nhưng bị trừ 5 triệu",
    "Khách đã nhận lại thẻ nhưng bị trừ 2 triệu",
    "Khách chưa nhận lại thẻ sau khi bị nuốt thẻ",
    "Khách hỏi đã nhận lại thẻ chưa, thẻ bị nuốt hôm qua",
    "Đã nhận lại thẻ tuần trước. Hôm nay lại bị nuốt thẻ",
    "Không có khiếu nại. Khách bị nuốt thẻ.",
    "Khách bị nuốt thẻ, chưa được xử lý xong",
    "Thẻ không hiểu sao bị nuốt",
    "Thẻ không biết vì sao bị nuốt",
    "Thẻ bị máy ATM nuốt mất",
    "ATM nuốt không trả thẻ",
    "Thẻ của khách, máy nuốt luôn",
    "Khách nói thẻ ATM bị kẹt trong máy",
    "Máy ATM giữ mất thẻ của khách",
    "Khách bị trừ tiền, ngân hàng đã hoàn một phần tiền",
    "Khách bị trừ tiền, đã hoàn chưa đủ tiền",
    "Khách lo thẻ bị nuốt nên hỏi trước cách xử lý",  # a worry reads like a fact: blocked rather than missed
])
def test_incident(text):
    assert detect(text)["level"] == "INCIDENT", detect(text)


@pytest.mark.parametrize("text", [
    "Khách rất bức xúc vì chờ lâu",
    "Khách yêu cầu khoá thẻ",
    "Thẻ tín dụng của khách bị lỗi",
    "khach yeu cau khoa the",
    "Khách chưa hài lòng với cách phục vụ",
    "khach phan anh ve thai do nhan vien",
])
def test_verify(text):
    assert detect(text)["level"] == "VERIFY", detect(text)


@pytest.mark.parametrize("text", [
    "", None,
    "Khách hỏi lãi suất tiết kiệm 6 tháng",
    "không có khiếu nại hay sự cố gì",
    "Không có khiếu nại, sự cố gì",
    "khong co khieu nai hay su co gi",
    "khách hỏi biểu phí, không có khiếu nại gì",
    "Khách không bị nuốt thẻ",
    "Thẻ không bị nuốt",
    "the khong bi nuot",
    "Thẻ chưa bị nuốt lần nào",
    "Thẻ của khách chưa từng bị nuốt",
    "Thẻ của khách không hề bị máy nuốt",
    "Máy không nuốt thẻ",
    "Thẻ ATM không bị kẹt",
    "Khách chưa từng bị lừa đảo",
    "Khách đã nhận lại thẻ",
    "Khách bị nuốt thẻ tuần trước, nay đã nhận lại thẻ",
    "Khách đã nhận lại thẻ sau khi bị nuốt thẻ",
    "Đã xử lý xong sự cố nuốt thẻ, khách hài lòng",
    "Khách từng khiếu nại phí. Vụ việc đã giải quyết xong.",
    "Khách đã nhận thẻ mới, dùng tốt, rất hài lòng",
    "Khách thật sự có nhu cầu vay mua nhà mặt tiền",
    "Khach that su co nhu cau mua nha mat tien",
    "Gặp anh Phan Anh Tuấn tư vấn thẻ",
])
def test_no_incident(text):
    assert detect(text) == {"level": None, "matched": []}


def test_matched_names_the_phrases():
    assert detect("khach bi nuot the, rat buc xuc")["matched"] == ["bị nuốt", "bức xúc"]
