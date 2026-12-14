"""Idempotent V1 -> V2 Data Migration & Reconciliation Script for VietABank KBM.

Migrates all existing V1 kb_documents / kb_chunks into V2 relational structure:
- Seeds starter V2 taxonomy dictionaries (if missing)
- Creates kb_document_versions with SHA-256 checksums from existing MinIO binaries (no object copying)
- Maps V1 department/category/doc_type/security_level into separated V2 dimensions:
  * kb_document_types & kb_knowledge_types
  * kb_business_domains & kb_business_topics (N-N)
  * kb_organization_units via kb_document_units (ISSUING_UNIT / OWNER_UNIT)
  * kb_applicability_scopes via kb_document_applicability
  * kb_security_classifications & kb_document_access_rules (strictly preserving V1 access bounds)
- Links all kb_chunks.version_id and kb_ingestion_jobs.version_id
- Writes reconciliation rows to kb_legacy_mappings

Usage:
    cd web_app/knowledge_service
    .venv/bin/python scripts/migrate_v1_to_v2.py --dry-run
    .venv/bin/python scripts/migrate_v1_to_v2.py
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.database.db import close_pool, get_conn
from app.database.storage import get_storage
from app.features.taxonomy.service import seed_default_taxonomy


def _parse_vn_date(raw: str) -> Optional[date]:
    s = (raw or "").strip()
    if not s:
        return None
    m_iso = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", s)
    if m_iso:
        try:
            return date(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
        except ValueError:
            return None
    m_vn = re.match(r"^(\d{1,2})[\/\-\.](\d{1,2})[\/\-\.](\d{4})$", s)
    if m_vn:
        try:
            return date(int(m_vn.group(3)), int(m_vn.group(2)), int(m_vn.group(1)))
        except ValueError:
            return None
    return None


def _detect_file_format(file_name: str, mime_type: str) -> str:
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


def _infer_v2_classification(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Deterministic rule-based classification from V1 metadata + title/filename."""
    text = f"{doc.get('doc_code', '')} {doc.get('title', '')} {doc.get('file_name', '')} {doc.get('doc_type', '')} {doc.get('category', '')}".lower()
    dept = (doc.get("department") or "TOAN_HANG").upper()

    # 1. Document Type (form/nature of document)
    if "biểu lãi suất" in text or "biểu phí" in text:
        doc_type_code = "RATE_FEE_SCHEDULE"
    elif "điều kiện" in text and "điều khoản" in text:
        doc_type_code = "TERMS_CONDITIONS"
    elif "quy chế" in text:
        doc_type_code = "CHARTER"
    elif "quy trình" in text:
        doc_type_code = "PROCEDURE_DOC"
    elif "hướng dẫn" in text:
        doc_type_code = "GUIDELINE_DOC"
    elif "quyết định" in text or "qđ-" in text:
        doc_type_code = "DECISION"
    elif "thông báo" in text:
        doc_type_code = "NOTICE"
    elif "gói tài khoản" in text or "sản phẩm" in text or "dịch vụ" in text:
        doc_type_code = "PRODUCT_GUIDE"
    else:
        doc_type_code = "REGULATION_DOC"

    # 2. Primary Knowledge Type (purpose/substance of knowledge)
    if "quy trình" in text or "sao lưu" in text or "phê duyệt trước" in text:
        kt_code = "PROCEDURE"
    elif "hướng dẫn" in text or "smart otp" in text or "ekyc" in text:
        kt_code = "GUIDELINE"
    elif "biểu lãi suất" in text or "gói tài khoản" in text or "sản phẩm" in text or "thanh toán hóa đơn" in text:
        kt_code = "PRODUCT"
    elif "quy chế" in text or "chính sách" in text:
        kt_code = "POLICY"
    else:
        kt_code = "REGULATION"

    # 3. Business Domains & Topics (multi-dimensional, NOT copied blindly from department!)
    domains: List[str] = []
    topics: List[str] = []
    if any(k in text for k in ("bảo lãnh", "tín dụng", "cho vay", "hạn mức")):
        domains.append("DOM_CREDIT")
        if "bảo lãnh" in text:
            topics.append("TOP_GUARANTEE")
        if "phê duyệt trước" in text:
            topics.append("TOP_PREAPPROVED_CARD")
    if any(k in text for k in ("tiết kiệm", "tiền gửi", "lãi suất cơ sở")):
        domains.append("DOM_DEPOSIT")
        if "lãi suất cơ sở" in text:
            topics.append("TOP_BASE_RATE")
        if "tiết kiệm" in text or "tiền gửi" in text:
            topics.append("TOP_SAVINGS_TERM")
    if any(k in text for k in ("thẻ", "tài khoản thanh toán", "hóa đơn", "gói tài khoản")):
        domains.append("DOM_PAYMENT")
        if "thẻ" in text:
            topics.append("TOP_CARD_TERMS")
        if "tài khoản thanh toán" in text or "tài khoản" in text:
            topics.append("TOP_CORP_ACCOUNT")
        if "hóa đơn" in text:
            topics.append("TOP_BILL_AUTOPAY")
    if any(k in text for k in ("ekyc", "smart otp", "ngân hàng điện tử", "pg app")):
        domains.append("DOM_DIGITAL_BANKING")
        if "otp" in text or "ekyc" in text:
            topics.append("TOP_EKYC_OTP")
        if "ngân hàng điện tử" in text:
            topics.append("TOP_EBANKING_TERMS")
    if any(k in text for k in ("ngân sách", "kho bạc", "song phương", "vận hành")):
        domains.append("DOM_OPERATIONS")
        if "kho bạc" in text or "ngân sách" in text:
            topics.append("TOP_TAX_TREASURY")
    if any(k in text for k in ("an toàn", "bảo mật", "truy cập từ xa", "sao lưu", "phục hồi", "ai gateway", "cntt")):
        domains.append("DOM_TECHNOLOGY")
        if "bảo mật" in text or "an toàn" in text:
            topics.append("TOP_INFOSEC")
        if "truy cập từ xa" in text:
            topics.append("TOP_REMOTE_ACCESS")
        if "sao lưu" in text:
            topics.append("TOP_BACKUP_DR")
    if any(k in text for k in ("cskh", "chăm sóc khách hàng", "sự cố", "điều 11")):
        domains.append("DOM_CUSTOMER")
        topics.append("TOP_CSKH_INCIDENT")
    if any(k in text for k in ("lãi suất", "biểu phí")):
        domains.append("DOM_FINANCE")

    if not domains:
        domains.append("DOM_OPERATIONS")

    # Deduplicate preserving order
    domains = list(dict.fromkeys(domains))
    topics = list(dict.fromkeys(topics))

    # 4. Applicability Scopes (independent from Access Control!)
    scopes: List[str] = []
    if dept == "TOAN_HANG" or "toàn hàng" in text or "cẩm nang" in text:
        scopes.append("SCOPE_BANKWIDE")
    if dept == "NHBL" or any(k in text for k in ("khcn", "cá nhân", "ekyc", "smart otp", "pg_diamond", "visa")):
        scopes.extend(["SCOPE_RETAIL_BIZ", "SCOPE_CUST_INDIVIDUAL"])
    if dept == "NHDN" or any(k in text for k in ("khdn", "doanh nghiệp", "tổ chức", "khtc", "kho bạc")):
        scopes.extend(["SCOPE_CORP_BIZ", "SCOPE_CUST_CORPORATE"])
    if dept in ("KCNTT", "KVH"):
        scopes.extend(["SCOPE_IT_OPS", "SCOPE_HEAD_OFFICE"])
    if not scopes:
        scopes.append("SCOPE_BANKWIDE")
    scopes = list(dict.fromkeys(scopes))

    # 5. Organization Unit relationship (OWNER_UNIT + ISSUING_UNIT)
    unit_rels: List[Tuple[str, str]] = [(dept, "OWNER_UNIT")]
    if dept != "TOAN_HANG" and any(k in text for k in ("hđqt", "quy chế", "quyết định")):
        unit_rels.append(("TOAN_HANG", "ISSUING_UNIT"))

    # 6. Source type
    fn_low = (doc.get("file_name") or "").lower()
    if fn_low.endswith(".txt") and doc.get("doc_id") in (2, 3):
        source_type = "SEED"
    elif doc.get("doc_id") == 1:
        source_type = "SEED"
    else:
        source_type = "DRIVE_IMPORT"

    return {
        "doc_type_code": doc_type_code,
        "knowledge_type_code": kt_code,
        "domain_codes": domains,
        "topic_codes": topics,
        "scope_codes": scopes,
        "unit_rels": unit_rels,
        "security_code": (doc.get("security_level") or "PUBLIC").upper(),
        "source_type": source_type,
    }


