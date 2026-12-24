"""KBM V3 Balanced Hybrid RAG Search with Strict Pre-Filters, Embedding Alignment, Reranker & Abstention Gate."""

from __future__ import annotations

import json
import logging
import re
import time
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException

from app.database.db import get_conn
from app.database.security import build_acl_sql_clause, compute_effective_acl
from app.features.documents.embedder import EmbeddingProviderError, embed_texts, vector_to_pg_literal
from app.features.documents.service import parse_optional_date
from app.features.search.reranker import rerank_candidates
from app.settings import get_settings

logger = logging.getLogger(__name__)

STOPWORDS = {
    "là", "và", "của", "cho", "về", "các", "những", "trong", "khi", "có", "không",
    "được", "như", "thế", "nào", "tôi", "biết", "nội", "dung", "hãy", "xem",
    "hỏi", "với", "từ", "theo", "tại", "hay", "hoặc", "gì", "ra", "sao", "vào",
    "bị", "đang", "một", "cái", "này", "kia", "đó", "thì", "mà", "nên", "cần",
}
ARTICLE_NUM_RE = re.compile(r"điều\s+(\d+)", re.IGNORECASE)
DOC_CODE_QUERY_RE = re.compile(r"\b([A-Z]{2,8}-\d{1,5}/\d{4}|\d{1,5}/\d{4}/[A-ZĐÂĂÊÔƠƯ0-9\-]{2,15})\b", re.IGNORECASE)
TOKEN_RE = re.compile(
    r"[a-zA-Z0-9àáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđ]+",
    re.IGNORECASE,
)


def expand_queries(query: str) -> List[str]:
    q = " ".join((query or "").strip().split())
    if not q:
        return []
    sub_queries = [q]
    words = TOKEN_RE.findall(q.lower())
    keywords = [w for w in words if len(w) >= 2 and w not in STOPWORDS]
    kw_str = " ".join(keywords[:10]).strip()
    if kw_str and kw_str.lower() != q.lower() and len(keywords) >= 2:
        sub_queries.append(kw_str)
    return sub_queries[:2]


