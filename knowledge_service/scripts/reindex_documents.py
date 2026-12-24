"""Controlled Verification & Re-indexing of KBM Documents (MinIO + pgvector Embedding Alignment).

Usage:
    cd web_app/knowledge_service
    .venv/bin/python scripts/reindex_documents.py --verify-only
    .venv/bin/python scripts/reindex_documents.py --only-mismatched-model --dry-run
    .venv/bin/python scripts/reindex_documents.py --only-mismatched-model
    .venv/bin/python scripts/reindex_documents.py --doc-id 27
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.database.db import close_pool, get_conn
from app.database.storage import get_storage
from app.features.documents.embedder import (
    EmbeddingProviderError,
    _local_hash_embedding,
    embed_texts,
    vector_to_pg_literal,
)
from app.features.documents.parser_chunker import chunk_pages, extract_pages
from app.features.documents.service import bump_kb_revision
from app.settings import get_settings

PART_SUFFIX_RE = re.compile(r"\s*\(Phần\s+\d+\)\s*$", re.IGNORECASE)


def _count_outline_headings(chunks: List[Dict[str, Any]]) -> int:
    seen: List[str] = []
    for c in chunks:
        base = PART_SUFFIX_RE.sub("", str(c.get("section_title") or "")).strip()
        if not seen or seen[-1] != base:
            seen.append(base)
    return len(seen)


def _detect_stored_vector_space(cur: Any, version_id: int) -> tuple[str, float]:
    """Mathematically verify whether ALL chunks of a version use Gemini embedding vs local-hybrid-hash."""
    cur.execute(
        """
        SELECT section_title, content, embedding::text AS emb_txt
        FROM kb_chunks
        WHERE version_id = %s
        ORDER BY chunk_index ASC
        """,
        [version_id],
    )
    rows = cur.fetchall()
    if not rows:
        return "MISSING", 0.0
    max_dot = -1.0
    for row in rows:
        if not row.get("emb_txt"):
            return "MISSING", 0.0
        stored = [float(x) for x in row["emb_txt"].strip("[]").split(",")]
        recomputed = _local_hash_embedding(f"{row['section_title']}\n{row['content']}", len(stored))
        dot = sum(a * b for a, b in zip(stored, recomputed))
        if dot > max_dot:
            max_dot = dot
        if dot > 0.99:
            return "LOCAL_HASH", dot
    return "GEMINI_EMBED", max_dot


def verify_and_optionally_stamp(*, stamp_verified: bool = False) -> Dict[str, Any]:
    """Read-only inspection of all current document versions (and optional metadata stamping for verified Gemini docs)."""
    settings = get_settings()
    target_model = settings.kbm_embedding_model
    storage = get_storage()
    mismatched_ids: List[int] = []
    verified_gemini_ids: List[int] = []
    minio_errors: List[int] = []

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT d.doc_id, d.doc_code, d.knowledge_tier, d.status,
                       v.version_id, v.file_name, v.chunk_count, v.minio_object_key,
                       COALESCE(v.embedding_model, '') AS ver_embed_model
                FROM kb_documents d
                JOIN kb_document_versions v ON v.version_id = d.current_version_id
                ORDER BY d.doc_id ASC
                """
            )
            docs = [dict(r) for r in cur.fetchall()]

            for d in docs:
                doc_id = int(d["doc_id"])
                vid = int(d["version_id"])
                space, dot = _detect_stored_vector_space(cur, vid)
                try:
                    raw, backend = storage.download_bytes(d["minio_object_key"])
                    file_ok = f"{backend}:{len(raw)}B"
                except Exception as exc:
                    file_ok = f"MISSING({exc})"
                    minio_errors.append(doc_id)

                if space != "GEMINI_EMBED":
                    mismatched_ids.append(doc_id)
                else:
                    verified_gemini_ids.append(doc_id)
                    if stamp_verified and d["ver_embed_model"] != target_model:
                        cur.execute(
                            "UPDATE kb_document_versions SET embedding_model = %s, embedding_dim = %s, embedding_status = 'READY' WHERE version_id = %s",
                            [target_model, settings.kbm_embedding_dim, vid],
                        )
                        cur.execute(
                            "UPDATE kb_chunks SET embedding_model = %s WHERE version_id = %s",
                            [target_model, vid],
                        )

                print(
                    f"  doc_id={doc_id:2d} | {d['doc_code']:16s} | tier={d['knowledge_tier']:8s} | "
                    f"chunks={d['chunk_count']:3d} | space={space:12s} (dot_hash={dot:+.4f}) | "
                    f"db_model={d['ver_embed_model'] or '-':20s} | file={file_ok}"
                )
            if stamp_verified and verified_gemini_ids:
                bump_kb_revision(cur)

    print(
        f"\n[VERIFY] Total={len(docs)} | GEMINI_EMBED={len(verified_gemini_ids)} | "
        f"MISMATCHED(LOCAL_HASH/MISSING)={len(mismatched_ids)} {mismatched_ids} | MINIO_ERR={minio_errors}"
    )
    return {
        "mismatched_ids": mismatched_ids,
        "verified_gemini_ids": verified_gemini_ids,
        "minio_errors": minio_errors,
    }


