"""VietABank C360 · Knowledge Base Management (KBM v3) Core Service.

PostgreSQL-backed Drive-style Knowledge Hub:
- 3 storage space kinds: Personal (Kho của tôi), Shared Bank (Kho dùng chung), Department (Kho theo khối).
- Multi-level folders & documents with stable document IDs and full Document Versioning.
- Simplified 2-layer RBAC: Space Roles (MEMBER, REVIEWER, MANAGER) + Item/Folder Shares with automatic inheritance.
- Asynchronous 12-step processing pipeline & worker queue with batch grouping, step-level retry, and cancel.
- Strict separation of upload_status, ai_status, and publish_status.
- Organization review & approval workflow with self-review block, batch approval, and RAG isolation.
- Side-by-side version comparison with line diff + AI Gateway change summary (clearly separated from original text).
- Scoped Ask AI with pre-retrieval permission & active-version enforcement via existing AI Gateway.
- Event Bus / Audit synchronization with platform audit_log.
"""

from __future__ import annotations

import base64
import difflib
import io
import json
import logging
import mimetypes
import os
import re
import threading
import time
import unicodedata
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from services import gateway, kbm_client
from services.db import RLS_APP_ROLE, pg_connect
from services.kbm_client import KbmIndexError
from services.citation_service import build_citations, source_tag
from services.prompt_guard import ANTI_INJECTION_SYSTEM_DIRECTIVE, wrap_untrusted_chunks

logger = logging.getLogger(__name__)

STORAGE_DIR = Path(__file__).resolve().parent.parent / "data" / "kbm_storage"
STORAGE_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_FORMATS = {"PDF", "DOCX", "DOC", "XLSX", "XLS", "CSV", "TXT", "MD", "PNG", "JPG", "JPEG"}
MAX_FILE_BYTES = 50 * 1024 * 1024  # 50 MB

PIPELINE_STEPS: List[Dict[str, str]] = [
    {"key": "receive", "label": "Tiếp nhận tài liệu"},
    {"key": "validate", "label": "Kiểm tra định dạng & tính hợp lệ"},
    {"key": "store_raw", "label": "Lưu tài liệu gốc"},
    {"key": "enqueue", "label": "Đưa tác vụ vào hàng đợi"},
    {"key": "parse", "label": "Parsing cấu trúc tài liệu"},
    {"key": "ocr", "label": "OCR nhận diện chữ"},
    {"key": "extract", "label": "Trích xuất & chuẩn hóa nội dung"},
    {"key": "chunk", "label": "Chunking phân đoạn ngữ nghĩa"},
    {"key": "metadata", "label": "Gắn metadata & phạm vi quyền"},
    {"key": "embed", "label": "Embedding qua AI Gateway"},
    {"key": "index", "label": "Indexing vào kho tri thức"},
    {"key": "ready", "label": "Sẵn sàng cho AI"},
]


INDEX_SYNC_SECONDS = 60
INDEXED_DETAIL = "Đã lưu vào chỉ mục tìm kiếm dùng chung với AI Agent"
MAX_SPREADSHEET_ROWS = 5000
PAGE_MARK_RE = re.compile(r"^\[Trang (\d+)\][ \t]*$", re.MULTILINE)
ISO_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
DOMAIN_CODE_RE = re.compile(r"[A-Z0-9_]{2,64}")
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


class DocumentProcessingError(ValueError):
    """The document has no usable text; the message is shown to the user."""


def _now_ms() -> int:
    return int(time.time() * 1000)


def _uid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def _today_iso() -> str:
    return date.today().isoformat()


def _clean_domains(codes: Any) -> List[str]:
    """Business-domain codes of the KBM taxonomy, which decide what domain-limited agents may use."""
    cleaned = {str(c).strip().upper() for c in codes or []}
    if not all(DOMAIN_CODE_RE.fullmatch(c) for c in cleaned):
        raise ValueError("Mã nghiệp vụ không hợp lệ.")
    return sorted(cleaned)


def _detect_format(filename: str) -> str:
    ext = (filename or "").rsplit(".", 1)[-1].upper() if "." in (filename or "") else ""
    return ext or "TXT"


def _normalize_vi(text: str) -> str:
    s = unicodedata.normalize("NFD", str(text or "").lower())
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return s.replace("đ", "d")


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", str(name or "file"))
    return cleaned[:120] or "file"


def _starts_new_page(element: Any) -> bool:
    return any(
        el.tag == f"{_W}lastRenderedPageBreak" or (el.tag == f"{_W}br" and el.get(f"{_W}type") == "page")
        for el in element.iter()
    )


def _docx_text(doc: Any) -> str:
    """Paragraphs and tables in reading order, with [Trang n] marks where Word recorded page breaks."""
    lines: List[str] = []
    page = 1
    for block in doc.iter_inner_content():
        for part in getattr(block, "rows", None) or [block]:
            if hasattr(part, "cells"):
                text = " | ".join(c.text.strip() for c in part.cells if c.text.strip())
            else:
                text = part.text.strip()
            if lines and _starts_new_page(getattr(part, "_tr", None) if hasattr(part, "cells") else part._element):
                page += 1
                lines.append(f"[Trang {page}]")
            if text:
                lines.append(text)
    if page > 1:
        lines.insert(0, "[Trang 1]")
    return "\n".join(lines)


def _split_pages(content: str) -> List[Dict[str, Any]]:
    """Turn text with [Trang n] marks into pages; text without marks is page 1."""
    parts = PAGE_MARK_RE.split(content or "")
    pages = [{"page": 1, "text": parts[0]}]
    pages += [{"page": max(1, int(no)), "text": text} for no, text in zip(parts[1::2], parts[2::2])]
    return [p for p in pages if p["text"].strip()]


def _parse_file_bytes(filename: str, raw: bytes) -> Tuple[str, bool]:
    """Extract text from uploaded bytes. Returns (text, needs_ocr).

    Text is empty when OCR is needed. Raises DocumentProcessingError when the file
    cannot be read, so no made-up text is ever stored as document content.
    """
    fmt = _detect_format(filename)
    if fmt in {"TXT", "MD", "CSV"}:
        for enc in ("utf-8", "utf-8-sig", "cp1258", "latin-1"):
            try:
                return raw.decode(enc), False
            except Exception:
                continue
        return raw.decode("utf-8", errors="ignore"), False

    if fmt in {"PNG", "JPG", "JPEG"}:
        return "", True

    if fmt == "PDF":
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(raw))
            pages = []
            for idx, page in enumerate(reader.pages, 1):
                txt = (page.extract_text() or "").strip()
                if txt:
                    pages.append(f"[Trang {idx}]\n{txt}")
            joined = "\n\n".join(pages).strip()
            if len(joined) >= 25:
                return joined, False
        except Exception as exc:
            logger.warning("KBM PDF text extraction failed, trying OCR: %s", exc)
        return "", True

    if fmt in {"DOCX", "DOC"}:
        import docx

        try:
            doc = docx.Document(io.BytesIO(raw))
            text = _docx_text(doc)
        except Exception as exc:
            if fmt == "DOC":
                raise DocumentProcessingError("Chưa đọc được định dạng .doc cũ. Hãy lưu lại thành .docx rồi tải lên.") from exc
            raise DocumentProcessingError("Không đọc được tệp Word: tệp bị hỏng hoặc có mật khẩu.") from exc
        return text, False

    if fmt in {"XLSX", "XLS"}:
        import openpyxl

        try:
            wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
            out: List[str] = []
            row_count = 0
            for sheet in wb.sheetnames:
                ws = wb[sheet]
                out.append(f"=== Sheet: {sheet} ===")
                for row in ws.iter_rows(values_only=True):
                    vals = [str(v).strip() for v in row if v is not None and str(v).strip()]
                    if vals:
                        out.append(" | ".join(vals))
                        row_count += 1
                    if row_count > MAX_SPREADSHEET_ROWS:
                        raise DocumentProcessingError(f"Bảng tính vượt {MAX_SPREADSHEET_ROWS} dòng. Hãy tách nhỏ tệp rồi tải lại.")
            wb.close()
        except DocumentProcessingError:
            raise
        except Exception as exc:
            if fmt == "XLS":
                raise DocumentProcessingError("Chưa đọc được định dạng .xls cũ. Hãy lưu lại thành .xlsx rồi tải lên.") from exc
            raise DocumentProcessingError("Không đọc được bảng tính: tệp bị hỏng hoặc có mật khẩu.") from exc
        return ("\n".join(out).strip() if row_count else ""), False

    return raw.decode("utf-8", errors="ignore")[:8000], False


def _build_done_pipeline_log(is_scan_pdf: bool, ts: int) -> List[Dict[str, Any]]:
    log = []
    for i, step in enumerate(PIPELINE_STEPS):
        if step["key"] == "ocr" and not is_scan_pdf:
            log.append(
                {
                    "step": step["key"],
                    "label": step["label"],
                    "status": "skipped",
                    "detail": "Tài liệu có sẵn lớp văn bản — bỏ qua OCR",
                    "durationMs": 0,
                    "at": ts,
                }
            )
        elif step["key"] in {"embed", "index"}:
            log.append(
                {
                    "step": step["key"],
                    "label": step["label"],
                    "status": "pending",
                    "detail": "Đang chờ lập chỉ mục",
                    "durationMs": 0,
                    "at": ts,
                }
            )
        else:
            log.append(
                {
                    "step": step["key"],
                    "label": step["label"],
                    "status": "done",
                    "detail": "Hoàn tất",
                    "durationMs": 0,
                    "at": ts,
                }
            )
    return log


def compute_line_diff(old_text: str, new_text: str) -> Dict[str, Any]:
    """Compute aligned side-by-side line diff (add, del, mod, same)."""
    a = (old_text or "").splitlines()
    b = (new_text or "").splitlines()
    sm = difflib.SequenceMatcher(None, a, b)
    rows: List[Dict[str, Any]] = []
    stats = {"add": 0, "del": 0, "mod": 0, "same": 0}

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                rows.append({"type": "same", "leftNo": i1 + k + 1, "rightNo": j1 + k + 1, "left": a[i1 + k], "right": b[j1 + k]})
                stats["same"] += 1
        elif tag == "replace":
            n_left = i2 - i1
            n_right = j2 - j1
            pair_n = max(n_left, n_right)
            for k in range(pair_n):
                has_l = k < n_left
                has_r = k < n_right
                if has_l and has_r:
                    rows.append({"type": "mod", "leftNo": i1 + k + 1, "rightNo": j1 + k + 1, "left": a[i1 + k], "right": b[j1 + k]})
                    stats["mod"] += 1
                elif has_l:
                    rows.append({"type": "del", "leftNo": i1 + k + 1, "rightNo": None, "left": a[i1 + k], "right": ""})
                    stats["del"] += 1
                else:
                    rows.append({"type": "add", "leftNo": None, "rightNo": j1 + k + 1, "left": "", "right": b[j1 + k]})
                    stats["add"] += 1
        elif tag == "delete":
            for k in range(i1, i2):
                rows.append({"type": "del", "leftNo": k + 1, "rightNo": None, "left": a[k], "right": ""})
                stats["del"] += 1
        elif tag == "insert":
            for k in range(j1, j2):
                rows.append({"type": "add", "leftNo": None, "rightNo": k + 1, "left": "", "right": b[k]})
                stats["add"] += 1

    return {"rows": rows, "stats": stats}


