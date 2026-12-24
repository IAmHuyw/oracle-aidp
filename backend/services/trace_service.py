"""End-to-End AI Turn Trace Persistence (PII-Masked) linked by X-Trace-Id across Core AI <-> KBM."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

from services.db import pg_connect
from services.privacy_gateway import scrub_for_llm

logger = logging.getLogger(__name__)


def _mask_text(text: str, limit: int = 3000) -> str:
    if not text:
        return ""
    scrubbed, _ = scrub_for_llm(str(text)[:limit])
    return str(scrubbed)


def record_turn_trace(
    *,
    trace_id: str,
    endpoint: str,
    username: str,
    role_name: str = "",
    agent_id: str = "",
    question: str = "",
    rewritten_query: str = "",
    active_model: str = "",
    inference_params: Optional[Dict[str, Any]] = None,
    retrieved_chunks: Optional[List[Dict[str, Any]]] = None,
    prompt_snapshot: str = "",
    answer: str = "",
    citations: Optional[List[Dict[str, Any]]] = None,
    citation_valid: bool = True,
    outcome_status: str = "ANSWERED",
    error_detail: str = "",
    latency_ms: int = 0,
    tokens_in: int = 0,
    tokens_out: int = 0,
) -> None:
    """Persist one end-to-end turn trace into `ai_turn_traces` (non-blocking, PII-masked)."""
    if not trace_id:
        return
    log_prompts = os.getenv("AI_TRACE_LOG_PROMPTS", "false").strip().lower() in ("1", "true", "yes")
    compact_chunks = [
        {
            "chunk_id": c.get("chunk_id"),
            "doc_id": c.get("doc_id"),
            "version_id": c.get("version_id"),
            "doc_code": c.get("doc_code", ""),
            "page": c.get("page", 1),
            "version": c.get("version", 1),
            "knowledge_tier": c.get("knowledge_tier", "OFFICIAL"),
            "embedding_model": c.get("embedding_model", ""),
            "score": c.get("score", 0.0),
            "raw_scores": c.get("raw_scores") or {},
        }
        for c in (retrieved_chunks or [])
    ]
    compact_cites = [
        {
            "chunk_id": c.get("chunk_id"),
            "doc_id": c.get("doc_id"),
            "doc_code": c.get("doc_code", ""),
            "page": c.get("page", 1),
            "chip": c.get("chip", ""),
            "score": c.get("score", 0.0),
        }
        for c in (citations or [])
    ]
    try:
        with pg_connect(bypass_rls=True) as conn:
            conn.execute(
                """
                INSERT INTO ai_turn_traces (
                    trace_id, endpoint, username, role_name, agent_id,
                    question_masked, rewritten_query, active_model, inference_params_json,
                    retrieved_chunks_json, prompt_snapshot_masked, answer_masked,
                    citations_json, citation_valid, outcome_status, error_detail,
                    latency_ms, tokens_in, tokens_out, created_at
                ) VALUES (
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s, %s
                )
                ON CONFLICT (trace_id) DO UPDATE SET
                    answer_masked = EXCLUDED.answer_masked,
                    outcome_status = EXCLUDED.outcome_status,
                    latency_ms = EXCLUDED.latency_ms
                """,
                (
                    trace_id,
                    endpoint,
                    username,
                    role_name,
                    agent_id,
                    _mask_text(question, 1200),
                    _mask_text(rewritten_query, 1200),
                    active_model,
                    json.dumps(inference_params or {}, ensure_ascii=False),
                    json.dumps(compact_chunks, ensure_ascii=False),
                    _mask_text(prompt_snapshot, 4000) if log_prompts else "",
                    _mask_text(answer, 3000),
                    json.dumps(compact_cites, ensure_ascii=False),
                    1 if citation_valid else 0,
                    outcome_status,
                    str(error_detail or "")[:400],
                    int(latency_ms or 0),
                    int(tokens_in or 0),
                    int(tokens_out or 0),
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            conn.commit()
    except Exception as exc:
        logger.error("Failed to record ai_turn_trace (trace_id=%s): %s", trace_id, exc)


def get_turn_trace(trace_id: str) -> Optional[Dict[str, Any]]:
    with pg_connect(bypass_rls=True) as conn:
        row = conn.execute("SELECT * FROM ai_turn_traces WHERE trace_id = %s", (trace_id,)).fetchone()
    if not row:
        return None
    r = dict(row)
    for k in ("inference_params_json", "retrieved_chunks_json", "citations_json"):
        try:
            r[k.replace("_json", "")] = json.loads(r.get(k) or ("[]" if "chunks" in k or "citations" in k else "{}"))
        except Exception:
            r[k.replace("_json", "")] = [] if "chunks" in k or "citations" in k else {}
    return r
