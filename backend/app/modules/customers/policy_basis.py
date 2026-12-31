"""The rule behind each kind of sales block. Only this file quotes the regulation; a test compares every quote with the PDF."""

from __future__ import annotations

from typing import Any, Dict, Optional

DOC_CODE = "VAB-CSKH-C360-2026-01"
DOC_TITLE = "Cẩm nang quy định sản phẩm, quy trình xử lý sự cố thẻ và chính sách Next Best Offer / Next Best Action"
DEMO_NOTICE = "Quy định mẫu cho bản demo, chưa phải văn bản ngân hàng ban hành"

# sales_block_kind: (article, clause, page, quote)
_RULES = {
    "incident": (
        "Điều 11", "khoản 1", 4,
        "Khi hồ sơ khách hàng tồn tại bất kỳ sự cố/khiếu nại mức độ cao nào đang ở trạng thái STATUS: OPEN (bao gồm: sự cố "
        "nuốt thẻ ATM, rút tiền không nhả tiền nhưng trừ tài khoản, khiếu nại giao dịch/phí chưa đóng), hệ thống Gold "
        "Customer 360 BẮT BUỘC bật cờ SALES_SUPPRESSED = TRUE.",
    ),
    "cooling": (
        "Điều 12", "khoản 1", 4,
        "Đã qua thời gian hạ nhiệt tối thiểu 48 giờ tính từ thời điểm đóng sự cố mà không phát sinh khiếu nại bổ sung.",
    ),
    "card": ("Điều 12", "khoản 1", 4, "khách hàng đã nhận lại/cấp lại thẻ thành công"),
    "followup": (
        "Điều 12", "khoản 2", 4,
        "Chỉ khi khách hàng xác nhận hài lòng mới tiếp tục nối lại tư vấn sản phẩm NBO phù hợp",
    ),
}


def policy_basis(kind: Optional[str]) -> Optional[Dict[str, Any]]:
    if not kind:
        return None
    article, clause, page, excerpt = _RULES[kind]
    return {
        "doc_code": DOC_CODE, "doc_title": DOC_TITLE, "article": article, "clause": clause, "page": page,
        "excerpt": excerpt, "is_demo": True, "notice": DEMO_NOTICE,
    }


def citation(kind: str, basis: Optional[dict] = None) -> str:
    if basis and basis.get("unavailable"):
        return basis["notice"]
    if basis and basis.get("version_id") and not basis.get("is_demo"):
        return f"Căn cứ: {basis['clause']}, {basis['doc_code']} (KBM {basis['version_id']})."
    article, clause, page, _ = _RULES[kind]
    return f"Căn cứ: {article} {clause}, trang {page}, {DOC_CODE} (quy định mẫu cho bản demo)."
