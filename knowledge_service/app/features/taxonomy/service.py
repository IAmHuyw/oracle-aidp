"""Taxonomy & Reference Dictionary Service (DB-driven, cycle-safe, deprecate-only)."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from fastapi import HTTPException
from psycopg import errors as pg_errors

from app.database.db import get_conn
from app.database.security import require_kbm_admin

TAXONOMY_TABLES: Dict[str, Dict[str, Any]] = {
    "business_domains": {
        "table": "kb_business_domains",
        "has_parent": True,
        "extra_cols": [],
        "ref_checks": [
            ("kb_document_domains", "domain_id"),
            ("kb_business_topics", "domain_id"),
            ("kb_business_domains", "parent_id"),
        ],
    },
    "business_topics": {
        "table": "kb_business_topics",
        "has_parent": True,
        "extra_cols": ["domain_id"],
        "ref_checks": [
            ("kb_document_topics", "topic_id"),
            ("kb_business_topics", "parent_id"),
        ],
    },
    "knowledge_types": {
        "table": "kb_knowledge_types",
        "has_parent": False,
        "extra_cols": [],
        "ref_checks": [("kb_documents", "primary_knowledge_type_id")],
    },
    "document_types": {
        "table": "kb_document_types",
        "has_parent": False,
        "extra_cols": ["doc_group"],
        "ref_checks": [("kb_documents", "document_type_id")],
    },
    "organization_units": {
        "table": "kb_organization_units",
        "has_parent": True,
        "extra_cols": ["unit_type"],
        "ref_checks": [
            ("kb_document_units", "unit_id"),
            ("kb_organization_units", "parent_id"),
        ],
    },
    "applicability_scopes": {
        "table": "kb_applicability_scopes",
        "has_parent": True,
        "extra_cols": ["scope_type"],
        "ref_checks": [
            ("kb_document_applicability", "scope_id"),
            ("kb_applicability_scopes", "parent_id"),
        ],
    },
    "security_classifications": {
        "table": "kb_security_classifications",
        "has_parent": False,
        "extra_cols": ["rank"],
        "ref_checks": [("kb_documents", "security_classification_id")],
    },
}

CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9_\-]{1,63}$")
VALID_TAXONOMY_STATUSES = {"ACTIVE", "DEPRECATED", "INACTIVE"}

# Starter VietABank POC/Dev Taxonomy (all manageable via DB/UI without code changes)
DEFAULT_DOMAINS = [
    ("DOM_CREDIT", "Tín dụng", "Cho vay, bảo lãnh, hạn mức tín dụng KHCN & KHDN", 10),
    ("DOM_DEPOSIT", "Huy động vốn", "Tiền gửi tiết kiệm, tiền gửi có kỳ hạn, chứng chỉ tiền gửi", 20),
    ("DOM_PAYMENT", "Thanh toán & Thẻ", "Tài khoản thanh toán, thẻ tín dụng/ghi nợ, thanh toán song phương", 30),
    ("DOM_CUSTOMER", "Khách hàng & CSKH", "Phân khúc khách hàng, chăm sóc khách hàng, tra soát khiếu nại", 40),
    ("DOM_RISK", "Quản trị rủi ro", "Rủi ro tín dụng, rủi ro hoạt động, kiểm soát nội bộ", 50),
    ("DOM_LEGAL_COMPLIANCE", "Pháp lý & Tuân thủ", "Quy định pháp luật, tuân thủ, bảo vệ dữ liệu cá nhân", 60),
    ("DOM_OPERATIONS", "Vận hành ngân hàng", "Quy trình vận hành, hạch toán, phối hợp thu NSNN", 70),
    ("DOM_DIGITAL_BANKING", "Ngân hàng số", "eKYC, Smart OTP, Mobile/Internet Banking", 80),
    ("DOM_TECHNOLOGY", "Công nghệ thông tin", "An toàn bảo mật HTTT, truy cập từ xa, sao lưu phục hồi", 90),
    ("DOM_FINANCE", "Tài chính & Biểu phí", "Biểu lãi suất, biểu phí dịch vụ, tài chính kế toán", 100),
    ("DOM_HR_ADMIN", "Nhân sự & Hành chính", "Nội quy lao động, đào tạo, quản trị hành chính", 110),
]

DEFAULT_TOPICS = [
    ("DOM_CREDIT", "TOP_GUARANTEE", "Bảo lãnh doanh nghiệp", 10),
    ("DOM_CREDIT", "TOP_PREAPPROVED_CARD", "Phê duyệt trước thẻ tín dụng", 20),
    ("DOM_CREDIT", "TOP_RETAIL_LOAN", "Cho vay khách hàng cá nhân", 30),
    ("DOM_DEPOSIT", "TOP_SAVINGS_TERM", "Tiền gửi tiết kiệm & có kỳ hạn", 10),
    ("DOM_DEPOSIT", "TOP_BASE_RATE", "Biểu lãi suất cơ sở", 20),
    ("DOM_PAYMENT", "TOP_CARD_TERMS", "Điều kiện điều khoản thẻ", 10),
    ("DOM_PAYMENT", "TOP_CORP_ACCOUNT", "Tài khoản thanh toán tổ chức", 20),
    ("DOM_PAYMENT", "TOP_BILL_AUTOPAY", "Thanh toán hóa đơn tự động", 30),
    ("DOM_OPERATIONS", "TOP_TAX_TREASURY", "Thu NSNN & Kho bạc Nhà nước", 10),
    ("DOM_DIGITAL_BANKING", "TOP_EKYC_OTP", "eKYC & Smart OTP", 10),
    ("DOM_DIGITAL_BANKING", "TOP_EBANKING_TERMS", "Điều khoản Ngân hàng điện tử", 20),
    ("DOM_TECHNOLOGY", "TOP_INFOSEC", "An toàn bảo mật hệ thống thông tin", 10),
    ("DOM_TECHNOLOGY", "TOP_REMOTE_ACCESS", "Quản lý truy cập từ xa", 20),
    ("DOM_TECHNOLOGY", "TOP_BACKUP_DR", "Sao lưu & Phục hồi dữ liệu", 30),
    ("DOM_CUSTOMER", "TOP_CSKH_INCIDENT", "Chăm sóc khách hàng & Xử lý sự cố", 10),
]

DEFAULT_KNOWLEDGE_TYPES = [
    ("POLICY", "Chính sách", "Định hướng, nguyên tắc, chính sách ngân hàng", 10),
    ("REGULATION", "Quy định", "Yêu cầu, quy tắc bắt buộc áp dụng", 20),
    ("PROCEDURE", "Quy trình", "Trình tự, các bước thực hiện nghiệp vụ", 30),
    ("GUIDELINE", "Hướng dẫn", "Hướng dẫn thao tác, hướng dẫn sử dụng dịch vụ", 40),
    ("PRODUCT", "Kiến thức sản phẩm", "Thông tin, điều kiện, đặc tính, biểu lãi suất sản phẩm", 50),
    ("FAQ", "Hỏi đáp", "Câu hỏi thường gặp và giải đáp nhanh", 60),
    ("CASE_STUDY", "Tình huống nghiệp vụ", "Tình huống thực tế và cách xử lý", 70),
    ("BEST_PRACTICE", "Kinh nghiệm tốt", "Phương pháp đã được kiểm chứng", 80),
    ("TRAINING", "Đào tạo", "Nội dung đào tạo, học tập nội bộ", 90),
    ("REFERENCE", "Tham khảo", "Tài liệu tham khảo, biểu mẫu đính kèm", 100),
]

DEFAULT_DOCUMENT_TYPES = [
    ("DECISION", "Quyết định", "Văn bản nội bộ", 10),
    ("CHARTER", "Quy chế", "Văn bản nội bộ", 20),
    ("REGULATION_DOC", "Quy định", "Văn bản nội bộ", 30),
    ("PROCEDURE_DOC", "Quy trình", "Văn bản nội bộ", 40),
    ("NOTICE", "Thông báo", "Văn bản điều hành", 50),
    ("GUIDELINE_DOC", "Hướng dẫn", "Tài liệu nghiệp vụ", 60),
    ("TERMS_CONDITIONS", "Điều kiện & Điều khoản", "Hồ sơ / Biểu mẫu", 70),
    ("RATE_FEE_SCHEDULE", "Biểu phí / Biểu lãi suất", "Hồ sơ / Biểu mẫu", 80),
    ("FORM_TEMPLATE", "Biểu mẫu", "Hồ sơ / Biểu mẫu", 90),
    ("PRODUCT_GUIDE", "Tài liệu sản phẩm", "Tài liệu nghiệp vụ", 100),
]

DEFAULT_ORG_UNITS = [
    ("TOAN_HANG", "Toàn hàng VietABank", "HOI_SO", None, 10),
    ("NHBL", "Khối Ngân hàng Bán lẻ (NHBL)", "KHOI", "TOAN_HANG", 20),
    ("NHDN", "Khối Ngân hàng Doanh nghiệp (NHDN)", "KHOI", "TOAN_HANG", 30),
    ("KCNTT", "Khối Công nghệ Thông tin (KCNTT)", "KHOI", "TOAN_HANG", 40),
    ("KVH", "Khối Vận hành (KVH)", "KHOI", "TOAN_HANG", 50),
    ("QTRR", "Khối Quản trị Rủi ro (QTRR)", "KHOI", "TOAN_HANG", 60),
]

DEFAULT_APPLICABILITY_SCOPES = [
    ("ORGANIZATION", "SCOPE_BANKWIDE", "Toàn ngân hàng", "Áp dụng cho toàn hệ thống Hội sở và mạng lưới", 10),
    ("ORGANIZATION", "SCOPE_HEAD_OFFICE", "Hội sở chính", "Áp dụng cho các đơn vị tại Hội sở chính", 20),
    ("ORGANIZATION", "SCOPE_BRANCH_NETWORK", "Mạng lưới Chi nhánh / PGD", "Áp dụng tại các Chi nhánh và Phòng giao dịch", 30),
    ("BUSINESS", "SCOPE_RETAIL_BIZ", "Nghiệp vụ Bán lẻ", "Hoạt động kinh doanh và dịch vụ bán lẻ", 40),
    ("BUSINESS", "SCOPE_CORP_BIZ", "Nghiệp vụ Doanh nghiệp", "Hoạt động kinh doanh và tín dụng doanh nghiệp", 50),
    ("BUSINESS", "SCOPE_IT_OPS", "Vận hành & CNTT", "Hệ thống công nghệ thông tin và vận hành tập trung", 60),
    ("CUSTOMER", "SCOPE_CUST_INDIVIDUAL", "Khách hàng Cá nhân (KHCN)", "Áp dụng đối với khách hàng cá nhân", 70),
    ("CUSTOMER", "SCOPE_CUST_CORPORATE", "Khách hàng Doanh nghiệp / Tổ chức (KHDN)", "Áp dụng đối với khách hàng tổ chức/doanh nghiệp", 80),
]

DEFAULT_SECURITY_CLASSIFICATIONS = [
    ("PUBLIC", "Công khai nội bộ", "Tài liệu phổ biến rộng rãi cho cán bộ nhân viên trong phạm vi được cấp quyền", 10),
    ("INTERNAL", "Nội bộ", "Tài liệu lưu hành nội bộ theo phạm vi nghiệp vụ/đơn vị", 20),
    ("RESTRICTED", "Hạn chế", "Tài liệu giới hạn cho nhóm đơn vị/chức danh cụ thể", 30),
    ("CONFIDENTIAL", "Mật", "Tài liệu mật chỉ dành cho Ban Lãnh đạo, Quản trị và đơn vị đặc thù", 40),
]


def _get_spec(kind: str) -> Dict[str, Any]:
    spec = TAXONOMY_TABLES.get(kind)
    if not spec:
        raise HTTPException(
            status_code=400,
            detail=f"Danh mục không hợp lệ: {kind}. Hỗ trợ: {', '.join(TAXONOMY_TABLES.keys())}",
        )
    return spec


def _normalize_code(raw: str) -> str:
    code = re.sub(r"[^A-Z0-9_\-]", "_", (raw or "").strip().upper())
    if not CODE_RE.match(code):
        raise HTTPException(status_code=400, detail="Mã danh mục chỉ gồm chữ in hoa, số, gạch dưới/ngang (2–64 ký tự).")
    return code


def _assert_no_cycle(cur: Any, table: str, item_id: int, new_parent_id: Optional[int]) -> None:
    if new_parent_id is None:
        return
    if new_parent_id == item_id:
        raise HTTPException(status_code=400, detail="Danh mục không thể tự trỏ làm cha của chính nó.")
    visited = {item_id}
    cur_pid: Optional[int] = new_parent_id
    while cur_pid is not None:
        if cur_pid in visited:
            raise HTTPException(status_code=400, detail="Quan hệ cha-con tạo vòng lặp không hợp lệ.")
        visited.add(cur_pid)
        cur.execute(f"SELECT parent_id FROM {table} WHERE id = %s", [cur_pid])
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=400, detail=f"Không tìm thấy danh mục cha id={cur_pid}.")
        cur_pid = row["parent_id"]


def seed_default_taxonomy() -> None:
    """Idempotent seed of starter KBM V2 taxonomy dictionaries."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            for code, name, desc, order in DEFAULT_DOMAINS:
                cur.execute(
                    """
                    INSERT INTO kb_business_domains (code, name, description, sort_order)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (code) DO NOTHING
                    """,
                    [code, name, desc, order],
                )

            cur.execute("SELECT id, code FROM kb_business_domains")
            dom_by_code = {r["code"]: r["id"] for r in cur.fetchall()}

            for dom_code, code, name, order in DEFAULT_TOPICS:
                dom_id = dom_by_code.get(dom_code)
                if not dom_id:
                    continue
                cur.execute(
                    """
                    INSERT INTO kb_business_topics (domain_id, code, name, sort_order)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (code) DO NOTHING
                    """,
                    [dom_id, code, name, order],
                )

            for code, name, desc, order in DEFAULT_KNOWLEDGE_TYPES:
                cur.execute(
                    """
                    INSERT INTO kb_knowledge_types (code, name, description, sort_order)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (code) DO NOTHING
                    """,
                    [code, name, desc, order],
                )

            for code, name, group, order in DEFAULT_DOCUMENT_TYPES:
                cur.execute(
                    """
                    INSERT INTO kb_document_types (code, name, doc_group, sort_order)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (code) DO NOTHING
                    """,
                    [code, name, group, order],
                )

            for code, name, utype, parent_code, order in DEFAULT_ORG_UNITS:
                pid = None
                if parent_code:
                    cur.execute("SELECT id FROM kb_organization_units WHERE code = %s", [parent_code])
                    prow = cur.fetchone()
                    pid = prow["id"] if prow else None
                cur.execute(
                    """
                    INSERT INTO kb_organization_units (code, name, unit_type, parent_id, sort_order)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (code) DO NOTHING
                    """,
                    [code, name, utype, pid, order],
                )

            for stype, code, name, desc, order in DEFAULT_APPLICABILITY_SCOPES:
                cur.execute(
                    """
                    INSERT INTO kb_applicability_scopes (scope_type, code, name, description, sort_order)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (code) DO NOTHING
                    """,
                    [stype, code, name, desc, order],
                )

            for code, name, desc, rank in DEFAULT_SECURITY_CLASSIFICATIONS:
                cur.execute(
                    """
                    INSERT INTO kb_security_classifications (code, name, description, rank)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (code) DO NOTHING
                    """,
                    [code, name, desc, rank],
                )


