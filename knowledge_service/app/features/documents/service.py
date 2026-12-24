"""KBM V2 Documents, Versions, Multi-Dimensional Classification & Lifecycle Service."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException

from app.database.db import get_conn
from app.database.security import build_acl_sql_clause, compute_effective_acl, require_kbm_admin, require_upload_scope
from app.database.storage import get_storage
from app.features.documents.embedder import embed_texts, vector_to_pg_literal
from app.features.documents.parser_chunker import auto_extract_metadata, chunk_pages, extract_pages
from app.features.taxonomy.service import seed_default_taxonomy
from app.settings import MAX_UPLOAD_BYTES, VALID_CHUNK_MODES, get_settings

VALID_DOC_STATUSES = {"DRAFT", "IN_REVIEW", "ACTIVE", "EXPIRED", "SUPERSEDED", "ARCHIVED"}
VALID_KNOWLEDGE_TIERS = {"OFFICIAL", "REFERENCE", "DEMO", "TEST"}
VALID_UNIT_ROLES = {"ISSUING_UNIT", "OWNER_UNIT", "RESPONSIBLE_UNIT", "COORDINATING_UNIT"}
VALID_RULE_SUBJECTS = {"GROUP", "ROLE", "ORG_UNIT", "USER", "ALL"}
VALID_RULE_ACTIONS = {"ALL", "VIEW", "DOWNLOAD", "RETRIEVE", "MANAGE"}
VALID_RULE_EFFECTS = {"ALLOW", "DENY"}


def safe_filename(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._\-]", "_", name or "document.pdf")


def detect_file_format(file_name: str, mime_type: str) -> str:
    low = (file_name or "").lower()
    mt = (mime_type or "").lower()
    if low.endswith(".pdf") or "pdf" in mt:
        return "PDF"
    if low.endswith(".docx") or "wordprocessingml" in mt:
        return "DOCX"
    if low.endswith(".xlsx") or low.endswith(".xlsm") or "sheet" in mt or "excel" in mt:
        return "XLSX"
    if low.endswith(".txt") or "text/plain" in mt:
        return "TXT"
    return "OTHER"


def parse_optional_date(raw: Optional[str]) -> Optional[date]:
    s = (raw or "").strip()
    if not s:
        return None
    m_iso = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", s)
    if m_iso:
        try:
            return date(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Ngày không hợp lệ: {s}") from None
    m_vn = re.match(r"^(\d{1,2})[\/\-\.](\d{1,2})[\/\-\.](\d{4})$", s)
    if m_vn:
        try:
            return date(int(m_vn.group(3)), int(m_vn.group(2)), int(m_vn.group(1)))
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Ngày không hợp lệ: {s}") from None
    raise HTTPException(status_code=400, detail=f"Định dạng ngày phải là YYYY-MM-DD hoặc DD/MM/YYYY: {s}")


def _map_doc_type_text_to_code(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return "REGULATION_DOC"
    up = s.upper()
    if re.match(r"^[A-Z0-9_]+$", up):
        return up
    low = s.lower()
    if "biểu phí" in low or "biểu lãi" in low:
        return "RATE_FEE_SCHEDULE"
    if "quyết định" in low or "qđ-" in low:
        return "DECISION"
    if "quy chế" in low:
        return "CHARTER"
    if "quy trình" in low:
        return "PROCEDURE_DOC"
    if "thông báo" in low:
        return "NOTICE"
    if "hướng dẫn" in low:
        return "GUIDELINE_DOC"
    if "điều kiện" in low or "điều khoản" in low:
        return "TERMS_CONDITIONS"
    if "biểu mẫu" in low:
        return "FORM_TEMPLATE"
    return "REGULATION_DOC"


def _infer_knowledge_type_code(doc_type_code: str, text_hint: str) -> str:
    low = (text_hint or "").lower()
    if doc_type_code == "PROCEDURE_DOC" or "quy trình" in low:
        return "PROCEDURE"
    if doc_type_code == "GUIDELINE_DOC" or "hướng dẫn" in low:
        return "GUIDELINE"
    if doc_type_code in ("RATE_FEE_SCHEDULE", "PRODUCT_GUIDE") or "sản phẩm" in low or "biểu lãi" in low:
        return "PRODUCT"
    if doc_type_code == "CHARTER" or "chính sách" in low:
        return "POLICY"
    return "REGULATION"


def get_kb_revision() -> int:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT kb_revision FROM kb_system_state WHERE id = 1")
            row = cur.fetchone()
            return int(row["kb_revision"]) if row else 1


def bump_kb_revision(cur: Any) -> int:
    cur.execute(
        """
        INSERT INTO kb_system_state (id, kb_revision, updated_at)
        VALUES (1, 2, NOW())
        ON CONFLICT (id) DO UPDATE
        SET kb_revision = kb_system_state.kb_revision + 1, updated_at = NOW()
        RETURNING kb_revision
        """
    )
    row = cur.fetchone()
    return int(row["kb_revision"]) if row else 1


def get_storage_counts() -> Dict[str, Any]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS docs FROM kb_documents")
            docs = int(cur.fetchone()["docs"])
            cur.execute("SELECT COUNT(*) AS versions FROM kb_document_versions")
            versions = int(cur.fetchone()["versions"])
            cur.execute("SELECT COUNT(*) AS chunks FROM kb_chunks")
            chunks = int(cur.fetchone()["chunks"])
    return {
        "storage": get_storage().backend_name,
        "documents": docs,
        "versions": versions,
        "chunks": chunks,
    }


def _resolve_id_by_code(
    cur: Any,
    table: str,
    code: str,
    *,
    required: bool = True,
    fallback_code: Optional[str] = None,
) -> Optional[int]:
    c = (code or "").strip().upper()
    if c:
        cur.execute(f"SELECT id FROM {table} WHERE code = %s", [c])
        row = cur.fetchone()
        if row:
            return int(row["id"])
        if required and not fallback_code:
            raise HTTPException(status_code=400, detail=f"Không tìm thấy mã danh mục '{c}' trong {table}.")
    if fallback_code:
        cur.execute(f"SELECT id FROM {table} WHERE code = %s", [fallback_code])
        row = cur.fetchone()
        if row:
            return int(row["id"])
    return None


def _hydrate_documents(cur: Any, base_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Batch-load N-N domains, topics, units, applicability scopes & access rules without N+1 queries."""
    if not base_rows:
        return []
    doc_ids = [int(r["doc_id"]) for r in base_rows]
    by_id: Dict[int, Dict[str, Any]] = {}
    for r in base_rows:
        item = dict(r)
        item["domains"] = []
        item["topics"] = []
        item["units"] = []
        item["applicability_scopes"] = []
        item["access_rules"] = []
        by_id[int(r["doc_id"])] = item

    cur.execute(
        """
        SELECT dd.doc_id, bd.id, bd.code, bd.name
        FROM kb_document_domains dd
        JOIN kb_business_domains bd ON bd.id = dd.domain_id
        WHERE dd.doc_id = ANY(%s)
        ORDER BY bd.sort_order ASC, bd.id ASC
        """,
        [doc_ids],
    )
    for r in cur.fetchall():
        by_id[int(r["doc_id"])]["domains"].append({"id": r["id"], "code": r["code"], "name": r["name"]})

    cur.execute(
        """
        SELECT dt.doc_id, bt.id, bt.code, bt.name, bt.domain_id
        FROM kb_document_topics dt
        JOIN kb_business_topics bt ON bt.id = dt.topic_id
        WHERE dt.doc_id = ANY(%s)
        ORDER BY bt.sort_order ASC, bt.id ASC
        """,
        [doc_ids],
    )
    for r in cur.fetchall():
        by_id[int(r["doc_id"])]["topics"].append(
            {"id": r["id"], "code": r["code"], "name": r["name"], "domain_id": r["domain_id"]}
        )

    cur.execute(
        """
        SELECT du.doc_id, ou.id, ou.code, ou.name, du.relationship_type
        FROM kb_document_units du
        JOIN kb_organization_units ou ON ou.id = du.unit_id
        WHERE du.doc_id = ANY(%s)
        ORDER BY ou.sort_order ASC, ou.id ASC
        """,
        [doc_ids],
    )
    for r in cur.fetchall():
        by_id[int(r["doc_id"])]["units"].append(
            {"id": r["id"], "code": r["code"], "name": r["name"], "relationship_type": r["relationship_type"]}
        )

    cur.execute(
        """
        SELECT da.doc_id, s.id, s.code, s.name, s.scope_type
        FROM kb_document_applicability da
        JOIN kb_applicability_scopes s ON s.id = da.scope_id
        WHERE da.doc_id = ANY(%s)
        ORDER BY s.sort_order ASC, s.id ASC
        """,
        [doc_ids],
    )
    for r in cur.fetchall():
        by_id[int(r["doc_id"])]["applicability_scopes"].append(
            {"id": r["id"], "code": r["code"], "name": r["name"], "scope_type": r["scope_type"]}
        )

    cur.execute(
        """
        SELECT rule_id, doc_id, subject_type, subject_value, action, effect, created_by, created_at
        FROM kb_document_access_rules
        WHERE doc_id = ANY(%s)
        ORDER BY rule_id ASC
        """,
        [doc_ids],
    )
    for r in cur.fetchall():
        by_id[int(r["doc_id"])]["access_rules"].append(dict(r))

    return [by_id[int(r["doc_id"])] for r in base_rows]


