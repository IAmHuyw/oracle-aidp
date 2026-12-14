"""Unified Embedding Client (Gemini Embedding API + deterministic local fallback)."""

from __future__ import annotations

import hashlib
import math
import re
import time
from typing import List, Tuple

import httpx

from app.settings import get_settings

TOKEN_RE = re.compile(
    r"[a-zA-Z0-9àáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđ]+",
    re.IGNORECASE,
)


def _local_hash_embedding(text: str, dim: int) -> List[float]:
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


def embed_texts(texts: List[str], task_type: str = "RETRIEVAL_DOCUMENT") -> Tuple[List[List[float]], str]:
    settings = get_settings()
    dim = settings.kbm_embedding_dim
    model = settings.kbm_embedding_model
    api_key = settings.gemini_api_key.strip()

    if not texts:
        return [], model

    if api_key:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:batchEmbedContents?key={api_key}"
            all_vecs: List[List[float]] = []
            batch_size = 35
            with httpx.Client(timeout=45.0) as client:
                for i in range(0, len(texts), batch_size):
                    if i > 0:
                        time.sleep(0.25)
                    batch = texts[i : i + batch_size]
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
                    for attempt in range(4):
                        r = client.post(url, json={"requests": reqs})
                        if r.status_code == 200:
                            break
                        if r.status_code in (429, 500, 502, 503, 504) and attempt < 3:
                            retry_after = float(r.headers.get("Retry-After") or (2.5 * (2**attempt)))
                            time.sleep(min(20.0, max(1.0, retry_after)))
                            continue
                        raise RuntimeError(f"Gemini embed HTTP {r.status_code}")
                    if r is None or r.status_code != 200:
                        raise RuntimeError("Gemini embed failed after retries")
                    embeddings = r.json().get("embeddings") or []
                    if len(embeddings) != len(batch):
                        raise RuntimeError("Embedding count mismatch")
                    for e in embeddings:
                        vals = e.get("values") or []
                        if len(vals) != dim:
                            raise RuntimeError("Embedding dim mismatch")
                        all_vecs.append(vals)
            return all_vecs, f"{model} ({dim}-d)"
        except Exception:
            pass

    return [_local_hash_embedding(t, dim) for t in texts], f"local-hybrid-hash ({dim}-d)"


def vector_to_pg_literal(vec: List[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"