def list_taxonomy_items(kind: str, *, include_inactive: bool = False) -> List[Dict[str, Any]]:
    spec = _get_spec(kind)
    table = spec["table"]
    where = "" if include_inactive else "WHERE status = 'ACTIVE'"
    order = "ORDER BY rank ASC, id ASC" if kind == "security_classifications" else "ORDER BY sort_order ASC, id ASC"
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {table} {where} {order}")
            return [dict(r) for r in cur.fetchall()]


def get_taxonomy_bundle(*, include_inactive: bool = False) -> Dict[str, List[Dict[str, Any]]]:
    return {kind: list_taxonomy_items(kind, include_inactive=include_inactive) for kind in TAXONOMY_TABLES}


def create_taxonomy_item(ctx: Dict[str, Any], kind: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    require_kbm_admin(ctx)
    spec = _get_spec(kind)
    table = spec["table"]
    code = _normalize_code(payload.get("code", ""))
    name = (payload.get("name") or "").strip()
    if len(name) < 2:
        raise HTTPException(status_code=400, detail="Tên danh mục tối thiểu 2 ký tự.")

    cols = ["code", "name"]
    vals: List[Any] = [code, name]
    if kind != "organization_units":
        cols.append("description")
        vals.append((payload.get("description") or "").strip())
    if kind != "security_classifications":
        cols.append("sort_order")
        vals.append(int(payload.get("sort_order") or 0))

    if spec["has_parent"] and payload.get("parent_id") is not None:
        cols.append("parent_id")
        vals.append(int(payload["parent_id"]))

    for col in spec["extra_cols"]:
        val = payload.get(col)
        if col == "domain_id":
            if val is None:
                raise HTTPException(status_code=400, detail="Chủ đề nghiệp vụ bắt buộc chọn lĩnh vực (domain_id).")
            cols.append(col)
            vals.append(int(val))
        elif col == "rank":
            cols.append(col)
            vals.append(int(val if val is not None else 20))
        elif val is not None and str(val).strip():
            cols.append(col)
            vals.append(str(val).strip())

    placeholders = ", ".join(["%s"] * len(cols))
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders}) RETURNING *",
                    vals,
                )
                return dict(cur.fetchone())
    except pg_errors.UniqueViolation:
        raise HTTPException(status_code=409, detail=f"Mã danh mục '{code}' đã tồn tại.") from None
    except pg_errors.ForeignKeyViolation as exc:
        raise HTTPException(status_code=400, detail=f"Tham chiếu danh mục cha/lĩnh vực không tồn tại: {exc}") from None