DOC_BASE_SELECT = """
    SELECT
        d.doc_id, d.doc_code, d.title, d.language, d.source_type, d.status,
        COALESCE(d.knowledge_tier, 'OFFICIAL') AS knowledge_tier,
        COALESCE(d.source_org, 'VIETABANK') AS source_org,
        d.supersedes_doc_id,
        d.needs_metadata_review, d.tags, d.current_version_id,
        d.created_by, d.assigned_reviewer, d.return_reason, d.reviewed_by, d.approved_by, d.reviewed_at,
        d.created_at, d.updated_at,
        COALESCE(dt.code, '') AS document_type_code,
        COALESCE(dt.name, '') AS document_type_name,
        COALESCE(kt.code, '') AS knowledge_type_code,
        COALESCE(kt.name, '') AS knowledge_type_name,
        COALESCE(sc.code, 'PUBLIC') AS security_code,
        COALESCE(sc.name, 'Công khai nội bộ') AS security_name,
        COALESCE(sc.rank, 10) AS security_rank,
        COALESCE(v.version_no, 1) AS version_no,
        COALESCE(v.file_name, '') AS file_name,
        COALESCE(v.file_format, 'PDF') AS file_format,
        COALESCE(v.mime_type, 'application/pdf') AS mime_type,
        COALESCE(v.file_size, 0) AS file_size,
        COALESCE(v.checksum_sha256, '') AS checksum_sha256,
        COALESCE(v.chunk_mode, 'HYBRID') AS chunk_mode,
        COALESCE(v.page_count, 0) AS page_count,
        COALESCE(v.chunk_count, 0) AS chunk_count,
        COALESCE(v.embedding_model, '') AS embedding_model,
        COALESCE(v.embedding_status, 'READY') AS embedding_status,
        v.issued_at,
        v.effective_from,
        v.effective_to
    FROM kb_documents d
    LEFT JOIN kb_document_versions v ON v.version_id = d.current_version_id
    LEFT JOIN kb_document_types dt ON dt.id = d.document_type_id
    LEFT JOIN kb_knowledge_types kt ON kt.id = d.primary_knowledge_type_id
    LEFT JOIN kb_security_classifications sc ON sc.id = d.security_classification_id
"""


def _fetch_one_hydrated(cur: Any, doc_id: int) -> Optional[Dict[str, Any]]:
    cur.execute(f"{DOC_BASE_SELECT} WHERE d.doc_id = %s", [doc_id])
    row = cur.fetchone()
    if not row:
        return None
    return _hydrate_documents(cur, [dict(row)])[0]


def _get_doc_owner_unit_code(cur: Any, doc_id: int) -> str:
    cur.execute(
        """
        SELECT ou.code
        FROM kb_document_units du
        JOIN kb_organization_units ou ON ou.id = du.unit_id
        WHERE du.doc_id = %s
        ORDER BY CASE WHEN du.relationship_type = 'OWNER_UNIT' THEN 0 ELSE 1 END, ou.id ASC
        LIMIT 1
        """,
        [doc_id],
    )
    row = cur.fetchone()
    return str(row["code"]) if row else "TOAN_HANG"


