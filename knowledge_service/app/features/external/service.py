"""Index documents owned by the Knowledge Hub.

One Hub document *version* maps to one row in kb_documents, keyed by external_ref.
The Hub owns permissions: these documents are invisible to every normal KBM query and
are only searched when the Hub names them in the request (see search.service).
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional

from app.database.db import get_conn
from app.features.documents.embedder import embed_texts, vector_to_pg_literal
from app.features.documents.parser_chunker import chunk_pages
from app.features.documents.service import bump_kb_revision, detect_file_format, parse_optional_date
from app.settings import get_settings

CHUNK_COLUMNS = "chunk_index, section_title, page_number, content, token_count"


def _find_current(external_ref: str, checksum: str, model: str) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        doc = conn.execute(
            """SELECT d.doc_id, v.version_id, v.embedding_model
               FROM kb_documents d JOIN kb_document_versions v ON v.version_id = d.current_version_id
               WHERE d.external_ref = %s AND v.checksum_sha256 = %s AND v.embedding_model = %s""",
            [external_ref, checksum, model],
        ).fetchone()
        if not doc:
            return None
        chunks = conn.execute(
            f"SELECT {CHUNK_COLUMNS} FROM kb_chunks WHERE version_id = %s ORDER BY chunk_index",
            [doc["version_id"]],
        ).fetchall()
    return {"doc_id": doc["doc_id"], "embedding_model": doc["embedding_model"], "chunks": chunks}


def index_external_document(
    external_ref: str,
    *,
    title: str,
    file_name: str,
    pages: List[Dict[str, Any]],
    effective_from: Optional[str],
    created_by: str,
) -> Dict[str, Any]:
    """Chunk, embed and store a Hub version. Safe to repeat: unchanged input is not embedded again."""
    effective = parse_optional_date(effective_from)
    fingerprint = json.dumps([title, file_name, str(effective or ""), pages], ensure_ascii=False, sort_keys=True)
    checksum = hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()
    current = _find_current(external_ref, checksum, get_settings().kbm_embedding_model)
    if current:
        return current

    chunks = chunk_pages(pages)
    if not chunks:
        raise ValueError("Tài liệu không có nội dung văn bản để lập chỉ mục.")
    vectors, model_label = embed_texts([f"{c['section_title']}\n{c['content']}" for c in chunks])
    model = model_label.split(" (", 1)[0].strip()

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM kb_documents WHERE external_ref = %s", [external_ref])
            cur.execute(
                """INSERT INTO kb_documents (doc_code, title, source_type, knowledge_tier, status, external_ref, created_by)
                   VALUES (%s, %s, 'HUB', 'OFFICIAL', 'ACTIVE', %s, %s) RETURNING doc_id""",
                [external_ref, title, external_ref, created_by],
            )
            doc_id = cur.fetchone()["doc_id"]
            cur.execute(
                """INSERT INTO kb_document_versions (
                       doc_id, version_no, file_name, file_format, mime_type, minio_object_key, checksum_sha256,
                       page_count, chunk_count, embedding_model, embedding_dim, effective_from, status, created_by
                   ) VALUES (%s, 1, %s, %s, '', '', %s, %s, %s, %s, %s, %s, 'ACTIVE', %s) RETURNING version_id""",
                [
                    doc_id, file_name, detect_file_format(file_name, ""), checksum,
                    max(p["page"] for p in pages), len(chunks), model, len(vectors[0]), effective, created_by,
                ],
            )
            version_id = cur.fetchone()["version_id"]
            cur.execute("UPDATE kb_documents SET current_version_id = %s WHERE doc_id = %s", [version_id, doc_id])
            cur.executemany(
                f"""INSERT INTO kb_chunks (doc_id, version_id, {CHUNK_COLUMNS}, embedding_model, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::vector)""",
                [
                    [
                        doc_id, version_id, c["chunk_index"], c["section_title"], c["page_number"],
                        c["content"], c["token_count"], model, vector_to_pg_literal(vec),
                    ]
                    for c, vec in zip(chunks, vectors)
                ],
            )
            bump_kb_revision(cur)
    return {"doc_id": doc_id, "embedding_model": model, "chunks": chunks}


def delete_external_document(external_ref: str) -> bool:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM kb_documents WHERE external_ref = %s", [external_ref])
            deleted = cur.rowcount > 0
            if deleted:
                bump_kb_revision(cur)
    return deleted
