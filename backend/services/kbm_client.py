"""HTTP Client connecting Core AI (:8000) to the independent KBM V2 Microservice (:8100)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any, Dict, List, Optional

import httpx

KBM_BASE_URL = os.getenv("KBM_BASE_URL", "http://127.0.0.1:8100").rstrip("/")
KBM_SERVICE_KEY = os.getenv("KBM_SERVICE_KEY", "vab-kbm-internal-secret-2026")
KBM_JWT_SECRET = os.getenv("KBM_JWT_SECRET", "vab-kbm-platform-jwt-secret-2026")
KBM_APP_ID = os.getenv("KBM_APP_ID", "vietabank_c360").strip().lower()


def _sign_kbm_jwt(claims: Dict[str, Any], ttl_seconds: int = 120) -> str:
    """Sign a short-lived HS256 Service JWT carrying trusted consumer app + user + agent claims."""
    now = int(time.time())
    payload = {**claims, "iat": now, "exp": now + ttl_seconds}
    hdr = base64.urlsafe_b64encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode()).rstrip(b"=").decode("ascii")
    pay = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode()).rstrip(b"=").decode("ascii")
    sig = base64.urlsafe_b64encode(
        hmac.new(KBM_JWT_SECRET.encode("utf-8"), f"{hdr}.{pay}".encode("ascii"), hashlib.sha256).digest()
    ).rstrip(b"=").decode("ascii")
    return f"{hdr}.{pay}.{sig}"

# Business-domain scopes for AI Agents (separated cleanly from Organization Units!)
AGENT_SCOPE_TO_DOMAINS: Dict[str, List[str]] = {
    "CARD_CREDIT": ["DOM_CREDIT", "DOM_PAYMENT"],
    "DEPOSIT_LOAN": ["DOM_DEPOSIT", "DOM_CREDIT", "DOM_FINANCE"],
    "CSKH_COMPLIANCE": ["DOM_CUSTOMER", "DOM_LEGAL_COMPLIANCE"],
}

ORG_UNIT_SCOPES = {"TOAN_HANG", "NHBL", "NHDN", "KCNTT", "KVH", "QTRR"}


def build_kbm_headers(
    user: Any,
    agent_kb_scope: Optional[str] = None,
) -> Dict[str, str]:
    """Translate Core AI authenticated user (dict or CurrentUserDTO) + agent scope into Signed JWT + Consumer App headers."""
    if hasattr(user, "model_dump"):
        u = user.model_dump()
    elif isinstance(user, dict):
        u = user
    else:
        u = {
            "role_name": getattr(user, "role_name", "BRANCH_RM"),
            "username": getattr(user, "username", "anonymous"),
        }
    role = str(u.get("role_name") or "BRANCH_RM").upper()
    username = str(u.get("username") or "anonymous")

    if role == "HO_ADMIN":
        user_depts = ["ALL"]
        can_conf = True
    elif role == "BRANCH_MANAGER":
        user_depts = ["NHBL", "NHDN", "KVH", "TOAN_HANG"]
        can_conf = True
    elif role == "DATA_ANALYST":
        user_depts = ["NHBL", "NHDN", "KVH", "TOAN_HANG"]
        can_conf = False
    else:
        # BRANCH_RM / BRANCH_TELESALES -> Retail Banking + Bank-wide, never CONFIDENTIAL
        user_depts = ["NHBL", "TOAN_HANG"]
        can_conf = False

    agent_depts: List[str] = []
    agent_doms: List[str] = []
    agent_scopes: List[str] = []

    headers: Dict[str, str] = {
        "X-Service-Key": KBM_SERVICE_KEY,
        "X-Consumer-App": KBM_APP_ID,
        "X-User-Name": username,
        "X-User-Role": role,
        "X-User-Departments": ",".join(user_depts),
        "X-User-Confidential": "true" if can_conf else "false",
    }
    if agent_kb_scope:
        scope_key = str(agent_kb_scope).strip().upper()
        if scope_key in AGENT_SCOPE_TO_DOMAINS:
            agent_doms = list(AGENT_SCOPE_TO_DOMAINS[scope_key])
            headers["X-Agent-Domains"] = ",".join(agent_doms)
        elif scope_key in ORG_UNIT_SCOPES:
            agent_depts = [scope_key, "TOAN_HANG"]
            headers["X-Agent-Departments"] = ",".join(agent_depts)
        elif scope_key.startswith("DOM_"):
            agent_doms = [scope_key]
            headers["X-Agent-Domains"] = scope_key
        elif scope_key.startswith("SCOPE_"):
            agent_scopes = [scope_key]
            headers["X-Agent-Scopes"] = scope_key
        elif scope_key != "ALL":
            agent_depts = ["ALL"]
            headers["X-Agent-Departments"] = "ALL"

    jwt_token = _sign_kbm_jwt(
        {
            "app_id": KBM_APP_ID,
            "sub": username,
            "role": role,
            "depts": user_depts,
            "conf": can_conf,
            "agent_depts": agent_depts,
            "agent_doms": agent_doms,
            "agent_scopes": agent_scopes,
        }
    )
    headers["Authorization"] = f"Bearer {jwt_token}"
    return headers


def kbm_search(
    *,
    user: Dict[str, Any],
    query: str,
    top_k: int = 4,
    agent_kb_scope: Optional[str] = None,
    agent_id: str = "",
    filters: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Call POST /kb/v2/search on KBM Microservice (:8100). Returns None if KBM is offline."""
    try:
        headers = build_kbm_headers(user, agent_kb_scope=agent_kb_scope)
        body: Dict[str, Any] = {
            "query": query,
            "top_k": top_k,
            "agent_id": agent_id,
            "expand_neighbors": True,
        }
        if filters:
            body["filters"] = filters
        with httpx.Client(timeout=12.0) as client:
            r = client.post(
                f"{KBM_BASE_URL}/kb/v2/search",
                headers=headers,
                json=body,
            )
            if r.status_code != 200:
                return None
            data = r.json()
            cites = data.get("citations") or []
            hits = [
                {
                    "chunk_id": c.get("chunk_id"),
                    "doc_id": c.get("doc_id"),
                    "version_id": c.get("version_id"),
                    "doc_code": c.get("doc_code", ""),
                    "title": c.get("doc_title", ""),
                    "section_title": c.get("title", ""),
                    "page": c.get("page", 1),
                    "version": c.get("version_no", 1),
                    "department": c.get("owner_unit", "TOAN_HANG"),
                    "domains": c.get("domains", []),
                    "document_type": c.get("document_type", ""),
                    "knowledge_type": c.get("knowledge_type", ""),
                    "security_level": c.get("security_code", "PUBLIC"),
                    "effective_from": c.get("effective_from"),
                    "score": c.get("score", 0.0),
                    "chip": c.get("chip", ""),
                    "snippet": c.get("snippet", ""),
                    "full_content": c.get("full_content", ""),
                    "preview_url": f"/api/kb/documents/{c.get('doc_id')}/file#page={c.get('page', 1)}",
                }
                for c in cites
            ]
            return {
                "hits": hits,
                "rag_trace": [
                    {
                        "step": st.get("step", ""),
                        "detail": st.get("detail", ""),
                        "ms": st.get("duration_ms", 1),
                    }
                    for st in (data.get("rag_trace") or [])
                ],
                "effective_departments": (data.get("acl") or {}).get("effective_departments", []),
                "effective_domains": (data.get("acl") or {}).get("effective_domains", []),
                "embedding_model": data.get("embed_model", "pgvector"),
                "latency_ms": data.get("latency_ms", 0),
            }
    except Exception:
        return None