def list_documents(
    ctx: Dict[str, Any],
    *,
    domain_code: str = "ALL",
    topic_code: str = "ALL",
    knowledge_type_code: str = "ALL",
    document_type_code: str = "ALL",
    org_unit_code: str = "ALL",
    applicability_code: str = "ALL",
    security_code: str = "ALL",
    status: str = "ALL",
    effective_at: str = "",
    q: str = "",
) -> Dict[str, Any]:
    acl = compute_effective_acl(
        ctx["role"],
        ctx["user_departments"],
        ctx["can_read_confidential"],
        ctx["agent_departments"],
        ctx.get("agent_domains"),
        ctx.get("agent_scopes"),
        consumer_app=ctx.get("consumer_app"),
    )
    acl_sql, acl_params = build_acl_sql_clause(acl, username=ctx["username"])

    where = [f"({acl_sql})"]
    params: List[Any] = list(acl_params)

    if domain_code and domain_code.upper() != "ALL":
        where.append(
            "EXISTS (SELECT 1 FROM kb_document_domains dd JOIN kb_business_domains bd ON bd.id = dd.domain_id WHERE dd.doc_id = d.doc_id AND bd.code = %s)"
        )
        params.append(domain_code.strip().upper())
    if topic_code and topic_code.upper() != "ALL":
        where.append(
            "EXISTS (SELECT 1 FROM kb_document_topics dt2 JOIN kb_business_topics bt ON bt.id = dt2.topic_id WHERE dt2.doc_id = d.doc_id AND bt.code = %s)"
        )
        params.append(topic_code.strip().upper())
    if knowledge_type_code and knowledge_type_code.upper() != "ALL":
        where.append("kt.code = %s")
        params.append(knowledge_type_code.strip().upper())
    if document_type_code and document_type_code.upper() != "ALL":
        where.append("dt.code = %s")
        params.append(document_type_code.strip().upper())
    if org_unit_code and org_unit_code.upper() != "ALL":
        where.append(
            "EXISTS (SELECT 1 FROM kb_document_units du JOIN kb_organization_units ou ON ou.id = du.unit_id WHERE du.doc_id = d.doc_id AND ou.code = %s)"
        )
        params.append(org_unit_code.strip().upper())
    if applicability_code and applicability_code.upper() != "ALL":
        where.append(
            "EXISTS (SELECT 1 FROM kb_document_applicability da JOIN kb_applicability_scopes s ON s.id = da.scope_id WHERE da.doc_id = d.doc_id AND s.code = %s)"
        )
        params.append(applicability_code.strip().upper())
    if security_code and security_code.upper() != "ALL":
        where.append("sc.code = %s")
        params.append(security_code.strip().upper())
    if status and status.upper() != "ALL":
        where.append("d.status = %s")
        params.append(status.strip().upper())
    if effective_at.strip():
        eff_dt = parse_optional_date(effective_at)
        where.append("(v.effective_from IS NULL OR v.effective_from <= %s) AND (v.effective_to IS NULL OR v.effective_to >= %s)")
        params.extend([eff_dt, eff_dt])
    if q.strip():
        like = f"%{q.strip()}%"
        where.append(
            "(d.doc_code ILIKE %s OR d.title ILIKE %s OR v.file_name ILIKE %s OR array_to_string(d.tags, ' ') ILIKE %s)"
        )
        params.extend([like, like, like, like])

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                {DOC_BASE_SELECT}
                WHERE {' AND '.join(where)}
                ORDER BY
                    CASE WHEN d.status = 'ACTIVE' THEN 0 WHEN d.status = 'IN_REVIEW' THEN 1 WHEN d.status = 'DRAFT' THEN 2 ELSE 3 END,
                    d.updated_at DESC, d.doc_id DESC
                """,
                params,
            )
            rows = _hydrate_documents(cur, [dict(r) for r in cur.fetchall()])

    return {
        "documents": rows,
        "total": len(rows),
        "acl": acl,
        "storage": get_storage().backend_name,
    }


def _sync_document_mappings(
    cur: Any,
    doc_id: int,
    *,
    domain_codes: Optional[List[str]] = None,
    topic_codes: Optional[List[str]] = None,
    units: Optional[List[Dict[str, str]]] = None,
    applicability_codes: Optional[List[str]] = None,
    access_rules: Optional[List[Dict[str, str]]] = None,
    actor: str = "system",
) -> None:
    if domain_codes is not None:
        cur.execute("DELETE FROM kb_document_domains WHERE doc_id = %s", [doc_id])
        for code in dict.fromkeys(c.strip().upper() for c in domain_codes if c and c.strip()):
            dom_id = _resolve_id_by_code(cur, "kb_business_domains", code)
            cur.execute("INSERT INTO kb_document_domains (doc_id, domain_id) VALUES (%s, %s) ON CONFLICT DO NOTHING", [doc_id, dom_id])

    if topic_codes is not None:
        cur.execute("DELETE FROM kb_document_topics WHERE doc_id = %s", [doc_id])
        for code in dict.fromkeys(c.strip().upper() for c in topic_codes if c and c.strip()):
            top_id = _resolve_id_by_code(cur, "kb_business_topics", code)
            cur.execute("INSERT INTO kb_document_topics (doc_id, topic_id) VALUES (%s, %s) ON CONFLICT DO NOTHING", [doc_id, top_id])

    if units is not None:
        cur.execute("DELETE FROM kb_document_units WHERE doc_id = %s", [doc_id])
        for u in units:
            ucode = (u.get("unit_code") or "").strip().upper()
            rel = (u.get("relationship_type") or "OWNER_UNIT").strip().upper()
            if rel not in VALID_UNIT_ROLES:
                raise HTTPException(status_code=400, detail=f"Vai trò đơn vị không hợp lệ: {rel}")
            uid = _resolve_id_by_code(cur, "kb_organization_units", ucode)
            cur.execute(
                "INSERT INTO kb_document_units (doc_id, unit_id, relationship_type) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                [doc_id, uid, rel],
            )

    if applicability_codes is not None:
        cur.execute("DELETE FROM kb_document_applicability WHERE doc_id = %s", [doc_id])
        for code in dict.fromkeys(c.strip().upper() for c in applicability_codes if c and c.strip()):
            sid = _resolve_id_by_code(cur, "kb_applicability_scopes", code)
            cur.execute(
                "INSERT INTO kb_document_applicability (doc_id, scope_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                [doc_id, sid],
            )

    if access_rules is not None:
        cur.execute("DELETE FROM kb_document_access_rules WHERE doc_id = %s", [doc_id])
        for r in access_rules:
            st = (r.get("subject_type") or "").strip().upper()
            sv = (r.get("subject_value") or "").strip()
            act = (r.get("action") or "VIEW").strip().upper()
            eff = (r.get("effect") or "ALLOW").strip().upper()
            if st not in VALID_RULE_SUBJECTS or act not in VALID_RULE_ACTIONS or eff not in VALID_RULE_EFFECTS or not sv:
                raise HTTPException(status_code=400, detail="Quy tắc truy cập không hợp lệ.")
            if st in ("ROLE", "ORG_UNIT", "ALL"):
                sv = sv.upper()
            cur.execute(
                """
                INSERT INTO kb_document_access_rules (doc_id, subject_type, subject_value, action, effect, created_by)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (doc_id, subject_type, subject_value, action) DO UPDATE SET effect = EXCLUDED.effect
                """,
                [doc_id, st, sv, act, eff, actor],
            )


def ingest_document_v2(
    *,
    file_name: str,
    file_bytes: bytes,
    mime_type: str,
    consumer_app_id: str = "vietabank_c360",
    doc_code: str = "",
    title: str = "",
    document_type_code: str = "",
    knowledge_type_code: str = "",
    security_code: str = "PUBLIC",
    source_type: str = "UPLOAD",
    knowledge_tier: str = "OFFICIAL",
    source_org: str = "VIETABANK",
    supersedes_doc_id: Optional[int] = None,
    domain_codes: Optional[List[str]] = None,
    topic_codes: Optional[List[str]] = None,
    units: Optional[List[Dict[str, str]]] = None,
    applicability_codes: Optional[List[str]] = None,
    access_rules: Optional[List[Dict[str, str]]] = None,
    chunk_mode: str = "HYBRID",
    language: str = "",
    issued_at: str = "",
    effective_from: str = "",
    effective_to: str = "",
    tags: Optional[List[str]] = None,
    confirm_metadata: bool = False,
    auto_activate: bool = True,
    allow_duplicate: bool = False,
    created_by: str = "system",
) -> Dict[str, Any]:
    if not file_bytes:
        raise ValueError("Tệp tải lên rỗng.")
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Tệp vượt quá giới hạn 50 MB.")

    cmode = (chunk_mode or "HYBRID").strip().upper()
    if cmode not in VALID_CHUNK_MODES:
        raise HTTPException(status_code=400, detail=f"Chiến thuật phân đoạn không hợp lệ: {cmode}")

    checksum = hashlib.sha256(file_bytes).hexdigest()
    if not allow_duplicate:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT d.doc_id, d.doc_code, d.title
                    FROM kb_document_versions v
                    JOIN kb_documents d ON d.doc_id = v.doc_id AND d.current_version_id = v.version_id
                    WHERE v.checksum_sha256 = %s AND d.status IN ('ACTIVE', 'IN_REVIEW', 'DRAFT')
                    LIMIT 1
                    """,
                    [checksum],
                )
                dup = cur.fetchone()
                if dup:
                    raise HTTPException(
                        status_code=409,
                        detail=f"Tệp này trùng nội dung (SHA-256) với văn bản đã có: {dup['doc_code']} — {dup['title']}.",
                    )

    pages, ocr_used = extract_pages(file_name, file_bytes)
    auto_meta = auto_extract_metadata(pages, file_name)

    final_dt_code = _map_doc_type_text_to_code(document_type_code or auto_meta["doc_type"])
    final_kt_code = (knowledge_type_code or "").strip().upper() or _infer_knowledge_type_code(final_dt_code, f"{title} {file_name}")
    final_lang = (language or "").strip() or auto_meta["language"]
    final_code = (doc_code or "").strip() or auto_meta["detected_code"] or f"VAB-{uuid.uuid4().hex[:6].upper()}"
    final_issued = parse_optional_date(issued_at or auto_meta["issued_date"])
    final_eff_from = parse_optional_date(effective_from or auto_meta["effective_date"])
    final_eff_to = parse_optional_date(effective_to)
    if final_eff_from and final_eff_to and final_eff_to < final_eff_from:
        raise HTTPException(status_code=400, detail="Ngày hết hiệu lực không thể trước ngày hiệu lực.")

    missing_any = not all([document_type_code.strip(), knowledge_type_code.strip(), issued_at.strip(), effective_from.strip()])
    needs_review = bool(missing_any and not confirm_metadata)

    chunks = chunk_pages(pages, mode=cmode)
    if not chunks:
        raise ValueError("Không thể trích xuất nội dung văn bản từ tệp tải lên.")

    chunk_texts = [f"{c['section_title']}\n{c['content']}" for c in chunks]
    vectors, embed_model = embed_texts(chunk_texts, task_type="RETRIEVAL_DOCUMENT")
    clean_embed_model = embed_model.split(" (", 1)[0].strip()
    embed_dim = len(vectors[0]) if vectors else get_settings().kbm_embedding_dim
    clean_tier = (knowledge_tier or "OFFICIAL").strip().upper()
    if clean_tier not in VALID_KNOWLEDGE_TIERS:
        raise HTTPException(status_code=400, detail=f"Tầng tri thức không hợp lệ: {clean_tier}")
    clean_org = (source_org or "VIETABANK").strip().upper() or "VIETABANK"

    eff_units = units or [{"unit_code": "TOAN_HANG", "relationship_type": "OWNER_UNIT"}]
    primary_unit_code = (eff_units[0].get("unit_code") or "TOAN_HANG").strip().upper()
    obj_key = f"{primary_unit_code}/{uuid.uuid4().hex[:12]}_{safe_filename(file_name)}"
    stored_uri = get_storage().upload_bytes(obj_key, file_bytes, content_type=mime_type or "application/octet-stream")

    doc_status = "ACTIVE" if auto_activate else "IN_REVIEW"
    page_count = max(int(p.get("page", 1)) for p in pages) if pages else 1
    file_format = detect_file_format(file_name, mime_type)
    eff_domains = domain_codes if domain_codes else ["DOM_OPERATIONS"]
    eff_scopes = applicability_codes if applicability_codes else ["SCOPE_BANKWIDE"]
    eff_rules = access_rules if access_rules is not None else [
        {"subject_type": "ORG_UNIT", "subject_value": primary_unit_code, "action": "ALL", "effect": "ALLOW"}
    ]

    with get_conn() as conn:
        with conn.cursor() as cur:
            dt_id = _resolve_id_by_code(cur, "kb_document_types", final_dt_code, fallback_code="REGULATION_DOC")
            kt_id = _resolve_id_by_code(cur, "kb_knowledge_types", final_kt_code, fallback_code="REGULATION")
            sec_id = _resolve_id_by_code(cur, "kb_security_classifications", (security_code or "PUBLIC").upper())

            cur.execute(
                """
                INSERT INTO kb_documents (
                    doc_code, title, language, source_type, knowledge_tier, source_org, supersedes_doc_id,
                    status, needs_metadata_review, tags,
                    document_type_id, primary_knowledge_type_id, security_classification_id,
                    created_by
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING doc_id
                """,
                [
                    final_code,
                    (title or "").strip() or file_name,
                    final_lang,
                    (source_type or "UPLOAD").upper(),
                    clean_tier,
                    clean_org,
                    supersedes_doc_id,
                    doc_status,
                    needs_review,
                    tags or [],
                    dt_id,
                    kt_id,
                    sec_id,
                    created_by,
                ],
            )
            new_doc_id = int(cur.fetchone()["doc_id"])

            cur.execute(
                """
                INSERT INTO kb_document_versions (
                    doc_id, version_no, file_name, file_format, mime_type, file_size,
                    minio_object_key, checksum_sha256, chunk_mode, page_count, chunk_count,
                    embedding_model, embedding_dim, embedding_status,
                    issued_at, effective_from, effective_to, status, created_by
                ) VALUES (%s, 1, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'READY', %s, %s, %s, %s, %s)
                RETURNING version_id
                """,
                [
                    new_doc_id,
                    file_name,
                    file_format,
                    mime_type or "application/pdf",
                    len(file_bytes),
                    stored_uri,
                    checksum,
                    cmode,
                    page_count,
                    len(chunks),
                    clean_embed_model,
                    embed_dim,
                    final_issued,
                    final_eff_from,
                    final_eff_to,
                    doc_status,
                    created_by,
                ],
            )
            new_ver_id = int(cur.fetchone()["version_id"])

            cur.execute(
                "UPDATE kb_documents SET current_version_id = %s WHERE doc_id = %s",
                [new_ver_id, new_doc_id],
            )

            _sync_document_mappings(
                cur,
                new_doc_id,
                domain_codes=eff_domains,
                topic_codes=topic_codes or [],
                units=eff_units,
                applicability_codes=eff_scopes,
                access_rules=eff_rules,
                actor=created_by,
            )

            for c, vec in zip(chunks, vectors):
                cur.execute(
                    """
                    INSERT INTO kb_chunks
                        (doc_id, version_id, chunk_index, section_title, page_number, content, token_count, embedding_model, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::vector)
                    """,
                    [
                        new_doc_id,
                        new_ver_id,
                        c["chunk_index"],
                        c["section_title"],
                        c["page_number"],
                        c["content"],
                        c["token_count"],
                        clean_embed_model,
                        vector_to_pg_literal(vec),
                    ],
                )

            if supersedes_doc_id and doc_status == "ACTIVE":
                cur.execute(
                    "UPDATE kb_documents SET status = 'SUPERSEDED', updated_at = NOW() WHERE doc_id = %s",
                    [supersedes_doc_id],
                )
            bump_kb_revision(cur)

            cur.execute(
                """
                INSERT INTO kb_ingestion_jobs (doc_id, version_id, job_type, status, progress, finished_at)
                VALUES (%s, %s, 'INGEST', 'DONE', 100, NOW())
                """,
                [new_doc_id, new_ver_id],
            )

            cur.execute(
                """
                INSERT INTO kb_audit_feedback (consumer_app_id, username, action_type, doc_id, detail_json)
                VALUES (%s, %s, 'UPLOAD', %s, %s::jsonb)
                """,
                [
                    consumer_app_id,
                    created_by,
                    new_doc_id,
                    json.dumps(
                        {
                            "doc_code": final_code,
                            "version_no": 1,
                            "domains": eff_domains,
                            "security_code": (security_code or "PUBLIC").upper(),
                            "chunks": len(chunks),
                            "ocr_used": ocr_used,
                            "embed_model": embed_model,
                        },
                        ensure_ascii=False,
                    ),
                ],
            )

            doc_row = _fetch_one_hydrated(cur, new_doc_id)

    doc_row["ocr_used"] = ocr_used
    doc_row["embed_model"] = embed_model
    return doc_row


