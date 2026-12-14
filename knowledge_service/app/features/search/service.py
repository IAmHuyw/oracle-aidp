"""KBM V2 5-Step Hybrid RAG Search & Feedback Service with Multi-Dimensional Filters & DENY > ALLOW ACL."""

from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException

from app.database.db import get_conn
from app.database.security import build_acl_sql_clause, compute_effective_acl
from app.features.documents.embedder import embed_texts, vector_to_pg_literal
from app.features.documents.service import parse_optional_date

STOPWORDS = {
    "là", "và", "của", "cho", "về", "các", "những", "trong", "khi", "có", "không",
    "được", "như", "thế", "nào", "tôi", "biết", "nội", "dung", "hãy", "xem",
    "hỏi", "với", "từ", "theo", "tại", "hay", "hoặc", "gì", "ra", "sao", "vào",
    "bị", "đang", "một", "cái", "này", "kia", "đó", "thì", "mà", "nên", "cần",
}
ARTICLE_NUM_RE = re.compile(r"điều\s+(\d+)", re.IGNORECASE)


def expand_queries(query: str) -> List[str]:
    q = " ".join((query or "").strip().split())
    if not q:
        return []
    sub_queries = [q]
    words = re.findall(
        r"[a-zA-Z0-9àáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđ]+",
        q.lower(),
    )
    keywords = [w for w in words if len(w) >= 2 and w not in STOPWORDS]
    kw_str = " ".join(keywords[:10]).strip()
    if kw_str and kw_str.lower() != q.lower():
        sub_queries.append(kw_str)

    m_art = ARTICLE_NUM_RE.search(q)
    if m_art:
        art_q = f"Điều {m_art.group(1)}"
        if art_q not in sub_queries:
            sub_queries.append(art_q)
    elif len(keywords) >= 5:
        half = " ".join(keywords[len(keywords) // 2 :])
        if half and half not in sub_queries:
            sub_queries.append(half)

    return sub_queries[:3]


def _build_metadata_filter_sql(filters: Optional[Dict[str, Any]]) -> Tuple[str, List[Any]]:
    if not filters:
        return "TRUE", []
    clauses: List[str] = ["TRUE"]
    params: List[Any] = []

    doms = [c.strip().upper() for c in (filters.get("domain_codes") or []) if c and c.strip()]
    if doms:
        clauses.append(
            "EXISTS (SELECT 1 FROM kb_document_domains dd JOIN kb_business_domains bd ON bd.id = dd.domain_id WHERE dd.doc_id = d.doc_id AND bd.code = ANY(%s))"
        )
        params.append(doms)

    tops = [c.strip().upper() for c in (filters.get("topic_codes") or []) if c and c.strip()]
    if tops:
        clauses.append(
            "EXISTS (SELECT 1 FROM kb_document_topics dt_f JOIN kb_business_topics bt ON bt.id = dt_f.topic_id WHERE dt_f.doc_id = d.doc_id AND bt.code = ANY(%s))"
        )
        params.append(tops)

    kts = [c.strip().upper() for c in (filters.get("knowledge_type_codes") or []) if c and c.strip()]
    if kts:
        clauses.append("kt.code = ANY(%s)")
        params.append(kts)

    dts = [c.strip().upper() for c in (filters.get("document_type_codes") or []) if c and c.strip()]
    if dts:
        clauses.append("dt.code = ANY(%s)")
        params.append(dts)

    units = [c.strip().upper() for c in (filters.get("org_unit_codes") or []) if c and c.strip()]
    if units:
        clauses.append(
            "EXISTS (SELECT 1 FROM kb_document_units du JOIN kb_organization_units ou ON ou.id = du.unit_id WHERE du.doc_id = d.doc_id AND ou.code = ANY(%s))"
        )
        params.append(units)

    scopes = [c.strip().upper() for c in (filters.get("applicability_codes") or []) if c and c.strip()]
    if scopes:
        clauses.append(
            "EXISTS (SELECT 1 FROM kb_document_applicability da JOIN kb_applicability_scopes s ON s.id = da.scope_id WHERE da.doc_id = d.doc_id AND s.code = ANY(%s))"
        )
        params.append(scopes)

    eff_at_raw = (filters.get("effective_at") or "").strip()
    if eff_at_raw:
        eff_dt = parse_optional_date(eff_at_raw)
        clauses.append("(v.effective_from IS NULL OR v.effective_from <= %s) AND (v.effective_to IS NULL OR v.effective_to >= %s)")
        params.extend([eff_dt, eff_dt])

    return " AND ".join(clauses), params


def search_knowledge(
    *,
    query: str,
    username: str,
    role: str,
    user_departments: List[str],
    can_read_confidential: bool,
    consumer_app: Optional[Dict[str, Any]] = None,
    agent_id: str = "",
    agent_departments: Optional[List[str]] = None,
    agent_domains: Optional[List[str]] = None,
    agent_scopes: Optional[List[str]] = None,
    filters: Optional[Dict[str, Any]] = None,
    top_k: int = 5,
    expand_neighbors: bool = True,
) -> Dict[str, Any]:
    t_start = time.perf_counter()
    trace: List[Dict[str, Any]] = []

    acl = compute_effective_acl(
        role,
        user_departments,
        can_read_confidential,
        agent_departments,
        agent_domains,
        agent_scopes,
        consumer_app=consumer_app,
    )
    acl_sql, acl_params = build_acl_sql_clause(acl, username=username)
    flt_sql, flt_params = _build_metadata_filter_sql(filters)

    t1 = time.perf_counter()
    sub_queries = expand_queries(query)
    if not sub_queries:
        return {"query": query, "matched_count": 0, "citations": [], "rag_trace": [], "acl": acl, "latency_ms": 1, "embed_model": ""}
    trace.append({
        "step": "Tách câu hỏi (Multi-Query)",
        "detail": f"{len(sub_queries)} truy vấn: {' | '.join(sub_queries)}",
        "duration_ms": max(1, int((time.perf_counter() - t1) * 1000)),
    })

    t2 = time.perf_counter()
    q_vecs, embed_model = embed_texts(sub_queries, task_type="RETRIEVAL_QUERY")
    trace.append({
        "step": "Mã hóa truy vấn (Embedding)",
        "detail": f"{len(q_vecs)} vector · {embed_model}",
        "duration_ms": max(1, int((time.perf_counter() - t2) * 1000)),
    })

    rrf_k = 40.0
    scores: Dict[int, float] = {}
    rows_by_id: Dict[int, Dict[str, Any]] = {}

    base_joins = """
        FROM kb_chunks c
        JOIN kb_document_versions v ON v.version_id = c.version_id
        JOIN kb_documents d ON d.doc_id = v.doc_id AND d.current_version_id = v.version_id
        LEFT JOIN kb_document_types dt ON dt.id = d.document_type_id
        LEFT JOIN kb_knowledge_types kt ON kt.id = d.primary_knowledge_type_id
        LEFT JOIN kb_security_classifications sc ON sc.id = d.security_classification_id
    """

    base_cols = """
        c.chunk_id, c.doc_id, c.version_id, c.chunk_index, c.section_title,
        c.page_number, c.content, c.token_count,
        d.doc_code, d.title AS doc_title,
        v.version_no, v.file_name, v.effective_from,
        COALESCE(dt.name, '') AS document_type,
        COALESCE(kt.name, '') AS knowledge_type,
        COALESCE(sc.code, 'PUBLIC') AS security_code
    """

    with get_conn() as conn:
        with conn.cursor() as cur:
            for idx, (sq, vec) in enumerate(zip(sub_queries, q_vecs), start=1):
                tv = time.perf_counter()
                vec_lit = vector_to_pg_literal(vec)
                cur.execute(
                    f"""
                    SELECT {base_cols}, 1 - (c.embedding <=> %s::vector) AS vec_sim
                    {base_joins}
                    WHERE d.status = 'ACTIVE'
                      AND v.status = 'ACTIVE'
                      AND ({acl_sql})
                      AND ({flt_sql})
                      AND c.embedding IS NOT NULL
                    ORDER BY c.embedding <=> %s::vector ASC
                    LIMIT 25
                    """,
                    [vec_lit, *acl_params, *flt_params, vec_lit],
                )
                vrows = cur.fetchall()
                for rank, r in enumerate(vrows, start=1):
                    cid = r["chunk_id"]
                    rows_by_id[cid] = dict(r)
                    sim_bonus = max(0.0, float(r.get("vec_sim") or 0.0)) * 0.35
                    scores[cid] = scores.get(cid, 0.0) + (1.0 / (rrf_k + rank)) + sim_bonus
                trace.append({
                    "step": f"Tìm ngữ nghĩa {idx}/{len(sub_queries)}",
                    "detail": f"{len(vrows)} đoạn ứng viên · \"{sq[:60]}\"",
                    "duration_ms": max(1, int((time.perf_counter() - tv) * 1000)),
                })

            tl = time.perf_counter()
            kw_tokens = [
                w
                for w in re.findall(
                    r"[a-zA-Z0-9àáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđ]+",
                    query.lower(),
                )
                if len(w) >= 2 and w not in STOPWORDS
            ][:8]
            ts_or = " | ".join(kw_tokens) if kw_tokens else query
            cur.execute(
                f"""
                SELECT {base_cols}, ts_rank_cd(c.tsv, to_tsquery('simple', %s)) AS lex_rank
                {base_joins}
                WHERE d.status = 'ACTIVE'
                  AND v.status = 'ACTIVE'
                  AND ({acl_sql})
                  AND ({flt_sql})
                  AND (
                      c.tsv @@ to_tsquery('simple', %s)
                      OR c.section_title ILIKE %s
                      OR d.doc_code ILIKE %s
                  )
                ORDER BY lex_rank DESC
                LIMIT 25
                """,
                [ts_or, *acl_params, *flt_params, ts_or, f"%{query[:40]}%", f"%{query[:40]}%"],
            )
            lrows = cur.fetchall()
            for rank, r in enumerate(lrows, start=1):
                cid = r["chunk_id"]
                if cid not in rows_by_id:
                    rows_by_id[cid] = dict(r)
                scores[cid] = scores.get(cid, 0.0) + (1.25 / (rrf_k + rank))
            trace.append({
                "step": "Tìm từ khóa (Lexical / BM25)",
                "detail": f"{len(lrows)} đoạn khớp từ khóa",
                "duration_ms": max(1, int((time.perf_counter() - tl) * 1000)),
            })

            tr = time.perf_counter()
            m_art = ARTICLE_NUM_RE.search(query)
            target_art = f"điều {m_art.group(1)}" if m_art else None
            for cid, r in rows_by_id.items():
                sec_low = (r.get("section_title") or "").lower()
                txt_low = (r.get("content") or "").lower()
                if target_art and target_art in sec_low:
                    scores[cid] += 0.45
                if kw_tokens:
                    hits_kw = sum(1 for w in kw_tokens if w in txt_low or w in sec_low)
                    scores[cid] += (hits_kw / len(kw_tokens)) * 0.28

            ranked_ids = sorted(scores.keys(), key=lambda cid: scores[cid], reverse=True)[:top_k]
            top_rows = [rows_by_id[cid] for cid in ranked_ids]
            trace.append({
                "step": "Hợp nhất & Chấm điểm lại (Rerank)",
                "detail": f"Hợp nhất {len(rows_by_id)} ứng viên → chọn Top {len(top_rows)} đoạn tốt nhất",
                "duration_ms": max(1, int((time.perf_counter() - tr) * 1000)),
            })

            # Enrich domains & owner_unit for top_rows
            doc_domains_map: Dict[int, List[str]] = {}
            doc_owner_map: Dict[int, str] = {}
            if top_rows:
                top_doc_ids = list({int(r["doc_id"]) for r in top_rows})
                cur.execute(
                    """
                    SELECT dd.doc_id, bd.code
                    FROM kb_document_domains dd
                    JOIN kb_business_domains bd ON bd.id = dd.domain_id
                    WHERE dd.doc_id = ANY(%s)
                    """,
                    [top_doc_ids],
                )
                for dr in cur.fetchall():
                    doc_domains_map.setdefault(int(dr["doc_id"]), []).append(dr["code"])

                cur.execute(
                    """
                    SELECT du.doc_id, ou.code, du.relationship_type
                    FROM kb_document_units du
                    JOIN kb_organization_units ou ON ou.id = du.unit_id
                    WHERE du.doc_id = ANY(%s)
                    ORDER BY CASE WHEN du.relationship_type = 'OWNER_UNIT' THEN 0 ELSE 1 END
                    """,
                    [top_doc_ids],
                )
                for ur in cur.fetchall():
                    doc_owner_map.setdefault(int(ur["doc_id"]), ur["code"])

            tn = time.perf_counter()
            expanded_count = 0
            if expand_neighbors and top_rows:
                for r in top_rows:
                    cur.execute(
                        """
                        SELECT chunk_index, section_title, content
                        FROM kb_chunks
                        WHERE version_id = %s AND chunk_index IN (%s, %s)
                        ORDER BY chunk_index ASC
                        """,
                        [r["version_id"], r["chunk_index"] - 1, r["chunk_index"] + 1],
                    )
                    neigh = cur.fetchall()
                    if neigh:
                        neighbor_ctx = "\n".join(n["content"][:320] for n in neigh)
                        r["expanded_content"] = f"{r['content']}\n\n[Ngữ cảnh đoạn liền kề]\n{neighbor_ctx}"
                        expanded_count += len(neigh)
                    else:
                        r["expanded_content"] = r["content"]
                trace.append({
                    "step": "Mở rộng đoạn kế bên (Neighbor ±1)",
                    "detail": f"Bổ sung ngữ cảnh từ {expanded_count} đoạn liền kề",
                    "duration_ms": max(1, int((time.perf_counter() - tn) * 1000)),
                })

            total_ms = max(1, int((time.perf_counter() - t_start) * 1000))
            cur.execute(
                """
                INSERT INTO kb_audit_feedback
                    (consumer_app_id, username, agent_id, action_type, query_text, returned_chunk_ids, detail_json, latency_ms)
                VALUES (%s, %s, %s, 'SEARCH', %s, %s, %s::jsonb, %s)
                """,
                [
                    (consumer_app or {}).get("app_id", "vietabank_c360"),
                    username,
                    agent_id,
                    query,
                    ranked_ids,
                    json.dumps(
                        {"acl": acl, "filters": filters or {}, "candidates": len(rows_by_id), "returned": len(top_rows)},
                        ensure_ascii=False,
                    ),
                    total_ms,
                ],
            )

    max_score = max((scores[cid] for cid in ranked_ids), default=1.0) or 1.0
    citations: List[Dict[str, Any]] = []
    for r in top_rows:
        cid = r["chunk_id"]
        did = int(r["doc_id"])
        norm_score = round(min(0.99, max(0.35, scores[cid] / max_score)), 2)
        short_sec = (r["section_title"] or f"Đoạn {r['chunk_index'] + 1}").strip()
        if len(short_sec) > 48:
            short_sec = short_sec[:45].rstrip() + "..."
        chip = f"{r['doc_code']} (v{r['version_no']}) — {short_sec} · tr.{r['page_number']}"
        citations.append({
            "chunk_id": cid,
            "doc_id": did,
            "version_id": r["version_id"],
            "version_no": int(r["version_no"] or 1),
            "doc_code": r["doc_code"],
            "doc_title": r["doc_title"],
            "title": r["section_title"] or r["doc_title"],
            "page": r["page_number"],
            "document_type": r["document_type"],
            "knowledge_type": r["knowledge_type"],
            "domains": doc_domains_map.get(did, []),
            "owner_unit": doc_owner_map.get(did, "TOAN_HANG"),
            "security_code": r["security_code"],
            "effective_from": r.get("effective_from"),
            "score": norm_score,
            "chip": chip,
            "snippet": r["content"][:280].replace("\n", " "),
            "full_content": r.get("expanded_content") or r["content"],
            "file_url": f"/api/kb/documents/{did}/file#page={r['page_number']}",
        })

    return {
        "query": query,
        "matched_count": len(citations),
        "citations": citations,
        "rag_trace": trace,
        "acl": acl,
        "latency_ms": max(1, int((time.perf_counter() - t_start) * 1000)),
        "embed_model": embed_model,
    }


def submit_feedback(
    ctx: Dict[str, Any],
    *,
    query_text: str,
    chunk_ids: List[int],
    rating: str,
    comment: str,
    agent_id: str,
) -> Dict[str, Any]:
    rating_up = rating.strip().upper()
    if rating_up not in ("UP", "DOWN"):
        raise HTTPException(status_code=400, detail="rating phải là UP hoặc DOWN")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO kb_audit_feedback
                    (consumer_app_id, username, agent_id, action_type, query_text, returned_chunk_ids, rating, comment)
                VALUES (%s, %s, %s, 'FEEDBACK', %s, %s, %s, %s)
                RETURNING id, created_at
                """,
                [ctx.get("consumer_app_id", "vietabank_c360"), ctx["username"], agent_id, query_text, chunk_ids, rating_up, comment],
            )
            return dict(cur.fetchone())