def reindex_documents(
    *,
    doc_ids: List[int] | None = None,
    only_mismatched_model: bool = False,
    dry_run: bool = False,
    include_inactive: bool = False,
    batch_size: int = 20,
    batch_sleep: float = 0.6,
) -> int:
    settings = get_settings()
    target_model = settings.kbm_embedding_model

    if only_mismatched_model:
        report = verify_and_optionally_stamp(stamp_verified=not dry_run)
        target_ids = report["mismatched_ids"]
        if doc_ids:
            target_ids = [i for i in target_ids if i in set(doc_ids)]
        if not target_ids:
            print("[OK] Không còn tài liệu nào lệch không gian vector.")
            return 0
        doc_ids = target_ids

    where = []
    params: List[Any] = []
    if not include_inactive:
        where.append("status = 'ACTIVE'")
    if doc_ids:
        where.append("doc_id = ANY(%s)")
        params.append(doc_ids)

    sql = """
        SELECT d.doc_id, d.doc_code, v.version_id, v.file_name, v.chunk_mode,
               v.page_count, v.chunk_count, v.minio_object_key
        FROM kb_documents d
        JOIN kb_document_versions v ON v.version_id = d.current_version_id
    """
    if where:
        sql += " WHERE " + " AND ".join(f"d.{w}" for w in where)
    sql += " ORDER BY d.doc_id ASC"

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            docs = [dict(r) for r in cur.fetchall()]

    if not docs:
        print("Không có tài liệu nào khớp điều kiện re-index.")
        return 0

    storage = get_storage()
    updated_count = 0
    failed_count = 0
    mode_tag = "DRY-RUN" if dry_run else "APPLY"
    print(f"[{mode_tag}] Bắt đầu re-embed {len(docs)} tài liệu bằng {target_model}...")

    for doc in docs:
        doc_id = int(doc["doc_id"])
        doc_code = doc["doc_code"]
        version_id = int(doc["version_id"])
        file_name = doc["file_name"]
        chunk_mode = doc.get("chunk_mode") or "HYBRID"

        try:
            # Prefer re-embedding EXISTING chunks directly to preserve chunk_ids & exact pages/sections
            # when chunks exist; otherwise re-parse from MinIO binary.
            with get_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT chunk_id, chunk_index, section_title, page_number, content, token_count,
                               COALESCE(embedding_model, '') AS embedding_model
                        FROM kb_chunks
                        WHERE version_id = %s
                        ORDER BY chunk_index ASC
                        """,
                        [version_id],
                    )
                    existing_chunks = [dict(r) for r in cur.fetchall()]

            if existing_chunks:
                chunks = existing_chunks
                ocr_used = False
                new_pages = int(doc["page_count"] or 1)
                reparse = False
            else:
                file_bytes, _ = storage.download_bytes(doc["minio_object_key"])
                pages, ocr_used = extract_pages(file_name, file_bytes)
                chunks = chunk_pages(pages, mode=chunk_mode)
                if not chunks:
                    print(f"  [SKIP] doc_id={doc_id:2d} {doc_code}: không trích xuất được nội dung.")
                    failed_count += 1
                    continue
                new_pages = max(int(p.get("page", 1)) for p in pages) if pages else 1
                reparse = True

            outline_cnt = _count_outline_headings(chunks)
            if dry_run:
                print(
                    f"  [DRY ] doc_id={doc_id:2d} {doc_code:18s} | "
                    f"chunks={len(chunks):3d} | mục lục={outline_cnt:3d} | mode={'reparse' if reparse else 'in-place'} | {file_name[:42]}"
                )
                updated_count += 1
                continue

            if reparse:
                chunk_texts = [f"{c['section_title']}\n{c['content']}" for c in chunks]
                vectors, embed_model_label = embed_texts(
                    chunk_texts,
                    task_type="RETRIEVAL_DOCUMENT",
                    batch_size=batch_size,
                    batch_sleep_sec=batch_sleep,
                )
                clean_model = embed_model_label.split(" (", 1)[0].strip()
                with get_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute("DELETE FROM kb_chunks WHERE version_id = %s", [version_id])
                        for c, vec in zip(chunks, vectors):
                            cur.execute(
                                """
                                INSERT INTO kb_chunks
                                    (doc_id, version_id, chunk_index, section_title, page_number, content, token_count, embedding_model, embedding)
                                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::vector)
                                """,
                                [
                                    doc_id,
                                    version_id,
                                    c["chunk_index"],
                                    c["section_title"],
                                    c["page_number"],
                                    c["content"],
                                    c["token_count"],
                                    clean_model,
                                    vector_to_pg_literal(vec),
                                ],
                            )
            else:
                # Per-batch checkpointing: commit each batch immediately so large documents resume cleanly on 429
                pending_chunks = (
                    [c for c in chunks if c.get("embedding_model") != target_model]
                    if only_mismatched_model
                    else chunks
                )
                embed_model_label = f"{target_model} ({settings.kbm_embedding_dim}-d)"
                clean_model = target_model
                eff_batch = max(1, min(35, int(batch_size)))
                for start in range(0, len(pending_chunks), eff_batch):
                    sub = pending_chunks[start : start + eff_batch]
                    sub_texts = [f"{c['section_title']}\n{c['content']}" for c in sub]
                    sub_vecs, embed_model_label = embed_texts(
                        sub_texts,
                        task_type="RETRIEVAL_DOCUMENT",
                        batch_size=eff_batch,
                        batch_sleep_sec=0.0,
                    )
                    clean_model = embed_model_label.split(" (", 1)[0].strip()
                    with get_conn() as conn:
                        with conn.cursor() as cur:
                            for c, vec in zip(sub, sub_vecs):
                                cur.execute(
                                    """
                                    UPDATE kb_chunks
                                    SET embedding = %s::vector, embedding_model = %s
                                    WHERE chunk_id = %s
                                    """,
                                    [vector_to_pg_literal(vec), clean_model, int(c["chunk_id"])],
                                )
                    print(
                        f"    [CKPT] doc_id={doc_id:2d} {doc_code}: "
                        f"{min(start + len(sub), len(pending_chunks))}/{len(pending_chunks)} chunks committed",
                        flush=True,
                    )
                    if start + eff_batch < len(pending_chunks) and batch_sleep > 0:
                        import time as _time
                        _time.sleep(batch_sleep)

            with get_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE kb_document_versions
                        SET page_count = %s, chunk_count = %s,
                            embedding_model = %s, embedding_dim = %s, embedding_status = 'READY'
                        WHERE version_id = %s
                        """,
                        [new_pages, len(chunks), clean_model, settings.kbm_embedding_dim, version_id],
                    )
                    cur.execute("UPDATE kb_documents SET updated_at = NOW() WHERE doc_id = %s", [doc_id])
                    cur.execute(
                        """
                        INSERT INTO kb_ingestion_jobs (doc_id, version_id, job_type, status, progress, finished_at)
                        VALUES (%s, %s, 'REINDEX', 'DONE', 100, NOW())
                        """,
                        [doc_id, version_id],
                    )
                    cur.execute(
                        """
                        INSERT INTO kb_audit_feedback (consumer_app_id, username, action_type, doc_id, detail_json)
                        VALUES ('vietabank_c360', 'system_reindex', 'REINDEX', %s, %s::jsonb)
                        """,
                        [
                            doc_id,
                            json.dumps(
                                {"chunks": len(chunks), "embed_model": embed_model_label, "ocr_used": ocr_used},
                                ensure_ascii=False,
                            ),
                        ],
                    )
                    bump_kb_revision(cur)

            print(
                f"  [ OK ] doc_id={doc_id:2d} {doc_code:18s} | "
                f"chunks={len(chunks):3d} | {embed_model_label}"
                + (" (OCR)" if ocr_used else "")
            )
            updated_count += 1
        except (EmbeddingProviderError, Exception) as exc:
            print(f"  [ERR ] doc_id={doc_id:2d} {doc_code}: {exc}")
            try:
                with get_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            """
                            INSERT INTO kb_ingestion_jobs (doc_id, version_id, job_type, status, progress, error_message, finished_at)
                            VALUES (%s, %s, 'REINDEX', 'FAILED', 0, %s, NOW())
                            """,
                            [doc_id, version_id, str(exc)[:500]],
                        )
            except Exception:
                pass
            failed_count += 1

    print(f"[{mode_tag}] Hoàn tất: {updated_count} thành công, {failed_count} lỗi.")
    return 0 if failed_count == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify & re-index KBM documents with strict embedding model alignment.")
    parser.add_argument("--verify-only", action="store_true", help="Chỉ đọc kiểm tra không gian vector & MinIO, không ghi DB.")
    parser.add_argument("--only-mismatched-model", action="store_true", help="Chỉ re-embed các tài liệu lệch vector (LOCAL_HASH) & gắn nhãn model đúng cho các doc đã dùng Gemini.")
    parser.add_argument("--dry-run", action="store_true", help="Xem trước danh sách xử lý, không ghi DB.")
    parser.add_argument("--doc-id", type=int, action="append", dest="doc_ids", help="Chỉ định doc_id cụ thể.")
    parser.add_argument("--include-inactive", action="store_true", help="Bao gồm cả tài liệu không ở trạng thái ACTIVE.")
    parser.add_argument("--batch-size", type=int, default=20, help="Số chunk mỗi batch gọi Gemini Embedding.")
    parser.add_argument("--batch-sleep", type=float, default=0.6, help="Thời gian nghỉ (giây) giữa các batch.")
    args = parser.parse_args()

    try:
        if args.verify_only:
            verify_and_optionally_stamp(stamp_verified=False)
            return 0
        return reindex_documents(
            doc_ids=args.doc_ids,
            only_mismatched_model=args.only_mismatched_model,
            dry_run=args.dry_run,
            include_inactive=args.include_inactive,
            batch_size=args.batch_size,
            batch_sleep=args.batch_sleep,
        )
    finally:
        close_pool()


if __name__ == "__main__":
    raise SystemExit(main())