def create_document_version_atomic(
    ctx: Dict[str, Any],
    *,
    doc_id: int,
    file_name: str,
    file_bytes: bytes,
    mime_type: str,
    chunk_mode: str = "HYBRID",
    issued_at: str = "",
    effective_from: str = "",
    effective_to: str = "",
) -> Tuple[Dict[str, Any], Optional[int]]:
    """Atomic Version Replace (v1 -> v2) on the SAME logical doc_id, preserving full version history."""
    app_id = ctx.get("consumer_app_id", "vietabank_c360")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM kb_documents WHERE doc_id = %s AND external_ref IS NULL", [doc_id])
            old_doc = cur.fetchone()
            if not old_doc:
                raise HTTPException(status_code=404, detail="Không tìm thấy văn bản cần cập nhật phiên bản.")
            owner_unit = _get_doc_owner_unit_code(cur, doc_id)
            old_ver_id = old_doc["current_version_id"]
            cur.execute("SELECT COALESCE(MAX(version_no), 0) AS max_v FROM kb_document_versions WHERE doc_id = %s", [doc_id])
            next_ver_no = int(cur.fetchone()["max_v"]) + 1

    require_upload_scope(ctx, owner_unit)

    if not file_bytes:
        raise HTTPException(status_code=400, detail="Tệp phiên bản mới rỗng.")
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Tệp vượt quá giới hạn 50 MB.")

    cmode = (chunk_mode or "HYBRID").strip().upper()
    if cmode not in VALID_CHUNK_MODES:
        raise HTTPException(status_code=400, detail=f"Chiến thuật phân đoạn không hợp lệ: {cmode}")

    final_issued = parse_optional_date(issued_at)
    final_eff_from = parse_optional_date(effective_from)
    final_eff_to = parse_optional_date(effective_to)
    if final_eff_from and final_eff_to and final_eff_to < final_eff_from:
        raise HTTPException(status_code=400, detail="Ngày hết hiệu lực không thể trước ngày hiệu lực.")

    try:
        pages, ocr_used = extract_pages(file_name or "document.pdf", file_bytes)
        chunks = chunk_pages(pages, mode=cmode)
        if not chunks:
            raise ValueError("Không thể trích xuất nội dung văn bản từ tệp phiên bản mới.")
        chunk_texts = [f"{c['section_title']}\n{c['content']}" for c in chunks]
        vectors, embed_model = embed_texts(chunk_texts, task_type="RETRIEVAL_DOCUMENT")
        clean_embed_model = embed_model.split(" (", 1)[0].strip()
        embed_dim = len(vectors[0]) if vectors else get_settings().kbm_embedding_dim
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Nạp phiên bản mới thất bại (phiên bản hiện tại được giữ nguyên): {exc}",
        ) from exc

    checksum = hashlib.sha256(file_bytes).hexdigest()
    page_count = max(int(p.get("page", 1)) for p in pages) if pages else 1
    file_format = detect_file_format(file_name, mime_type)
    obj_key = f"{owner_unit}/{uuid.uuid4().hex[:12]}_{safe_filename(file_name)}"
    stored_uri = get_storage().upload_bytes(obj_key, file_bytes, content_type=mime_type or "application/octet-stream")

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO kb_document_versions (
                    doc_id, version_no, file_name, file_format, mime_type, file_size,
                    minio_object_key, checksum_sha256, chunk_mode, page_count, chunk_count,
                    embedding_model, embedding_dim, embedding_status,
                    issued_at, effective_from, effective_to, status, supersedes_version_id, created_by
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'READY', %s, %s, %s, 'ACTIVE', %s, %s)
                RETURNING version_id
                """,
                [
                    doc_id,
                    next_ver_no,
                    file_name,
                    file_format,
                    mime_type or "application/pdf",
                    len(file_bytes),
                    stored_uri,
                    checksum,
                    cmode,
                    page_count,
                    len(chunks),
                    clean_embed_model,
                    embed_dim,
                    final_issued,
                    final_eff_from,
                    final_eff_to,
                    old_ver_id,
                    ctx["username"],
                ],
            )
            new_ver_id = int(cur.fetchone()["version_id"])

            for c, vec in zip(chunks, vectors):
                cur.execute(
                    """
                    INSERT INTO kb_chunks
                        (doc_id, version_id, chunk_index, section_title, page_number, content, token_count, embedding_model, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::vector)
                    """,
                    [
                        doc_id,
                        new_ver_id,
                        c["chunk_index"],
                        c["section_title"],
                        c["page_number"],
                        c["content"],
                        c["token_count"],
                        clean_embed_model,
                        vector_to_pg_literal(vec),
                    ],
                )

            # Switch current_version_id atomically and retire old version's search vectors
            cur.execute(
                "UPDATE kb_documents SET current_version_id = %s, status = 'ACTIVE', updated_at = NOW() WHERE doc_id = %s",
                [new_ver_id, doc_id],
            )
            if old_ver_id is not None:
                cur.execute("DELETE FROM kb_chunks WHERE version_id = %s", [old_ver_id])
                cur.execute(
                    "UPDATE kb_document_versions SET status = 'SUPERSEDED', chunk_count = 0 WHERE version_id = %s",
                    [old_ver_id],
                )
            bump_kb_revision(cur)

            cur.execute(
                """
                INSERT INTO kb_ingestion_jobs (doc_id, version_id, job_type, status, progress, finished_at)
                VALUES (%s, %s, 'REPLACE', 'DONE', 100, NOW())
                """,
                [doc_id, new_ver_id],
            )
            cur.execute(
                """
                INSERT INTO kb_audit_feedback (consumer_app_id, username, action_type, doc_id, detail_json)
                VALUES (%s, %s, 'REPLACE', %s, %s::jsonb)
                """,
                [
                    app_id,
                    ctx["username"],
                    doc_id,
                    json.dumps(
                        {
                            "version_no": next_ver_no,
                            "previous_version_id": old_ver_id,
                            "chunks": len(chunks),
                            "ocr_used": ocr_used,
                            "embed_model": embed_model,
                        },
                        ensure_ascii=False,
                    ),
                ],
            )
            updated = _fetch_one_hydrated(cur, doc_id)

    updated["ocr_used"] = ocr_used
    updated["embed_model"] = embed_model
    return updated, old_ver_id


def update_document_metadata(ctx: Dict[str, Any], doc_id: int, updates_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Update V2 metadata & N-N classification mappings WITHOUT re-embedding, recording change history."""
    app_id = ctx.get("consumer_app_id", "vietabank_c360")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT doc_id FROM kb_documents WHERE doc_id = %s AND external_ref IS NULL FOR UPDATE", [doc_id])
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Không tìm thấy văn bản.")
            before = _fetch_one_hydrated(cur, doc_id)
            owner_unit = _get_doc_owner_unit_code(cur, doc_id)
            require_upload_scope(ctx, owner_unit)

            doc_sets: List[str] = ["updated_at = NOW()"]
            doc_params: List[Any] = []
            sec_changed = False

            claim = updates_dict.get("claim_review")
            reason = updates_dict.get("return_reason")
            if claim or reason is not None:
                require_kbm_admin(ctx)
                if before["status"] != "IN_REVIEW" or before["current_version_id"] != updates_dict.get("review_version_id"):
                    raise HTTPException(409, "Hồ sơ đã thay đổi. Vui lòng tải lại.")
                if before.get("assigned_reviewer") not in (None, "", ctx["username"]):
                    raise HTTPException(409, "Hồ sơ đã được người khác nhận duyệt.")
                if claim:
                    if set(updates_dict) - {"claim_review", "review_version_id"}:
                        raise HTTPException(422, "Không thể thay đổi hồ sơ khi nhận duyệt.")
                    doc_sets.append("assigned_reviewer = %s")
                    doc_params.append(ctx["username"])
                else:
                    if not reason.strip() or updates_dict.get("status") != "DRAFT":
                        raise HTTPException(422, "Cần lý do khi trả về bản nháp.")
                    doc_sets.extend(["assigned_reviewer = NULL", "return_reason = %s"])
                    doc_params.append(reason.strip())

            if updates_dict.get("title") is not None:
                doc_sets.append("title = %s")
                doc_params.append(str(updates_dict["title"]).strip())
            if updates_dict.get("language") is not None:
                doc_sets.append("language = %s")
                doc_params.append(str(updates_dict["language"]).strip())
            if updates_dict.get("needs_metadata_review") is not None:
                doc_sets.append("needs_metadata_review = %s")
                doc_params.append(bool(updates_dict["needs_metadata_review"]))
            if updates_dict.get("tags") is not None:
                doc_sets.append("tags = %s")
                doc_params.append([str(t).strip() for t in updates_dict["tags"] if str(t).strip()])
            if updates_dict.get("knowledge_tier") is not None:
                ktier = str(updates_dict["knowledge_tier"]).strip().upper()
                if ktier not in VALID_KNOWLEDGE_TIERS:
                    raise HTTPException(status_code=400, detail=f"Tầng tri thức không hợp lệ: {ktier}")
                doc_sets.append("knowledge_tier = %s")
                doc_params.append(ktier)
            if updates_dict.get("source_org") is not None:
                doc_sets.append("source_org = %s")
                doc_params.append(str(updates_dict["source_org"]).strip().upper() or "VIETABANK")
            if "supersedes_doc_id" in updates_dict:
                doc_sets.append("supersedes_doc_id = %s")
                doc_params.append(updates_dict["supersedes_doc_id"])
            if updates_dict.get("status") is not None:
                st = str(updates_dict["status"]).strip().upper()
                if st not in VALID_DOC_STATUSES:
                    raise HTTPException(status_code=400, detail=f"Trạng thái không hợp lệ: {st}")
                doc_sets.append("status = %s")
                doc_params.append(st)
                if before.get("current_version_id"):
                    cur.execute(
                        "UPDATE kb_document_versions SET status = %s WHERE version_id = %s",
                        [st, before["current_version_id"]],
                    )
            if updates_dict.get("document_type_code") is not None:
                dt_id = _resolve_id_by_code(cur, "kb_document_types", updates_dict["document_type_code"])
                doc_sets.append("document_type_id = %s")
                doc_params.append(dt_id)
            if updates_dict.get("knowledge_type_code") is not None:
                kt_id = _resolve_id_by_code(cur, "kb_knowledge_types", updates_dict["knowledge_type_code"])
                doc_sets.append("primary_knowledge_type_id = %s")
                doc_params.append(kt_id)
            if updates_dict.get("security_code") is not None:
                sc_code = str(updates_dict["security_code"]).strip().upper()
                sc_id = _resolve_id_by_code(cur, "kb_security_classifications", sc_code)
                if sc_code != before.get("security_code"):
                    sec_changed = True
                doc_sets.append("security_classification_id = %s")
                doc_params.append(sc_id)

            doc_params.append(doc_id)
            cur.execute(f"UPDATE kb_documents SET {', '.join(doc_sets)} WHERE doc_id = %s", doc_params)

            # Effective dates live on current version
            ver_sets: List[str] = []
            ver_params: List[Any] = []
            for dfield in ("issued_at", "effective_from", "effective_to"):
                if dfield in updates_dict:
                    ver_sets.append(f"{dfield} = %s")
                    ver_params.append(parse_optional_date(updates_dict[dfield]))
            if ver_sets and before.get("current_version_id"):
                ver_params.append(before["current_version_id"])
                cur.execute(f"UPDATE kb_document_versions SET {', '.join(ver_sets)} WHERE version_id = %s", ver_params)

            _sync_document_mappings(
                cur,
                doc_id,
                domain_codes=updates_dict.get("domain_codes"),
                topic_codes=updates_dict.get("topic_codes"),
                units=updates_dict.get("units"),
                applicability_codes=updates_dict.get("applicability_codes"),
                access_rules=updates_dict.get("access_rules"),
                actor=ctx["username"],
            )

            after = _fetch_one_hydrated(cur, doc_id)
            bump_kb_revision(cur)

            cur.execute(
                """
                INSERT INTO kb_metadata_change_logs (doc_id, changed_by, before_json, after_json)
                VALUES (%s, %s, %s::jsonb, %s::jsonb)
                """,
                [
                    doc_id,
                    ctx["username"],
                    json.dumps(before, default=str, ensure_ascii=False),
                    json.dumps(after, default=str, ensure_ascii=False),
                ],
            )
            if sec_changed:
                cur.execute(
                    """
                    INSERT INTO kb_audit_feedback (consumer_app_id, username, action_type, doc_id, detail_json)
                    VALUES (%s, %s, 'CHANGE_SECURITY', %s, %s::jsonb)
                    """,
                    [
                        app_id,
                        ctx["username"],
                        doc_id,
                        json.dumps({"from": before["security_code"], "to": after["security_code"]}, ensure_ascii=False),
                    ],
                )
    return after


