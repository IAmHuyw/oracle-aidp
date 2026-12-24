"""Unified Embedding Client (Gemini Embedding API — Fail-Fast, Zero Silent Vector Space Mixing)."""

from __future__ import annotations

import hashlib
import logging
import math
import re
import time
from typing import List, Tuple

import httpx

from app.settings import get_settings

logger = logging.getLogger(__name__)

TOKEN_RE = re.compile(
    r"[a-zA-Z0-9àáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđ]+",
    re.IGNORECASE,
)


class EmbeddingProviderError(RuntimeError):
    """Raised when the configured embedding provider fails — never silently mixes vector spaces."""


def _local_hash_embedding(text: str, dim: int) -> List[float]:
    """Deterministic local hash projection (ONLY for explicit offline dev/test when enabled)."""
    vec = [0.0] * dim
    tokens = TOKEN_RE.findall((text or "").lower())
    features: List[str] = []
    for t in tokens:
        features.append(f"w:{t}")
        if len(t) >= 4:
            for i in range(len(t) - 2):
                features.append(f"c:{t[i:i+3]}")
    for i in range(len(tokens) - 1):
        features.append(f"b:{tokens[i]}_{tokens[i+1]}")

    if not features:
        vec[0] = 1.0
        return vec

    for feat in features:
        h = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(h[:4], "little") % dim
        sign = 1.0 if (h[4] & 1) == 0 else -1.0
        vec[idx] += sign

    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


RETRY_DELAY_RE = re.compile(r'(?:retryDelay"\s*:\s*"|Please retry in\s+)(\d+(?:\.\d+)?)s', re.IGNORECASE)


def _compute_retry_wait(resp: httpx.Response, attempt: int) -> float:
    header_val = (resp.headers.get("Retry-After") or "").strip()
    if header_val:
        try:
            return min(70.0, max(1.0, float(header_val) + 1.0))
        except ValueError:
            pass
    m = RETRY_DELAY_RE.search(resp.text or "")
    if m:
        try:
            return min(70.0, max(1.0, float(m.group(1)) + 1.5))
        except ValueError:
            pass
    if resp.status_code == 429:
        return min(65.0, 8.0 * (2**attempt))
    return min(30.0, 3.0 * (2**attempt))


def embed_texts(
    texts: List[str],
    task_type: str = "RETRIEVAL_DOCUMENT",
    *,
    batch_size: int = 20,
    batch_sleep_sec: float = 0.4,
    max_retries: int = 6,
) -> Tuple[List[List[float]], str]:
    settings = get_settings()
    dim = settings.kbm_embedding_dim
    model = settings.kbm_embedding_model
    api_key = settings.gemini_api_key.strip()

    if not texts:
        return [], f"{model} ({dim}-d)"

    if not api_key:
        if settings.kbm_allow_local_hash_embedding:
            logger.warning("GEMINI_API_KEY empty; using local-hybrid-hash because kbm_allow_local_hash_embedding=True")
            return [_local_hash_embedding(t, dim) for t in texts], f"local-hybrid-hash ({dim}-d)"
        raise EmbeddingProviderError(
            "GEMINI_API_KEY chưa được cấu hình và local-hybrid-hash fallback đã bị tắt để bảo vệ không gian vector."
        )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:batchEmbedContents?key={api_key}"
    all_vecs: List[List[float]] = []
    eff_batch = max(1, min(35, int(batch_size)))
    attempts = max(1, int(max_retries))

    try:
        with httpx.Client(timeout=60.0) as client:
            for i in range(0, len(texts), eff_batch):
                if i > 0 and batch_sleep_sec > 0:
                    time.sleep(batch_sleep_sec)
                batch = texts[i : i + eff_batch]
                reqs = [
                    {
                        "model": f"models/{model}",
                        "content": {"parts": [{"text": (t or " ")[:3500]}]},
                        "taskType": task_type,
                        "outputDimensionality": dim,
                    }
                    for t in batch
                ]
                r = None
                last_err = ""
                for attempt in range(attempts):
                    try:
                        r = client.post(url, json={"requests": reqs})
                    except Exception as req_exc:
                        last_err = str(req_exc)
                        if attempt < attempts - 1:
                            time.sleep(min(25.0, 2.0 * (2**attempt)))
                            continue
                        raise EmbeddingProviderError(f"Gemini embed network error (batch {i}): {last_err}") from req_exc

                    if r.status_code == 200:
                        break
                    last_err = f"HTTP {r.status_code}: {(r.text or '')[:240]}"
                    if r.status_code in (429, 500, 502, 503, 504) and attempt < attempts - 1:
                        wait_s = _compute_retry_wait(r, attempt)
                        logger.warning(
                            "Gemini embed transient error (batch=%d, attempt=%d/%d): %s — retrying in %.1fs",
                            i,
                            attempt + 1,
                            attempts,
                            last_err,
                            wait_s,
                        )
                        time.sleep(wait_s)
                        continue
                    raise EmbeddingProviderError(f"Gemini embed failed (batch {i}): {last_err}")

                if r is None or r.status_code != 200:
                    raise EmbeddingProviderError(f"Gemini embed exhausted retries (batch {i}): {last_err}")

                embeddings = r.json().get("embeddings") or []
                if len(embeddings) != len(batch):
                    raise EmbeddingProviderError(
                        f"Embedding count mismatch (batch {i}): expected {len(batch)}, got {len(embeddings)}"
                    )
                for e in embeddings:
                    vals = e.get("values") or []
                    if len(vals) != dim:
                        raise EmbeddingProviderError(
                            f"Embedding dim mismatch (batch {i}): expected {dim}, got {len(vals)}"
                        )
                    all_vecs.append(vals)
        return all_vecs, f"{model} ({dim}-d)"
    except EmbeddingProviderError as exc:
        logger.error("Embedding provider failed (model=%s, texts=%d): %s", model, len(texts), exc)
        raise
    except Exception as exc:
        logger.error("Unexpected embedding provider error (model=%s, texts=%d): %s", model, len(texts), exc)
        raise EmbeddingProviderError(f"Unexpected embedding error: {exc}") from exc


def vector_to_pg_literal(vec: List[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"