def update_taxonomy_item(ctx: Dict[str, Any], kind: str, item_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
    require_kbm_admin(ctx)
    spec = _get_spec(kind)
    table = spec["table"]

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {table} WHERE id = %s", [item_id])
            existing = cur.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="Không tìm thấy mục danh mục.")

            updates = ["updated_at = NOW()"]
            params: List[Any] = []

            if payload.get("name") is not None:
                nm = str(payload["name"]).strip()
                if len(nm) < 2:
                    raise HTTPException(status_code=400, detail="Tên danh mục tối thiểu 2 ký tự.")
                updates.append("name = %s")
                params.append(nm)
            if payload.get("description") is not None and kind != "organization_units":
                updates.append("description = %s")
                params.append(str(payload["description"]).strip())
            if payload.get("status") is not None:
                st = str(payload["status"]).strip().upper()
                if st not in VALID_TAXONOMY_STATUSES:
                    raise HTTPException(status_code=400, detail=f"Trạng thái không hợp lệ: {st}")
                updates.append("status = %s")
                params.append(st)
            if payload.get("sort_order") is not None and kind != "security_classifications":
                updates.append("sort_order = %s")
                params.append(int(payload["sort_order"]))
            if spec["has_parent"] and "parent_id" in payload:
                pid = payload["parent_id"]
                _assert_no_cycle(cur, table, item_id, pid)
                updates.append("parent_id = %s")
                params.append(pid)
            for col in spec["extra_cols"]:
                if payload.get(col) is not None:
                    updates.append(f"{col} = %s")
                    params.append(payload[col])

            params.append(item_id)
            cur.execute(f"UPDATE {table} SET {', '.join(updates)} WHERE id = %s RETURNING *", params)
            return dict(cur.fetchone())


def deprecate_taxonomy_item(ctx: Dict[str, Any], kind: str, item_id: int) -> Dict[str, Any]:
    """Never hard-delete referenced taxonomy items; deprecate safely instead."""
    require_kbm_admin(ctx)
    spec = _get_spec(kind)
    table = spec["table"]
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {table} WHERE id = %s", [item_id])
            existing = cur.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="Không tìm thấy mục danh mục.")

            ref_count = 0
            for ref_tbl, ref_col in spec["ref_checks"]:
                cur.execute(f"SELECT COUNT(*) AS cnt FROM {ref_tbl} WHERE {ref_col} = %s", [item_id])
                ref_count += int(cur.fetchone()["cnt"])

            if ref_count > 0:
                cur.execute(
                    f"UPDATE {table} SET status = 'DEPRECATED', updated_at = NOW() WHERE id = %s RETURNING *",
                    [item_id],
                )
                return dict(cur.fetchone())

            cur.execute(f"DELETE FROM {table} WHERE id = %s RETURNING *", [item_id])
            return dict(cur.fetchone())