def approve_document(ctx: Dict[str, Any], doc_id: int) -> Dict[str, Any]:
    require_kbm_admin(ctx)
    app_id = ctx.get("consumer_app_id", "vietabank_c360")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_version_id, assigned_reviewer FROM kb_documents WHERE doc_id = %s AND external_ref IS NULL FOR UPDATE", [doc_id])
            row = cur.fetchone()
            if row and row.get("assigned_reviewer") not in (None, "", ctx["username"]):
                raise HTTPException(409, "Hồ sơ đã được người khác nhận duyệt.")
            if not row:
                raise HTTPException(status_code=404, detail="Không tìm thấy văn bản.")
            cur.execute(
                """
                UPDATE kb_documents
                SET status = 'ACTIVE', needs_metadata_review = FALSE, assigned_reviewer = NULL, return_reason = NULL,
                    reviewed_by = %s, approved_by = %s, reviewed_at = NOW(), updated_at = NOW()
                WHERE doc_id = %s
                """,
                [ctx["username"], ctx["username"], doc_id],
            )
            if row["current_version_id"]:
                cur.execute(
                    "UPDATE kb_document_versions SET status = 'ACTIVE' WHERE version_id = %s",
                    [row["current_version_id"]],
                )
            cur.execute(
                """
                INSERT INTO kb_audit_feedback (consumer_app_id, username, action_type, doc_id, detail_json)
                VALUES (%s, %s, 'APPROVE', %s, '{"status":"ACTIVE"}'::jsonb)
                """,
                [app_id, ctx["username"], doc_id],
            )
            bump_kb_revision(cur)
            return _fetch_one_hydrated(cur, doc_id)


