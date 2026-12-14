"""Re-index existing KBM documents from original MinIO binaries without re-uploading.

Usage:
    cd web_app/knowledge_service
    .venv/bin/python scripts/reindex_documents.py --dry-run
    .venv/bin/python scripts/reindex_documents.py --doc-id 29
    .venv/bin/python scripts/reindex_documents.py
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

# Ensure `app` package is importable when invoked as `python scripts/reindex_documents.py`
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.database.db import close_pool, get_conn
from app.database.storage import get_storage
from app.features.documents.embedder import embed_texts, vector_to_pg_literal
from app.features.documents.parser_chunker import chunk_pages, extract_pages

PART_SUFFIX_RE = re.compile(r"\s*\(Phần\s+\d+\)\s*$", re.IGNORECASE)


def _count_outline_headings(chunks: List[Dict[str, Any]]) -> int:
    seen: List[str] = []
    for c in chunks:
        base = PART_SUFFIX_RE.sub("", str(c.get("section_title") or "")).strip()
        if not seen or seen[-1] != base:
            seen.append(base)
    return len(seen)


def reindex_documents(*, doc_ids: List[int] | None = None, dry_run: bool = False, include_inactive: bool = False) -> int:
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
    print(f"[{mode_tag}] Bắt đầu xử lý {len(docs)} tài liệu...")

    for doc in docs:
        doc_id = int(doc["doc_id"])
        doc_code = doc["doc_code"]
        file_name = doc["file_name"]
        chunk_mode = doc.get("chunk_mode") or "HYBRID"

        try:
            file_bytes, _ = storage.download_bytes(doc["minio_object_key"])
            pages, ocr_used = extract_pages(file_name, file_bytes)
            chunks = chunk_pages(pages, mode=chunk_mode)
            if not chunks:
                print(f"  [SKIP] doc_id={doc_id:2d} {doc_code}: không trích xuất được nội dung.")
                failed_count += 1
                continue

            new_pages = max(int(p.get("page", 1)) for p in pages) if pages else 1
            outline_cnt = _count_outline_headings(chunks)

            if dry_run:
                print(
                    f"  [DRY ] doc_id={doc_id:2d} {doc_code:18s} | "
                    f"pages {doc['page_count']:3d} -> {new_pages:3d} | "
                    f"chunks {doc['chunk_count']:3d} -> {len(chunks):3d} | "
                    f"mục lục: {outline_cnt:3d} | {file_name[:42]}"
                )
                updated_count += 1
                continue

            chunk_texts = [f"{c['section_title']}\n{c['content']}" for c in chunks]
            vectors, embed_model = embed_texts(chunk_texts, task_type="RETRIEVAL_DOCUMENT")

            version_id = int(doc["version_id"])
            with get_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM kb_chunks WHERE version_id = %s", [version_id])
                    for c, vec in zip(chunks, vectors):
                        cur.execute(
                            """
                            INSERT INTO kb_chunks
                                (doc_id, version_id, chunk_index, section_title, page_number, content, token_count, embedding)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s::vector)
                            """,
                            [
                                doc_id,
                                version_id,
                                c["chunk_index"],
                                c["section_title"],
                                c["page_number"],
                                c["content"],
                                c["token_count"],
                                vector_to_pg_literal(vec),
                            ],
                        )
                    cur.execute(
                        """
                        UPDATE kb_document_versions
                        SET page_count = %s, chunk_count = %s
                        WHERE version_id = %s
                        """,
                        [new_pages, len(chunks), version_id],
                    )
                    cur.execute("UPDATE kb_documents SET updated_at = NOW() WHERE doc_id = %s", [doc_id])

            print(
                f"  [ OK ] doc_id={doc_id:2d} {doc_code:18s} | "
                f"pages {doc['page_count']:3d} -> {new_pages:3d} | "
                f"chunks {doc['chunk_count']:3d} -> {len(chunks):3d} | "
                f"mục lục: {outline_cnt:3d} | {embed_model}"
                + (" (OCR)" if ocr_used else "")
            )
            updated_count += 1
        except Exception as exc:
            print(f"  [ERR ] doc_id={doc_id:2d} {doc_code}: {exc}")
            failed_count += 1

    print(f"[{mode_tag}] Hoàn tất: {updated_count} thành công, {failed_count} lỗi.")
    return 0 if failed_count == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Re-index KBM documents from original MinIO binaries.")
    parser.add_argument("--dry-run", action="store_true", help="Xem trước kết quả bóc mục lục & chunk, không ghi DB.")
    parser.add_argument("--doc-id", type=int, action="append", dest="doc_ids", help="Chỉ re-index doc_id chỉ định (có thể truyền nhiều lần).")
    parser.add_argument("--include-inactive", action="store_true", help="Bao gồm cả tài liệu không ở trạng thái ACTIVE.")
    args = parser.parse_args()

    try:
        return reindex_documents(
            doc_ids=args.doc_ids,
            dry_run=args.dry_run,
            include_inactive=args.include_inactive,
        )
    finally:
        close_pool()


if __name__ == "__main__":
    raise SystemExit(main())