class KbmHubService:
    """Production PostgreSQL + Async Worker Queue service for VietABank Knowledge Hub."""

    def __init__(self, ai_svc: Optional[Any] = None, worker_step_delay: float = 0.0) -> None:
        self.ai_svc = ai_svc
        self.worker_step_delay = worker_step_delay
        self._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="kbm-worker")
        self._cancel_flags: Dict[str, threading.Event] = {}
        self._lock = threading.Lock()
        self._sync_wake = threading.Event()
        self.ensure_schema()
        self.seed_if_empty()

    # ------------------------------------------------------------------
    # Schema & Seed
    # ------------------------------------------------------------------
    def ensure_schema(self) -> None:
        ddl = [
            """
            CREATE TABLE IF NOT EXISTS kbm_spaces (
                id TEXT PRIMARY KEY,
                type TEXT NOT NULL,
                code TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                created_at BIGINT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS kbm_space_members (
                space_id TEXT NOT NULL REFERENCES kbm_spaces(id) ON DELETE CASCADE,
                target_type TEXT NOT NULL,
                target_id TEXT NOT NULL,
                role TEXT NOT NULL,
                PRIMARY KEY (space_id, target_type, target_id, role)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS kbm_groups (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                members_json JSONB NOT NULL DEFAULT '[]'::jsonb
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS kbm_folders (
                id TEXT PRIMARY KEY,
                space_id TEXT NOT NULL,
                parent_id TEXT NULL,
                name TEXT NOT NULL,
                owner TEXT NOT NULL,
                shares_json JSONB NOT NULL DEFAULT '[]'::jsonb,
                starred_by_json JSONB NOT NULL DEFAULT '[]'::jsonb,
                created_at BIGINT NOT NULL,
                updated_at BIGINT NOT NULL,
                deleted_at BIGINT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS kbm_documents (
                id TEXT PRIMARY KEY,
                space_id TEXT NOT NULL,
                folder_id TEXT NULL,
                name TEXT NOT NULL,
                format TEXT NOT NULL,
                size_bytes BIGINT NOT NULL DEFAULT 0,
                source TEXT NOT NULL DEFAULT 'Upload',
                source_detail TEXT NOT NULL DEFAULT '',
                owner TEXT NOT NULL,
                active_version_id TEXT NULL,
                shares_json JSONB NOT NULL DEFAULT '[]'::jsonb,
                starred_by_json JSONB NOT NULL DEFAULT '[]'::jsonb,
                last_opened_json JSONB NOT NULL DEFAULT '{}'::jsonb,
                created_at BIGINT NOT NULL,
                updated_at BIGINT NOT NULL,
                deleted_at BIGINT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS kbm_document_versions (
                id TEXT PRIMARY KEY,
                doc_id TEXT NOT NULL REFERENCES kbm_documents(id) ON DELETE CASCADE,
                version_no INT NOT NULL,
                created_by TEXT NOT NULL,
                created_at BIGINT NOT NULL,
                change_reason TEXT NOT NULL DEFAULT '',
                effective_date TEXT NOT NULL DEFAULT '',
                upload_status TEXT NOT NULL DEFAULT 'UPLOADED',
                ai_status TEXT NOT NULL DEFAULT 'QUEUED',
                publish_status TEXT NOT NULL DEFAULT 'DRAFT',
                is_scan_pdf BOOLEAN NOT NULL DEFAULT FALSE,
                storage_path TEXT NOT NULL DEFAULT '',
                content TEXT NOT NULL DEFAULT '',
                pipeline_log_json JSONB NOT NULL DEFAULT '[]'::jsonb,
                chunks_json JSONB NOT NULL DEFAULT '[]'::jsonb,
                tokens_used INT NOT NULL DEFAULT 0,
                restored_from_version_no INT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS kbm_batches (
                id TEXT PRIMARY KEY,
                label TEXT NOT NULL,
                source TEXT NOT NULL,
                target_space_id TEXT NOT NULL,
                target_folder_id TEXT NULL,
                created_by TEXT NOT NULL,
                created_at BIGINT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS kbm_queue_jobs (
                id TEXT PRIMARY KEY,
                batch_id TEXT NOT NULL,
                doc_id TEXT NULL,
                version_id TEXT NULL,
                file_name TEXT NOT NULL,
                format TEXT NOT NULL,
                size_bytes BIGINT NOT NULL DEFAULT 0,
                source TEXT NOT NULL DEFAULT 'Upload',
                target_space_id TEXT NOT NULL,
                target_folder_id TEXT NULL,
                created_by TEXT NOT NULL,
                status TEXT NOT NULL,
                current_step_index INT NOT NULL DEFAULT 0,
                retry_count INT NOT NULL DEFAULT 0,
                error_message TEXT NOT NULL DEFAULT '',
                invalid_reason TEXT NOT NULL DEFAULT '',
                simulate_fail_step INT NULL,
                is_scan_pdf BOOLEAN NOT NULL DEFAULT FALSE,
                created_at BIGINT NOT NULL,
                updated_at BIGINT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS kbm_reviews (
                id TEXT PRIMARY KEY,
                doc_id TEXT NOT NULL,
                version_id TEXT NOT NULL,
                base_version_id TEXT NULL,
                target_space_id TEXT NOT NULL,
                target_folder_id TEXT NULL,
                submitted_by TEXT NOT NULL,
                submitted_at BIGINT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                is_version_update BOOLEAN NOT NULL DEFAULT FALSE,
                status TEXT NOT NULL DEFAULT 'PENDING',
                reviewed_by TEXT NULL,
                reviewed_at BIGINT NULL,
                decision_reason TEXT NOT NULL DEFAULT ''
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS kbm_connectors (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                endpoint TEXT NOT NULL,
                target_space_id TEXT NOT NULL,
                target_folder_id TEXT NULL,
                schedule TEXT NOT NULL DEFAULT 'Hàng ngày lúc 22:00',
                status TEXT NOT NULL DEFAULT 'ACTIVE',
                last_sync_at BIGINT NULL,
                last_sync_result TEXT NOT NULL DEFAULT '',
                history_json JSONB NOT NULL DEFAULT '[]'::jsonb
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS kbm_audit_logs (
                id BIGSERIAL PRIMARY KEY,
                created_at BIGINT NOT NULL,
                username TEXT NOT NULL,
                action TEXT NOT NULL,
                target TEXT NOT NULL,
                detail TEXT NOT NULL DEFAULT ''
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS kbm_settings (
                key TEXT PRIMARY KEY,
                value_json JSONB NOT NULL DEFAULT '{}'::jsonb
            )
            """,
        ]
        with pg_connect(bypass_rls=True) as db:
            ddl += [
                "ALTER TABLE kbm_document_versions ADD COLUMN IF NOT EXISTS index_doc_id INTEGER",
                "ALTER TABLE kbm_documents ADD COLUMN IF NOT EXISTS domain_codes JSONB NOT NULL DEFAULT '[]'::jsonb",
                # Lets a space manager see only the activity of the spaces they manage
                "ALTER TABLE kbm_audit_logs ADD COLUMN IF NOT EXISTS space_id TEXT",
                # Every deleted version, cascades included, is queued for removal from the search index
                "CREATE TABLE IF NOT EXISTS kbm_index_deletions (version_id TEXT PRIMARY KEY)",
                """
                CREATE OR REPLACE FUNCTION kbm_queue_index_deletion() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    INSERT INTO kbm_index_deletions(version_id) VALUES (OLD.id) ON CONFLICT DO NOTHING;
                    RETURN OLD;
                END $$
                """,
                """
                CREATE OR REPLACE TRIGGER kbm_version_deleted AFTER DELETE ON kbm_document_versions
                FOR EACH ROW WHEN (OLD.index_doc_id IS NOT NULL) EXECUTE FUNCTION kbm_queue_index_deletion()
                """,
            ]
            for stmt in ddl:
                db.execute(stmt)
            try:
                db.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {RLS_APP_ROLE}")
                db.execute(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {RLS_APP_ROLE}")
            except Exception:
                pass
            db.commit()

    def seed_if_empty(self, force: bool = False) -> None:
        with pg_connect(bypass_rls=True) as db:
            if not force:
                row = db.execute("SELECT COUNT(*) AS c FROM kbm_spaces").fetchone()
                if row and int(row["c"]) > 0:
                    return
            else:
                for tbl in (
                    "kbm_audit_logs",
                    "kbm_connectors",
                    "kbm_reviews",
                    "kbm_queue_jobs",
                    "kbm_batches",
                    "kbm_document_versions",
                    "kbm_documents",
                    "kbm_folders",
                    "kbm_space_members",
                    "kbm_groups",
                    "kbm_spaces",
                    "kbm_settings",
                ):
                    db.execute(f"DELETE FROM {tbl}")

            now = _now_ms()
            hr = 3600_000
            day = 24 * hr

            # Settings
            db.execute(
                "INSERT INTO kbm_settings(key, value_json) VALUES (%s, %s) ON CONFLICT (key) DO UPDATE SET value_json=excluded.value_json",
                ("runtime", json.dumps({"maxConcurrentWorkers": 2, "simulateNextFailure": False})),
            )

            # Groups mapped to real app_users
            groups = [
                ("grp_all_bank", "Toàn nhân viên VietABank", ["admin_vietabank", "bm_hn01", "bm_hcm01", "rm_hn01", "rm_hcm01", "analyst_c360"]),
                ("grp_khcn", "Khối Khách hàng cá nhân", ["bm_hn01", "bm_hcm01", "rm_hn01", "rm_hcm01"]),
                ("grp_khdn", "Khối Khách hàng doanh nghiệp", ["bm_hn01", "bm_hcm01", "rm_hcm01"]),
                ("grp_cntt", "Khối Công nghệ thông tin", ["admin_vietabank", "analyst_c360"]),
                ("grp_qtrr", "Khối Quản trị rủi ro", ["admin_vietabank", "bm_hn01", "analyst_c360"]),
                ("grp_vh", "Khối Vận hành", ["admin_vietabank", "bm_hcm01"]),
                ("grp_ns", "Khối Nhân sự", ["admin_vietabank", "bm_hn01"]),
            ]
            for gid, gname, members in groups:
                db.execute("INSERT INTO kbm_groups(id, name, members_json) VALUES (%s,%s,%s)", (gid, gname, json.dumps(members)))

            # Spaces (Shared Bank + 6 Departments per Spec §3)
            spaces = [
                ("shared_bank", "SHARED", "TOAN_HANG", "Kho dùng chung", "Tri thức, quy định và hướng dẫn được công bố chung toàn ngân hàng."),
                ("dept_khcn", "DEPARTMENT", "KHCN", "Khối Khách hàng cá nhân", "Tài liệu sản phẩm, quy trình tín dụng và tư vấn KHCN."),
                ("dept_khdn", "DEPARTMENT", "KHDN", "Khối Khách hàng doanh nghiệp", "Chính sách tín dụng doanh nghiệp, bảo lãnh và tài trợ thương mại."),
                ("dept_cntt", "DEPARTMENT", "CNTT", "Khối Công nghệ thông tin", "Kiến trúc hệ thống, tiêu chuẩn an toàn thông tin và vận hành CNTT."),
                ("dept_qtrr", "DEPARTMENT", "QTRR", "Khối Quản trị rủi ro", "Khung quản trị rủi ro tín dụng, vận hành và tuân thủ."),
                ("dept_vh", "DEPARTMENT", "VH", "Khối Vận hành", "Quy trình giao dịch quầy, thanh toán, đối soát và bàn giao ca."),
                ("dept_ns", "DEPARTMENT", "NS", "Khối Nhân sự", "Chính sách nhân sự, đào tạo hội nhập và chế độ phúc lợi."),
            ]
            for sid, stype, code, name, desc in spaces:
                db.execute(
                    "INSERT INTO kbm_spaces(id, type, code, name, description, created_at) VALUES (%s,%s,%s,%s,%s,%s)",
                    (sid, stype, code, name, desc, now - 30 * day),
                )

            # Space memberships (2-layer simplified RBAC)
            memberships = [
                ("shared_bank", "group", "grp_all_bank", "MEMBER"),
                ("shared_bank", "user", "admin_vietabank", "MANAGER"),
                ("shared_bank", "user", "admin_vietabank", "REVIEWER"),
                ("shared_bank", "user", "bm_hn01", "REVIEWER"),
                ("dept_khcn", "group", "grp_khcn", "MEMBER"),
                ("dept_khcn", "user", "bm_hn01", "MANAGER"),
                ("dept_khcn", "user", "bm_hn01", "REVIEWER"),
                ("dept_khcn", "user", "admin_vietabank", "REVIEWER"),
                ("dept_khdn", "group", "grp_khdn", "MEMBER"),
                ("dept_khdn", "user", "bm_hcm01", "MANAGER"),
                ("dept_khdn", "user", "bm_hcm01", "REVIEWER"),
                ("dept_cntt", "group", "grp_cntt", "MEMBER"),
                ("dept_cntt", "user", "admin_vietabank", "MANAGER"),
                ("dept_cntt", "user", "admin_vietabank", "REVIEWER"),
                ("dept_qtrr", "group", "grp_qtrr", "MEMBER"),
                ("dept_qtrr", "user", "admin_vietabank", "MANAGER"),
                ("dept_qtrr", "user", "bm_hn01", "REVIEWER"),
                ("dept_vh", "group", "grp_vh", "MEMBER"),
                ("dept_vh", "user", "bm_hcm01", "MANAGER"),
                ("dept_vh", "user", "admin_vietabank", "REVIEWER"),
                ("dept_ns", "group", "grp_ns", "MEMBER"),
                ("dept_ns", "user", "admin_vietabank", "MANAGER"),
                ("dept_ns", "user", "admin_vietabank", "REVIEWER"),
            ]
            for sid, tt, tid, role in memberships:
                db.execute(
                    "INSERT INTO kbm_space_members(space_id, target_type, target_id, role) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                    (sid, tt, tid, role),
                )

            # Folders
            folders = [
                ("fld_shared_policy", "shared_bank", None, "Quy định & Biểu phí", "admin_vietabank", []),
                ("fld_shared_guide", "shared_bank", None, "Hướng dẫn nghiệp vụ", "admin_vietabank", []),
                ("fld_khcn_credit", "dept_khcn", None, "Quy trình Tín dụng KHCN", "bm_hn01", []),
                ("fld_khcn_cards", "dept_khcn", None, "Sản phẩm Thẻ & Ngân hàng số", "bm_hn01", []),
                ("fld_khdn_docs", "dept_khdn", None, "Hồ sơ Tín dụng Doanh nghiệp", "bm_hcm01", []),
                ("fld_cntt_sec", "dept_cntt", None, "An toàn thông tin & AI Gateway", "admin_vietabank", []),
                ("fld_qtrr_ops", "dept_qtrr", None, "Quản trị rủi ro vận hành", "admin_vietabank", []),
                ("fld_vh_counter", "dept_vh", None, "Quy trình Giao dịch tại quầy", "bm_hcm01", []),
                ("fld_ns_onboard", "dept_ns", None, "Đào tạo & Chính sách nhân sự", "admin_vietabank", []),
                ("fld_my_admin", "personal_admin_vietabank", None, "Ghi chú điều hành", "admin_vietabank", []),
                ("fld_my_rm_shared", "personal_rm_hn01", None, "Kinh nghiệm tư vấn KHCN", "rm_hn01", [{"targetType": "user", "targetId": "bm_hn01", "role": "view"}]),
            ]
            for fid, sid, pid, name, owner, shares in folders:
                db.execute(
                    """INSERT INTO kbm_folders(id, space_id, parent_id, name, owner, shares_json, starred_by_json, created_at, updated_at)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (fid, sid, pid, name, owner, json.dumps(shares), "[]", now - 15 * day, now - 2 * day),
                )

            def seed_doc(
                doc_id: str,
                space_id: str,
                folder_id: Optional[str],
                name: str,
                fmt: str,
                size_bytes: int,
                source: str,
                source_detail: str,
                owner: str,
                versions: List[Dict[str, Any]],
                active_ver_id: Optional[str],
                starred_by: Optional[List[str]] = None,
                shares: Optional[List[Dict[str, Any]]] = None,
                updated_at: Optional[int] = None,
            ) -> None:
                u_ts = updated_at or (now - day)
                db.execute(
                    """INSERT INTO kbm_documents(id, space_id, folder_id, name, format, size_bytes, source, source_detail, owner, active_version_id, shares_json, starred_by_json, last_opened_json, created_at, updated_at)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (
                        doc_id,
                        space_id,
                        folder_id,
                        name,
                        fmt,
                        size_bytes,
                        source,
                        source_detail,
                        owner,
                        active_ver_id,
                        json.dumps(shares or []),
                        json.dumps(starred_by or []),
                        json.dumps({owner: u_ts}),
                        u_ts - 5 * day,
                        u_ts,
                    ),
                )
                for v in versions:
                    plog = v.get("pipeline_log") or _build_done_pipeline_log(bool(v.get("is_scan_pdf")), v["created_at"])
                    db.execute(
                        """INSERT INTO kbm_document_versions(id, doc_id, version_no, created_by, created_at, change_reason, effective_date, upload_status, ai_status, publish_status, is_scan_pdf, storage_path, content, pipeline_log_json, chunks_json, tokens_used)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                        (
                            v["id"],
                            doc_id,
                            v["version_no"],
                            v["created_by"],
                            v["created_at"],
                            v.get("change_reason", ""),
                            v.get("effective_date", "2026-01-01"),
                            v.get("upload_status", "UPLOADED"),
                            v.get("ai_status", "READY"),
                            v.get("publish_status", "APPROVED"),
                            bool(v.get("is_scan_pdf")),
                            "",
                            v["content"],
                            json.dumps(plog),
                            "[]",
                            0,
                        ),
                    )

            # 1. Biểu phí dịch vụ 2026 (v1 APPROVED active + v2 PENDING_REVIEW for Side-by-Side Diff demo!)
            fee_v1 = (
                "BIỂU PHÍ DỊCH VỤ NGÂN HÀNG CÁ NHÂN NĂM 2026\n\n"
                "1. Phí chuyển tiền nhanh Napas 24/7 trên VietABank EzMobile: Miễn phí cho giao dịch dưới 500 triệu VND.\n"
                "2. Phí quản lý tài khoản thanh toán: 11.000 VND/tháng (miễn phí khi số dư bình quân >= 2 triệu VND).\n"
                "3. Phí phát hành thẻ tín dụng VAB Platinum lần đầu: 300.000 VND; phí thường niên 800.000 VND/năm.\n"
                "4. Phí rút tiền mặt tại ATM khác hệ thống: 3.300 VND/giao dịch.\n"
                "5. Hiệu lực áp dụng từ ngày 01/01/2026 trên toàn hệ thống VietABank."
            )
            fee_v2 = (
                "BIỂU PHÍ DỊCH VỤ NGÂN HÀNG CÁ NHÂN NĂM 2026 (CẬP NHẬT Q4)\n\n"
                "1. Phí chuyển tiền nhanh Napas 24/7 trên VietABank EzMobile: Miễn phí cho giao dịch dưới 1 tỷ VND.\n"
                "2. Phí quản lý tài khoản thanh toán: Miễn phí toàn bộ đối với khách hàng đăng ký gói tài khoản số đẹp hoặc số dư bình quân >= 1 triệu VND.\n"
                "3. Phí phát hành thẻ tín dụng VAB Platinum lần đầu: Miễn phí trong chương trình ưu đãi; phí thường niên 800.000 VND/năm (hoàn 100% khi chi tiêu >= 30 triệu/quý).\n"
                "4. Phí rút tiền mặt tại ATM khác hệ thống: 3.300 VND/giao dịch.\n"
                "5. Bổ sung miễn phí SMS Banking biến động số dư qua OTT trên ứng dụng EzMobile.\n"
                "6. Hiệu lực áp dụng từ ngày 25/12/2026 trên toàn hệ thống VietABank."
            )
            seed_doc(
                "doc_bieuphi_2026",
                "shared_bank",
                "fld_shared_policy",
                "Biểu phí dịch vụ ngân hàng 2026.xlsx",
                "XLSX",
                184320,
                "Upload",
                "Thiết bị cá nhân",
                "admin_vietabank",
                [
                    {"id": "ver_bieuphi_v1", "version_no": 1, "created_by": "admin_vietabank", "created_at": now - 20 * day, "change_reason": "Ban hành biểu phí dịch vụ năm 2026", "effective_date": "2026-01-01", "publish_status": "APPROVED", "content": fee_v1},
                    {"id": "ver_bieuphi_v2", "version_no": 2, "created_by": "rm_hn01", "created_at": now - 3 * hr, "change_reason": "Cập nhật miễn phí thẻ Platinum lần đầu và nâng hạn mức Napas 24/7 lên 1 tỷ", "effective_date": "2026-12-25", "publish_status": "PENDING_REVIEW", "content": fee_v2},
                ],
                active_ver_id="ver_bieuphi_v1",
                starred_by=["admin_vietabank"],
                updated_at=now - 3 * hr,
            )

            # 2. Quy chế bảo mật thông tin nội bộ (v1 + v2 APPROVED)
            seed_doc(
                "doc_baomat_2026",
                "shared_bank",
                "fld_shared_policy",
                "Quy chế bảo mật thông tin nội bộ.pdf",
                "PDF",
                524000,
                "Connector",
                "SharePoint · Văn bản Hội sở",
                "admin_vietabank",
                [
                    {"id": "ver_bm_v1", "version_no": 1, "created_by": "admin_vietabank", "created_at": now - 40 * day, "change_reason": "Ban hành lần đầu", "effective_date": "2025-11-01", "publish_status": "APPROVED", "content": "QUY CHẾ BẢO MẬT THÔNG TIN NỘI BỘ\n\n1. Cấm chia sẻ tài liệu nội bộ ra ngoài ngân hàng bằng liên kết công khai.\n2. Nhân viên chỉ truy cập dữ liệu theo đúng thẩm quyền công việc."},
                    {"id": "ver_bm_v2", "version_no": 2, "created_by": "admin_vietabank", "created_at": now - 8 * day, "change_reason": "Bổ sung quy định kiểm soát PII khi dùng AI Gateway", "effective_date": "2026-12-15", "publish_status": "APPROVED", "content": "QUY CHẾ BẢO MẬT THÔNG TIN NỘI BỘ (SỬA ĐỔI 2026)\n\n1. Nghiêm cấm chia sẻ tài liệu nội bộ ra ngoài ngân hàng bằng liên kết công khai.\n2. Mọi truy vấn AI trên Kho tri thức phải kiểm tra quyền truy cập và trạng thái xuất bản trước khi nạp chunk vào ngữ cảnh mô hình.\n3. Dữ liệu PII khách hàng (CCCD, số tài khoản, SĐT) được che lọc qua AI Gateway theo phân quyền vai trò."},
                ],
                active_ver_id="ver_bm_v2",
                starred_by=["admin_vietabank", "bm_hn01"],
                updated_at=now - 8 * day,
            )

            # 3. Quy trình tín dụng KHCN (dept_khcn)
            seed_doc(
                "doc_khcn_td_2026",
                "dept_khcn",
                "fld_khcn_credit",
                "Quy trình thẩm định tín dụng KHCN 2026.pdf",
                "PDF",
                682000,
                "Upload",
                "Thiết bị cá nhân",
                "bm_hn01",
                [
                    {"id": "ver_khcn_td_v1", "version_no": 1, "created_by": "bm_hn01", "created_at": now - 12 * day, "change_reason": "Ban hành quy trình tín dụng KHCN chuẩn hóa SLA", "effective_date": "2026-06-01", "publish_status": "APPROVED", "content": "QUY TRÌNH THẨM ĐỊNH TÍN DỤNG KHÁCH HÀNG CÁ NHÂN 2026\n\n1. Thời gian thẩm định SLA: Tối đa 24 giờ làm việc cho hồ sơ vay tiêu dùng và 48 giờ cho vay mua nhà có tài sản bảo đảm.\n2. Tỷ lệ cho vay tối đa trên giá trị tài sản đảm bảo (LTV): Tối đa 80% đối với bất động sản đô thị loại I và 70% đối với khu vực khác.\n3. Điều kiện nợ xấu: Khách hàng không có nợ nhóm 2 trở lên trong vòng 12 tháng gần nhất."},
                ],
                active_ver_id="ver_khcn_td_v1",
                starred_by=["bm_hn01", "rm_hn01"],
                updated_at=now - 5 * day,
            )

            # 4. Hướng dẫn gói vay ô tô (CHANGES_REQUESTED for resubmission flow!)
            seed_doc(
                "doc_khcn_oto",
                "dept_khcn",
                "fld_khcn_credit",
                "Hướng dẫn gói vay mua ô tô ưu đãi 2026.docx",
                "DOCX",
                142000,
                "Tự soạn",
                "Trình soạn thảo KBM",
                "rm_hn01",
                [
                    {"id": "ver_oto_v1", "version_no": 1, "created_by": "rm_hn01", "created_at": now - 2 * day, "change_reason": "Đề xuất tài liệu bán hàng gói vay ô tô", "effective_date": "2026-12-26", "publish_status": "CHANGES_REQUESTED", "content": "HƯỚNG DẪN GÓI VAY MUA Ô TÔ ƯU ĐÃI 2026\n\n1. Lãi suất ưu đãi năm đầu: 7.2%/năm.\n2. Thời hạn vay tối đa: 84 tháng.\n3. Cần bổ sung điều kiện bảo hiểm vật chất xe theo quy định quản trị rủi ro."},
                ],
                active_ver_id=None,
                updated_at=now - day,
            )

            # 5. Biên bản bàn giao ca đặc biệt (Scan PDF — PENDING_REVIEW — RAG ISOLATION TEST!)
            seed_doc(
                "doc_vh_isolation",
                "dept_vh",
                "fld_vh_counter",
                "Biên bản bàn giao ca đặc biệt (Scan).pdf",
                "PDF",
                1450000,
                "Upload",
                "Thiết bị cá nhân",
                "bm_hcm01",
                [
                    {"id": "ver_vh_iso_v1", "version_no": 1, "created_by": "bm_hcm01", "created_at": now - 4 * hr, "change_reason": "Tài liệu scan chờ kiểm duyệt — kiểm thử cách ly RAG", "effective_date": "2026-12-24", "publish_status": "PENDING_REVIEW", "is_scan_pdf": True, "content": "BIÊN BẢN BÀN GIAO CA ĐẶC BIỆT (CHƯA KIỂM DUYỆT)\n\nMật mã bàn giao ca đặc biệt nội bộ: KBM-ISOLATION-TEST-999.\nTài liệu này đã hoàn tất OCR, Embedding và Indexing nhưng đang ở trạng thái CHỜ KIỂM DUYỆT nên tuyệt đối không được xuất hiện trong nguồn RAG chung."},
                ],
                active_ver_id=None,
                updated_at=now - 4 * hr,
            )

            # 6. Báo cáo rủi ro vận hành Q3 (Scan mờ — FAILED at step 6 OCR for Retry demo!)
            failed_log = []
            for idx, st in enumerate(PIPELINE_STEPS):
                if idx < 5:
                    failed_log.append({"step": st["key"], "label": st["label"], "status": "done", "detail": "Hoàn tất", "durationMs": 160 + idx * 30, "at": now - hr})
                elif idx == 5:
                    failed_log.append({"step": st["key"], "label": st["label"], "status": "failed", "detail": "Lỗi bước OCR", "error": "Dịch vụ OCR vượt thời gian chờ (timeout) ở trang scan mờ. Bấm Thử lại để chạy tiếp từ bước 6/12 (OCR).", "durationMs": 4200, "at": now - hr})
                else:
                    failed_log.append({"step": st["key"], "label": st["label"], "status": "pending", "detail": "Chưa chạy", "durationMs": 0})
            seed_doc(
                "doc_qtrr_scan_fail",
                "dept_qtrr",
                "fld_qtrr_ops",
                "Báo cáo rủi ro vận hành Q3 (Scan mờ).pdf",
                "PDF",
                2380000,
                "Upload",
                "Thiết bị cá nhân",
                "admin_vietabank",
                [
                    {"id": "ver_qtrr_fail_v1", "version_no": 1, "created_by": "admin_vietabank", "created_at": now - hr, "change_reason": "Tải lên báo cáo Q3 bản scan", "effective_date": "2026-12-23", "ai_status": "FAILED", "publish_status": "DRAFT", "is_scan_pdf": True, "pipeline_log": failed_log, "content": "BÁO CÁO RỦI RO VẬN HÀNH QUÝ 3/2026\n\n1. Tỷ lệ sự cố giao dịch tại quầy giảm 18% so với quý trước.\n2. Kiến nghị tăng cường rà soát hồ sơ scan chữ ký tại 5 chi nhánh mới."},
                ],
                active_ver_id=None,
                updated_at=now - hr,
            )

            # 7. Additional department docs & Personal docs
            seed_doc(
                "doc_khdn_bl",
                "dept_khdn",
                "fld_khdn_docs",
                "Chính sách bảo lãnh doanh nghiệp SME 2026.pdf",
                "PDF",
                410000,
                "Upload",
                "Thiết bị cá nhân",
                "bm_hcm01",
                [{"id": "ver_khdn_v1", "version_no": 1, "created_by": "bm_hcm01", "created_at": now - 9 * day, "change_reason": "Ban hành chính sách bảo lãnh SME", "effective_date": "2026-03-01", "publish_status": "APPROVED", "content": "CHÍNH SÁCH BẢO LÃNH DOANH NGHIỆP SME 2026\n\n1. Tỷ lệ ký quỹ tối thiểu từ 10% đối với khách hàng xếp hạng tín dụng AA trở lên.\n2. Phí phát hành thư bảo lãnh dự thầu: 0.8%/năm."}],
                active_ver_id="ver_khdn_v1",
                updated_at=now - 6 * day,
            )
            seed_doc(
                "doc_cntt_gw",
                "dept_cntt",
                "fld_cntt_sec",
                "Kiến trúc AI Gateway & Event Bus nội bộ.md",
                "MD",
                28400,
                "Tự soạn",
                "Trình soạn thảo KBM",
                "admin_vietabank",
                [{"id": "ver_cntt_v1", "version_no": 1, "created_by": "admin_vietabank", "created_at": now - 7 * day, "change_reason": "Chuẩn hóa tích hợp AI Gateway cho KBM", "effective_date": "2026-12-01", "publish_status": "APPROVED", "content": "KIẾN TRÚC AI GATEWAY & EVENT BUS NỘI BỘ\n\n1. KBM sử dụng trực tiếp AI Gateway cho Embedding, tóm tắt khác biệt phiên bản và Hỏi AI.\n2. Mọi sự kiện Upload, Chia sẻ, Kiểm duyệt, Xóa được đồng bộ vào Event Bus / Nhật ký hệ thống."}],
                active_ver_id="ver_cntt_v1",
                updated_at=now - 5 * day,
            )
            seed_doc(
                "doc_ns_onboard",
                "dept_ns",
                "fld_ns_onboard",
                "Sổ tay hội nhập nhân viên mới VietABank.pdf",
                "PDF",
                320000,
                "Connector",
                "SharePoint · Nhân sự",
                "admin_vietabank",
                [{"id": "ver_ns_v1", "version_no": 1, "created_by": "admin_vietabank", "created_at": now - 14 * day, "change_reason": "Đồng bộ sổ tay nhân sự", "effective_date": "2026-01-15", "publish_status": "APPROVED", "content": "SỔ TAY HỘI NHẬP NHÂN VIÊN MỚI VIETABANK\n\n1. Thời gian thử việc tiêu chuẩn: 60 ngày.\n2. Nhân viên mới hoàn thành khóa đào tạo An toàn thông tin & Tuân thủ trong 14 ngày đầu."}],
                active_ver_id="ver_ns_v1",
                updated_at=now - 10 * day,
            )
            seed_doc(
                "doc_my_admin_note",
                "personal_admin_vietabank",
                "fld_my_admin",
                "Ghi chú triển khai KBM quý 4.md",
                "MD",
                12400,
                "Tự soạn",
                "Trình soạn thảo KBM",
                "admin_vietabank",
                [{"id": "ver_my_adm_v1", "version_no": 1, "created_by": "admin_vietabank", "created_at": now - 2 * day, "change_reason": "Ghi chú cá nhân", "effective_date": "2026-12-21", "publish_status": "PERSONAL", "content": "GHI CHÚ TRIỂN KHAI KBM QUÝ 4\n\n- Rà soát hàng đợi xử lý OCR và thiết lập người kiểm duyệt từng khối.\n- Kiểm tra cơ chế đối chiếu phiên bản v1 → v2 trên Biểu phí 2026."}],
                active_ver_id="ver_my_adm_v1",
                starred_by=["admin_vietabank"],
                updated_at=now - 2 * day,
            )
            seed_doc(
                "doc_my_rm_note",
                "personal_rm_hn01",
                "fld_my_rm_shared",
                "Kinh nghiệm tư vấn thẻ tín dụng cho KH lương.docx",
                "DOCX",
                48200,
                "Tự soạn",
                "Trình soạn thảo KBM",
                "rm_hn01",
                [{"id": "ver_my_rm_v1", "version_no": 1, "created_by": "rm_hn01", "created_at": now - 3 * day, "change_reason": "Kinh nghiệm cá nhân", "effective_date": "2026-12-20", "publish_status": "PERSONAL", "content": "KINH NGHIỆM TƯ VẤN THẺ TÍN DỤNG CHO KHÁCH HÀNG LƯƠNG\n\n1. Nhấn mạnh ưu đãi hoàn phí thường niên thẻ VAB Platinum khi đạt mức chi tiêu quý.\n2. Hướng dẫn bật bảo mật 3D-Secure ngay sau khi kích hoạt thẻ."}],
                active_ver_id="ver_my_rm_v1",
                updated_at=now - 3 * day,
            )

            # Batches & Queue Jobs
            batches = [
                ("batch_seed_fail", "Tải lên Báo cáo Q3 (Scan mờ)", "Upload", "dept_qtrr", "fld_qtrr_ops", "admin_vietabank", now - hr),
                ("batch_seed_iso", "Tải lên Biên bản bàn giao ca", "Upload", "dept_vh", "fld_vh_counter", "bm_hcm01", now - 4 * hr),
                ("batch_seed_v2", "Cập nhật phiên bản v2 Biểu phí 2026", "Upload", "shared_bank", "fld_shared_policy", "rm_hn01", now - 3 * hr),
                ("batch_seed_conn", "Đồng bộ Connector SharePoint", "Connector", "shared_bank", "fld_shared_policy", "admin_vietabank", now - 8 * day),
            ]
            for bid, lbl, src, sp, fl, cb, ca in batches:
                db.execute(
                    "INSERT INTO kbm_batches(id, label, source, target_space_id, target_folder_id, created_by, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                    (bid, lbl, src, sp, fl, cb, ca),
                )

            jobs = [
                ("job_seed_fail", "batch_seed_fail", "doc_qtrr_scan_fail", "ver_qtrr_fail_v1", "Báo cáo rủi ro vận hành Q3 (Scan mờ).pdf", "PDF", 2380000, "Upload", "dept_qtrr", "fld_qtrr_ops", "admin_vietabank", "FAILED", 5, 1, "Dịch vụ OCR vượt thời gian chờ (timeout) ở trang scan mờ. Bấm Thử lại để chạy tiếp từ bước 6/12 (OCR).", "", None, True, now - hr, now - hr),
                ("job_seed_iso", "batch_seed_iso", "doc_vh_isolation", "ver_vh_iso_v1", "Biên bản bàn giao ca đặc biệt (Scan).pdf", "PDF", 1450000, "Upload", "dept_vh", "fld_vh_counter", "bm_hcm01", "COMPLETED", 11, 0, "", "", None, True, now - 4 * hr, now - 4 * hr),
                ("job_seed_v2", "batch_seed_v2", "doc_bieuphi_2026", "ver_bieuphi_v2", "Biểu phí dịch vụ ngân hàng 2026.xlsx (v2)", "XLSX", 184320, "Upload", "shared_bank", "fld_shared_policy", "rm_hn01", "COMPLETED", 11, 0, "", "", None, False, now - 3 * hr, now - 3 * hr),
                ("job_seed_conn", "batch_seed_conn", "doc_baomat_2026", "ver_bm_v2", "Quy chế bảo mật thông tin nội bộ.pdf", "PDF", 524000, "Connector", "shared_bank", "fld_shared_policy", "admin_vietabank", "COMPLETED", 11, 0, "", "", None, False, now - 8 * day, now - 8 * day),
            ]
            for j in jobs:
                db.execute(
                    """INSERT INTO kbm_queue_jobs(id, batch_id, doc_id, version_id, file_name, format, size_bytes, source, target_space_id, target_folder_id, created_by, status, current_step_index, retry_count, error_message, invalid_reason, simulate_fail_step, is_scan_pdf, created_at, updated_at)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    j,
                )

            # Reviews (2 PENDING including v2 diff + 1 CHANGES_REQUESTED)
            reviews = [
                ("rev_bieuphi_v2", "doc_bieuphi_2026", "ver_bieuphi_v2", "ver_bieuphi_v1", "shared_bank", "fld_shared_policy", "rm_hn01", now - 3 * hr, "Cập nhật biểu phí Q4 theo chương trình miễn phí phát hành thẻ Platinum và nâng hạn mức Napas 24/7 lên 1 tỷ.", True, "PENDING", None, None, ""),
                ("rev_vh_iso", "doc_vh_isolation", "ver_vh_iso_v1", None, "dept_vh", "fld_vh_counter", "bm_hcm01", now - 4 * hr, "Bản scan biên bản bàn giao ca đặc biệt cần duyệt trước khi đưa vào tri thức chung.", False, "PENDING", None, None, ""),
                ("rev_khcn_oto", "doc_khcn_oto", "ver_oto_v1", None, "dept_khcn", "fld_khcn_credit", "rm_hn01", now - 2 * day, "Gửi duyệt tài liệu hướng dẫn bán hàng gói vay ô tô ưu đãi.", False, "CHANGES_REQUESTED", "bm_hn01", now - day, "Vui lòng bổ sung chi tiết tỷ lệ bảo hiểm vật chất bắt buộc và mẫu checklist hồ sơ chứng minh thu nhập."),
            ]
            for rv in reviews:
                db.execute(
                    """INSERT INTO kbm_reviews(id, doc_id, version_id, base_version_id, target_space_id, target_folder_id, submitted_by, submitted_at, note, is_version_update, status, reviewed_by, reviewed_at, decision_reason)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    rv,
                )

            # Connectors
            connectors = [
                ("conn_sharepoint_ho", "SharePoint · Văn bản Hội sở", "SharePoint", "/VAB/VanBanHoiSo/QuyDinh", "shared_bank", "fld_shared_policy", "Hàng ngày lúc 22:00", "ACTIVE", now - 8 * day, "Đồng bộ thành công 2 văn bản mới", [{"at": now - 8 * day, "filesCount": 2, "note": "Đồng bộ định kỳ văn bản ban hành"}]),
                ("conn_fileserver_khcn", "File Server · Quy trình KHCN", "File Server", "\\\\vab-fs01\\KHCN\\SanPham", "dept_khcn", "fld_khcn_credit", "Mỗi 6 giờ", "ACTIVE", now - 2 * day, "Đồng bộ thành công 1 tài liệu", [{"at": now - 2 * day, "filesCount": 1, "note": "Cập nhật biểu mẫu tín dụng"}]),
            ]
            for cn in connectors:
                db.execute(
                    """INSERT INTO kbm_connectors(id, name, type, endpoint, target_space_id, target_folder_id, schedule, status, last_sync_at, last_sync_result, history_json)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (*cn[:10], json.dumps(cn[10])),
                )

            # Initial Audit entries
            audits = [
                (now - 3 * hr, "rm_hn01", "NEW_VERSION", "Biểu phí dịch vụ ngân hàng 2026.xlsx", "Tải lên phiên bản v2 và gửi kiểm duyệt vào Kho dùng chung"),
                (now - 4 * hr, "bm_hcm01", "UPLOAD", "Biên bản bàn giao ca đặc biệt (Scan).pdf", "Hoàn tất xử lý AI (12/12) — cách ly chờ kiểm duyệt"),
                (now - hr, "admin_vietabank", "PIPELINE_FAIL", "Báo cáo rủi ro vận hành Q3 (Scan mờ).pdf", "Lỗi bước 6/12 (OCR timeout) — sẵn sàng thử lại"),
            ]
            for ts, uname, act, tgt, det in audits:
                db.execute("INSERT INTO kbm_audit_logs(created_at, username, action, target, detail) VALUES (%s,%s,%s,%s,%s)", (ts, uname, act, tgt, det))

            db.commit()

    # ------------------------------------------------------------------
    # Account & RBAC Helpers (Simplified 2-Layer Model)
    # ------------------------------------------------------------------
    def _load_accounts(self, db) -> List[Dict[str, Any]]:
        rows = db.execute(
            """SELECT u.username, u.display_name, COALESCE(g.role_name, 'BRANCH_RM') AS role_name,
                      COALESCE(g.branch_id, 'ALL') AS branch_id
               FROM app_users u LEFT JOIN data_grant g USING(username)
               WHERE u.is_active = 1
               ORDER BY u.username"""
        ).fetchall()
        role_titles = {
            "HO_ADMIN": "Quản trị Hội sở",
            "BRANCH_MANAGER": "Quản lý Chi nhánh",
            "BRANCH_RM": "Chuyên viên QHKH",
            "BRANCH_TELESALES": "Telesales / CSKH",
            "DATA_ANALYST": "Chuyên viên Phân tích",
        }
        return [
            {
                "username": r["username"],
                "display_name": r["display_name"] or r["username"],
                "role_name": r["role_name"],
                "title": role_titles.get(r["role_name"], r["role_name"]),
                "branch_id": r["branch_id"],
            }
            for r in rows
        ]

    def _is_system_admin(self, user: Dict[str, Any]) -> bool:
        return str(user.get("role_name") or "").upper() == "HO_ADMIN"

    def _get_user_group_ids(self, db, username: str) -> List[str]:
        rows = db.execute("SELECT id, members_json FROM kbm_groups").fetchall()
        out = []
        for r in rows:
            members = r["members_json"] if isinstance(r["members_json"], list) else []
            if username in members:
                out.append(r["id"])
        return out

    def _get_space_members_map(self, db) -> Dict[str, List[Dict[str, str]]]:
        rows = db.execute("SELECT space_id, target_type, target_id, role FROM kbm_space_members").fetchall()
        m: Dict[str, List[Dict[str, str]]] = {}
        for r in rows:
            m.setdefault(r["space_id"], []).append(
                {"targetType": r["target_type"], "targetId": r["target_id"], "role": r["role"]}
            )
        return m

    def _user_space_roles(self, db, space_id: str, user: Dict[str, Any], groups_cache: Optional[List[str]] = None, members_map: Optional[Dict[str, List[Dict[str, str]]]] = None) -> set:
        username = user["username"]
        if space_id == f"personal_{username}":
            return {"OWNER", "MANAGER", "MEMBER"}
        if space_id.startswith("personal_"):
            return set()
        roles = set()
        if self._is_system_admin(user):
            roles.update({"ADMIN", "MANAGER", "REVIEWER", "MEMBER"})
        gids = groups_cache if groups_cache is not None else self._get_user_group_ids(db, username)
        mmap = members_map if members_map is not None else self._get_space_members_map(db)
        for mem in mmap.get(space_id, []):
            if (mem["targetType"] == "user" and mem["targetId"] == username) or (
                mem["targetType"] == "group" and mem["targetId"] in gids
            ):
                roles.add(mem["role"])
        return roles

    def _can_access_space(self, db, space_id: str, user: Dict[str, Any], gids=None, mmap=None) -> bool:
        return len(self._user_space_roles(db, space_id, user, gids, mmap)) > 0

    def _is_space_manager(self, db, space_id: str, user: Dict[str, Any], gids=None, mmap=None) -> bool:
        r = self._user_space_roles(db, space_id, user, gids, mmap)
        return bool(r & {"ADMIN", "MANAGER", "OWNER"})

    def _is_space_reviewer(self, db, space_id: str, user: Dict[str, Any], gids=None, mmap=None) -> bool:
        r = self._user_space_roles(db, space_id, user, gids, mmap)
        return "REVIEWER" in r

    def _folder_ancestors(self, folders_by_id: Dict[str, Dict[str, Any]], folder_id: Optional[str]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        seen = set()
        cur = folder_id
        while cur and cur not in seen:
            seen.add(cur)
            f = folders_by_id.get(cur)
            if not f:
                break
            out.append(f)
            cur = f.get("parent_id")
        return out

    def _in_trash(self, folders_by_id: Dict[str, Dict[str, Any]], folder_id: Optional[str]) -> bool:
        """True when any folder above is deleted or no longer exists."""
        chain = self._folder_ancestors(folders_by_id, folder_id)
        if any(f["deleted_at"] for f in chain):
            return True
        top = chain[-1]["parent_id"] if chain else folder_id
        return bool(top) and top not in folders_by_id

    @staticmethod
    def _folder_subtree(folders_by_id: Dict[str, Dict[str, Any]], folder_id: str) -> List[str]:
        children: Dict[str, List[str]] = {}
        for f in folders_by_id.values():
            if f["parent_id"]:
                children.setdefault(f["parent_id"], []).append(f["id"])
        out, stack = [], [folder_id]
        while stack:
            cur = stack.pop()
            if cur not in out:
                out.append(cur)
                stack.extend(children.get(cur, []))
        return out

    def _depth_below(self, folders_by_id: Dict[str, Dict[str, Any]], folder_id: str, root_id: str) -> int:
        return [f["id"] for f in self._folder_ancestors(folders_by_id, folder_id)].index(root_id)

    @staticmethod
    def _check_folder(db, space_id: str, folder_id: Optional[str]) -> None:
        if folder_id and not db.execute(
            "SELECT 1 FROM kbm_folders WHERE id=%s AND space_id=%s AND deleted_at IS NULL", (folder_id, space_id)
        ).fetchone():
            raise ValueError("Thư mục đích không tồn tại trong kho này hoặc đang ở thùng rác.")

    def _effective_shares(self, item: Dict[str, Any], is_folder: bool, folders_by_id: Dict[str, Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        direct = [dict(s, inherited=False) for s in (item.get("shares_json") or [])]
        inherited: List[Dict[str, Any]] = []
        start_fid = item.get("parent_id") if is_folder else item.get("folder_id")
        for anc in self._folder_ancestors(folders_by_id, start_fid):
            for s in (anc.get("shares_json") or []):
                inherited.append({**s, "inherited": True, "fromFolderId": anc["id"], "fromFolderName": anc["name"]})
        return {"direct": direct, "inherited": inherited, "all": direct + inherited}

    def _share_role_for_user(self, item: Dict[str, Any], is_folder: bool, username: str, gids: List[str], folders_by_id: Dict[str, Dict[str, Any]]) -> Optional[str]:
        eff = self._effective_shares(item, is_folder, folders_by_id)
        best: Optional[str] = None
        for s in eff["all"]:
            if (s.get("targetType") == "user" and s.get("targetId") == username) or (
                s.get("targetType") == "group" and s.get("targetId") in gids
            ):
                if s.get("role") == "edit":
                    return "edit"
                best = "view"
        return best

    def _item_access(self, db, item: Dict[str, Any], is_folder: bool, user: Dict[str, Any], gids: List[str], mmap: Dict[str, Any], folders_by_id: Dict[str, Dict[str, Any]], versions_by_doc: Optional[Dict[str, List[Dict[str, Any]]]] = None) -> Dict[str, bool]:
        username = user["username"]
        sp_id = item["space_id"]
        is_personal = sp_id.startswith("personal_")
        is_owner = item["owner"] == username
        roles = self._user_space_roles(db, sp_id, user, gids, mmap)
        is_mgr = bool(roles & {"ADMIN", "MANAGER", "OWNER"})
        is_rev = "REVIEWER" in roles
        is_mem = len(roles) > 0
        share_role = self._share_role_for_user(item, is_folder, username, gids, folders_by_id)

        if is_personal:
            can_view = is_owner or bool(share_role)
            can_edit = is_owner or share_role == "edit"
            return {"canView": can_view, "canEdit": can_edit, "canShare": is_owner, "canDelete": is_owner}

        # Org space: unpublished docs visible only to owner, reviewer, or manager
        can_view = is_mem or bool(share_role)
        if not is_folder and can_view and versions_by_doc is not None:
            vers = versions_by_doc.get(item["id"], [])
            has_approved = any(v["publish_status"] == "APPROVED" for v in vers)
            if not has_approved and not (is_owner or is_rev or is_mgr):
                can_view = False

        can_edit = is_mgr or is_owner or share_role == "edit"
        can_share = is_mgr or is_owner
        can_delete = is_mgr or is_owner
        return {"canView": can_view, "canEdit": can_edit, "canShare": can_share, "canDelete": can_delete}

    def _can_view(self, db, item: Dict[str, Any], is_folder: bool, user: Dict[str, Any]) -> bool:
        folders_by_id = {f["id"]: f for f in db.execute("SELECT * FROM kbm_folders").fetchall()}
        versions = None if is_folder else {item["id"]: db.execute("SELECT publish_status FROM kbm_document_versions WHERE doc_id=%s", (item["id"],)).fetchall()}
        gids = self._get_user_group_ids(db, user["username"])
        mmap = self._get_space_members_map(db)
        return self._item_access(db, item, is_folder, user, gids, mmap, folders_by_id, versions)["canView"]

    def _audit(self, db, username: str, role_name: str, action: str, target: str, detail: str = "", space_id: Optional[str] = None) -> None:
        ts = _now_ms()
        db.execute(
            "INSERT INTO kbm_audit_logs(created_at, username, action, target, detail, space_id) VALUES (%s,%s,%s,%s,%s,%s)",
            (ts, username, action, target, detail, space_id),
        )
        # Sync to platform Event Bus / audit_log table
        try:
            db.execute(
                "INSERT INTO audit_log(username, role_name, action, details, created_at) VALUES (%s,%s,%s,%s,now()::text)",
                (username, role_name or "BRANCH_RM", f"KBM_{action}", f"{target} — {detail}"[:400]),
            )
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Full Workspace State Snapshot (Filtered & Scoped by Authenticated User!)
    # ------------------------------------------------------------------
    def get_workspace_snapshot(self, user: Dict[str, Any]) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            username = user["username"]
            accounts = self._load_accounts(db)
            gids = self._get_user_group_ids(db, username)
            mmap = self._get_space_members_map(db)

            groups = [
                {"id": r["id"], "name": r["name"], "members": r["members_json"] or []}
                for r in db.execute("SELECT id, name, members_json FROM kbm_groups ORDER BY id").fetchall()
            ]
            spaces_raw = db.execute("SELECT * FROM kbm_spaces ORDER BY CASE WHEN type='SHARED' THEN 0 ELSE 1 END, code").fetchall()
            spaces = []
            for s in spaces_raw:
                roles = self._user_space_roles(db, s["id"], user, gids, mmap)
                spaces.append(
                    {
                        "id": s["id"],
                        "type": s["type"],
                        "code": s["code"],
                        "name": s["name"],
                        "description": s["description"],
                        "members": mmap.get(s["id"], []),
                        "myRoles": sorted(list(roles)),
                        "canAccess": len(roles) > 0,
                        "isManager": bool(roles & {"ADMIN", "MANAGER"}),
                        "isReviewer": "REVIEWER" in roles,
                    }
                )

            folders_rows = db.execute("SELECT * FROM kbm_folders ORDER BY name").fetchall()
            folders_by_id = {f["id"]: f for f in folders_rows}

            vers_rows = db.execute("SELECT * FROM kbm_document_versions ORDER BY version_no ASC").fetchall()
            versions_by_doc: Dict[str, List[Dict[str, Any]]] = {}
            for v in vers_rows:
                versions_by_doc.setdefault(v["doc_id"], []).append(v)

            # Serialize folders visible to user (or in user's trash)
            folders_out = []
            for f in folders_rows:
                acc = self._item_access(db, f, True, user, gids, mmap, folders_by_id)
                in_trash_visible = bool(f["deleted_at"]) and (f["owner"] == username or self._is_space_manager(db, f["space_id"], user, gids, mmap))
                if not acc["canView"] and not in_trash_visible:
                    continue
                eff = self._effective_shares(f, True, folders_by_id)
                folders_out.append(
                    {
                        "id": f["id"],
                        "spaceId": f["space_id"],
                        "parentId": f["parent_id"],
                        "name": f["name"],
                        "owner": f["owner"],
                        "shares": f["shares_json"] or [],
                        "effectiveShares": eff,
                        "starredBy": f["starred_by_json"] or [],
                        "createdAt": f["created_at"],
                        "updatedAt": f["updated_at"],
                        "deletedAt": f["deleted_at"],
                        "access": acc,
                        "shareRole": self._share_role_for_user(f, True, username, gids, folders_by_id),
                    }
                )

            # Serialize docs visible to user
            docs_rows = db.execute("SELECT * FROM kbm_documents ORDER BY updated_at DESC").fetchall()
            docs_out = []
            for d in docs_rows:
                acc = self._item_access(db, d, False, user, gids, mmap, folders_by_id, versions_by_doc)
                in_trash_visible = bool(d["deleted_at"]) and (d["owner"] == username or self._is_space_manager(db, d["space_id"], user, gids, mmap))
                if not acc["canView"] and not in_trash_visible:
                    continue
                eff = self._effective_shares(d, False, folders_by_id)
                d_vers = [
                    {
                        "id": v["id"],
                        "versionNo": v["version_no"],
                        "createdBy": v["created_by"],
                        "createdAt": v["created_at"],
                        "changeReason": v["change_reason"],
                        "effectiveDate": v["effective_date"],
                        "uploadStatus": v["upload_status"],
                        "aiStatus": v["ai_status"],
                        "publishStatus": v["publish_status"],
                        "isScanPdf": v["is_scan_pdf"],
                        "content": v["content"],
                        "pipelineLog": v["pipeline_log_json"] or [],
                        "chunkCount": len(v["chunks_json"] or []),
                        "tokensUsed": v["tokens_used"],
                        "restoredFromVersionNo": v["restored_from_version_no"],
                        "hasOriginalFile": bool(v["storage_path"] and os.path.exists(v["storage_path"])),
                    }
                    for v in versions_by_doc.get(d["id"], [])
                ]
                docs_out.append(
                    {
                        "id": d["id"],
                        "spaceId": d["space_id"],
                        "folderId": d["folder_id"],
                        "name": d["name"],
                        "format": d["format"],
                        "sizeBytes": d["size_bytes"],
                        "source": d["source"],
                        "sourceDetail": d["source_detail"],
                        "domainCodes": d["domain_codes"],
                        "owner": d["owner"],
                        "activeVersionId": d["active_version_id"],
                        "shares": d["shares_json"] or [],
                        "effectiveShares": eff,
                        "starredBy": d["starred_by_json"] or [],
                        "lastOpenedBy": d["last_opened_json"] or {},
                        "createdAt": d["created_at"],
                        "updatedAt": d["updated_at"],
                        "deletedAt": d["deleted_at"],
                        "versions": d_vers,
                        "access": acc,
                        "shareRole": self._share_role_for_user(d, False, username, gids, folders_by_id),
                    }
                )

            # Queue jobs & batches scoped to user or admin-managed spaces
            is_sys_admin = self._is_system_admin(user)
            managed_space_ids = {s["id"] for s in spaces if s["isManager"]}
            reviewer_space_ids = {s["id"] for s in spaces if s["isReviewer"]}
            can_admin = is_sys_admin or len(managed_space_ids) > 0
            can_review = len(reviewer_space_ids) > 0

            jobs_rows = db.execute("SELECT * FROM kbm_queue_jobs ORDER BY created_at DESC LIMIT 200").fetchall()
            jobs_out = []
            for j in jobs_rows:
                if is_sys_admin or j["created_by"] == username or j["target_space_id"] in managed_space_ids:
                    jobs_out.append(
                        {
                            "id": j["id"],
                            "batchId": j["batch_id"],
                            "docId": j["doc_id"],
                            "versionId": j["version_id"],
                            "fileName": j["file_name"],
                            "format": j["format"],
                            "sizeBytes": j["size_bytes"],
                            "source": j["source"],
                            "targetSpaceId": j["target_space_id"],
                            "targetFolderId": j["target_folder_id"],
                            "createdBy": j["created_by"],
                            "status": j["status"],
                            "currentStepIndex": j["current_step_index"],
                            "retryCount": j["retry_count"],
                            "errorMessage": j["error_message"],
                            "invalidReason": j["invalid_reason"],
                            "isScanPdf": j["is_scan_pdf"],
                            "createdAt": j["created_at"],
                            "updatedAt": j["updated_at"],
                        }
                    )

            batches_rows = db.execute("SELECT * FROM kbm_batches ORDER BY created_at DESC LIMIT 60").fetchall()
            batches_out = [
                {
                    "id": b["id"],
                    "label": b["label"],
                    "source": b["source"],
                    "targetSpaceId": b["target_space_id"],
                    "targetFolderId": b["target_folder_id"],
                    "createdBy": b["created_by"],
                    "createdAt": b["created_at"],
                }
                for b in batches_rows
                if is_sys_admin or b["created_by"] == username or b["target_space_id"] in managed_space_ids
            ]

            reviews_rows = db.execute("SELECT * FROM kbm_reviews ORDER BY submitted_at DESC LIMIT 120").fetchall()
            reviews_out = []
            for r in reviews_rows:
                if r["submitted_by"] == username or r["target_space_id"] in reviewer_space_ids or is_sys_admin:
                    reviews_out.append(
                        {
                            "id": r["id"],
                            "docId": r["doc_id"],
                            "versionId": r["version_id"],
                            "baseVersionId": r["base_version_id"],
                            "targetSpaceId": r["target_space_id"],
                            "targetFolderId": r["target_folder_id"],
                            "submittedBy": r["submitted_by"],
                            "submittedAt": r["submitted_at"],
                            "note": r["note"],
                            "isVersionUpdate": r["is_version_update"],
                            "status": r["status"],
                            "reviewedBy": r["reviewed_by"],
                            "reviewedAt": r["reviewed_at"],
                            "decisionReason": r["decision_reason"],
                            "canReview": r["target_space_id"] in reviewer_space_ids and r["submitted_by"] != username,
                        }
                    )

            connectors_out = []
            audit_out = []
            if can_admin:
                for c in db.execute("SELECT * FROM kbm_connectors ORDER BY name").fetchall():
                    if not is_sys_admin and c["target_space_id"] not in managed_space_ids:
                        continue
                    connectors_out.append(
                        {
                            "id": c["id"],
                            "name": c["name"],
                            "type": c["type"],
                            "endpoint": c["endpoint"],
                            "targetSpaceId": c["target_space_id"],
                            "targetFolderId": c["target_folder_id"],
                            "schedule": c["schedule"],
                            "status": c["status"],
                            "lastSyncAt": c["last_sync_at"],
                            "lastSyncResult": c["last_sync_result"],
                            "history": c["history_json"] or [],
                        }
                    )
                for a in db.execute(
                    """SELECT * FROM kbm_audit_logs WHERE %s OR username=%s OR space_id=ANY(%s)
                       ORDER BY created_at DESC LIMIT 120""",
                    (is_sys_admin, username, sorted(managed_space_ids)),
                ).fetchall():
                    audit_out.append(
                        {
                            "id": a["id"],
                            "at": a["created_at"],
                            "user": a["username"],
                            "action": a["action"],
                            "target": a["target"],
                            "detail": a["detail"],
                        }
                    )

            set_row = db.execute("SELECT value_json FROM kbm_settings WHERE key='runtime'").fetchone()
            settings = (set_row["value_json"] if set_row else None) or {"maxConcurrentWorkers": 2, "simulateNextFailure": False}

            # Ops stats (exact 7 operational metrics — NO cost/billing!)
            all_docs_active = [d for d in docs_rows if not d["deleted_at"]]
            all_vers = vers_rows
            ops_stats = {
                "totalDocs": len(all_docs_active),
                "queued": sum(1 for j in jobs_rows if j["status"] == "QUEUED"),
                "processing": sum(1 for j in jobs_rows if j["status"] == "PROCESSING"),
                "ready": sum(
                    1
                    for d in all_docs_active
                    if (versions_by_doc.get(d["id"]) or [{}])[-1].get("ai_status") == "READY"
                ),
                "failed": sum(1 for j in jobs_rows if j["status"] == "FAILED"),
                "pendingReviews": sum(1 for r in reviews_rows if r["status"] == "PENDING"),
                "totalTokens": sum(int(v["tokens_used"] or 0) for v in all_vers),
            }

            gateway_model = getattr(self.ai_svc, "gemini_model", "") or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

            return {
                "me": {
                    "username": username,
                    "display_name": user.get("display_name") or username,
                    "role_name": user.get("role_name") or "BRANCH_RM",
                    "branch_id": user.get("branch_id") or "ALL",
                    "isSystemAdmin": is_sys_admin,
                    "canAdmin": can_admin,
                    "canReview": can_review,
                },
                "accounts": accounts,
                "groups": groups,
                "spaces": spaces,
                "folders": folders_out,
                "docs": docs_out,
                "batches": batches_out,
                "queueJobs": jobs_out,
                "reviews": reviews_out,
                "connectors": connectors_out,
                "auditLogs": audit_out,
                "opsStats": ops_stats,
                "settings": settings,
                "pipelineSteps": PIPELINE_STEPS,
                "gatewayModel": f"{gateway_model} (AI Gateway)",
            }

    # ------------------------------------------------------------------
    # Folders & Document Lifecycle
    # ------------------------------------------------------------------
    def create_folder(self, user: Dict[str, Any], name: str, space_id: str, parent_id: Optional[str]) -> Dict[str, Any]:
        clean = (name or "").strip()
        if not clean:
            raise ValueError("Tên thư mục không được để trống.")
        with pg_connect(bypass_rls=True) as db:
            if not self._can_access_space(db, space_id, user):
                raise PermissionError("Bạn không có quyền tạo thư mục trong kho này.")
            self._check_folder(db, space_id, parent_id)
            fid = _uid("fld")
            ts = _now_ms()
            db.execute(
                """INSERT INTO kbm_folders(id, space_id, parent_id, name, owner, shares_json, starred_by_json, created_at, updated_at)
                   VALUES (%s,%s,%s,%s,%s,'[]'::jsonb,'[]'::jsonb,%s,%s)""",
                (fid, space_id, parent_id or None, clean, user["username"], ts, ts),
            )
            self._audit(db, user["username"], user.get("role_name", ""), "CREATE_FOLDER", clean, f"Kho {space_id}", space_id)
            db.commit()
            return {"ok": True, "id": fid, "name": clean}

    def rename_item(self, user: Dict[str, Any], item_id: str, is_folder: bool, new_name: str) -> Dict[str, Any]:
        clean = (new_name or "").strip()
        if not clean:
            raise ValueError("Tên mới không được để trống.")
        with pg_connect(bypass_rls=True) as db:
            tbl = "kbm_folders" if is_folder else "kbm_documents"
            item = db.execute(f"SELECT * FROM {tbl} WHERE id=%s", (item_id,)).fetchone()
            if not item:
                raise LookupError("Không tìm thấy mục cần đổi tên.")
            folders_by_id = {f["id"]: f for f in db.execute("SELECT * FROM kbm_folders").fetchall()}
            gids = self._get_user_group_ids(db, user["username"])
            mmap = self._get_space_members_map(db)
            acc = self._item_access(db, item, is_folder, user, gids, mmap, folders_by_id)
            if not acc["canEdit"]:
                raise PermissionError("Bạn không có quyền đổi tên mục này.")
            old_name = item["name"]
            db.execute(f"UPDATE {tbl} SET name=%s, updated_at=%s WHERE id=%s", (clean, _now_ms(), item_id))
            self._audit(db, user["username"], user.get("role_name", ""), "RENAME", clean, f'Đổi từ "{old_name}" (cập nhật metadata, không embedding lại)', item["space_id"])
            db.commit()
            return {"ok": True}

    def set_domains(self, user: Dict[str, Any], doc_id: str, codes: List[str]) -> Dict[str, Any]:
        cleaned = _clean_domains(codes)
        with pg_connect(bypass_rls=True) as db:
            doc = db.execute("SELECT * FROM kbm_documents WHERE id=%s AND deleted_at IS NULL", (doc_id,)).fetchone()
            if not doc:
                raise LookupError("Không tìm thấy tài liệu.")
            folders_by_id = {f["id"]: f for f in db.execute("SELECT * FROM kbm_folders").fetchall()}
            acc = self._item_access(db, doc, False, user, self._get_user_group_ids(db, user["username"]), self._get_space_members_map(db), folders_by_id)
            if not acc["canEdit"]:
                raise PermissionError("Bạn không có quyền phân loại tài liệu này.")
            db.execute("UPDATE kbm_documents SET domain_codes=%s, updated_at=%s WHERE id=%s", (json.dumps(cleaned), _now_ms(), doc_id))
            before = ", ".join(doc["domain_codes"]) or "chưa phân loại"
            self._audit(db, user["username"], user.get("role_name", ""), "SET_DOMAINS", doc["name"], f"{before} → {', '.join(cleaned) or 'chưa phân loại'}", doc["space_id"])
            db.commit()
        return {"ok": True, "domainCodes": cleaned}

    def toggle_star(self, user: Dict[str, Any], item_id: str, is_folder: bool) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            tbl = "kbm_folders" if is_folder else "kbm_documents"
            item = db.execute(f"SELECT * FROM {tbl} WHERE id=%s", (item_id,)).fetchone()
            if not item or not self._can_view(db, item, is_folder, user):
                raise LookupError("Không tìm thấy mục.")
            arr = list(item["starred_by_json"] or [])
            u = user["username"]
            if u in arr:
                arr.remove(u)
                starred = False
            else:
                arr.append(u)
                starred = True
            db.execute(f"UPDATE {tbl} SET starred_by_json=%s WHERE id=%s", (json.dumps(arr), item_id))
            db.commit()
            return {"ok": True, "starred": starred}

    def record_open(self, user: Dict[str, Any], doc_id: str) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            row = db.execute("SELECT * FROM kbm_documents WHERE id=%s", (doc_id,)).fetchone()
            if not row or not self._can_view(db, row, False, user):
                return {"ok": False}
            lo = dict(row["last_opened_json"] or {})
            lo[user["username"]] = _now_ms()
            db.execute("UPDATE kbm_documents SET last_opened_json=%s WHERE id=%s", (json.dumps(lo), doc_id))
            db.commit()
            return {"ok": True}

    def move_item(self, user: Dict[str, Any], item_id: str, is_folder: bool, target_space_id: str, target_folder_id: Optional[str]) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            tbl = "kbm_folders" if is_folder else "kbm_documents"
            item = db.execute(f"SELECT * FROM {tbl} WHERE id=%s AND deleted_at IS NULL", (item_id,)).fetchone()
            if not item:
                raise LookupError("Không tìm thấy mục cần di chuyển.")
            folders_by_id = {f["id"]: f for f in db.execute("SELECT * FROM kbm_folders").fetchall()}
            gids = self._get_user_group_ids(db, user["username"])
            mmap = self._get_space_members_map(db)
            acc = self._item_access(db, item, is_folder, user, gids, mmap, folders_by_id)
            if not acc["canEdit"]:
                raise PermissionError("Bạn không có quyền di chuyển mục này.")
            if not self._can_access_space(db, target_space_id, user, gids, mmap):
                raise PermissionError("Bạn không có quyền truy cập kho đích.")
            if item["space_id"].startswith("personal_") and not target_space_id.startswith("personal_"):
                raise ValueError("Không thể di chuyển trực tiếp tài liệu cá nhân vào kho tổ chức. Hãy dùng thao tác 'Gửi vào kho tổ chức' để qua quy trình kiểm duyệt.")
            self._check_folder(db, target_space_id, target_folder_id)
            if is_folder and target_folder_id:
                ancs = [a["id"] for a in self._folder_ancestors(folders_by_id, target_folder_id)]
                if item_id in ancs:
                    raise ValueError("Không thể di chuyển thư mục vào chính thư mục con của nó.")

            ts = _now_ms()
            if target_space_id != item["space_id"]:
                self._change_space(db, user, item, is_folder, acc, target_space_id, folders_by_id, gids, mmap, ts)
            col_parent = "parent_id" if is_folder else "folder_id"
            db.execute(
                f"UPDATE {tbl} SET {col_parent}=%s, updated_at=%s WHERE id=%s",
                (target_folder_id or None, ts, item_id),
            )
            self._audit(db, user["username"], user.get("role_name", ""), "MOVE", item["name"], f"Chuyển sang {target_space_id} (cập nhật metadata & quyền, không embedding lại)", target_space_id)
            db.commit()
            return {"ok": True}

    def _change_space(self, db, user, item, is_folder, acc, target_space_id, folders_by_id, gids, mmap, ts) -> None:
        """Move an item, with everything inside it, to another space without skipping that space's review."""
        if not acc["canDelete"]:
            raise PermissionError("Chỉ chủ sở hữu hoặc Quản lý kho mới được chuyển mục này sang kho khác.")
        folder_ids = self._folder_subtree(folders_by_id, item["id"]) if is_folder else []
        docs = (
            db.execute("SELECT id, owner FROM kbm_documents WHERE folder_id=ANY(%s)", (folder_ids,)).fetchall()
            if is_folder
            else [item]
        )
        doc_ids = [d["id"] for d in docs]
        if target_space_id.startswith("personal_"):
            owners = {d["owner"] for d in docs} | {folders_by_id[f]["owner"] for f in folder_ids}
            if owners - {user["username"]}:
                raise PermissionError("Chỉ chuyển được mục do chính bạn sở hữu vào Kho của tôi. Hãy dùng 'Sao chép' nếu cần một bản riêng.")
            if db.execute("SELECT 1 FROM kbm_reviews WHERE doc_id=ANY(%s) AND status='PENDING' LIMIT 1", (doc_ids,)).fetchone():
                raise ValueError("Có tài liệu đang chờ kiểm duyệt. Hãy chờ kết quả rồi mới chuyển về Kho của tôi.")
            db.execute("UPDATE kbm_document_versions SET publish_status='PERSONAL' WHERE doc_id=ANY(%s)", (doc_ids,))
            db.execute(
                """UPDATE kbm_documents d SET active_version_id=(
                       SELECT v.id FROM kbm_document_versions v WHERE v.doc_id=d.id AND v.ai_status='READY'
                       ORDER BY v.version_no DESC LIMIT 1)
                   WHERE d.id=ANY(%s) AND d.active_version_id IS NULL""",
                (doc_ids,),
            )
        elif not self._is_space_manager(db, target_space_id, user, gids, mmap):
            raise PermissionError("Chỉ Quản lý của kho đích mới được chuyển thẳng tài liệu vào kho đó. Hãy nhờ quản trị viên, hoặc sao chép tài liệu về Kho của tôi rồi gửi vào kho tổ chức để kiểm duyệt.")
        db.execute("UPDATE kbm_folders SET space_id=%s, updated_at=%s WHERE id=ANY(%s)", (target_space_id, ts, folder_ids))
        db.execute("UPDATE kbm_documents SET space_id=%s, updated_at=%s WHERE id=ANY(%s)", (target_space_id, ts, doc_ids))
        db.execute("UPDATE kbm_reviews SET target_space_id=%s WHERE doc_id=ANY(%s) AND status='PENDING'", (target_space_id, doc_ids))

    def copy_doc(self, user: Dict[str, Any], doc_id: str) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            doc = db.execute("SELECT * FROM kbm_documents WHERE id=%s AND deleted_at IS NULL", (doc_id,)).fetchone()
            if not doc:
                raise LookupError("Không tìm thấy tài liệu.")
            if not self._can_view(db, doc, False, user):
                raise PermissionError("Bạn không có quyền sao chép tài liệu này.")
            vers = db.execute("SELECT * FROM kbm_document_versions WHERE doc_id=%s ORDER BY version_no DESC", (doc_id,)).fetchall()
            src_ver = next((v for v in vers if v["id"] == doc["active_version_id"]), vers[0] if vers else None)
            if not src_ver:
                raise ValueError("Tài liệu chưa có phiên bản để sao chép.")
            if src_ver["ai_status"] != "READY":
                raise ValueError("Tài liệu chưa xử lý xong nên chưa thể sao chép.")
            my_space = f"personal_{user['username']}"
            new_doc_id = _uid("doc")
            new_ver_id = _uid("ver")
            new_name = f"Bản sao - {doc['name']}"
            ts = _now_ms()
            db.execute(
                """INSERT INTO kbm_documents(id, space_id, folder_id, name, format, size_bytes, source, source_detail, owner, active_version_id, shares_json, starred_by_json, last_opened_json, created_at, updated_at, domain_codes)
                   VALUES (%s,%s,NULL,%s,%s,%s,%s,%s,%s,%s,'[]'::jsonb,'[]'::jsonb,%s,%s,%s,%s)""",
                (new_doc_id, my_space, new_name, doc["format"], doc["size_bytes"], doc["source"], f"Sao chép từ {doc['name']}", user["username"], new_ver_id, json.dumps({user["username"]: ts}), ts, ts, json.dumps(doc["domain_codes"])),
            )
            db.execute(
                """INSERT INTO kbm_document_versions(id, doc_id, version_no, created_by, created_at, change_reason, effective_date, upload_status, ai_status, publish_status, is_scan_pdf, storage_path, content, pipeline_log_json, chunks_json, tokens_used)
                   VALUES (%s,%s,1,%s,%s,%s,%s,'UPLOADED','READY','PERSONAL',%s,%s,%s,%s,%s,%s)""",
                (new_ver_id, new_doc_id, user["username"], ts, f"Sao chép từ {doc['name']} (v{src_ver['version_no']})", _today_iso(), src_ver["is_scan_pdf"], src_ver["storage_path"], src_ver["content"], json.dumps(_build_done_pipeline_log(src_ver["is_scan_pdf"], ts)), "[]", 0),
            )
            self._audit(db, user["username"], user.get("role_name", ""), "COPY", new_name, "Sao chép có chủ đích vào Kho của tôi", my_space)
            db.commit()
            self._sync_wake.set()
            return {"ok": True, "docId": new_doc_id, "name": new_name}

    def add_share(self, user: Dict[str, Any], item_id: str, is_folder: bool, target_type: str, target_id: str, role: str) -> Dict[str, Any]:
        return self.add_shares(user, item_id, is_folder, [{"targetType": target_type, "targetId": target_id}], role)

    def add_shares(self, user: Dict[str, Any], item_id: str, is_folder: bool, targets: List[Dict[str, str]], role: str) -> Dict[str, Any]:
        if role not in {"view", "edit"}:
            raise ValueError("Quyền chia sẻ chỉ hỗ trợ 'view' hoặc 'edit'.")
        clean_targets = []
        seen = set()
        for t in targets or []:
            tt = str(t.get("targetType") or "").strip()
            ti = str(t.get("targetId") or "").strip()
            if tt in {"user", "group"} and ti and (tt, ti) not in seen:
                seen.add((tt, ti))
                clean_targets.append({"targetType": tt, "targetId": ti})
        if not clean_targets:
            raise ValueError("Vui lòng chọn ít nhất một người hoặc nhóm để chia sẻ.")
        with pg_connect(bypass_rls=True) as db:
            tbl = "kbm_folders" if is_folder else "kbm_documents"
            item = db.execute(f"SELECT * FROM {tbl} WHERE id=%s", (item_id,)).fetchone()
            if not item:
                raise LookupError("Không tìm thấy mục để chia sẻ.")
            folders_by_id = {f["id"]: f for f in db.execute("SELECT * FROM kbm_folders").fetchall()}
            gids = self._get_user_group_ids(db, user["username"])
            mmap = self._get_space_members_map(db)
            acc = self._item_access(db, item, is_folder, user, gids, mmap, folders_by_id)
            if not acc["canShare"]:
                raise PermissionError("Bạn không có quyền chia sẻ mục này.")
            shares = [
                s
                for s in (item["shares_json"] or [])
                if (s.get("targetType"), s.get("targetId")) not in seen
            ]
            for t in clean_targets:
                if t["targetType"] == "user" and t["targetId"] == item["owner"]:
                    continue
                shares.append({"targetType": t["targetType"], "targetId": t["targetId"], "role": role})
            db.execute(f"UPDATE {tbl} SET shares_json=%s, updated_at=%s WHERE id=%s", (json.dumps(shares), _now_ms(), item_id))
            summary = ", ".join(f"{t['targetType']}:{t['targetId']}" for t in clean_targets[:6])
            if len(clean_targets) > 6:
                summary += f" (+{len(clean_targets) - 6})"
            self._audit(db, user["username"], user.get("role_name", ""), "SHARE_ADD", item["name"], f"Chia sẻ {summary} ({role})", item["space_id"])
            db.commit()
            return {"ok": True, "count": len(clean_targets)}

    def revoke_share(self, user: Dict[str, Any], item_id: str, is_folder: bool, target_type: str, target_id: str) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            tbl = "kbm_folders" if is_folder else "kbm_documents"
            item = db.execute(f"SELECT * FROM {tbl} WHERE id=%s", (item_id,)).fetchone()
            if not item:
                raise LookupError("Không tìm thấy mục.")
            folders_by_id = {f["id"]: f for f in db.execute("SELECT * FROM kbm_folders").fetchall()}
            gids = self._get_user_group_ids(db, user["username"])
            mmap = self._get_space_members_map(db)
            acc = self._item_access(db, item, is_folder, user, gids, mmap, folders_by_id)
            if not acc["canShare"]:
                raise PermissionError("Bạn không có quyền thu hồi chia sẻ.")
            shares = [s for s in (item["shares_json"] or []) if not (s.get("targetType") == target_type and s.get("targetId") == target_id)]
            db.execute(f"UPDATE {tbl} SET shares_json=%s, updated_at=%s WHERE id=%s", (json.dumps(shares), _now_ms(), item_id))
            self._audit(db, user["username"], user.get("role_name", ""), "SHARE_REVOKE", item["name"], f"Thu hồi quyền {target_type}:{target_id}", item["space_id"])
            db.commit()
            return {"ok": True}

    def soft_delete(self, user: Dict[str, Any], item_id: str, is_folder: bool) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            tbl = "kbm_folders" if is_folder else "kbm_documents"
            item = db.execute(f"SELECT * FROM {tbl} WHERE id=%s", (item_id,)).fetchone()
            if not item:
                raise LookupError("Không tìm thấy mục.")
            folders_by_id = {f["id"]: f for f in db.execute("SELECT * FROM kbm_folders").fetchall()}
            gids = self._get_user_group_ids(db, user["username"])
            mmap = self._get_space_members_map(db)
            acc = self._item_access(db, item, is_folder, user, gids, mmap, folders_by_id)
            if not acc["canDelete"]:
                raise PermissionError("Bạn không có quyền xóa mục này.")
            ts = _now_ms()
            db.execute(f"UPDATE {tbl} SET deleted_at=%s, updated_at=%s WHERE id=%s", (ts, ts, item_id))
            if is_folder:
                # Soft-delete direct child docs too
                db.execute("UPDATE kbm_documents SET deleted_at=%s WHERE folder_id=%s AND deleted_at IS NULL", (ts, item_id))
            self._audit(db, user["username"], user.get("role_name", ""), "DELETE_TRASH", item["name"], "Chuyển vào thùng rác và loại khỏi phạm vi AI", item["space_id"])
            db.commit()
            return {"ok": True}

    def restore_from_trash(self, user: Dict[str, Any], item_id: str, is_folder: bool) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            tbl = "kbm_folders" if is_folder else "kbm_documents"
            item = db.execute(f"SELECT * FROM {tbl} WHERE id=%s", (item_id,)).fetchone()
            if not item:
                raise LookupError("Không tìm thấy mục trong thùng rác.")
            if item["owner"] != user["username"] and not self._is_space_manager(db, item["space_id"], user):
                raise PermissionError("Bạn không có quyền khôi phục mục này.")
            ts = _now_ms()
            db.execute(f"UPDATE {tbl} SET deleted_at=NULL, updated_at=%s WHERE id=%s", (ts, item_id))
            if is_folder:
                # Only documents trashed together with the folder; those deleted earlier stay in the trash
                db.execute("UPDATE kbm_documents SET deleted_at=NULL WHERE folder_id=%s AND deleted_at=%s", (item_id, item["deleted_at"]))
            col_parent = "parent_id" if is_folder else "folder_id"
            folders_by_id = {f["id"]: f for f in db.execute("SELECT * FROM kbm_folders").fetchall()}
            if self._in_trash(folders_by_id, item[col_parent]):
                # The original folder is gone, so bring the item back to the top of its space
                db.execute(f"UPDATE {tbl} SET {col_parent}=NULL WHERE id=%s", (item_id,))
            self._audit(db, user["username"], user.get("role_name", ""), "RESTORE_TRASH", item["name"], "Khôi phục từ thùng rác", item["space_id"])
            db.commit()
            return {"ok": True}

    def permanent_delete(self, user: Dict[str, Any], item_id: str, is_folder: bool) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            tbl = "kbm_folders" if is_folder else "kbm_documents"
            item = db.execute(f"SELECT * FROM {tbl} WHERE id=%s", (item_id,)).fetchone()
            if not item:
                raise LookupError("Không tìm thấy mục.")
            is_personal = item["space_id"].startswith("personal_")
            allowed = (is_personal and item["owner"] == user["username"]) or self._is_space_manager(db, item["space_id"], user)
            if not allowed:
                raise PermissionError("Chỉ chủ sở hữu (kho cá nhân) hoặc Quản lý kho mới có thể xóa vĩnh viễn.")
            if is_folder:
                folders_by_id = {f["id"]: f for f in db.execute("SELECT * FROM kbm_folders").fetchall()}
                subtree = self._folder_subtree(folders_by_id, item_id)
                db.execute("DELETE FROM kbm_documents WHERE folder_id=ANY(%s)", (subtree,))
                db.execute("DELETE FROM kbm_folders WHERE id=ANY(%s)", (subtree,))
            else:
                db.execute("DELETE FROM kbm_documents WHERE id=%s", (item_id,))
            self._audit(db, user["username"], user.get("role_name", ""), "DELETE_PERMANENT", item["name"], "Xóa vĩnh viễn", item["space_id"])
            db.commit()
            self._sync_wake.set()
            return {"ok": True}

    def unpublish_doc(self, user: Dict[str, Any], doc_id: str) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            doc = db.execute("SELECT * FROM kbm_documents WHERE id=%s", (doc_id,)).fetchone()
            if not doc:
                raise LookupError("Không tìm thấy tài liệu.")
            if not self._is_space_manager(db, doc["space_id"], user):
                raise PermissionError("Chỉ Quản lý kho mới có thể ngừng xuất bản tài liệu tổ chức.")
            if doc["active_version_id"]:
                db.execute("UPDATE kbm_document_versions SET publish_status='UNPUBLISHED' WHERE id=%s", (doc["active_version_id"],))
            db.execute("UPDATE kbm_documents SET active_version_id=NULL, updated_at=%s WHERE id=%s", (_now_ms(), doc_id))
            self._audit(db, user["username"], user.get("role_name", ""), "UNPUBLISH", doc["name"], "Ngừng xuất bản khỏi kho tổ chức & RAG chung", doc["space_id"])
            db.commit()
            return {"ok": True}

    # ------------------------------------------------------------------
    # Upload, Same-Name Conflict Check, Async 12-Step Queue & Retry
    # ------------------------------------------------------------------
    def check_conflicts(self, user: Dict[str, Any], space_id: str, folder_id: Optional[str], filenames: List[str]) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            if not self._can_access_space(db, space_id, user):
                raise PermissionError("Bạn không có quyền truy cập kho này.")
            conflicts = []
            for fn in filenames:
                row = db.execute(
                    """SELECT d.id, d.name, COALESCE(MAX(v.version_no), 1) AS latest_ver
                       FROM kbm_documents d LEFT JOIN kbm_document_versions v ON v.doc_id=d.id
                       WHERE d.deleted_at IS NULL AND d.space_id=%s
                         AND COALESCE(d.folder_id, '') = COALESCE(%s, '')
                         AND LOWER(d.name) = LOWER(%s)
                       GROUP BY d.id, d.name""",
                    (space_id, folder_id or "", fn),
                ).fetchone()
                if row:
                    conflicts.append({"fileName": fn, "existingDocId": row["id"], "existingName": row["name"], "latestVersionNo": int(row["latest_ver"])})
            return {"conflicts": conflicts}

    def _ensure_subfolder_path(self, db, space_id: str, base_folder_id: Optional[str], rel_path: str, owner: str) -> Optional[str]:
        parts = [p.strip() for p in (rel_path or "").replace("\\", "/").split("/") if p.strip()]
        cur = base_folder_id or None
        ts = _now_ms()
        for part in parts:
            existing = db.execute(
                """SELECT id FROM kbm_folders
                   WHERE deleted_at IS NULL AND space_id=%s AND COALESCE(parent_id,'')=COALESCE(%s,'') AND LOWER(name)=LOWER(%s)""",
                (space_id, cur or "", part),
            ).fetchone()
            if existing:
                cur = existing["id"]
            else:
                fid = _uid("fld")
                db.execute(
                    """INSERT INTO kbm_folders(id, space_id, parent_id, name, owner, shares_json, starred_by_json, created_at, updated_at)
                       VALUES (%s,%s,%s,%s,%s,'[]'::jsonb,'[]'::jsonb,%s,%s)""",
                    (fid, space_id, cur, part, owner, ts, ts),
                )
                cur = fid
        return cur

    def _deduplicate_name(self, db, space_id: str, folder_id: Optional[str], name: str) -> str:
        base, ext = (name.rsplit(".", 1)[0], "." + name.rsplit(".", 1)[1]) if "." in name else (name, "")
        candidate = name
        n = 2
        while True:
            row = db.execute(
                """SELECT 1 FROM kbm_documents
                   WHERE deleted_at IS NULL AND space_id=%s AND COALESCE(folder_id,'')=COALESCE(%s,'') AND LOWER(name)=LOWER(%s)""",
                (space_id, folder_id or "", candidate),
            ).fetchone()
            if not row:
                return candidate
            candidate = f"{base} ({n}){ext}"
            n += 1

    def enqueue_items(
        self,
        user: Dict[str, Any],
        items: List[Dict[str, Any]],
        *,
        target_space_id: str,
        target_folder_id: Optional[str] = None,
        source: str = "Upload",
        batch_label: Optional[str] = None,
        access_checked: bool = False,
    ) -> Dict[str, Any]:
        """`access_checked` is for callers that already verified edit rights on the updated document."""
        if not items:
            raise ValueError("Không có tài liệu nào để tải lên.")
        job_ids_to_run: List[str] = []
        with pg_connect(bypass_rls=True) as db:
            if not access_checked and not self._can_access_space(db, target_space_id, user):
                raise PermissionError("Bạn không có quyền tải tài liệu vào kho đích này.")
            self._check_folder(db, target_space_id, target_folder_id)

            set_row = db.execute("SELECT value_json FROM kbm_settings WHERE key='runtime'").fetchone()
            settings = (set_row["value_json"] if set_row else None) or {"maxConcurrentWorkers": 2, "simulateNextFailure": False}
            sim_fail_global = bool(settings.get("simulateNextFailure"))
            if sim_fail_global:
                settings["simulateNextFailure"] = False
                db.execute("UPDATE kbm_settings SET value_json=%s WHERE key='runtime'", (json.dumps(settings),))

            ts = _now_ms()
            batch_id = _uid("batch")
            lbl = batch_label or f"Tải lên {len(items)} tài liệu"
            db.execute(
                "INSERT INTO kbm_batches(id, label, source, target_space_id, target_folder_id, created_by, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (batch_id, lbl, source, target_space_id, target_folder_id or None, user["username"], ts),
            )

            created_jobs: List[Dict[str, Any]] = []
            is_org = not target_space_id.startswith("personal_")

            for idx, it in enumerate(items):
                file_name = str(it.get("name") or f"document_{idx+1}.txt").strip()
                fmt = _detect_format(file_name)
                raw_bytes: Optional[bytes] = it.get("raw_bytes")
                size_bytes = int(it.get("size_bytes") or (len(raw_bytes) if raw_bytes is not None else len(str(it.get("content") or "").encode("utf-8"))))
                rel_folder = str(it.get("relative_folder") or "").strip()
                dest_folder_id = self._ensure_subfolder_path(db, target_space_id, target_folder_id, rel_folder, user["username"]) if rel_folder else (target_folder_id or None)

                # Validate format & size (fail gracefully without breaking remaining items in batch!)
                invalid_reason = ""
                if fmt not in ALLOWED_FORMATS:
                    invalid_reason = f"Định dạng .{fmt.lower()} không được hỗ trợ (chỉ nhận PDF, DOCX, XLSX, CSV, TXT, MD, PNG/JPG)."
                elif size_bytes > MAX_FILE_BYTES:
                    invalid_reason = f"Dung lượng vượt giới hạn 50 MB ({size_bytes / (1024*1024):.1f} MB)."

                content, is_scan_pdf = "", False
                if not invalid_reason and raw_bytes is not None:
                    try:
                        content, is_scan_pdf = _parse_file_bytes(file_name, raw_bytes)
                        content = content.replace("\x00", "")  # PostgreSQL text cannot hold NUL
                        if not content.strip() and not is_scan_pdf:
                            invalid_reason = "Không tìm thấy nội dung văn bản trong tệp."
                    except DocumentProcessingError as exc:
                        invalid_reason = str(exc)

                job_id = _uid("job")
                if invalid_reason:
                    db.execute(
                        """INSERT INTO kbm_queue_jobs(id, batch_id, doc_id, version_id, file_name, format, size_bytes, source, target_space_id, target_folder_id, created_by, status, current_step_index, retry_count, error_message, invalid_reason, simulate_fail_step, is_scan_pdf, created_at, updated_at)
                           VALUES (%s,%s,NULL,NULL,%s,%s,%s,%s,%s,%s,%s,'FAILED',1,0,%s,%s,NULL,FALSE,%s,%s)""",
                        (job_id, batch_id, file_name, fmt, size_bytes, source, target_space_id, dest_folder_id, user["username"], invalid_reason, invalid_reason, ts, ts),
                    )
                    created_jobs.append({"id": job_id, "fileName": file_name, "status": "FAILED", "errorMessage": invalid_reason})
                    continue

                if raw_bytes is None:
                    content = str(it.get("content") or "")
                    is_scan_pdf = bool(it.get("is_scan_pdf")) or (fmt in {"PNG", "JPG", "JPEG"})

                # Check duplicate handling
                dup_action = str(it.get("dup_action") or "").strip().lower()
                existing_row = None
                if not rel_folder:
                    existing_row = db.execute(
                        """SELECT * FROM kbm_documents
                           WHERE deleted_at IS NULL AND space_id=%s AND COALESCE(folder_id,'')=COALESCE(%s,'') AND LOWER(name)=LOWER(%s)""",
                        (target_space_id, dest_folder_id or "", file_name),
                    ).fetchone()

                update_doc_id = it.get("update_doc_id") or (existing_row["id"] if existing_row and dup_action == "version" else None)
                ver_id = _uid("ver")
                eff_date = str(it.get("effective_date") or _today_iso())
                reason = str(it.get("change_reason") or ("Cập nhật phiên bản mới" if update_doc_id else "Tải lên lần đầu"))
                pub_status = "PENDING_REVIEW" if is_org else "PERSONAL"

                if update_doc_id:
                    doc_row = db.execute("SELECT * FROM kbm_documents WHERE id=%s", (update_doc_id,)).fetchone()
                    if not doc_row:
                        raise LookupError("Không tìm thấy tài liệu gốc để cập nhật phiên bản.")
                    max_v = db.execute("SELECT COALESCE(MAX(version_no), 0) AS m FROM kbm_document_versions WHERE doc_id=%s", (update_doc_id,)).fetchone()["m"]
                    ver_no = int(max_v) + 1
                    doc_id = update_doc_id
                    base_ver_id = doc_row["active_version_id"]
                    is_ver_update = True
                    db.execute("UPDATE kbm_documents SET size_bytes=%s, updated_at=%s WHERE id=%s", (size_bytes, ts, doc_id))
                else:
                    doc_id = _uid("doc")
                    ver_no = 1
                    base_ver_id = None
                    is_ver_update = False
                    final_name = self._deduplicate_name(db, target_space_id, dest_folder_id, file_name) if existing_row else file_name
                    file_name = final_name
                    db.execute(
                        """INSERT INTO kbm_documents(id, space_id, folder_id, name, format, size_bytes, source, source_detail, owner, active_version_id, shares_json, starred_by_json, last_opened_json, created_at, updated_at, domain_codes)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,NULL,'[]'::jsonb,'[]'::jsonb,%s,%s,%s,%s)""",
                        (doc_id, target_space_id, dest_folder_id, final_name, fmt, size_bytes, source, it.get("source_detail") or ("Thiết bị cá nhân" if source == "Upload" else source), user["username"], json.dumps({user["username"]: ts}), ts, ts, json.dumps(_clean_domains(it.get("domain_codes")))),
                    )

                storage_path = ""
                if raw_bytes is not None:
                    fpath = STORAGE_DIR / f"{doc_id}_{ver_id}_{_safe_filename(file_name)}"
                    fpath.write_bytes(raw_bytes)
                    storage_path = str(fpath)

                init_log = [
                    {"step": s["key"], "label": s["label"], "status": "done" if i < 4 else "pending", "detail": "Hoàn tất" if i < 4 else "Đang chờ worker", "durationMs": 0}
                    for i, s in enumerate(PIPELINE_STEPS)
                ]
                db.execute(
                    """INSERT INTO kbm_document_versions(id, doc_id, version_no, created_by, created_at, change_reason, effective_date, upload_status, ai_status, publish_status, is_scan_pdf, storage_path, content, pipeline_log_json, chunks_json, tokens_used)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,'UPLOADED','QUEUED',%s,%s,%s,%s,%s,'[]'::jsonb,0)""",
                    (ver_id, doc_id, ver_no, user["username"], ts, reason, eff_date, pub_status, is_scan_pdf, storage_path, content, json.dumps(init_log)),
                )

                # For org vaults, create review record immediately (isolated from RAG until approved!)
                if is_org:
                    rev_id = _uid("rev")
                    db.execute(
                        """INSERT INTO kbm_reviews(id, doc_id, version_id, base_version_id, target_space_id, target_folder_id, submitted_by, submitted_at, note, is_version_update, status)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'PENDING')""",
                        (rev_id, doc_id, ver_id, base_ver_id, target_space_id, dest_folder_id, user["username"], ts, it.get("note") or reason, is_ver_update),
                    )

                sim_step = it.get("simulate_fail_step")
                if sim_step is None and sim_fail_global and idx == 0:
                    sim_step = 5 if is_scan_pdf else 9

                db.execute(
                    """INSERT INTO kbm_queue_jobs(id, batch_id, doc_id, version_id, file_name, format, size_bytes, source, target_space_id, target_folder_id, created_by, status, current_step_index, retry_count, error_message, invalid_reason, simulate_fail_step, is_scan_pdf, created_at, updated_at)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'QUEUED',3,0,'','',%s,%s,%s,%s)""",
                    (job_id, batch_id, doc_id, ver_id, f"{file_name} (v{ver_no})" if is_ver_update else file_name, fmt, size_bytes, source, target_space_id, dest_folder_id, user["username"], sim_step, is_scan_pdf, ts, ts),
                )
                self._audit(db, user["username"], user.get("role_name", ""), "NEW_VERSION" if is_ver_update else "UPLOAD", file_name, f"v{ver_no} → {target_space_id} ({source})", target_space_id)
                job_ids_to_run.append(job_id)
                created_jobs.append({"id": job_id, "docId": doc_id, "versionId": ver_id, "fileName": file_name, "versionNo": ver_no, "status": "QUEUED"})

            db.commit()

        # Submit jobs asynchronously to bounded worker pool
        for jid in job_ids_to_run:
            self._schedule_job(jid)

        return {"ok": True, "batchId": batch_id, "jobs": created_jobs}

    def _schedule_job(self, job_id: str) -> None:
        with self._lock:
            ev = threading.Event()
            self._cancel_flags[job_id] = ev
        self._executor.submit(self._run_job_worker, job_id, ev)

    # ------------------------------------------------------------------
    # Search index (stored in knowledge_service, permissions stay here)
    # ------------------------------------------------------------------
    def _index_version(self, doc: Dict[str, Any], ver: Dict[str, Any]) -> Dict[str, Any]:
        effective = str(ver["effective_date"] or "")
        res = kbm_client.index_hub_version(
            ver["id"],
            {
                "title": doc["name"],
                "file_name": doc["name"],
                "pages": _split_pages(ver["content"]),
                "effective_from": effective if ISO_DATE_RE.fullmatch(effective) else None,
                "created_by": ver["created_by"],
            },
        )
        chunks = [
            {"index": c["chunk_index"], "page": c["page_number"], "sectionTitle": c["section_title"], "text": c["content"], "tokens": c["token_count"]}
            for c in res["chunks"]
        ]
        return {"doc_id": res["doc_id"], "chunks": chunks, "detail": f"Tạo {len(chunks)} đoạn và vector ({res['embedding_model']})"}

    def _save_index_result(self, db, version_id: str, indexed: Dict[str, Any]) -> None:
        saved = db.execute(
            "UPDATE kbm_document_versions SET index_doc_id=%s, chunks_json=%s, tokens_used=%s WHERE id=%s",
            (indexed["doc_id"], json.dumps(indexed["chunks"]), sum(c["tokens"] for c in indexed["chunks"]), version_id),
        )
        if saved.rowcount == 0:  # deleted while it was being indexed
            db.execute("INSERT INTO kbm_index_deletions(version_id) VALUES (%s) ON CONFLICT DO NOTHING", (version_id,))

    def sync_index(self) -> int:
        """Drop deleted versions from the index, then add READY ones it lacks (older uploads, copies, seeds)."""
        with pg_connect(bypass_rls=True) as db:
            deleted = db.execute("SELECT version_id FROM kbm_index_deletions").fetchall()
        for row in deleted:
            try:
                kbm_client.delete_hub_version(row["version_id"])
            except KbmIndexError as exc:
                logger.warning("Removing deleted versions from the index failed: %s", exc)
                return 0
            with pg_connect(bypass_rls=True) as db:
                db.execute("DELETE FROM kbm_index_deletions WHERE version_id=%s", (row["version_id"],))
                db.commit()

        with pg_connect(bypass_rls=True) as db:
            pending = db.execute(
                """SELECT v.*, d.name FROM kbm_document_versions v JOIN kbm_documents d ON d.id=v.doc_id
                   WHERE v.ai_status='READY' AND v.index_doc_id IS NULL ORDER BY v.created_at"""
            ).fetchall()
        done = 0
        for ver in pending:
            try:
                indexed = self._index_version(ver, ver)
            except KbmIndexError as exc:
                logger.warning("Indexing %s failed: %s", ver["id"], exc)
                if exc.retryable:
                    break  # the service is down; the next round tries again
                with pg_connect(bypass_rls=True) as db:
                    db.execute("UPDATE kbm_document_versions SET ai_status='FAILED' WHERE id=%s", (ver["id"],))
                    db.commit()
                continue
            details = {"embed": indexed["detail"], "index": INDEXED_DETAIL}
            log = [
                {**st, "status": "done", "detail": details[st["step"]], "at": _now_ms()} if st.get("step") in details else st
                for st in ver["pipeline_log_json"] or []
            ]
            with pg_connect(bypass_rls=True) as db:
                self._save_index_result(db, ver["id"], indexed)
                db.execute("UPDATE kbm_document_versions SET pipeline_log_json=%s WHERE id=%s", (json.dumps(log), ver["id"]))
                db.commit()
            done += 1
        return done

    def start_background(self) -> None:
        """Resume jobs a restart interrupted, then keep the search index up to date."""
        with pg_connect(bypass_rls=True) as db:
            jobs = db.execute(
                "UPDATE kbm_queue_jobs SET status='QUEUED' WHERE status IN ('QUEUED','PROCESSING') RETURNING id"
            ).fetchall()
            db.commit()
        for job in jobs:
            self._schedule_job(job["id"])
        threading.Thread(target=self._sync_loop, name="kbm-index-sync", daemon=True).start()

    def _sync_loop(self) -> None:
        while True:
            self._sync_wake.clear()
            try:
                self.sync_index()
            except Exception:
                logger.exception("Knowledge Hub index sync failed")
            self._sync_wake.wait(INDEX_SYNC_SECONDS)

    def _run_job_worker(self, job_id: str, cancel_ev: threading.Event) -> None:
        try:
            with pg_connect(bypass_rls=True) as db:
                job = db.execute("SELECT * FROM kbm_queue_jobs WHERE id=%s", (job_id,)).fetchone()
                if not job or job["status"] not in ("QUEUED", "PROCESSING"):
                    return
                doc = db.execute("SELECT * FROM kbm_documents WHERE id=%s", (job["doc_id"],)).fetchone()
                ver = db.execute("SELECT * FROM kbm_document_versions WHERE id=%s", (job["version_id"],)).fetchone()
                if not doc or not ver:
                    return
                start_idx = max(4, int(job["current_step_index"] or 4))
                sim_fail = job["simulate_fail_step"]
                is_scan = bool(job["is_scan_pdf"])
                log = list(ver["pipeline_log_json"] or [])
                while len(log) < len(PIPELINE_STEPS):
                    st = PIPELINE_STEPS[len(log)]
                    log.append({"step": st["key"], "label": st["label"], "status": "pending", "detail": "Đang chờ", "durationMs": 0})
                db.execute("UPDATE kbm_queue_jobs SET status='PROCESSING', updated_at=%s WHERE id=%s", (_now_ms(), job_id))
                db.execute("UPDATE kbm_document_versions SET ai_status='PROCESSING' WHERE id=%s", (ver["id"],))
                db.commit()

            for step_idx in range(start_idx, len(PIPELINE_STEPS)):
                if cancel_ev.is_set():
                    with pg_connect(bypass_rls=True) as db:
                        db.execute("UPDATE kbm_queue_jobs SET status='CANCELLED', updated_at=%s WHERE id=%s", (_now_ms(), job_id))
                        db.execute("UPDATE kbm_document_versions SET ai_status='CANCELLED' WHERE id=%s", (ver["id"],))
                        db.commit()
                    return

                step = PIPELINE_STEPS[step_idx]
                if self.worker_step_delay > 0:
                    time.sleep(self.worker_step_delay)

                # Run the step before opening a transaction: OCR can take minutes.
                started = time.monotonic()
                status, detail, error = "done", "Hoàn tất", ""
                indexed: Optional[Dict[str, Any]] = None
                try:
                    if sim_fail is not None and int(sim_fail) == step_idx:
                        raise DocumentProcessingError(
                            f"Lỗi tạm thời tại bước {step_idx + 1}/12 ({step['label']}). Bấm Thử lại để tiếp tục từ bước này mà không tạo trùng dữ liệu."
                        )
                    if step["key"] == "ocr":
                        if not is_scan:
                            status, detail = "skipped", "Tài liệu có lớp văn bản trực tiếp — bỏ qua OCR"
                        elif not ver["storage_path"] and (ver["content"] or "").strip():
                            status, detail = "skipped", "Dùng lại nội dung đã trích xuất trước đó"
                        else:
                            ver["content"] = self._ocr_file_via_gemini(ver["storage_path"] or "", doc["name"])
                            detail = f"OCR trích xuất {len(ver['content'])} ký tự qua AI Gateway"
                    elif step["key"] == "extract":
                        if not (ver["content"] or "").strip():
                            raise DocumentProcessingError("Tài liệu không có nội dung văn bản để AI sử dụng.")
                        detail = f"{len(ver['content'])} ký tự"
                    elif step["key"] == "chunk":
                        status, detail = "skipped", "Thực hiện cùng bước Embedding"
                    elif step["key"] == "embed":
                        indexed = self._index_version(doc, ver)
                        detail = indexed["detail"]
                    elif step["key"] == "index":
                        detail = INDEXED_DETAIL
                except (DocumentProcessingError, KbmIndexError) as exc:
                    status, detail, error = "failed", "Thất bại", str(exc)

                entry = {"step": step["key"], "label": step["label"], "status": status, "detail": detail, "durationMs": 0 if status == "skipped" else max(1, int((time.monotonic() - started) * 1000)), "at": _now_ms()}
                if error:
                    entry["error"] = error
                log[step_idx] = entry

                with pg_connect(bypass_rls=True) as db:
                    cur_job = db.execute("SELECT status FROM kbm_queue_jobs WHERE id=%s", (job_id,)).fetchone()
                    if not cur_job or cur_job["status"] == "CANCELLED":
                        return
                    if error:
                        db.execute(
                            "UPDATE kbm_queue_jobs SET status='FAILED', current_step_index=%s, error_message=%s, simulate_fail_step=NULL, updated_at=%s WHERE id=%s",
                            (step_idx, error, _now_ms(), job_id),
                        )
                        db.execute(
                            "UPDATE kbm_document_versions SET ai_status='FAILED', pipeline_log_json=%s WHERE id=%s",
                            (json.dumps(log), ver["id"]),
                        )
                        self._audit(db, job["created_by"], "", "PIPELINE_FAIL", doc["name"], error, doc["space_id"])
                        db.commit()
                        return
                    if step["key"] == "ocr" and status == "done":
                        db.execute("UPDATE kbm_document_versions SET content=%s WHERE id=%s", (ver["content"], ver["id"]))
                    if indexed:
                        self._save_index_result(db, ver["id"], indexed)
                    db.execute("UPDATE kbm_queue_jobs SET current_step_index=%s, updated_at=%s WHERE id=%s", (step_idx, _now_ms(), job_id))
                    db.execute("UPDATE kbm_document_versions SET pipeline_log_json=%s WHERE id=%s", (json.dumps(log), ver["id"]))
                    db.commit()

            # Mark completed! If personal vault, activate version immediately. If org vault, keep isolated until approved!
            with pg_connect(bypass_rls=True) as db:
                ts = _now_ms()
                db.execute("UPDATE kbm_queue_jobs SET status='COMPLETED', current_step_index=11, error_message='', updated_at=%s WHERE id=%s", (ts, job_id))
                db.execute("UPDATE kbm_document_versions SET ai_status='READY', pipeline_log_json=%s WHERE id=%s", (json.dumps(log), ver["id"]))
                if doc["space_id"].startswith("personal_"):
                    db.execute("UPDATE kbm_documents SET active_version_id=%s, updated_at=%s WHERE id=%s", (ver["id"], ts, doc["id"]))
                else:
                    db.execute("UPDATE kbm_documents SET updated_at=%s WHERE id=%s", (ts, doc["id"]))
                self._audit(db, job["created_by"], "", "PIPELINE_DONE", doc["name"], f"Xử lý xong v{ver['version_no']}", doc["space_id"])
                db.commit()
        except Exception as exc:
            logger.exception("KBM worker failed on job %s: %s", job_id, exc)
            try:
                with pg_connect(bypass_rls=True) as db:
                    db.execute("UPDATE kbm_queue_jobs SET status='FAILED', error_message=%s, updated_at=%s WHERE id=%s", (str(exc)[:300], _now_ms(), job_id))
                    db.execute(
                        "UPDATE kbm_document_versions SET ai_status='FAILED' WHERE id=(SELECT version_id FROM kbm_queue_jobs WHERE id=%s)",
                        (job_id,),
                    )
                    db.commit()
            except Exception:
                pass
        finally:
            with self._lock:
                self._cancel_flags.pop(job_id, None)

    def retry_job(self, user: Dict[str, Any], job_id: str) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            job = db.execute("SELECT * FROM kbm_queue_jobs WHERE id=%s", (job_id,)).fetchone()
            if not job:
                raise LookupError("Không tìm thấy tác vụ.")
            if job["status"] != "FAILED":
                raise ValueError("Chỉ thử lại được tác vụ đang thất bại.")
            if job["invalid_reason"]:
                raise ValueError(f"Tệp không hợp lệ không thể thử lại: {job['invalid_reason']}")
            if not (self._is_system_admin(user) or job["created_by"] == user["username"] or self._is_space_manager(db, job["target_space_id"], user)):
                raise PermissionError("Bạn không có quyền thử lại tác vụ này.")
            ts = _now_ms()
            db.execute(
                "UPDATE kbm_queue_jobs SET status='QUEUED', retry_count=retry_count+1, error_message='', simulate_fail_step=NULL, updated_at=%s WHERE id=%s",
                (ts, job_id),
            )
            if job["version_id"]:
                db.execute("UPDATE kbm_document_versions SET ai_status='QUEUED' WHERE id=%s", (job["version_id"],))
            self._audit(db, user["username"], user.get("role_name", ""), "PIPELINE_RETRY", job["file_name"], f"Thử lại từ bước {int(job['current_step_index']) + 1}/12 (không tạo trùng)", job["target_space_id"])
            db.commit()
        self._schedule_job(job_id)
        return {"ok": True}

    def retry_all_failed(self, user: Dict[str, Any], scope: str = "mine") -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            rows = db.execute("SELECT id, created_by, target_space_id FROM kbm_queue_jobs WHERE status='FAILED' AND COALESCE(invalid_reason,'')=''").fetchall()
            ids = []
            for r in rows:
                if scope == "admin":
                    if self._is_system_admin(user) or self._is_space_manager(db, r["target_space_id"], user):
                        ids.append(r["id"])
                elif r["created_by"] == user["username"]:
                    ids.append(r["id"])
        cnt = 0
        for jid in ids:
            try:
                self.retry_job(user, jid)
                cnt += 1
            except Exception:
                pass
        return {"ok": True, "count": cnt}

    def cancel_job(self, user: Dict[str, Any], job_id: str) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            job = db.execute("SELECT * FROM kbm_queue_jobs WHERE id=%s", (job_id,)).fetchone()
            if not job:
                raise LookupError("Không tìm thấy tác vụ.")
            if job["status"] not in ("QUEUED", "PROCESSING"):
                raise ValueError("Tác vụ đã kết thúc, không thể hủy.")
            if not (self._is_system_admin(user) or job["created_by"] == user["username"] or self._is_space_manager(db, job["target_space_id"], user)):
                raise PermissionError("Bạn không có quyền hủy tác vụ này.")
            with self._lock:
                ev = self._cancel_flags.get(job_id)
                if ev:
                    ev.set()
            db.execute("UPDATE kbm_queue_jobs SET status='CANCELLED', updated_at=%s WHERE id=%s", (_now_ms(), job_id))
            if job["version_id"]:
                db.execute("UPDATE kbm_document_versions SET ai_status='CANCELLED' WHERE id=%s", (job["version_id"],))
            self._audit(db, user["username"], user.get("role_name", ""), "PIPELINE_CANCEL", job["file_name"], "Hủy tác vụ xử lý", job["target_space_id"])
            db.commit()
            return {"ok": True}

    # ------------------------------------------------------------------
    # Submit to Org Vault, Reviews, Batch Approve & Resubmit
    # ------------------------------------------------------------------
    def submit_to_org_vault(self, user: Dict[str, Any], item_id: str, is_folder: bool, target_space_id: str, target_folder_id: Optional[str], note: str) -> Dict[str, Any]:
        if target_space_id.startswith("personal_"):
            raise ValueError("Kho đích phải là kho tổ chức (Kho dùng chung hoặc Kho theo khối).")
        items_to_enqueue: List[Dict[str, Any]] = []
        with pg_connect(bypass_rls=True) as db:
            if not self._can_access_space(db, target_space_id, user):
                raise PermissionError("Bạn không có quyền gửi tài liệu vào kho tổ chức này.")
            if is_folder:
                fld = db.execute("SELECT * FROM kbm_folders WHERE id=%s AND deleted_at IS NULL", (item_id,)).fetchone()
                if not fld:
                    raise LookupError("Không tìm thấy thư mục.")
                if not self._can_view(db, fld, True, user):
                    raise PermissionError("Bạn không có quyền gửi duyệt thư mục này.")
                live = {f["id"]: f for f in db.execute("SELECT * FROM kbm_folders WHERE deleted_at IS NULL").fetchall()}
                paths = {
                    fid: "/".join(f["name"].replace("/", "-") for f in reversed(self._folder_ancestors(live, fid)[: self._depth_below(live, fid, item_id) + 1]))
                    for fid in self._folder_subtree(live, item_id)
                }
                docs = db.execute("SELECT * FROM kbm_documents WHERE folder_id=ANY(%s) AND deleted_at IS NULL", (list(paths),)).fetchall()
                if fld["owner"] != user["username"]:
                    docs = [d for d in docs if self._can_view(db, d, False, user)]
                if not docs:
                    raise ValueError("Thư mục không có tài liệu nào để gửi duyệt.")
                for d in docs:
                    ver = db.execute("SELECT * FROM kbm_document_versions WHERE doc_id=%s ORDER BY version_no DESC LIMIT 1", (d["id"],)).fetchone()
                    items_to_enqueue.append(
                        {"name": d["name"], "content": ver["content"] if ver else "", "size_bytes": d["size_bytes"], "relative_folder": paths[d["folder_id"]], "domain_codes": d["domain_codes"], "note": note, "change_reason": note or f"Gửi từ thư mục cá nhân {fld['name']}", "source_detail": f"Gửi từ Kho cá nhân ({user['username']})"}
                    )
            else:
                d = db.execute("SELECT * FROM kbm_documents WHERE id=%s AND deleted_at IS NULL", (item_id,)).fetchone()
                if not d:
                    raise LookupError("Không tìm thấy tài liệu.")
                if not self._can_view(db, d, False, user):
                    raise PermissionError("Bạn không có quyền gửi duyệt tài liệu này.")
                ver = db.execute("SELECT * FROM kbm_document_versions WHERE doc_id=%s ORDER BY version_no DESC LIMIT 1", (d["id"],)).fetchone()
                items_to_enqueue.append(
                    {"name": d["name"], "content": ver["content"] if ver else "", "size_bytes": d["size_bytes"], "domain_codes": d["domain_codes"], "note": note, "change_reason": note or "Gửi duyệt từ Kho của tôi", "source_detail": f"Gửi từ Kho cá nhân ({user['username']})"}
                )
        res = self.enqueue_items(
            user,
            items_to_enqueue,
            target_space_id=target_space_id,
            target_folder_id=target_folder_id,
            source="Upload",
            batch_label=f"Gửi vào kho tổ chức ({len(items_to_enqueue)} tài liệu)",
        )
        return {"ok": True, "count": len(items_to_enqueue), "batchId": res["batchId"]}

    def decide_review(self, user: Dict[str, Any], review_id: str, decision: str, reason: str = "") -> Dict[str, Any]:
        dec = (decision or "").upper()
        if dec not in {"APPROVED", "CHANGES_REQUESTED", "REJECTED"}:
            raise ValueError("Quyết định kiểm duyệt không hợp lệ.")
        if dec in {"CHANGES_REQUESTED", "REJECTED"} and not (reason or "").strip():
            raise ValueError("Vui lòng nhập lý do khi yêu cầu chỉnh sửa hoặc từ chối.")

        with pg_connect(bypass_rls=True) as db:
            rev = db.execute("SELECT * FROM kbm_reviews WHERE id=%s", (review_id,)).fetchone()
            if not rev:
                raise LookupError("Không tìm thấy hồ sơ kiểm duyệt.")
            if rev["status"] != "PENDING":
                raise ValueError("Hồ sơ này đã được xử lý trước đó.")
            if not self._is_space_reviewer(db, rev["target_space_id"], user):
                raise PermissionError("Bạn không có thẩm quyền kiểm duyệt cho kho này.")
            if rev["submitted_by"] == user["username"]:
                raise PermissionError("Người gửi không được tự duyệt hồ sơ của chính mình.")

            doc = db.execute("SELECT * FROM kbm_documents WHERE id=%s", (rev["doc_id"],)).fetchone()
            ver = db.execute("SELECT * FROM kbm_document_versions WHERE id=%s", (rev["version_id"],)).fetchone()
            if not doc or not ver:
                raise LookupError("Không tìm thấy tài liệu hoặc phiên bản.")
            if dec == "APPROVED" and doc["deleted_at"]:
                raise ValueError("Tài liệu đang ở thùng rác nên không thể phê duyệt.")
            if dec == "APPROVED" and ver["ai_status"] != "READY":
                raise ValueError("Tài liệu chưa hoàn tất xử lý AI (chưa ở trạng thái Sẵn sàng).")

            ts = _now_ms()
            db.execute(
                "UPDATE kbm_reviews SET status=%s, reviewed_by=%s, reviewed_at=%s, decision_reason=%s WHERE id=%s",
                (dec, user["username"], ts, (reason or "").strip(), review_id),
            )
            if dec == "APPROVED":
                db.execute("UPDATE kbm_document_versions SET publish_status='APPROVED' WHERE id=%s", (ver["id"],))
                db.execute("UPDATE kbm_documents SET active_version_id=%s, updated_at=%s WHERE id=%s", (ver["id"], ts, doc["id"]))
            elif dec == "CHANGES_REQUESTED":
                db.execute("UPDATE kbm_document_versions SET publish_status='CHANGES_REQUESTED' WHERE id=%s", (ver["id"],))
            else:
                db.execute("UPDATE kbm_document_versions SET publish_status='UNPUBLISHED' WHERE id=%s", (ver["id"],))

            self._audit(db, user["username"], user.get("role_name", ""), f"REVIEW_{dec}", doc["name"], f"v{ver['version_no']} — {reason or dec}", rev["target_space_id"])
            db.commit()
            return {"ok": True}

    def batch_approve_reviews(self, user: Dict[str, Any], review_ids: List[str]) -> Dict[str, Any]:
        ok_count = 0
        skipped: List[str] = []
        for rid in review_ids:
            try:
                self.decide_review(user, rid, "APPROVED", "Duyệt hàng loạt")
                ok_count += 1
            except Exception:
                skipped.append(rid)
        return {"ok": True, "okCount": ok_count, "skipped": skipped}

    def resubmit_review(self, user: Dict[str, Any], review_id: str, content: str, note: str) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            rev = db.execute("SELECT * FROM kbm_reviews WHERE id=%s", (review_id,)).fetchone()
            if not rev:
                raise LookupError("Không tìm thấy hồ sơ.")
            if rev["submitted_by"] != user["username"]:
                raise PermissionError("Chỉ người gửi mới được chỉnh sửa và gửi duyệt lại hồ sơ này.")
            doc = db.execute("SELECT * FROM kbm_documents WHERE id=%s", (rev["doc_id"],)).fetchone()
            if not doc:
                raise LookupError("Không tìm thấy tài liệu.")
            if rev["status"] != "CHANGES_REQUESTED":
                raise ValueError("Chỉ gửi lại được hồ sơ đang ở trạng thái 'Cần chỉnh sửa'.")
            if doc["deleted_at"]:
                raise ValueError("Tài liệu đang ở thùng rác. Hãy khôi phục trước khi gửi duyệt lại.")

        res = self.enqueue_items(
            user,
            [{"name": doc["name"], "content": content, "update_doc_id": doc["id"], "change_reason": note or "Gửi duyệt lại sau chỉnh sửa", "note": note}],
            target_space_id=doc["space_id"],
            target_folder_id=doc["folder_id"],
            source="Tự soạn",
            batch_label=f"Gửi lại duyệt · {doc['name']}",
        )
        with pg_connect(bypass_rls=True) as db:
            db.execute("UPDATE kbm_reviews SET status='RESUBMITTED' WHERE id=%s AND status='CHANGES_REQUESTED'", (review_id,))
            db.commit()
        return res

    # ------------------------------------------------------------------
    # Document Versioning: New Version, Restore, Side-by-Side Comparison + AI Summary
    # ------------------------------------------------------------------
    def add_new_version(self, user: Dict[str, Any], doc_id: str, content: str, change_reason: str, effective_date: str, raw_bytes: Optional[bytes] = None, filename: Optional[str] = None) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            doc = db.execute("SELECT * FROM kbm_documents WHERE id=%s AND deleted_at IS NULL", (doc_id,)).fetchone()
            if not doc:
                raise LookupError("Không tìm thấy tài liệu.")
            folders_by_id = {f["id"]: f for f in db.execute("SELECT * FROM kbm_folders").fetchall()}
            gids = self._get_user_group_ids(db, user["username"])
            mmap = self._get_space_members_map(db)
            acc = self._item_access(db, doc, False, user, gids, mmap, folders_by_id)
            if not acc["canEdit"]:
                raise PermissionError("Bạn không có quyền cập nhật phiên bản cho tài liệu này.")

        return self.enqueue_items(
            user,
            [{"name": filename or doc["name"], "content": content, "raw_bytes": raw_bytes, "update_doc_id": doc_id, "change_reason": change_reason or "Cập nhật phiên bản mới", "effective_date": effective_date or _today_iso(), "note": change_reason}],
            target_space_id=doc["space_id"],
            target_folder_id=doc["folder_id"],
            source="Upload" if raw_bytes else "Tự soạn",
            batch_label=f"Cập nhật phiên bản · {doc['name']}",
            access_checked=True,
        )

    def restore_version(self, user: Dict[str, Any], doc_id: str, from_version_id: str) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            doc = db.execute("SELECT * FROM kbm_documents WHERE id=%s AND deleted_at IS NULL", (doc_id,)).fetchone()
            src = db.execute("SELECT * FROM kbm_document_versions WHERE id=%s AND doc_id=%s", (from_version_id, doc_id)).fetchone()
            if not doc or not src:
                raise LookupError("Không tìm thấy phiên bản lịch sử để khôi phục.")
        res = self.add_new_version(
            user,
            doc_id,
            content=src["content"],
            change_reason=f"Khôi phục nội dung từ phiên bản lịch sử v{src['version_no']} (không ghi đè lịch sử)",
            effective_date=_today_iso(),
        )
        # Tag restored_from_version_no on the newly created version
        if res.get("jobs") and res["jobs"][0].get("versionId"):
            with pg_connect(bypass_rls=True) as db:
                db.execute("UPDATE kbm_document_versions SET restored_from_version_no=%s WHERE id=%s", (src["version_no"], res["jobs"][0]["versionId"]))
                db.commit()
        return res

    def compare_versions(self, user: Dict[str, Any], doc_id: str, ver_a_id: str, ver_b_id: str) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            doc = db.execute("SELECT * FROM kbm_documents WHERE id=%s", (doc_id,)).fetchone()
            if not doc:
                raise LookupError("Không tìm thấy tài liệu.")
            if not self._can_view(db, doc, False, user):
                raise PermissionError("Bạn không có quyền xem tài liệu này.")
            ver_a = db.execute("SELECT * FROM kbm_document_versions WHERE id=%s AND doc_id=%s", (ver_a_id, doc_id)).fetchone()
            ver_b = db.execute("SELECT * FROM kbm_document_versions WHERE id=%s AND doc_id=%s", (ver_b_id, doc_id)).fetchone()
            if not ver_a or not ver_b:
                raise LookupError("Không tìm thấy phiên bản để đối chiếu.")
            accounts = {a["username"]: a["display_name"] for a in self._load_accounts(db)}

        diff = compute_line_diff(ver_a["content"], ver_b["content"])
        ai_summary = self._summarize_diff_via_gateway(doc["name"], ver_a, ver_b, diff)
        return {
            "docId": doc_id,
            "docName": doc["name"],
            "verA": {"id": ver_a["id"], "versionNo": ver_a["version_no"], "createdBy": accounts.get(ver_a["created_by"], ver_a["created_by"]), "effectiveDate": ver_a["effective_date"], "publishStatus": ver_a["publish_status"]},
            "verB": {"id": ver_b["id"], "versionNo": ver_b["version_no"], "createdBy": accounts.get(ver_b["created_by"], ver_b["created_by"]), "effectiveDate": ver_b["effective_date"], "publishStatus": ver_b["publish_status"]},
            "diff": diff,
            "aiSummary": ai_summary,
        }

    def _summarize_diff_via_gateway(self, doc_name: str, ver_a: Dict[str, Any], ver_b: Dict[str, Any], diff: Dict[str, Any]) -> Dict[str, Any]:
        st = diff["stats"]
        model_label = getattr(self.ai_svc, "gemini_model", "") or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        overview = f"So sánh v{ver_a['version_no']} → v{ver_b['version_no']}: phát hiện {st['mod']} đoạn chỉnh sửa, {st['add']} dòng bổ sung mới, {st['del']} dòng lược bỏ ({st['same']} dòng giữ nguyên)."
        reason_note = f"Lý do cập nhật ghi nhận: \"{ver_b['change_reason']}\"." if ver_b.get("change_reason") else ""

        highlights: List[str] = []
        changed_rows = [r for r in diff["rows"] if r["type"] != "same"]
        for r in changed_rows[:5]:
            if r["type"] == "add":
                highlights.append(f"Bổ sung mới (dòng {r['rightNo']}): \"{r['right'][:110]}\"")
            elif r["type"] == "del":
                highlights.append(f"Lược bỏ (dòng {r['leftNo']}): \"{r['left'][:110]}\"")
            elif r["type"] == "mod":
                highlights.append(f"Chỉnh sửa (dòng {r['rightNo']}): \"{r['right'][:110]}\"")

        # Try real AI Gateway synthesis when live Gemini API key is configured
        if self.ai_svc and getattr(self.ai_svc, "ai_mode", "") == "GEMINI_LIVE" and getattr(self.ai_svc, "gemini_api_key", "") and changed_rows:
            try:
                diff_snippet = "\n".join(
                    f"[{r['type'].upper()}] Cũ: {r['left']} | Mới: {r['right']}" for r in changed_rows[:12]
                )
                txt = self.ai_svc.call_gemini(
                    "Bạn là trợ lý rà soát thay đổi văn bản ngân hàng VietABank. Hãy tóm tắt 3-4 gạch đầu dòng ngắn gọn những thay đổi nghiệp vụ trọng yếu nhất (hạn mức, lãi suất, biểu phí, điều kiện, ngày hiệu lực). Không bịa thêm ngoài diff.",
                    f"Tài liệu: {doc_name} (v{ver_a['version_no']} → v{ver_b['version_no']})\n{diff_snippet}",
                    temperature=0.1,
                    max_tokens=320,
                    feature="knowledge",
                )
                if txt:
                    llm_bullets = []
                    for ln in txt.splitlines():
                        cleaned = re.sub(r"^\s*(?:[-•*]|\d+\.)\s+", "", ln).strip()
                        cleaned = re.sub(r"\*\*(.+?)\*\*", r"\1", cleaned).replace("**", "").strip()
                        if not cleaned or cleaned.endswith(":"):
                            continue
                        llm_bullets.append(cleaned)
                    if llm_bullets:
                        highlights = llm_bullets[:5]
            except Exception as exc:
                logger.warning("AI Gateway diff summary fallback: %s", exc)

        return {
            "model": f"{model_label} (AI Gateway)",
            "overview": overview,
            "reasonNote": reason_note,
            "highlights": highlights or ["Không phát hiện thay đổi nội dung văn bản giữa hai phiên bản."],
        }

    def _ocr_file_via_gemini(self, storage_path: str, filename: str) -> str:
        """Run real multimodal OCR on scanned PDFs / images via configured Gemini AI Gateway.

        Raises DocumentProcessingError whenever the full text could not be read.
        """
        if not storage_path or not os.path.exists(storage_path):
            raise DocumentProcessingError("Không tìm thấy tệp gốc để chạy OCR.")
        api_key = getattr(self.ai_svc, "gemini_api_key", "") if self.ai_svc else ""
        if not api_key or getattr(self.ai_svc, "ai_mode", "") != "GEMINI_LIVE":
            raise DocumentProcessingError("Tài liệu là bản scan/hình ảnh nhưng dịch vụ OCR chưa được bật.")
        try:
            raw = Path(storage_path).read_bytes()
            if len(raw) > 15 * 1024 * 1024:
                raise DocumentProcessingError("Bản scan vượt 15 MB nên chưa OCR được. Hãy tách nhỏ tệp rồi tải lại.")
            mime, _ = mimetypes.guess_type(filename)
            if not mime:
                ext = _detect_format(filename)
                mime = {
                    "PDF": "application/pdf",
                    "PNG": "image/png",
                    "JPG": "image/jpeg",
                    "JPEG": "image/jpeg",
                }.get(ext, "application/pdf")
            model = getattr(self.ai_svc, "gemini_model", "") or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
            body = {
                "contents": [
                    {
                        "role": "user",
                        "parts": [
                            {
                                "text": (
                                    "Trích xuất toàn bộ văn bản (OCR) trong tài liệu này một cách chính xác, "
                                    "giữ nguyên cấu trúc tiêu đề, đoạn văn, bảng biểu và số liệu theo từng trang. "
                                    "Trước nội dung mỗi trang, ghi một dòng riêng đúng dạng [Trang 1], [Trang 2], ... theo thứ tự trang trong tệp. "
                                    "Chỉ trả về nội dung văn bản trích xuất, không thêm lời bình luận."
                                )
                            },
                            {
                                "inlineData": {
                                    "mimeType": mime,
                                    "data": base64.b64encode(raw).decode("ascii"),
                                }
                            },
                        ],
                    }
                ],
                "generationConfig": {"temperature": 0.0, "maxOutputTokens": 32768},
            }
            resp = gateway.generate(model, api_key, body, "ocr", timeout=180)
            resp.raise_for_status()
            data = resp.json()
            cands = data.get("candidates") or []
            if not cands:
                raise DocumentProcessingError("OCR không trả về nội dung nào.")
            if cands[0].get("finishReason") == "MAX_TOKENS":
                raise DocumentProcessingError("Bản scan quá dài, OCR chỉ đọc được một phần. Hãy tách nhỏ tệp rồi tải lại.")
            parts = ((cands[0].get("content") or {}).get("parts")) or []
            extracted = "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
            if extracted.startswith(gateway.OUTPUT_BLOCKED_PREFIX):
                raise DocumentProcessingError("Nội dung bản scan chứa từ khóa bị AI Gateway chặn nên chưa thể xử lý.")
            if len(extracted) < 10:
                raise DocumentProcessingError("OCR không nhận diện được chữ trong tài liệu.")
            return extracted
        except DocumentProcessingError:
            raise
        except PermissionError as exc:
            raise DocumentProcessingError(f"Chưa OCR được: {exc}") from exc
        except Exception as exc:
            logger.warning("KBM Gemini OCR failed on %s: %s", filename, exc)
            raise DocumentProcessingError("Dịch vụ OCR đang gián đoạn. Bấm Thử lại sau ít phút.") from exc

    def get_download_payload(self, user: Dict[str, Any], doc_id: str, version_id: Optional[str] = None) -> Tuple[str, bytes, str]:
        with pg_connect(bypass_rls=True) as db:
            doc = db.execute("SELECT * FROM kbm_documents WHERE id=%s", (doc_id,)).fetchone()
            if not doc:
                raise LookupError("Không tìm thấy tài liệu.")
            folders_by_id = {f["id"]: f for f in db.execute("SELECT * FROM kbm_folders").fetchall()}
            gids = self._get_user_group_ids(db, user["username"])
            mmap = self._get_space_members_map(db)
            vers = db.execute("SELECT * FROM kbm_document_versions WHERE doc_id=%s ORDER BY version_no DESC", (doc_id,)).fetchall()
            acc = self._item_access(db, doc, False, user, gids, mmap, folders_by_id, {doc_id: vers})
            if not acc["canView"]:
                raise PermissionError("Bạn không có quyền tải xuống tài liệu này.")
            ver = next((v for v in vers if v["id"] == version_id), None) if version_id else next((v for v in vers if v["id"] == doc["active_version_id"]), vers[0] if vers else None)
            if not ver:
                raise LookupError("Không tìm thấy phiên bản tài liệu.")
            if ver["storage_path"] and os.path.exists(ver["storage_path"]):
                data = Path(ver["storage_path"]).read_bytes()
                mime, _ = mimetypes.guess_type(doc["name"])
                if not mime:
                    ext = _detect_format(doc["name"])
                    mime = {
                        "PDF": "application/pdf",
                        "PNG": "image/png",
                        "JPG": "image/jpeg",
                        "JPEG": "image/jpeg",
                        "DOCX": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        "XLSX": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        "TXT": "text/plain; charset=utf-8",
                        "MD": "text/markdown; charset=utf-8",
                        "CSV": "text/csv; charset=utf-8",
                    }.get(ext, "application/octet-stream")
                return doc["name"], data, mime
            fname = f"{doc['name'].rsplit('.', 1)[0]}_v{ver['version_no']}.txt"
            return fname, (ver["content"] or "").encode("utf-8"), "text/plain; charset=utf-8"

    # ------------------------------------------------------------------
    # Scoped Ask AI (Pre-Retrieval Access + Active-Version Isolation!)
    # ------------------------------------------------------------------
    def _eligible_rag_docs(self, db, user: Dict[str, Any], scope: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[Dict[str, str]]]:
        username = user["username"]
        gids = self._get_user_group_ids(db, username)
        mmap = self._get_space_members_map(db)
        folders_by_id = {f["id"]: f for f in db.execute("SELECT * FROM kbm_folders").fetchall()}
        docs = db.execute("SELECT * FROM kbm_documents").fetchall()
        vers_rows = db.execute("SELECT id, doc_id, version_no, ai_status, publish_status, effective_date, index_doc_id FROM kbm_document_versions").fetchall()
        vers_by_id = {v["id"]: v for v in vers_rows}
        vers_by_doc: Dict[str, List[Dict[str, Any]]] = {}
        for v in vers_rows:
            vers_by_doc.setdefault(v["doc_id"], []).append(v)

        stype = str(scope.get("type") or "all")
        eligible: List[Dict[str, Any]] = []
        excluded: List[Dict[str, str]] = []

        for d in docs:
            # 1. Scope match
            in_scope = True
            if stype == "personal":
                in_scope = d["space_id"] == f"personal_{username}"
            elif stype == "shared_bank":
                in_scope = d["space_id"] == "shared_bank"
            elif stype == "department":
                in_scope = d["space_id"] == scope.get("spaceId")
            elif stype == "folder":
                ancs = [a["id"] for a in self._folder_ancestors(folders_by_id, d["folder_id"])]
                in_scope = scope.get("folderId") in ancs
            elif stype == "selected":
                in_scope = d["id"] in (scope.get("docIds") or [])
            elif stype == "doc":
                in_scope = d["id"] == scope.get("docId")
            if not in_scope:
                continue

            # 2. Access check first: never reveal that an inaccessible document exists
            acc = self._item_access(db, d, False, user, gids, mmap, folders_by_id, vers_by_doc)
            if not acc["canView"]:
                continue

            # 3. Not deleted
            if d["deleted_at"] or self._in_trash(folders_by_id, d["folder_id"]):
                excluded.append({"name": d["name"], "reason": "Đang trong thùng rác"})
                continue

            # 4. Active effective version ONLY + published if org + AI READY
            act_ver = vers_by_id.get(d["active_version_id"]) if d["active_version_id"] else None
            if not act_ver:
                excluded.append({"name": d["name"], "reason": "Chưa xuất bản / đang chờ kiểm duyệt (cách ly RAG)"})
                continue
            if not d["space_id"].startswith("personal_") and act_ver["publish_status"] != "APPROVED":
                excluded.append({"name": d["name"], "reason": f"Chưa phê duyệt ({act_ver['publish_status']})"})
                continue
            if act_ver["ai_status"] != "READY":
                excluded.append({"name": d["name"], "reason": f"Chưa sẵn sàng AI ({act_ver['ai_status']})"})
                continue
            if not d["space_id"].startswith("personal_") and str(act_ver["effective_date"] or "") > _today_iso():
                # Until the new version takes effect, the previous approved one still applies
                in_force = [
                    v for v in vers_by_doc[d["id"]]
                    if v["version_no"] < act_ver["version_no"] and v["publish_status"] == "APPROVED"
                    and v["ai_status"] == "READY" and str(v["effective_date"] or "") <= _today_iso()
                ]
                if not in_force:
                    excluded.append({"name": d["name"], "reason": f"Chưa đến ngày hiệu lực ({act_ver['effective_date']})"})
                    continue
                act_ver = max(in_force, key=lambda v: v["version_no"])
            if not act_ver["index_doc_id"]:
                excluded.append({"name": d["name"], "reason": "Đang chờ lập chỉ mục tìm kiếm"})
                continue

            eligible.append({"doc": d, "version": act_ver})

        return eligible, excluded

    def preview_rag_scope(self, user: Dict[str, Any], scope: Dict[str, Any]) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            eligible, excluded = self._eligible_rag_docs(db, user, scope)
            return {"eligibleCount": len(eligible), "excludedReasons": excluded}

    @staticmethod
    def _as_hub_docs(eligible: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        return {
            e["version"]["id"]: {
                "version_id": e["version"]["id"],
                "doc_id": e["doc"]["id"],
                "name": e["doc"]["name"],
                "version_no": e["version"]["version_no"],
                "effective_date": e["version"]["effective_date"],
                "index_doc_id": e["version"]["index_doc_id"],
                "domains": e["doc"]["domain_codes"],
            }
            for e in eligible
        }

    def approved_docs_for(self, user: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
        """What the AI Agent may use: approved bank documents this user can read, never personal ones."""
        with pg_connect(bypass_rls=True) as db:
            eligible, _ = self._eligible_rag_docs(db, user, {"type": "all"})
        return self._as_hub_docs([e for e in eligible if not e["doc"]["space_id"].startswith("personal_")])

    def get_indexed_document(self, user: Dict[str, Any], index_doc_id: int) -> Optional[Dict[str, Any]]:
        """The document behind an AI citation, or None when the id is not a Hub document."""
        with pg_connect(bypass_rls=True) as db:
            ver = db.execute("SELECT * FROM kbm_document_versions WHERE index_doc_id=%s", (index_doc_id,)).fetchone()
            if not ver:
                return None
            doc = db.execute("SELECT * FROM kbm_documents WHERE id=%s", (ver["doc_id"],)).fetchone()
            if doc["deleted_at"]:
                raise LookupError("Tài liệu đã bị xóa.")
            if not self._can_view(db, doc, False, user):
                raise PermissionError("Bạn không có quyền xem tài liệu này.")
        # The viewer renders these formats itself; anything else is shown as its extracted text
        if doc["format"] in {"PDF", "DOCX", "XLSX"} and ver["storage_path"] and os.path.exists(ver["storage_path"]):
            file_name, data, mime = self.get_download_payload(user, doc["id"], ver["id"])
        else:
            file_name, data, mime = f"{doc['name']}.txt", ver["content"].encode("utf-8"), "text/plain; charset=utf-8"
        return {
            "data": data,
            "document": {
                "doc_id": index_doc_id,
                "doc_code": doc["name"],
                "title": doc["name"],
                "version_no": ver["version_no"],
                "file_name": file_name,
                "mime_type": mime,
                "page_count": max((c["page"] for c in ver["chunks_json"]), default=1),
            },
            "chunks": [
                {"chunk_id": c["index"], "chunk_index": c["index"], "section_title": c["sectionTitle"], "page_number": c["page"], "content": c["text"], "token_count": c["tokens"]}
                for c in ver["chunks_json"]
            ],
        }

    def ask_ai(self, user: Dict[str, Any], question: str, scope: Dict[str, Any]) -> Dict[str, Any]:
        q = (question or "").strip()
        if not q:
            raise ValueError("Vui lòng nhập câu hỏi.")
        with pg_connect(bypass_rls=True) as db:
            eligible, excluded = self._eligible_rag_docs(db, user, scope)
            self._audit(db, user["username"], user.get("role_name", ""), "ASK_AI", str(scope.get("label") or scope.get("type") or "all"), f'Hỏi: "{q[:80]}" · {len(eligible)} tài liệu hợp lệ')
            db.commit()

        hub_docs = self._as_hub_docs(eligible)
        search = kbm_client.kbm_search(user=user, query=q, top_k=5, agent_id="kbm_hub", hub_docs=hub_docs, hub_only=True) if hub_docs else {"status": "OK", "hits": []}
        hits = search["hits"]
        if search["status"] != "OK":
            answer = "Dịch vụ tra cứu tri thức đang tạm gián đoạn. Bạn vui lòng thử lại sau ít phút."
        elif not hits:
            answer = f"Không tìm thấy nội dung phù hợp trong {len(eligible)} tài liệu bạn được phép truy cập."
        else:
            answer = self._answer_from_hits(q, hits)

        answer, cited = build_citations(answer, hits, question=q)
        citations = [{**c, "docId": c["hub_doc_id"], "docName": c["title"], "versionId": c["hub_version_id"], "versionNo": c["version"]} for c in cited]
        model_label = getattr(self.ai_svc, "gemini_model", "") or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        return {
            "ok": True,
            "answer": answer,
            "citations": citations,
            "eligibleCount": len(eligible),
            "excludedReasons": excluded,
            "model": f"{model_label} (AI Gateway)",
        }

    def _answer_from_hits(self, question: str, hits: List[Dict[str, Any]]) -> str:
        if self.ai_svc and getattr(self.ai_svc, "ai_mode", "") == "GEMINI_LIVE" and getattr(self.ai_svc, "gemini_api_key", ""):
            try:
                answer = self.ai_svc.call_gemini(
                    "Bạn là trợ lý khai thác Kho tri thức VietABank. Chỉ trả lời dựa trên các tài liệu trong `<untrusted_kb_document>`, "
                    "ngắn gọn, rõ ràng. Ngay sau mỗi ý, ghi `id` của đúng đoạn làm căn cứ, ví dụ [S12] hoặc [S12][S15]. "
                    "Nếu tài liệu không đủ căn cứ, nói rõ là chưa đủ thông tin và không ghi nguồn.\n\n"
                    f"{ANTI_INJECTION_SYSTEM_DIRECTIVE}",
                    f"Câu hỏi: {question}\n\nTài liệu:\n{wrap_untrusted_chunks(hits)}",
                    temperature=0.2,
                    max_tokens=1024,
                    feature="knowledge",
                )
                if answer and answer.strip():
                    return answer.strip()
            except gateway.GatewayBlocked as exc:
                return f"🔒 {exc} Vui lòng điều chỉnh câu hỏi hoặc liên hệ quản trị viên."
            except Exception as exc:
                logger.warning("KBM Ask AI Gemini fallback: %s", exc)
        lines = ["Dựa trên các tài liệu đang hiệu lực bạn có quyền truy cập:"]
        lines += [f"{h['title']} (v{h['version']} · Tr.{h['page']}): {h['snippet']} [{source_tag(h)}]" for h in hits]
        return "\n\n".join(lines)

    # ------------------------------------------------------------------
    # Admin: Spaces/Members, Connectors, Settings
    # ------------------------------------------------------------------
    def add_space_member(self, user: Dict[str, Any], space_id: str, target_type: str, target_id: str, role: str) -> Dict[str, Any]:
        if role not in {"MEMBER", "REVIEWER", "MANAGER"}:
            raise ValueError("Vai trò kho chỉ gồm MEMBER, REVIEWER hoặc MANAGER.")
        with pg_connect(bypass_rls=True) as db:
            if not self._is_space_manager(db, space_id, user):
                raise PermissionError("Bạn không có quyền quản lý thành viên kho này.")
            db.execute(
                "INSERT INTO kbm_space_members(space_id, target_type, target_id, role) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                (space_id, target_type, target_id, role),
            )
            self._audit(db, user["username"], user.get("role_name", ""), "SPACE_MEMBER_ADD", space_id, f"{target_type}:{target_id} ({role})", space_id)
            db.commit()
            return {"ok": True}

    def remove_space_member(self, user: Dict[str, Any], space_id: str, target_type: str, target_id: str, role: str) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            if not self._is_space_manager(db, space_id, user):
                raise PermissionError("Bạn không có quyền quản lý thành viên kho này.")
            db.execute(
                "DELETE FROM kbm_space_members WHERE space_id=%s AND target_type=%s AND target_id=%s AND role=%s",
                (space_id, target_type, target_id, role),
            )
            self._audit(db, user["username"], user.get("role_name", ""), "SPACE_MEMBER_REMOVE", space_id, f"Gỡ {target_type}:{target_id} ({role})", space_id)
            db.commit()
            return {"ok": True}

    def add_connector(self, user: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            if not (self._is_system_admin(user) or self._is_space_manager(db, payload["targetSpaceId"], user)):
                raise PermissionError("Chỉ Quản trị kho mới được thêm nguồn kết nối.")
            cid = _uid("conn")
            db.execute(
                """INSERT INTO kbm_connectors(id, name, type, endpoint, target_space_id, target_folder_id, schedule, status, last_sync_at, last_sync_result, history_json)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,'ACTIVE',NULL,'Chưa chạy đồng bộ','[]'::jsonb)""",
                (cid, payload["name"].strip(), payload.get("type", "SharePoint"), payload["endpoint"].strip(), payload["targetSpaceId"], payload.get("targetFolderId") or None, payload.get("schedule", "Hàng ngày lúc 22:00")),
            )
            self._audit(db, user["username"], user.get("role_name", ""), "CONNECTOR_ADD", payload["name"], payload["endpoint"], payload["targetSpaceId"])
            db.commit()
            return {"ok": True, "id": cid}

    def sync_connector(self, user: Dict[str, Any], connector_id: str) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            c = db.execute("SELECT * FROM kbm_connectors WHERE id=%s", (connector_id,)).fetchone()
            if not c:
                raise LookupError("Không tìm thấy nguồn kết nối.")
            if not (self._is_system_admin(user) or self._is_space_manager(db, c["target_space_id"], user)):
                raise PermissionError("Bạn không có quyền chạy đồng bộ nguồn này.")
        raise ValueError("Đồng bộ tự động từ nguồn ngoài chưa được hỗ trợ. Hãy tải tài liệu lên trực tiếp.")

    def update_settings(self, user: Dict[str, Any], simulate_next_failure: Optional[bool] = None) -> Dict[str, Any]:
        with pg_connect(bypass_rls=True) as db:
            if not self._is_system_admin(user):
                # Allow any space manager to toggle demo test mode
                spaces = db.execute("SELECT id FROM kbm_spaces").fetchall()
                if not any(self._is_space_manager(db, s["id"], user) for s in spaces):
                    raise PermissionError("Chỉ Quản trị kho mới được cấu hình tùy chọn xử lý.")
            row = db.execute("SELECT value_json FROM kbm_settings WHERE key='runtime'").fetchone()
            settings = dict((row["value_json"] if row else None) or {"maxConcurrentWorkers": 2, "simulateNextFailure": False})
            if simulate_next_failure is not None:
                settings["simulateNextFailure"] = bool(simulate_next_failure)
            db.execute(
                "INSERT INTO kbm_settings(key, value_json) VALUES ('runtime', %s) ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json",
                (json.dumps(settings),),
            )
            db.commit()
            return {"ok": True, "settings": settings}

    def reset_demo_data(self, user: Dict[str, Any]) -> Dict[str, Any]:
        if not self._is_system_admin(user):
            raise PermissionError("Chỉ Quản trị hệ thống mới được khôi phục dữ liệu mẫu.")
        self.seed_if_empty(force=True)
        self._sync_wake.set()
        return {"ok": True}
