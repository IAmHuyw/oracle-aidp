"""Bank-wide C360 parameters. Only an approved, effective KBM Hub version can supply evidence."""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

from app.modules.customers.policy_basis import DEMO_NOTICE

SERVICE_CLAUSES = {"incident": "Sự cố đang mở", "card": "Thẻ bị giữ", "followup": "Xác nhận sau sự cố"}


def requires_approval() -> bool:
    return os.getenv("APP_ENV", "development").strip().lower() not in {"development", "demo", "test"}


def missing_policy(parameters: dict, basis: dict) -> list[str]:
    missing = DEFAULT_PARAMETERS.keys() - parameters.keys()
    care = SERVICE_CLAUSES.keys() - (basis.get("service_evidence") or {}).keys()
    return sorted([PARAMETER_METADATA[k]["label_vi"] for k in missing] + [SERVICE_CLAUSES[k] for k in care])


CORE_PARAMETER_KEYS = ("maturity_days", "utilization_threshold")

DEFAULT_PARAMETERS: Dict[str, Any] = {
    "maturity_days": 15,
    "utilization_threshold": 0.75,
    "cooling_hours": 48,
    "rank_weights": [40, 25, 20, 15],
    "min_age": 18,
    "platinum_min_assets": 1_000_000_000,
    "classic_min_assets": 100_000_000,
    "casa_ratio_threshold": 0.25,
    "max_open_leads": 3,
    "max_contacts_per_30d": 4,
    "product_rejection_cooldown_days": 30,
    "card_min_ratings": ["AAA", "AA", "A", "BBB", "BB"],
    "platinum_ratings": ["AAA", "AA", "A"],
}

PARAMETER_METADATA: Dict[str, Dict[str, Any]] = {
    "maturity_days": {"category": "SIGNAL_THRESHOLD", "unit": "days", "label_vi": "Cửa sổ nhắc đáo hạn tiết kiệm"},
    "utilization_threshold": {"category": "SIGNAL_THRESHOLD", "unit": "ratio", "label_vi": "Ngưỡng tỷ lệ sử dụng hạn mức thẻ"},
    "cooling_hours": {"category": "HARD_RULE", "unit": "hours", "label_vi": "Thời gian hạ nhiệt sau sự cố (Điều 12)"},
    "rank_weights": {"category": "SCORING", "unit": "%", "label_vi": "Trọng số xếp hạng"},
    "min_age": {"category": "HARD_RULE", "unit": "years", "label_vi": "Độ tuổi tối thiểu sản phẩm tín dụng (Điều 3)"},
    "platinum_min_assets": {"category": "HARD_RULE", "unit": "VND", "label_vi": "Tổng tài sản tối thiểu Visa Platinum (Điều 3/4)"},
    "classic_min_assets": {"category": "SIGNAL_THRESHOLD", "unit": "VND", "label_vi": "Ngưỡng tài sản gợi ý chủ động Visa Classic (Q2)"},
    "casa_ratio_threshold": {"category": "SIGNAL_THRESHOLD", "unit": "ratio", "label_vi": "Ngưỡng tỷ trọng CASA thấp"},
    "max_open_leads": {"category": "CONTACT_POLICY", "unit": "count", "label_vi": "Trần Lead đang mở trên mỗi khách hàng"},
    "max_contacts_per_30d": {"category": "CONTACT_POLICY", "unit": "count", "label_vi": "Giới hạn số lần liên hệ tiếp thị / 30 ngày"},
    "product_rejection_cooldown_days": {"category": "CONTACT_POLICY", "unit": "days", "label_vi": "Thời gian tạm dừng chào lại sau khi KH từ chối SP"},
    "card_min_ratings": {"category": "HARD_RULE", "unit": "list", "label_vi": "Danh sách hạng tín dụng tối thiểu mở thẻ"},
    "platinum_ratings": {"category": "HARD_RULE", "unit": "list", "label_vi": "Danh sách hạng tín dụng Visa Platinum"},
}


def today() -> date:
    return datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()