def list_document_versions(ctx: Dict[str, Any], doc_id: int) -> Dict[str, Any]:
    acl = compute_effective_acl(
        ctx["role"], ctx["user_departments"], ctx["can_read_confidential"], ctx["agent_departments"],
        ctx.get("agent_domains"), ctx.get("agent_scopes"), consumer_app=ctx.get("consumer_app"),
    )
    acl_sql, acl_params = build_acl_sql_clause(acl, username=ctx["username"])
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT d.doc_id
                FROM kb_documents d
                LEFT JOIN kb_security_classifications sc ON sc.id = d.security_classification_id
                WHERE d.doc_id = %s AND ({acl_sql})
                """,
                [doc_id, *acl_params],
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Không tìm thấy văn bản hoặc bạn không có quyền xem.")
            cur.execute(
                "SELECT * FROM kb_document_versions WHERE doc_id = %s ORDER BY version_no DESC",
                [doc_id],
            )
            versions = [dict(r) for r in cur.fetchall()]
    return {"doc_id": doc_id, "versions": versions, "total": len(versions)}


def preview_chunks(ctx: Dict[str, Any], doc_id: int, version_id: Optional[int] = None) -> Dict[str, Any]:
    acl = compute_effective_acl(
        ctx["role"], ctx["user_departments"], ctx["can_read_confidential"], ctx["agent_departments"],
        ctx.get("agent_domains"), ctx.get("agent_scopes"), consumer_app=ctx.get("consumer_app"),
    )
    acl_sql, acl_params = build_acl_sql_clause(acl, username=ctx["username"])
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(f"{DOC_BASE_SELECT} WHERE d.doc_id = %s AND ({acl_sql})", [doc_id, *acl_params])
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Không tìm thấy văn bản hoặc bạn không có quyền xem.")
            doc = _hydrate_documents(cur, [dict(row)])[0]
            target_vid = version_id or doc.get("current_version_id")
            if target_vid:
                cur.execute(
                    """
                    SELECT chunk_id, version_id, chunk_index, section_title, page_number, content, token_count
                    FROM kb_chunks
                    WHERE doc_id = %s AND version_id = %s
                    ORDER BY chunk_index ASC
                    """,
                    [doc_id, target_vid],
                )
            else:
                cur.execute(
                    """
                    SELECT chunk_id, version_id, chunk_index, section_title, page_number, content, token_count
                    FROM kb_chunks
                    WHERE doc_id = %s
                    ORDER BY chunk_index ASC
                    """,
                    [doc_id],
                )
            chunks = [dict(r) for r in cur.fetchall()]
    return {"document": doc, "chunks": chunks, "total": len(chunks)}


def get_document_file(ctx: Dict[str, Any], doc_id: int, version_id: Optional[int] = None) -> Tuple[bytes, str, str]:
    acl = compute_effective_acl(
        ctx["role"], ctx["user_departments"], ctx["can_read_confidential"], ctx["agent_departments"],
        ctx.get("agent_domains"), ctx.get("agent_scopes"), consumer_app=ctx.get("consumer_app"),
    )
    acl_sql, acl_params = build_acl_sql_clause(acl, username=ctx["username"], required_action="DOWNLOAD")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT d.doc_id, d.current_version_id
                FROM kb_documents d
                LEFT JOIN kb_security_classifications sc ON sc.id = d.security_classification_id
                WHERE d.doc_id = %s AND ({acl_sql})
                """,
                [doc_id, *acl_params],
            )
            doc = cur.fetchone()
            if not doc:
                raise HTTPException(status_code=404, detail="Không tìm thấy tệp hoặc bạn không có quyền truy cập.")
            vid = version_id or doc["current_version_id"]
            cur.execute(
                "SELECT file_name, mime_type, minio_object_key FROM kb_document_versions WHERE doc_id = %s AND version_id = %s",
                [doc_id, vid],
            )
            ver = cur.fetchone()
    if not ver:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiên bản tệp.")
    try:
        data, _ = get_storage().download_bytes(ver["minio_object_key"])
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return data, ver["mime_type"] or "application/pdf", safe_filename(ver["file_name"])