def _build_metadata_filter_sql(filters: Optional[Dict[str, Any]]) -> Tuple[str, List[Any], bool, date]:
    flt = filters or {}
    clauses: List[str] = ["TRUE"]
    params: List[Any] = []

    if flt.get("doc_id") is not None:
        clauses.append("d.doc_id = %s")
        params.append(flt["doc_id"])
    doms = [c.strip().upper() for c in (flt.get("domain_codes") or []) if c and c.strip()]
    if doms:
        clauses.append(
            "EXISTS (SELECT 1 FROM kb_document_domains dd JOIN kb_business_domains bd ON bd.id = dd.domain_id WHERE dd.doc_id = d.doc_id AND bd.code = ANY(%s))"
        )
        params.append(doms)

    tops = [c.strip().upper() for c in (flt.get("topic_codes") or []) if c and c.strip()]
    if tops:
        clauses.append(
            "EXISTS (SELECT 1 FROM kb_document_topics dt_f JOIN kb_business_topics bt ON bt.id = dt_f.topic_id WHERE dt_f.doc_id = d.doc_id AND bt.code = ANY(%s))"
        )
        params.append(tops)

    kts = [c.strip().upper() for c in (flt.get("knowledge_type_codes") or []) if c and c.strip()]
    if kts:
        clauses.append("kt.code = ANY(%s)")
        params.append(kts)

    dts = [c.strip().upper() for c in (flt.get("document_type_codes") or []) if c and c.strip()]
    if dts:
        clauses.append("dt.code = ANY(%s)")
        params.append(dts)

    units = [c.strip().upper() for c in (flt.get("org_unit_codes") or []) if c and c.strip()]
    if units:
        clauses.append(
            "EXISTS (SELECT 1 FROM kb_document_units du JOIN kb_organization_units ou ON ou.id = du.unit_id WHERE du.doc_id = d.doc_id AND ou.code = ANY(%s))"
        )
        params.append(units)

    scopes = [c.strip().upper() for c in (flt.get("applicability_codes") or []) if c and c.strip()]
    if scopes:
        clauses.append(
            "EXISTS (SELECT 1 FROM kb_document_applicability da JOIN kb_applicability_scopes s ON s.id = da.scope_id WHERE da.doc_id = d.doc_id AND s.code = ANY(%s))"
        )
        params.append(scopes)

    # Optional source_org filter — empty by default so all VietABank official/test docs are searchable
    source_orgs = [c.strip().upper() for c in (flt.get("source_orgs") or []) if c and c.strip()]
    if source_orgs:
        clauses.append("COALESCE(d.source_org, 'VIETABANK') = ANY(%s)")
        params.append(source_orgs)

    # Knowledge tier isolation: default OFFICIAL only (excludes DEMO/SEED & TEST unless explicitly requested)
    tiers = [c.strip().upper() for c in (flt.get("knowledge_tiers") or []) if c and c.strip()]
    if not tiers:
        tiers = ["OFFICIAL"]
    clauses.append("COALESCE(d.knowledge_tier, 'OFFICIAL') = ANY(%s)")
    params.append(tiers)

    include_historical = bool(flt.get("include_historical", False))
    eff_at_raw = (flt.get("effective_at") or "").strip()
    eff_dt = parse_optional_date(eff_at_raw) if eff_at_raw else date.today()

    if include_historical:
        clauses.append("d.status IN ('ACTIVE', 'EXPIRED', 'SUPERSEDED')")
        clauses.append("v.status IN ('ACTIVE', 'EXPIRED', 'SUPERSEDED')")
        if eff_at_raw:
            clauses.append("(v.effective_from IS NULL OR v.effective_from <= %s) AND (v.effective_to IS NULL OR v.effective_to >= %s)")
            params.extend([eff_dt, eff_dt])
    else:
        clauses.append("d.status = 'ACTIVE'")
        clauses.append("v.status = 'ACTIVE'")
        clauses.append("(v.effective_from IS NULL OR v.effective_from <= %s) AND (v.effective_to IS NULL OR v.effective_to >= %s)")
        params.extend([eff_dt, eff_dt])

    return " AND ".join(clauses), params, include_historical, eff_dt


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
    trace_id: str = "",
    reranker_mode: Optional[str] = None,
    external_refs: Optional[List[str]] = None,
    external_only: bool = False,
) -> Dict[str, Any]:
    t_start = time.perf_counter()
    settings = get_settings()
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
    acl_sql, acl_params = build_acl_sql_clause(acl, username=username, required_action="RETRIEVE")
    flt_sql, flt_params, include_historical, eff_dt = _build_metadata_filter_sql(filters)

    # Hub documents: the caller's list replaces KBM ACL, and they carry no KBM taxonomy to filter on.
    scope_sql, scope_params = f"({acl_sql}) AND ({flt_sql})", [*acl_params, *flt_params]
    if external_refs or external_only:
        date_filters = {k: (filters or {}).get(k) for k in ("include_historical", "effective_at")}
        ext_sql, ext_params, _, _ = _build_metadata_filter_sql(date_filters)
        ext_sql, ext_params = f"d.external_ref = ANY(%s) AND ({ext_sql})", [external_refs or [], *ext_params]
        if external_only:
            scope_sql, scope_params = ext_sql, ext_params
        else:
            scope_sql, scope_params = f"(({scope_sql}) OR ({ext_sql}))", [*scope_params, *ext_params]

    t1 = time.perf_counter()
    sub_queries = expand_queries(query)
    if not sub_queries:
        return {
            "query": query,
            "matched_count": 0,
            "citations": [],
            "rag_trace": [],
            "acl": acl,
            "latency_ms": 1,
            "embed_model": "",
            "reranker_model": "",
            "abstention_reason": "NO_CANDIDATES",
            "trace_id": trace_id,
        }
    trace.append({
        "step": "Chuẩn hóa truy vấn (Query Prep)",
        "detail": f"{len(sub_queries)} truy vấn · mốc hiệu lực {eff_dt.isoformat()}{' (gồm lịch sử)' if include_historical else ''}",
        "duration_ms": max(1, int((time.perf_counter() - t1) * 1000)),
    })

    t2 = time.perf_counter()
    try:
        q_vecs, embed_model_label = embed_texts(sub_queries, task_type="RETRIEVAL_QUERY")
    except EmbeddingProviderError as exc:
        logger.error("KBM search embedding failed (trace_id=%s): %s", trace_id, exc)
        raise HTTPException(status_code=503, detail=f"Dịch vụ Embedding truy vấn đang tạm gián đoạn: {exc}") from exc
    active_embed_model = embed_model_label.split(" (", 1)[0].strip()
    trace.append({
        "step": "Mã hóa truy vấn (Embedding)",
        "detail": f"{len(q_vecs)} vector · {embed_model_label}",
        "duration_ms": max(1, int((time.perf_counter() - t2) * 1000)),
    })

    base_joins = """
        FROM kb_chunks c
        JOIN kb_document_versions v ON v.version_id = c.version_id
        JOIN kb_documents d ON d.doc_id = v.doc_id AND d.current_version_id = v.version_id
        LEFT JOIN kb_document_types dt ON dt.id = d.document_type_id
        LEFT JOIN kb_knowledge_types kt ON kt.id = d.primary_knowledge_type_id
        LEFT JOIN kb_security_classifications sc ON sc.id = d.security_classification_id
        LEFT JOIN kb_documents d_sup ON d_sup.supersedes_doc_id = d.doc_id AND d_sup.status = 'ACTIVE'
    """

    base_cols = """
        c.chunk_id, c.doc_id, d.external_ref, c.version_id, c.chunk_index, c.section_title,
        c.page_number, c.content, c.token_count,
        COALESCE(c.embedding_model, '') AS embedding_model,
        d.doc_code, d.title AS doc_title, d.status AS doc_status,
        COALESCE(d.source_org, 'VIETABANK') AS source_org,
        COALESCE(d.knowledge_tier, 'OFFICIAL') AS knowledge_tier,
        v.version_no, v.file_name, v.effective_from, v.effective_to,
        COALESCE(dt.name, '') AS document_type,
        COALESCE(kt.name, '') AS knowledge_type,
        COALESCE(sc.code, 'PUBLIC') AS security_code,
        d_sup.doc_code AS superseded_by_doc_code
    """

    rows_by_id: Dict[int, Dict[str, Any]] = {}
    vec_best_rank: Dict[int, int] = {}
    vec_best_sim: Dict[int, float] = {}
    lex_best_rank: Dict[int, int] = {}
    lex_best_score: Dict[int, float] = {}
    exact_doc_hits: set[int] = set()

    detected_doc_codes = [m.upper() for m in DOC_CODE_QUERY_RE.findall(query or "")]
    # Rank passages by the question text, excluding the identifier shared by every section.
    intent = re.sub(r"\b[\w-]+/[\w/-]+", "", query or "").strip().lower()
    kw_tokens = [w for w in TOKEN_RE.findall(intent) if len(w) >= 2 and w not in STOPWORDS][:10]

    with get_conn() as conn:
        with conn.cursor() as cur:
            # Keep scanning past rows the permission filter drops, or small scopes return nothing
            cur.execute("SET LOCAL hnsw.iterative_scan = strict_order")

            # 1. Vector Recall — strictly aligned to active_embed_model (zero mixing with hash vectors)
            for idx, (sq, vec) in enumerate(zip(sub_queries, q_vecs), start=1):
                tv = time.perf_counter()
                vec_lit = vector_to_pg_literal(vec)
                cur.execute(
                    f"""
                    SELECT {base_cols}, 1 - (c.embedding <=> %s::vector) AS vec_sim
                    {base_joins}
                    WHERE ({scope_sql})
                      AND c.embedding IS NOT NULL
                      AND c.embedding_model = %s
                    ORDER BY c.embedding <=> %s::vector ASC
                    LIMIT 25
                    """,
                    [vec_lit, *scope_params, active_embed_model, vec_lit],
                )
                vrows = cur.fetchall()
                for rank, r in enumerate(vrows, start=1):
                    cid = int(r["chunk_id"])
                    if cid not in rows_by_id:
                        rows_by_id[cid] = dict(r)
                    sim = float(r.get("vec_sim") or 0.0)
                    if cid not in vec_best_sim or sim > vec_best_sim[cid]:
                        vec_best_sim[cid] = sim
                    if cid not in vec_best_rank or rank < vec_best_rank[cid]:
                        vec_best_rank[cid] = rank
                trace.append({
                    "step": f"Tìm ngữ nghĩa {idx}/{len(sub_queries)}",
                    "detail": f"{len(vrows)} đoạn ứng viên ({active_embed_model}) · \"{sq[:55]}\"",
                    "duration_ms": max(1, int((time.perf_counter() - tv) * 1000)),
                })

            # 2. Lexical / Full-Text + Exact doc_code Recall (AND-priority then OR-relaxed)
            tl = time.perf_counter()
            ts_and = " & ".join(kw_tokens[:6]) if kw_tokens else ""
            ts_or = " | ".join(kw_tokens[:8]) if kw_tokens else ""
            lrows: List[Dict[str, Any]] = []

            if ts_and:
                cur.execute(
                    f"""
                    SELECT {base_cols}, ts_rank_cd(c.tsv, to_tsquery('simple', %s)) AS lex_rank
                    {base_joins}
                    WHERE ({scope_sql})
                      AND c.tsv @@ to_tsquery('simple', %s)
                    ORDER BY lex_rank DESC
                    LIMIT 20
                    """,
                    [ts_and, *scope_params, ts_and],
                )
                lrows.extend(cur.fetchall())

            if len(lrows) < 20 and (ts_or or detected_doc_codes):
                like_q = f"%{query.strip()[:45]}%"
                cur.execute(
                    f"""
                    SELECT {base_cols},
                           COALESCE(ts_rank_cd(c.tsv, to_tsquery('simple', %s)), 0.0) AS lex_rank
                    {base_joins}
                    WHERE ({scope_sql})
                      AND (
                          (%s <> '' AND c.tsv @@ to_tsquery('simple', %s))
                          OR c.section_title ILIKE %s
                          OR d.doc_code ILIKE %s
                          OR d.title ILIKE %s
                          OR UPPER(d.doc_code) = ANY(%s)
                      )
                    ORDER BY
                        CASE WHEN UPPER(d.doc_code) = ANY(%s) THEN 0 ELSE 1 END,
                        lex_rank DESC
                    LIMIT 25
                    """,
                    [
                        ts_or or "vietabank",
                        *scope_params,
                        ts_or,
                        ts_or or "vietabank",
                        like_q,
                        like_q,
                        like_q,
                        detected_doc_codes,
                        detected_doc_codes,
                    ],
                )
                seen_l = {int(r["chunk_id"]) for r in lrows}
                for r in cur.fetchall():
                    if int(r["chunk_id"]) not in seen_l:
                        lrows.append(r)
                        seen_l.add(int(r["chunk_id"]))

            for rank, r in enumerate(lrows, start=1):
                cid = int(r["chunk_id"])
                if cid not in rows_by_id:
                    rows_by_id[cid] = dict(r)
                lex_best_rank[cid] = rank
                lex_best_score[cid] = float(r.get("lex_rank") or 0.0)
                if detected_doc_codes and str(r.get("doc_code") or "").upper() in detected_doc_codes:
                    exact_doc_hits.add(cid)
            trace.append({
                "step": "Tìm từ khóa & Mã văn bản (Lexical / Exact)",
                "detail": f"{len(lrows)} đoạn ứng viên · exact_codes={detected_doc_codes or 'none'}",
                "duration_ms": max(1, int((time.perf_counter() - tl) * 1000)),
            })

            # 3. Balanced RRF Fusion (Vector 0.55 + Lexical 0.45 + Exact Match)
            tr = time.perf_counter()
            rrf_k = 60.0
            m_art = ARTICLE_NUM_RE.search(query or "")
            target_art = f"điều {m_art.group(1)}" if m_art else None

            candidates: List[Dict[str, Any]] = []
            for cid, r in rows_by_id.items():
                sec_low = (r.get("section_title") or "").lower()
                title_low = (r.get("doc_title") or "").lower()
                txt_low = (r.get("content") or "").lower()
                code_up = (r.get("doc_code") or "").upper()

                is_exact_doc = cid in exact_doc_hits or (bool(detected_doc_codes) and code_up in detected_doc_codes)
                is_exact_art = bool(target_art and target_art in sec_low)
                kw_hits = sum(1 for w in kw_tokens if w in txt_low or w in sec_low or w in title_low) if kw_tokens else 0
                kw_cov = (kw_hits / len(kw_tokens)) if kw_tokens else 0.0

                v_rrf = (1.0 / (rrf_k + vec_best_rank[cid])) if cid in vec_best_rank else 0.0
                l_rrf = (1.0 / (rrf_k + lex_best_rank[cid])) if cid in lex_best_rank else 0.0
                rrf_score = (0.55 * v_rrf) + (0.45 * l_rrf) + (0.04 if is_exact_doc else 0.0) + (0.015 * kw_cov)

                cand = dict(r)
                cand["phrase_match"] = bool(intent and len(kw_tokens)>=2 and (intent in sec_low or intent in txt_low))
                cand["best_vec_sim"] = round(vec_best_sim.get(cid, 0.0), 4)
                cand["vec_rank"] = vec_best_rank.get(cid)
                cand["lex_rank"] = lex_best_rank.get(cid)
                cand["lex_score"] = round(lex_best_score.get(cid, 0.0), 4)
                cand["kw_coverage"] = round(kw_cov, 4)
                cand["exact_doc_match"] = is_exact_doc
                cand["exact_article_match"] = is_exact_art
                cand["rrf_score"] = round(rrf_score, 6)
                candidates.append(cand)

            candidates.sort(key=lambda x: (x["exact_doc_match"], x["rrf_score"], x["best_vec_sim"]), reverse=True)

            # 4. Rerank Top 15 + Calibrated Abstention Threshold Gate
            reranked, used_reranker = rerank_candidates(query, candidates, top_n=15, mode=reranker_mode)

            min_rerank = float(settings.kbm_rerank_threshold)
            min_vec = float(settings.kbm_min_vec_sim)
            passed: List[Dict[str, Any]] = []
            for c in reranked:
                if c["exact_doc_match"]:
                    passed.append(c)
                    continue
                if c["rerank_score"] < min_rerank:
                    continue
                # Require meaningful semantic OR strong lexical overlap (blocks generic-word noise)
                if c["best_vec_sim"] >= min_vec or c["kw_coverage"] >= 0.45:
                    passed.append(c)

            # 5. Per-Document Diversity Cap (max 3 chunks/doc unless query targeted a specific doc_code)
            max_per_doc = top_k if detected_doc_codes else min(3, max(2, top_k))
            doc_counts: Dict[int, int] = {}
            top_rows: List[Dict[str, Any]] = []
            for c in passed:
                did = int(c["doc_id"])
                if doc_counts.get(did, 0) >= max_per_doc:
                    continue
                doc_counts[did] = doc_counts.get(did, 0) + 1
                top_rows.append(c)
                if len(top_rows) >= top_k:
                    break

            abstention_reason: Optional[str] = None
            if not candidates:
                abstention_reason = "NO_CANDIDATES"
            elif not top_rows:
                abstention_reason = "BELOW_THRESHOLD"

            trace.append({
                "step": f"Rerank & Lọc ngưỡng ({used_reranker})",
                "detail": (
                    f"{len(candidates)} ứng viên → {len(passed)} đạt ngưỡng (≥{min_rerank:.2f}) → chọn Top {len(top_rows)}"
                    + (f" · abstention={abstention_reason}" if abstention_reason else "")
                ),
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

            # 6. Neighbor Expansion with Overlap Deduplication (never duplicate chunks already in top_rows!)
            tn = time.perf_counter()
            expanded_count = 0
            selected_keys = {(int(r["version_id"]), int(r["chunk_index"])) for r in top_rows}
            included_neighbors: set[tuple[int, int]] = set()
            if expand_neighbors and top_rows:
                for r in top_rows:
                    vid = int(r["version_id"])
                    cidx = int(r["chunk_index"])
                    wanted = [
                        n_idx
                        for n_idx in (cidx - 1, cidx + 1)
                        if n_idx >= 0 and (vid, n_idx) not in selected_keys and (vid, n_idx) not in included_neighbors
                    ]
                    if wanted:
                        cur.execute(
                            """
                            SELECT chunk_index, section_title, content
                            FROM kb_chunks
                            WHERE version_id = %s AND chunk_index = ANY(%s)
                            ORDER BY chunk_index ASC
                            """,
                            [vid, wanted],
                        )
                        neigh = cur.fetchall()
                    else:
                        neigh = []
                    if neigh:
                        for n in neigh:
                            included_neighbors.add((vid, int(n["chunk_index"])))
                        neighbor_ctx = "\n".join(n["content"][:320] for n in neigh)
                        r["expanded_content"] = f"{r['content']}\n\n[Ngữ cảnh đoạn liền kề]\n{neighbor_ctx}"
                        expanded_count += len(neigh)
                    else:
                        r["expanded_content"] = r["content"]
                trace.append({
                    "step": "Mở rộng đoạn kế bên (Dedup Neighbor ±1)",
                    "detail": f"Bổ sung {expanded_count} đoạn liền kề không trùng lặp",
                    "duration_ms": max(1, int((time.perf_counter() - tn) * 1000)),
                })

            ranked_ids = [int(r["chunk_id"]) for r in top_rows]
            top_candidate_debug = [
                {
                    "chunk_id": int(c["chunk_id"]),
                    "doc_id": int(c["doc_id"]),
                    "doc_code": c.get("doc_code", ""),
                    "vec_sim": c.get("best_vec_sim", 0.0),
                    "lex_score": c.get("lex_score", 0.0),
                    "kw_cov": c.get("kw_coverage", 0.0),
                    "rerank": c.get("rerank_score", 0.0),
                    "embed_model": c.get("embedding_model", ""),
                }
                for c in reranked[:8]
            ]

            total_ms = max(1, int((time.perf_counter() - t_start) * 1000))
            cur.execute(
                """
                INSERT INTO kb_audit_feedback
                    (consumer_app_id, username, agent_id, action_type, query_text, returned_chunk_ids, detail_json, latency_ms, trace_id)
                VALUES (%s, %s, %s, 'SEARCH', %s, %s, %s::jsonb, %s, %s)
                """,
                [
                    (consumer_app or {}).get("app_id", "vietabank_c360"),
                    username,
                    agent_id,
                    query,
                    ranked_ids,
                    json.dumps(
                        {
                            "acl": acl,
                            "filters": filters or {},
                            "embed_model": embed_model_label,
                            "reranker_model": used_reranker,
                            "abstention_reason": abstention_reason,
                            "candidates": len(candidates),
                            "passed_threshold": len(passed),
                            "returned": len(top_rows),
                            "top_scores": top_candidate_debug,
                        },
                        ensure_ascii=False,
                    ),
                    total_ms,
                    trace_id,
                ],
            )

    today = date.today()
    citations: List[Dict[str, Any]] = []
    for r in top_rows:
        cid = int(r["chunk_id"])
        did = int(r["doc_id"])
        real_score = round(float(r.get("rerank_score") or 0.0), 4)
        short_sec = (r["section_title"] or f"Đoạn {r['chunk_index'] + 1}").strip()
        if len(short_sec) > 48:
            short_sec = short_sec[:45].rstrip() + "..."
        chip = f"{r['doc_code']} (v{r['version_no']}) — {short_sec} · tr.{r['page_number']}"
        eff_to = r.get("effective_to")
        is_hist = (str(r.get("doc_status") or "ACTIVE").upper() != "ACTIVE") or (
            eff_to is not None and eff_to < today
        )
        citations.append({
            "chunk_id": cid,
            "doc_id": did,
            "external_ref": r["external_ref"],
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
            "source_org": r.get("source_org", "VIETABANK"),
            "knowledge_tier": r.get("knowledge_tier", "OFFICIAL"),
            "effective_from": r.get("effective_from"),
            "effective_to": eff_to,
            "is_historical": is_hist,
            "superseded_by_doc_code": r.get("superseded_by_doc_code"),
            "embedding_model": r.get("embedding_model", ""),
            "raw_scores": {
                "vec_sim": float(r.get("best_vec_sim") or 0.0),
                "lex_score": float(r.get("lex_score") or 0.0),
                "kw_coverage": float(r.get("kw_coverage") or 0.0),
                "rrf_score": float(r.get("rrf_score") or 0.0),
                "rerank_score": real_score,
            },
            "score": real_score,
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
        "embed_model": embed_model_label,
        "reranker_model": used_reranker,
        "abstention_reason": abstention_reason,
        "trace_id": trace_id,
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