def migrate_v1_to_v2(*, dry_run: bool = False) -> int:
    seed_default_taxonomy()
    storage = get_storage()

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, code FROM kb_business_domains")
            dom_map = {r["code"]: r["id"] for r in cur.fetchall()}
            cur.execute("SELECT id, code FROM kb_business_topics")
            top_map = {r["code"]: r["id"] for r in cur.fetchall()}
            cur.execute("SELECT id, code FROM kb_knowledge_types")
            kt_map = {r["code"]: r["id"] for r in cur.fetchall()}
            cur.execute("SELECT id, code FROM kb_document_types")
            dt_map = {r["code"]: r["id"] for r in cur.fetchall()}
            cur.execute("SELECT id, code FROM kb_organization_units")
            unit_map = {r["code"]: r["id"] for r in cur.fetchall()}
            cur.execute("SELECT id, code FROM kb_applicability_scopes")
            scope_map = {r["code"]: r["id"] for r in cur.fetchall()}
            cur.execute("SELECT id, code FROM kb_security_classifications")
            sec_map = {r["code"]: r["id"] for r in cur.fetchall()}

            cur.execute("SELECT * FROM kb_documents ORDER BY doc_id ASC")
            docs = [dict(r) for r in cur.fetchall()]

    mode_tag = "DRY-RUN" if dry_run else "APPLY"
    print(f"[{mode_tag}] Bắt đầu migrate {len(docs)} văn bản V1 -> V2...")
    migrated = 0
    errors = 0

    for doc in docs:
        doc_id = int(doc["doc_id"])
        info = _infer_v2_classification(doc)
        file_format = _detect_file_format(doc["file_name"], doc.get("mime_type") or "")
        issued_at = _parse_vn_date(doc.get("issued_date") or "")
        effective_from = _parse_vn_date(doc.get("effective_date") or "")

        checksum = ""
        try:
            raw_bytes, _ = storage.download_bytes(doc["minio_object_key"])
            checksum = hashlib.sha256(raw_bytes).hexdigest()
        except Exception as exc:
            print(f"  [WARN] doc_id={doc_id} không đọc được MinIO để tính SHA-256: {exc}")

        if dry_run:
            print(
                f"  [DRY ] #{doc_id:2d} {doc['doc_code']:18s} | dt={info['doc_type_code']:16s} kt={info['knowledge_type_code']:10s} "
                f"| dom={','.join(info['domain_codes'])} | scope={','.join(info['scope_codes'])} | sha={checksum[:10]}"
            )
            migrated += 1
            continue

        try:
            with get_conn() as conn:
                with conn.cursor() as cur:
                    dt_id = dt_map.get(info["doc_type_code"])
                    kt_id = kt_map.get(info["knowledge_type_code"])
                    sec_id = sec_map.get(info["security_code"], sec_map["PUBLIC"])

                    # 1. Create or reuse kb_document_versions row for (doc_id, version_no)
                    ver_no = int(doc.get("version") or 1)
                    cur.execute(
                        """
                        INSERT INTO kb_document_versions (
                            doc_id, version_no, file_name, file_format, mime_type, file_size,
                            minio_object_key, checksum_sha256, chunk_mode, page_count, chunk_count,
                            issued_at, effective_from, status, created_by, created_at
                        ) VALUES (
                            %s, %s, %s, %s, %s, %s,
                            %s, %s, %s, %s, %s,
                            %s, %s, %s, %s, %s
                        )
                        ON CONFLICT (doc_id, version_no) DO UPDATE SET
                            file_format = EXCLUDED.file_format,
                            checksum_sha256 = EXCLUDED.checksum_sha256,
                            page_count = EXCLUDED.page_count,
                            chunk_count = EXCLUDED.chunk_count,
                            issued_at = COALESCE(EXCLUDED.issued_at, kb_document_versions.issued_at),
                            effective_from = COALESCE(EXCLUDED.effective_from, kb_document_versions.effective_from),
                            status = EXCLUDED.status
                        RETURNING version_id
                        """,
                        [
                            doc_id,
                            ver_no,
                            doc["file_name"],
                            file_format,
                            doc.get("mime_type") or "application/pdf",
                            int(doc.get("file_size") or 0),
                            doc["minio_object_key"],
                            checksum,
                            doc.get("chunk_mode") or "HYBRID",
                            int(doc.get("page_count") or 0),
                            int(doc.get("chunk_count") or 0),
                            issued_at,
                            effective_from,
                            doc.get("status") or "ACTIVE",
                            doc.get("created_by") or "system",
                            doc.get("created_at"),
                        ],
                    )
                    version_id = int(cur.fetchone()["version_id"])

                    # 2. Update kb_documents V2 FK columns + current_version_id
                    cur.execute(
                        """
                        UPDATE kb_documents
                        SET document_type_id = %s,
                            primary_knowledge_type_id = %s,
                            security_classification_id = %s,
                            source_type = %s,
                            current_version_id = %s
                        WHERE doc_id = %s
                        """,
                        [dt_id, kt_id, sec_id, info["source_type"], version_id, doc_id],
                    )

                    # 3. Link existing chunks & ingestion jobs to version_id
                    cur.execute("UPDATE kb_chunks SET version_id = %s WHERE doc_id = %s AND version_id IS NULL", [version_id, doc_id])
                    cur.execute("UPDATE kb_ingestion_jobs SET version_id = %s WHERE doc_id = %s AND version_id IS NULL", [version_id, doc_id])

                    # 4. N-N Mappings (idempotent)
                    for dcode in info["domain_codes"]:
                        did = dom_map.get(dcode)
                        if did:
                            cur.execute(
                                "INSERT INTO kb_document_domains (doc_id, domain_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                                [doc_id, did],
                            )
                    for tcode in info["topic_codes"]:
                        tid = top_map.get(tcode)
                        if tid:
                            cur.execute(
                                "INSERT INTO kb_document_topics (doc_id, topic_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                                [doc_id, tid],
                            )
                    for ucode, rel in info["unit_rels"]:
                        uid = unit_map.get(ucode)
                        if uid:
                            cur.execute(
                                "INSERT INTO kb_document_units (doc_id, unit_id, relationship_type) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                                [doc_id, uid, rel],
                            )
                    for scode in info["scope_codes"]:
                        sid = scope_map.get(scode)
                        if sid:
                            cur.execute(
                                "INSERT INTO kb_document_applicability (doc_id, scope_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                                [doc_id, sid],
                            )

                    # 5. Access Rules (strictly preserve V1 org-unit boundary; never widen access!)
                    dept = (doc.get("department") or "TOAN_HANG").upper()
                    cur.execute(
                        """
                        INSERT INTO kb_document_access_rules (doc_id, subject_type, subject_value, action, effect, created_by)
                        VALUES (%s, 'ORG_UNIT', %s, 'VIEW', 'ALLOW', 'migration_v2')
                        ON CONFLICT DO NOTHING
                        """,
                        [doc_id, dept],
                    )

                    # 6. Reconciliation mapping record
                    cur.execute(
                        """
                        INSERT INTO kb_legacy_mappings (entity_type, legacy_id, target_id, mapping_status, mapping_rule, notes)
                        VALUES ('kb_documents', %s, %s, 'MAPPED', 'v1_to_v2_auto_classify', %s)
                        ON CONFLICT (entity_type, legacy_id) DO UPDATE SET
                            target_id = EXCLUDED.target_id,
                            notes = EXCLUDED.notes,
                            migrated_at = NOW()
                        """,
                        [
                            str(doc_id),
                            f"doc:{doc_id}/ver:{version_id}",
                            f"dt={info['doc_type_code']};kt={info['knowledge_type_code']};dom={','.join(info['domain_codes'])}",
                        ],
                    )
            migrated += 1
        except Exception as exc:
            print(f"  [ERR ] doc_id={doc_id}: {exc}")
            errors += 1

    # Reconciliation verification
    if not dry_run:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) AS c FROM kb_documents")
                d_cnt = cur.fetchone()["c"]
                cur.execute("SELECT COUNT(*) AS c FROM kb_document_versions")
                v_cnt = cur.fetchone()["c"]
                cur.execute("SELECT COUNT(*) AS c FROM kb_chunks WHERE version_id IS NULL")
                orphan_chunks = cur.fetchone()["c"]
                cur.execute("SELECT COUNT(*) AS c FROM kb_legacy_mappings WHERE entity_type = 'kb_documents'")
                m_cnt = cur.fetchone()["c"]
        print(
            f"[RECONCILE] docs={d_cnt}, versions={v_cnt}, mapped={m_cnt}, orphan_chunks_without_version={orphan_chunks}"
        )

    print(f"[{mode_tag}] Hoàn tất: {migrated} thành công, {errors} lỗi.")
    return 0 if errors == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate KBM V1 data to V2 schema.")
    parser.add_argument("--dry-run", action="store_true", help="Xem trước mapping V1 -> V2, không ghi DB.")
    args = parser.parse_args()
    try:
        return migrate_v1_to_v2(dry_run=args.dry_run)
    finally:
        close_pool()


if __name__ == "__main__":
    raise SystemExit(main())