def delete_document(ctx: Dict[str, Any], doc_id: int) -> int:
    app_id = ctx.get("consumer_app_id", "vietabank_c360")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT doc_id, doc_code, title FROM kb_documents WHERE doc_id = %s AND external_ref IS NULL", [doc_id])
            old = cur.fetchone()
            if not old:
                raise HTTPException(status_code=404, detail="Không tìm thấy văn bản.")
            owner_unit = _get_doc_owner_unit_code(cur, doc_id)
            require_upload_scope(ctx, owner_unit)

            cur.execute("SELECT minio_object_key FROM kb_document_versions WHERE doc_id = %s", [doc_id])
            obj_keys = [r["minio_object_key"] for r in cur.fetchall() if r.get("minio_object_key")]

            cur.execute("DELETE FROM kb_documents WHERE doc_id = %s", [doc_id])
            bump_kb_revision(cur)
            cur.execute(
                """
                INSERT INTO kb_audit_feedback (consumer_app_id, username, action_type, doc_id, detail_json)
                VALUES (%s, %s, 'DELETE', %s, %s::jsonb)
                """,
                [
                    app_id,
                    ctx["username"],
                    doc_id,
                    json.dumps({"doc_code": old["doc_code"], "title": old["title"]}, ensure_ascii=False),
                ],
            )
    storage = get_storage()
    for key in obj_keys:
        storage.delete_object(key)
    return doc_id