def effective_parameters(release: Dict[str, Any] | None) -> Dict[str, Any]:
    """Return full parameter set with defaults merged beneath release-declared overrides."""
    merged = dict(DEFAULT_PARAMETERS)
    if release and isinstance(release.get("parameters"), dict):
        merged.update(release["parameters"])
    return merged


def parameter_provenance(release: Dict[str, Any] | None) -> Dict[str, str]:
    """Track which parameters come from an approved KBM release vs POC default."""
    declared = set((release or {}).get("parameters", {}).keys())
    approved = (release or {}).get("status") == "APPROVED"
    return {
        k: ("KBM_APPROVED" if approved and k in declared else "POC_DEFAULT")
        for k in DEFAULT_PARAMETERS
    }


def ensure_rule_schema(conn: Any) -> None:
    """Separate append-only proposals, approvals, and revocations. Hub resets never erase decision history."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS c360_rule_drafts (
            release_id TEXT PRIMARY KEY,
            maker TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
            effective_from DATE NOT NULL,
            effective_to DATE CHECK (effective_to > effective_from),
            maturity_days INTEGER NOT NULL CHECK (maturity_days BETWEEN 1 AND 365),
            utilization_threshold NUMERIC NOT NULL CHECK (utilization_threshold > 0 AND utilization_threshold <= 1),
            extended_parameters JSONB NOT NULL DEFAULT '{}'::jsonb,
            basis JSONB NOT NULL,
            UNIQUE (release_id, maker)
        )
    """)
    conn.execute(
        "ALTER TABLE c360_rule_drafts ADD COLUMN IF NOT EXISTS extended_parameters JSONB NOT NULL DEFAULT '{}'::jsonb"
    )
    conn.execute("""
        CREATE TABLE IF NOT EXISTS c360_rule_approvals (
            release_id TEXT PRIMARY KEY,
            maker TEXT NOT NULL,
            checker TEXT NOT NULL CHECK (lower(checker) <> lower(maker)),
            approved_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
            FOREIGN KEY (release_id, maker) REFERENCES c360_rule_drafts(release_id, maker)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS c360_rule_revocations (
            release_id TEXT PRIMARY KEY REFERENCES c360_rule_approvals(release_id),
            revoked_by TEXT NOT NULL,
            reason TEXT NOT NULL,
            revoked_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
        )
    """)
    conn.execute("""
        CREATE OR REPLACE FUNCTION c360_rule_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP <> 'INSERT' OR current_user = 'vab_app_user'
               OR current_setting('app.branch_id', true) IS DISTINCT FROM 'ALL' THEN
                RAISE EXCEPTION 'C360 rule history is immutable. Only head office may approve.';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    for table, events in (
        ("c360_rule_drafts", "UPDATE OR DELETE"),
        ("c360_rule_approvals", "INSERT OR UPDATE OR DELETE"),
        ("c360_rule_revocations", "INSERT OR UPDATE OR DELETE"),
    ):
        conn.execute(f"DROP TRIGGER IF EXISTS enforce_append_only ON {table}")
        conn.execute(f"""CREATE TRIGGER enforce_append_only BEFORE {events} ON {table}
                         FOR EACH ROW EXECUTE FUNCTION c360_rule_append_only()""")


_BASE_SELECT = """
    SELECT d.release_id, d.maker, d.effective_from, d.effective_to, d.maturity_days,
           d.utilization_threshold, d.extended_parameters, d.basis, d.created_at,
           a.checker, a.approved_at,
           rv.revoked_by, rv.reason AS revoke_reason, rv.revoked_at
    FROM c360_rule_drafts d
    LEFT JOIN c360_rule_approvals a USING (release_id)
    LEFT JOIN c360_rule_revocations rv USING (release_id)
"""
_DOC_SELECT = """
    SELECT d.id AS doc_id, v.id AS version_id, d.name AS title, v.version_no, v.effective_date
    {content}
    FROM kbm_documents d JOIN kbm_document_versions v ON v.doc_id=d.id AND d.active_version_id=v.id
    JOIN kbm_spaces s ON s.id=d.space_id
    WHERE s.id='shared_bank' AND s.type='SHARED' AND s.code='TOAN_HANG'
        AND d.deleted_at IS NULL AND v.publish_status='APPROVED' AND v.ai_status='READY'
        AND v.upload_status='UPLOADED'
        AND NOT EXISTS (SELECT 1 FROM kbm_folders f WHERE f.id=d.folder_id AND f.deleted_at IS NOT NULL)
"""


def _effective(doc: dict, as_of: date) -> bool:
    try:
        return date.fromisoformat(str(doc["effective_date"])[:10]) <= as_of
    except (ValueError, TypeError):
        return False


def available_documents(conn: Any) -> list[dict]:
    as_of = today()
    docs = conn.execute(_DOC_SELECT.format(content="") + " ORDER BY d.name").fetchall()
    return [doc for doc in docs if _effective(doc, as_of)]


def active_document(conn: Any, version_id: str, *, lock: bool = False) -> dict | None:
    sql = _DOC_SELECT.format(content=", v.content") + " AND v.id=%s"
    if lock:
        sql += " FOR SHARE OF d, v, s"
    doc = conn.execute(sql, (version_id,)).fetchone()
    return doc if doc and _effective(doc, today()) else None


def _clean(text: str) -> str:
    return " ".join(text.split())


# Match the metric and unit in a single phrase, never an unrelated number elsewhere in the PDF.
_METRICS = {
    "maturity_days": (r"đáo hạn", r"ngày"),
    "utilization_threshold": (r"sử dụng|hạn mức", r"%"),
    "cooling_hours": (r"hạ nhiệt", r"giờ"),
    "min_age": (r"tuổi tối thiểu|độ tuổi|từ đủ", r"tuổi"),
    "platinum_min_assets": (r"platinum", r"vnd|vnđ|đồng"),
    "classic_min_assets": (r"classic", r"vnd|vnđ|đồng"),
    "casa_ratio_threshold": (r"casa", r"%"),
    "max_open_leads": (r"lead đang mở|tối đa", r"lead"),
    "max_contacts_per_30d": (r"liên hệ|tiếp thị", r"lần\s*(?:/|trong|mỗi)\s*30 ngày"),
    "product_rejection_cooldown_days": (r"từ chối|chào lại", r"ngày"),
}


def _matches_value(key: str, value: Any, text: str) -> bool:
    if key == "rank_weights":
        labels = ("phù hợp", "cấp bách", "phản hồi", "giá trị")
        return (isinstance(value, list) and len(value) == 4
                and all(type(v) is int and 0 <= v <= 100 for v in value) and sum(value) == 100
                and all(re.search(rf"\b{label}\s*[:=]?\s*{v}\s*%", text, re.I)
                        for label, v in zip(labels, value)))
    if key in ("card_min_ratings", "platinum_ratings"):
        label = "platinum" if key == "platinum_ratings" else "thẻ"
        groups = re.findall(rf"(?:xếp )?hạng (?:tín dụng )?{label}\s*[:=]\s*([^.;]+)", text, re.I)
        return bool(value) and len(value) == len(set(value)) and all(
            re.fullmatch("[A-Z]{1,3}[+-]?", rating) for rating in value
        ) and any(sorted(value) == sorted(re.split(r"\s*[,/]\s*", group.strip().upper())) for group in groups)
    metric, unit = _METRICS[key]
    number = r"\d+(?:[.,]\d+)?" if unit == "%" else r"(?:\d{1,3}(?:[., ]\d{3})+|\d+)" if key.endswith("_assets") else r"\d+"
    pattern = rf"\b(?:{metric})\b[^\d.;]{{0,50}}?({number})\s*(?:{unit})(?!\w)"
    for found in re.findall(pattern, text, re.I):
        actual = Decimal(found.replace(",", ".")) / 100 if unit == "%" else Decimal(re.sub(r"\D", "", found))
        if actual == Decimal(str(value)):
            return True
    return False


def make_basis(doc: dict, clause: str, excerpt: str, utilization_clause: str, utilization_excerpt: str,
               parameters: dict, parameter_evidence: dict | None = None,
               service_evidence: dict | None = None) -> dict:
    """Use exact excerpts, ignoring whitespace breaks introduced by PDF extraction."""
    content = _clean(doc["content"])
    for section, text in ((clause, excerpt), (utilization_clause, utilization_excerpt)):
        if not _clean(section) or _clean(section) not in _clean(text) or _clean(text) not in content:
            raise ValueError("Trích đoạn phải có tên điều khoản và khớp nguyên văn với phiên bản KBM.")
    care = {}
    for kind, source in (service_evidence or {}).items():
        section, quote = _clean(source["clause"]), _clean(source["excerpt"])
        if (kind not in SERVICE_CLAUSES or not section or section == quote
                or not re.search(rf"(?<!\w){re.escape(section)}(?!\w)", quote) or quote not in content):
            raise ValueError("Căn cứ xử lý sự cố phải khớp điều khoản trong phiên bản KBM.")
        care[kind] = {"clause": section, "excerpt": quote}
    evidence = {}
    extended = parameters.keys() - set(CORE_PARAMETER_KEYS)
    if (parameter_evidence or {}).keys() - extended:
        raise ValueError("Căn cứ không có tham số tương ứng.")
    for key in sorted(extended):
        source = (parameter_evidence or {}).get(key, {"clause": clause, "excerpt": excerpt})
        section, quote = _clean(source["clause"]), _clean(source["excerpt"])
        if not section or section not in quote or quote not in content or not _matches_value(key, parameters[key], quote):
            raise ValueError(f"{PARAMETER_METADATA[key]['label_vi']} cần trích đúng điều khoản, giá trị và đơn vị trong KBM.")
        evidence[key] = {"clause": section, "excerpt": quote}
    if not _matches_value("maturity_days", parameters["maturity_days"], _clean(excerpt)):
        raise ValueError("Trích đoạn đáo hạn phải chứa đúng số ngày đã khai báo.")
    if not _matches_value("utilization_threshold", parameters["utilization_threshold"], _clean(utilization_excerpt)):
        raise ValueError("Trích đoạn sử dụng hạn mức phải chứa đúng tỷ lệ phần trăm đã khai báo.")
    return {
        **{key: doc[key] for key in ("doc_id", "version_id", "version_no", "title", "effective_date")},
        "clause": clause, "excerpt": excerpt, "utilization_clause": utilization_clause,
        "utilization_excerpt": utilization_excerpt,
        **({"parameter_evidence": evidence} if evidence else {}),
        **({"service_evidence": care} if care else {}),
        "content_sha256": hashlib.sha256(doc["content"].encode()).hexdigest(),
    }


def basis_matches(doc: dict | None, basis: dict, parameters: dict) -> bool:
    if not doc:
        return False
    try:
        return basis == make_basis(doc, basis["clause"], basis["excerpt"], basis["utilization_clause"],
                                   basis["utilization_excerpt"], parameters, basis.get("parameter_evidence"),
                                   basis.get("service_evidence"))
    except (KeyError, TypeError, ValueError):
        return False


def release_dict(row: dict) -> dict:
    ext = row.get("extended_parameters") or {}
    if isinstance(ext, str):
        ext = json.loads(ext)
    params = {
        "maturity_days": row["maturity_days"],
        "utilization_threshold": float(row["utilization_threshold"]),
        **{k: v for k, v in ext.items() if k in DEFAULT_PARAMETERS and v is not None},
    }
    status = "REVOKED" if row.get("revoked_at") else ("APPROVED" if row.get("checker") else "DRAFT")
    return {
        "release_id": row["release_id"],
        "status": status,
        "parameters": params,
        "maker": row["maker"],
        "checker": row["checker"],
        "basis": row["basis"],
        "is_demo": False,
        "effective_from": str(row["effective_from"]),
        "effective_to": str(row["effective_to"]) if row["effective_to"] else None,
        "created_at": str(row["created_at"]),
        "approved_at": str(row["approved_at"]) if row["approved_at"] else None,
        "revoked_by": row.get("revoked_by"),
        "revoke_reason": row.get("revoke_reason"),
        "revoked_at": str(row["revoked_at"]) if row.get("revoked_at") else None,
    }


def load_release(conn: Any, as_of: date | None = None) -> dict:
    """Select the latest non-revoked started release. Never silently revert to DEMO after approval."""
    day = as_of or today()
    rows = conn.execute(_BASE_SELECT + """
        WHERE a.release_id IS NOT NULL AND d.effective_from <= %s
        ORDER BY d.effective_from DESC, a.approved_at DESC, d.release_id DESC
    """, (day,)).fetchall()
    if not rows:
        if requires_approval():
            return {"release_id": "UNAVAILABLE", "status": "BLOCKED", "is_demo": False,
                    "parameters": {}, "basis": {},
                    "notice": "Tạm dừng chào bán vì chưa có bộ luật KBM đã duyệt đến ngày áp dụng."}
        return {
            "release_id": "DEMO",
            "status": "DEMO",
            "parameters": {k: DEFAULT_PARAMETERS[k] for k in CORE_PARAMETER_KEYS},
            "basis": {},
            "is_demo": True,
            "notice": DEMO_NOTICE,
        }

    # Skip explicitly revoked releases to allow clean rollback to prior valid approved release.
    candidate_row = next((r for r in rows if not r.get("revoked_at")), None)
    if not candidate_row:
        latest = rows[0]
        return {
            "release_id": latest["release_id"],
            "status": "BLOCKED",
            "is_demo": False,
            "parameters": {k: DEFAULT_PARAMETERS[k] for k in CORE_PARAMETER_KEYS},
            "basis": {},
            "notice": "Tạm dừng chào bán vì bộ luật đã bị thu hồi và không còn bản duyệt hợp lệ thay thế.",
        }

    release = release_dict(candidate_row)
    basis = release["basis"]
    doc = active_document(conn, basis.get("version_id")) if isinstance(basis, dict) else None
    if (
        (release["effective_to"] and release["effective_to"] <= day.isoformat())
        or not basis_matches(doc, basis, release["parameters"])
    ):
        return {
            "release_id": candidate_row["release_id"],
            "status": "BLOCKED",
            "is_demo": False,
            "parameters": {k: DEFAULT_PARAMETERS[k] for k in CORE_PARAMETER_KEYS},
            "basis": {},
            "notice": "Tạm dừng chào bán vì bộ luật đã hết hạn hoặc căn cứ KBM không còn hợp lệ.",
        }
    missing = missing_policy(release["parameters"], basis)
    if requires_approval() and missing:
        return {"release_id": release["release_id"], "status": "BLOCKED", "is_demo": False,
                "parameters": {}, "basis": {}, "notice": "Thiếu căn cứ đã duyệt cho " + ", ".join(missing)}
    release["service_basis"] = {
        kind: {"doc_code": basis["doc_id"], "doc_title": basis["title"], "version_id": basis["version_id"],
               "article": item["clause"], **item, "is_demo": False}
        for kind, item in basis.get("service_evidence", {}).items()
    }
    cooling = basis.get("parameter_evidence", {}).get("cooling_hours")
    if cooling:
        release["cooling_basis"] = {
            "doc_code": basis["doc_id"], "doc_title": basis["title"], "version_id": basis["version_id"],
            "article": cooling["clause"], **cooling, "is_demo": False,
        }
    release["basis"] = {key: basis[key] for key in ("doc_id", "version_id", "version_no")}
    return release


def history(conn: Any) -> list[dict]:
    return [release_dict(r) for r in conn.execute(_BASE_SELECT + " ORDER BY d.created_at DESC").fetchall()]


def locked_draft(conn: Any, release_id: str) -> dict | None:
    conn.execute("SELECT pg_advisory_xact_lock(198782301)")
    row = conn.execute(_BASE_SELECT + " WHERE d.release_id=%s FOR UPDATE OF d", (release_id,)).fetchone()
    return release_dict(row) if row else None
