"""Reranker module for KBM V3 Hybrid Search (Gemini Lightweight Pointwise + Deterministic Calibrated Fallback)."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.settings import get_settings

logger = logging.getLogger(__name__)

# Longer than any normal chunk: an answer late in a passage must still be seen, or the passage is dropped
RERANK_PASSAGE_CHARS = 6000


def _compute_hybrid_prior(cand: Dict[str, Any]) -> float:
    """Compute a calibrated [0.0, 1.0] relevance prior from real retrieval signals (no artificial 0.35-0.99 floor)."""
    vec_sim = max(0.0, min(1.0, float(cand.get("best_vec_sim") or 0.0)))
    kw_cov = max(0.0, min(1.0, float(cand.get("kw_coverage") or 0.0)))
    has_lex = 1.0 if cand.get("lex_rank") is not None else 0.0
    exact_code = 1.0 if cand.get("exact_doc_match") else 0.0
    exact_art = 1.0 if cand.get("exact_article_match") else 0.0

    # Calibrated on real gemini-embedding-001 (768-d) Vietnamese banking corpus:
    # Out-of-domain Vietnamese queries sit near 0.50-0.63 cosine (anisotropy floor) with low kw_cov,
    # whereas relevant banking queries reach >=0.68 cosine and/or strong lexical overlap.
    vec_norm = max(0.0, min(1.0, (vec_sim - 0.58) / 0.27))
    prior = (0.56 * vec_norm) + (0.28 * kw_cov) + (0.08 * has_lex) + (0.08 * exact_art)
    if exact_code > 0:
        prior = max(prior, 0.92)
    return round(max(0.0, min(1.0, prior)), 4)


def _call_gemini_pointwise_rerank(query: str, candidates: List[Dict[str, Any]]) -> Optional[Dict[int, float]]:
    settings = get_settings()
    api_key = settings.gemini_api_key.strip()
    if not api_key or not candidates:
        return None

    model = (settings.kbm_reranker_model or "gemini-3.5-flash-lite").strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    items_lines: List[str] = []
    for idx, c in enumerate(candidates):
        sec = str(c.get("section_title") or "")[:90]
        doc_code = str(c.get("doc_code") or "")
        doc_title = str(c.get("doc_title") or "")[:100]
        snippet = re.sub(r"\s+", " ", str(c.get("content") or "")).strip()[:RERANK_PASSAGE_CHARS]
        items_lines.append(f"[{idx}] ({doc_code} | {doc_title} | {sec}): {snippet}")

    prompt = (
        "Bạn là bộ chấm điểm độ liên quan tài liệu ngân hàng (Reranker).\n"
        "Đánh giá từng đoạn ứng viên có TRỰC TIẾP trả lời hoặc chứa quy định cho câu hỏi hay không.\n"
        "Thang điểm từ 0.00 đến 1.00:\n"
        "- 0.80–1.00: Trực tiếp trả lời đúng chủ đề/mã văn bản/điều khoản được hỏi.\n"
        "- 0.45–0.79: Liên quan cùng chủ đề nhưng chỉ trả lời một phần.\n"
        "- 0.00–0.25: Không liên quan, khác sản phẩm/nghiệp vụ, hoặc chỉ trùng từ chung chung.\n"
        'CHỈ trả về đúng 1 JSON hợp lệ dạng {"scores": [{"idx": 0, "score": 0.85}, ...]}.\n\n'
        f"Câu hỏi: {query}\n\n"
        "Các đoạn ứng viên:\n" + "\n".join(items_lines)
    )

    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.0,
            "maxOutputTokens": 512,
            "responseMimeType": "application/json",
        },
    }
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                url,
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json=payload,
            )
            if resp.status_code != 200:
                logger.warning("Gemini reranker HTTP %s — falling back to balanced_rrf", resp.status_code)
                return None
            data = resp.json()
            parts = ((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
            raw_txt = "".join(str(p.get("text") or "") for p in parts if not p.get("thought")).strip()
            m = re.search(r"\{.*\}", raw_txt, re.S)
            if not m:
                return None
            parsed = json.loads(m.group(0))
            out: Dict[int, float] = {}
            for item in parsed.get("scores") or []:
                try:
                    idx = int(item["idx"])
                    sc = max(0.0, min(1.0, float(item["score"])))
                    out[idx] = sc
                except Exception:
                    continue
            return out if out else None
    except Exception as exc:
        logger.warning("Gemini reranker failed (%s) — falling back to balanced_rrf", exc)
        return None


def rerank_candidates(
    query: str,
    candidates: List[Dict[str, Any]],
    *,
    top_n: int = 12,
    mode: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], str]:
    """Score and sort retrieval candidates, returning real [0.0, 1.0] rerank_score per candidate."""
    if not candidates:
        return [], "none"

    settings = get_settings()
    active_mode = (mode or settings.kbm_reranker_mode or "balanced_rrf").strip().lower()
    pool = candidates[: max(1, top_n)]

    for c in pool:
        c["hybrid_prior"] = _compute_hybrid_prior(c)

    used_model = "balanced_rrf"
    if active_mode == "gemini" and len(pool) >= 1:
        llm_scores = _call_gemini_pointwise_rerank(query, pool)
        if llm_scores:
            used_model = f"gemini-rerank ({settings.kbm_reranker_model})"
            for idx, c in enumerate(pool):
                prior = c["hybrid_prior"]
                if idx in llm_scores:
                    blended = (0.72 * llm_scores[idx]) + (0.28 * prior)
                else:
                    blended = prior * 0.65
                if c.get("exact_doc_match"):
                    blended = max(blended, 0.92)
                c["llm_rerank_score"] = round(llm_scores.get(idx, 0.0), 4)
                c["rerank_score"] = round(max(0.0, min(1.0, blended)), 4)
        else:
            for c in pool:
                c["rerank_score"] = c["hybrid_prior"]
    else:
        for c in pool:
            c["rerank_score"] = c["hybrid_prior"]

    pool.sort(key=lambda x: (x.get("exact_doc_match", False), x.get("phrase_match",False), x["rerank_score"], x.get("rrf_score", 0.0)), reverse=True)
    return pool, used_model