def seed_initial_documents() -> None:
    """Idempotent V2 seed of starter taxonomy and 3 banking policy docs."""
    seed_default_taxonomy()
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM kb_documents")
            if int(cur.fetchone()["cnt"]) > 0:
                return

    pdf_path = get_settings().docs_dir / "Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf"
    if pdf_path.exists():
        ingest_document_v2(
            file_name=pdf_path.name,
            file_bytes=pdf_path.read_bytes(),
            mime_type="application/pdf",
            doc_code="01/2026/QĐ-VAB",
            title="Quy định Sản phẩm, Biểu phí & Chăm sóc Khách hàng VietABank (Điều 1–14)",
            document_type_code="DECISION",
            knowledge_type_code="REGULATION",
            security_code="PUBLIC",
            source_type="SEED",
            knowledge_tier="DEMO",
            domain_codes=["DOM_CUSTOMER", "DOM_PAYMENT", "DOM_DEPOSIT", "DOM_CREDIT"],
            topic_codes=["TOP_CSKH_INCIDENT", "TOP_CARD_TERMS", "TOP_SAVINGS_TERM"],
            units=[{"unit_code": "TOAN_HANG", "relationship_type": "OWNER_UNIT"}],
            applicability_codes=["SCOPE_BANKWIDE", "SCOPE_CUST_INDIVIDUAL"],
            issued_at="01/01/2026",
            effective_from="15/01/2026",
            tags=["Điều 11", "Visa Platinum", "Tiết kiệm", "CSKH", "48h hạ nhiệt"],
            confirm_metadata=True,
            auto_activate=True,
            allow_duplicate=True,
            created_by="admin_vietabank",
        )

    nhbl_text = (
        "QUY TRÌNH PHÊ DUYỆT TRƯỚC THẺ TÍN DỤNG KHÔNG TÀI SẢN BẢO ĐẢM KHỐI NHBL\n"
        "Số hiệu: 1003/2026/QT-NHBL\n\n"
        "Điều 1. Phạm vi áp dụng\n"
        "Quy trình này chỉ áp dụng cho cán bộ Khối Ngân hàng Bán lẻ (NHBL) và Quản trị Hội sở.\n\n"
        "Điều 2. Điều kiện phê duyệt trước Visa Platinum\n"
        "Khách hàng phân khúc Priority có số dư tiết kiệm bình quân 6 tháng tối thiểu 2 tỷ đồng, "
        "không có nợ nhóm 2 trở lên và không có sự cố CSKH đang mở theo Điều 11 được cấp hạn mức tín dụng phê duyệt trước từ 150 đến 500 triệu đồng.\n\n"
        "Điều 3. Chính sách miễn phí thường niên\n"
        "Miễn 100% phí thường niên năm đầu cho khách hàng Priority và hoàn tiền 5% chi tiêu du lịch, ăn uống cuối tuần.\n"
    ).encode("utf-8")
    ingest_document_v2(
        file_name="QT_Phe_Duyet_Truoc_The_NHBL.txt",
        file_bytes=nhbl_text,
        mime_type="text/plain; charset=utf-8",
        doc_code="1003/2026/QT-NHBL",
        title="Quy trình phê duyệt trước thẻ tín dụng không TSBĐ — Khối NHBL",
        document_type_code="PROCEDURE_DOC",
        knowledge_type_code="PROCEDURE",
        security_code="RESTRICTED",
        source_type="SEED",
        knowledge_tier="DEMO",
        domain_codes=["DOM_CREDIT", "DOM_PAYMENT"],
        topic_codes=["TOP_PREAPPROVED_CARD"],
        units=[{"unit_code": "NHBL", "relationship_type": "OWNER_UNIT"}],
        applicability_codes=["SCOPE_RETAIL_BIZ", "SCOPE_CUST_INDIVIDUAL"],
        issued_at="10/02/2026",
        effective_from="01/03/2026",
        tags=["NHBL", "Phê duyệt trước", "Visa Platinum"],
        confirm_metadata=True,
        auto_activate=True,
        allow_duplicate=True,
        created_by="admin_vietabank",
    )

    sec_text = (
        "QUY CHẾ AN TOÀN BẢO MẬT HỆ THỐNG THÔNG TIN VÀ AI GATEWAY\n"
        "Số hiệu: 2216/2026/QC-HĐQT\n\n"
        "Điều 1. Phân loại tài liệu Mật\n"
        "Tài liệu này thuộc mức độ MẬT (CONFIDENTIAL), chỉ dành cho Ban Lãnh đạo, Quản trị Hội sở và Khối CNTT.\n\n"
        "Điều 2. Bảo vệ dữ liệu cá nhân khi gọi mô hình AI bên ngoài\n"
        "Nghiêm cấm gửi trực tiếp họ tên, số CCCD, số điện thoại, địa chỉ hoặc số tài khoản thật của khách hàng ra API LLM bên ngoài. "
        "Mọi truy vấn bắt buộc đi qua Privacy Gateway 2 chiều để ẩn danh thành token giả trước khi gửi và giải mã sau khi nhận kết quả.\n\n"
        "Điều 3. Kiểm soát truy cập cơ sở dữ liệu\n"
        "Tất cả truy vấn khách hàng bắt buộc áp dụng Row-Level Security (RLS) tại tầng PostgreSQL và lưu Nhật ký kiểm toán tối thiểu 5 năm.\n"
    ).encode("utf-8")
    ingest_document_v2(
        file_name="QC_An_Toan_Bao_Mat_AI_KCNTT.txt",
        file_bytes=sec_text,
        mime_type="text/plain; charset=utf-8",
        doc_code="2216/2026/QC-HĐQT",
        title="Quy chế An toàn bảo mật Hệ thống thông tin & AI Privacy Gateway",
        document_type_code="CHARTER",
        knowledge_type_code="POLICY",
        security_code="CONFIDENTIAL",
        source_type="SEED",
        knowledge_tier="DEMO",
        domain_codes=["DOM_TECHNOLOGY", "DOM_LEGAL_COMPLIANCE"],
        topic_codes=["TOP_INFOSEC"],
        units=[{"unit_code": "KCNTT", "relationship_type": "OWNER_UNIT"}],
        applicability_codes=["SCOPE_IT_OPS", "SCOPE_HEAD_OFFICE"],
        issued_at="09/03/2026",
        effective_from="15/03/2026",
        tags=["Bảo mật", "Privacy Gateway", "RLS", "KCNTT"],
        confirm_metadata=True,
        auto_activate=True,
        allow_duplicate=True,
        created_by="admin_vietabank",
    )
