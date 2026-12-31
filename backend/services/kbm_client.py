"""HTTP Client connecting Core AI (:8000) to the independent KBM V2 Microservice (:8100)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import time
import unicodedata
from typing import Any, Callable, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)

KBM_BASE_URL = os.getenv("KBM_BASE_URL", "http://127.0.0.1:8100").rstrip("/")
KBM_SERVICE_KEY = os.getenv("KBM_SERVICE_KEY", "vab-kbm-internal-secret-2026")
KBM_JWT_SECRET = os.getenv("KBM_JWT_SECRET", "vab-kbm-platform-jwt-secret-2026")
KBM_APP_ID = os.getenv("KBM_APP_ID", "vietabank_c360").strip().lower()
_KBM_HTTP_CLIENT: Optional[httpx.Client] = None
_KBM_REV_CACHE: Dict[str, Any] = {"ts": 0.0, "rev": 1}


# Knowledge Hub documents a user may read right now, keyed by Hub version id.
# The Hub registers this so permissions are always evaluated at question time.
HubDocs = Dict[str, Dict[str, Any]]
_hub_docs_provider: Optional[Callable[[Dict[str, Any]], HubDocs]] = None
KBM_INDEX_TIMEOUT = 600.0  # embedding a long document retries on provider rate limits
_HUB_SERVICE_USER = {"username": "knowledge_hub", "role_name": "HO_ADMIN"}


class KbmIndexError(RuntimeError):
    """Indexing failed; `retryable` tells whether the same request may succeed later."""

    def __init__(self, message: str, *, retryable: bool) -> None:
        super().__init__(message)
        self.retryable = retryable


def set_hub_docs_provider(provider: Optional[Callable[[Dict[str, Any]], HubDocs]]) -> None:
    global _hub_docs_provider
    _hub_docs_provider = provider


def hub_docs_for(user: Dict[str, Any], agent_kb_scope: Optional[str] = None, domains: Optional[List[str]] = None) -> HubDocs:
    """Approved Hub documents the user may read, limited to the agent's scope and to `domains` if given.

    An unclassified document matches no domain, so only an unrestricted agent can use it.
    Hub documents carry no organization unit, so an agent limited to a unit gets none.
    """
    scope = str(agent_kb_scope or "ALL").strip().upper()
    limits = [set(domains)] if domains else []
    if scope != "ALL":
        limits.append(set(AGENT_SCOPE_TO_DOMAINS.get(scope) or ([scope] if scope.startswith("DOM_") else [])))
    if _hub_docs_provider is None or not all(limits):
        return {}
    try:
        docs = _hub_docs_provider(user)
    except Exception:
        logger.exception("Could not read Knowledge Hub permissions; searching official documents only")
        return {}
    return {ref: d for ref, d in docs.items() if all(limit & set(d["domains"]) for limit in limits)}


def hub_docs_fingerprint(user: Dict[str, Any], agent_kb_scope: Optional[str] = None) -> int:
    """Changes whenever the user gains or loses a Hub document, so cached answers are dropped."""
    return hash(tuple(sorted((ref, d["name"]) for ref, d in hub_docs_for(user, agent_kb_scope).items())))


def _hub_request(method: str, version_id: str, body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    try:
        r = _get_kbm_client().request(
            method,
            f"{KBM_BASE_URL}/kb/v2/external-documents/{version_id}",
            headers=build_kbm_headers(_HUB_SERVICE_USER),
            json=body,
            timeout=KBM_INDEX_TIMEOUT,
        )
    except httpx.HTTPError as exc:
        raise KbmIndexError("Không kết nối được dịch vụ tri thức (KBM).", retryable=True) from exc
    if r.status_code != 200:
        logger.warning("KBM index %s %s failed: HTTP %s %s", method, version_id, r.status_code, r.text[:200])
        if r.status_code == 422:
            raise KbmIndexError("Không lập chỉ mục được nội dung tài liệu này.", retryable=False)
        raise KbmIndexError(f"Dịch vụ tri thức (KBM) đang lỗi (HTTP {r.status_code}).", retryable=True)
    return r.json()


def index_hub_version(version_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    return _hub_request("PUT", version_id, body)


def delete_hub_version(version_id: str) -> None:
    _hub_request("DELETE", version_id)


def _fold(text: str) -> str:
    s = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn").replace("đ", "d")


def _matches(query: str, *fields: Any) -> bool:
    """Every word of the query is in the fields. Many titles were typed without accents, so accents are ignored."""
    words = re.findall(r"\w+", _fold(query).replace("_", " "))
    text = " ".join(str(f or "") for f in fields)
    have = set(re.findall(r"\w+", _fold(text).replace("_", " ")))
    return all(w in have for w in words)


def _hub_label(doc: Dict[str, Any]) -> str:
    # Citations are written as [label ...], so the label itself cannot contain brackets
    return doc["name"].replace("[", "(").replace("]", ")")


def _apply_hub_identity(hit: Dict[str, Any], doc: Dict[str, Any]) -> None:
    """Show a Hub hit under its Hub name and version instead of its internal index id."""
    label = _hub_label(doc)
    hit.update(
        doc_code=label,
        title=doc["name"],
        version=doc["version_no"],
        department="Knowledge Hub",
        chip=f"{label} (v{doc['version_no']}) · tr.{hit['page']}",
        hub_doc_id=doc["doc_id"],
        hub_version_id=doc["version_id"],
    )


def _get_kbm_client() -> httpx.Client:
    global _KBM_HTTP_CLIENT
    if _KBM_HTTP_CLIENT is None or _KBM_HTTP_CLIENT.is_closed:
        _KBM_HTTP_CLIENT = httpx.Client(
            timeout=httpx.Timeout(12.0, connect=4.0),
            limits=httpx.Limits(max_connections=30, max_keepalive_connections=15),
        )
    return _KBM_HTTP_CLIENT


def kbm_get_revision(*, force_refresh: bool = True) -> int:
    """Fetch KBM system revision counter (cached 5s) to invalidate stale Core AI response cache."""
    now = time.time()
    if not force_refresh and (now - float(_KBM_REV_CACHE.get("ts") or 0.0)) < 5.0:
        return int(_KBM_REV_CACHE.get("rev") or 1)
    try:
        r = _get_kbm_client().get(f"{KBM_BASE_URL}/kb/v2/revision", timeout=2.5)
        if r.status_code == 200:
            rev = int((r.json() or {}).get("kb_revision") or 1)
            _KBM_REV_CACHE["ts"] = now
            _KBM_REV_CACHE["rev"] = rev
            return rev
    except Exception as exc:
        logger.debug("kbm_get_revision failed: %s", exc)
    return -1


def kbm_list_documents(
    *,
    user: Dict[str, Any],
    q: str = "",
    domain_code: str = "ALL",
    status: str = "ACTIVE",
    agent_kb_scope: Optional[str] = None,
    trace_id: str = "",
) -> Dict[str, Any]:
    """List ACL-permitted KBM documents (excluding DEMO tier) so AI Agent can browse available regulations."""
    try:
        headers = build_kbm_headers(user, agent_kb_scope=agent_kb_scope)
        if trace_id:
            headers["X-Trace-Id"] = trace_id
        params: Dict[str, Any] = {
            "domain_code": domain_code or "ALL",
            "status": status or "ACTIVE",
        }
        r = _get_kbm_client().get(f"{KBM_BASE_URL}/kb/v2/documents", headers=headers, params=params)
        if r.status_code != 200:
            return {"status": "UNAVAILABLE", "error": f"KBM HTTP {r.status_code}", "documents": []}
        data = r.json()
        raw_docs = data.get("documents") or []
        official_docs = [
            {
                "doc_id": d.get("doc_id"),
                "doc_code": d.get("doc_code", ""),
                "title": d.get("title", ""),
                "version_no": d.get("version_no", 1),
                "status": d.get("status", "ACTIVE"),
                "security_code": d.get("security_code", "PUBLIC"),
                "knowledge_tier": d.get("knowledge_tier", "OFFICIAL"),
                "effective_from": d.get("effective_from"),
                "effective_to": d.get("effective_to"),
                "domains": [x.get("code") for x in (d.get("domains") or []) if isinstance(x, dict)],
                "units": [x.get("code") for x in (d.get("units") or []) if isinstance(x, dict)],
            }
            for d in raw_docs
            if str(d.get("knowledge_tier") or "OFFICIAL").upper() == "OFFICIAL"
            and _matches(q, d.get("doc_code"), d.get("title"), d.get("file_name"), *(d.get("tags") or []))
        ]
        domain = (domain_code or "ALL").upper()
        official_docs += [
            {
                "doc_id": d["index_doc_id"],
                "doc_code": _hub_label(d),
                "title": d["name"],
                "version_no": d["version_no"],
                "status": "ACTIVE",
                "knowledge_tier": "OFFICIAL",
                "effective_from": d["effective_date"],
                "domains": d["domains"],
                "source": "Knowledge Hub",
            }
            for d in hub_docs_for(user, agent_kb_scope, None if domain == "ALL" else [domain]).values()
            if _matches(q, d["name"])
        ]
        return {"status": "OK", "error": None, "documents": official_docs, "total": len(official_docs)}
    except Exception as exc:
        logger.warning("kbm_list_documents failed (trace_id=%s): %s", trace_id, exc)
        return {"status": "UNAVAILABLE", "error": str(exc), "documents": [], "total": 0}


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
        default_depts = ["ALL"]
        default_conf = True
    elif role == "BRANCH_MANAGER":
        default_depts = ["NHBL", "NHDN", "KVH", "TOAN_HANG"]
        default_conf = True
    elif role == "DATA_ANALYST":
        default_depts = ["NHBL", "NHDN", "KVH", "TOAN_HANG"]
        default_conf = False
    else:
        # BRANCH_RM / BRANCH_TELESALES -> Retail Banking + Bank-wide, never CONFIDENTIAL
        default_depts = ["NHBL", "TOAN_HANG"]
        default_conf = False

    raw_org_units = u.get("org_unit_codes") or []
    if isinstance(raw_org_units, str):
        raw_org_units = [x.strip() for x in raw_org_units.split(",") if x.strip()]
    cleaned_org_units = [str(x).strip().upper() for x in raw_org_units if str(x).strip()]
    user_depts = cleaned_org_units if cleaned_org_units else default_depts

    raw_conf = u.get("can_read_confidential")
    can_conf = bool(raw_conf) if raw_conf is not None else default_conf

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
    trace_id: str = "",
    hub_docs: Optional[HubDocs] = None,
    hub_only: bool = False,
) -> Dict[str, Any]:
    """Call POST /kb/v2/search on KBM Microservice (:8100).

    `hub_docs` are the Hub versions to search; by default, every approved one the user may read.

    Always returns a structured dict with `status` in ("OK", "UNAVAILABLE") so callers
    can strictly distinguish KBM offline errors from valid zero-hit responses.
    """
    try:
        headers = build_kbm_headers(user, agent_kb_scope=agent_kb_scope)
        if trace_id:
            headers["X-Trace-Id"] = trace_id
        body: Dict[str, Any] = {
            "query": query,
            "top_k": top_k,
            "agent_id": agent_id,
            "expand_neighbors": True,
        }
        if filters:
            body["filters"] = filters
        if hub_docs is None:
            hub_docs = hub_docs_for(user, agent_kb_scope)
        if hub_docs or hub_only:
            body["external_refs"] = list(hub_docs)
            body["external_only"] = hub_only
        client = _get_kbm_client()
        r = client.post(
            f"{KBM_BASE_URL}/kb/v2/search",
            headers=headers,
            json=body,
        )
        if r.status_code != 200:
            err_msg = f"KBM search HTTP {r.status_code}: {r.text[:200]}"
            logger.warning("%s (trace_id=%s)", err_msg, trace_id)
            return {
                "status": "UNAVAILABLE",
                "error": err_msg,
                "hits": [],
                "rag_trace": [],
                "effective_departments": [],
                "effective_domains": [],
                "embedding_model": "",
                "latency_ms": 0,
            }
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
                "source_org": c.get("source_org", "VIETABANK"),
                "knowledge_tier": c.get("knowledge_tier", "OFFICIAL"),
                "effective_from": c.get("effective_from"),
                "effective_to": c.get("effective_to"),
                "is_historical": bool(c.get("is_historical", False)),
                "superseded_by_doc_code": c.get("superseded_by_doc_code"),
                "embedding_model": c.get("embedding_model", ""),
                "raw_scores": c.get("raw_scores") or {},
                "score": c.get("score", 0.0),
                "chip": c.get("chip", ""),
                "snippet": c.get("snippet", ""),
                "full_content": c.get("full_content", ""),
                "preview_url": f"/api/kb/documents/{c.get('doc_id')}/file#page={c.get('page', 1)}",
            }
            for c in cites
        ]
        for hit, c in zip(hits, cites):
            if c.get("external_ref"):
                _apply_hub_identity(hit, hub_docs[c["external_ref"]])
        return {
            "status": "OK",
            "error": None,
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
            "reranker_model": data.get("reranker_model", ""),
            "abstention_reason": data.get("abstention_reason"),
            "latency_ms": data.get("latency_ms", 0),
        }
    except Exception as exc:
        logger.warning("KBM search request failed (trace_id=%s): %s", trace_id, exc)
        return {
            "status": "UNAVAILABLE",
            "error": str(exc),
            "hits": [],
            "rag_trace": [],
            "effective_departments": [],
            "effective_domains": [],
            "embedding_model": "",
            "latency_ms": 0,
        }


def kbm_operation(path, user, method="GET", body=None, params=None, scope=None):
    headers = build_kbm_headers(user, agent_kb_scope=scope)
    return _get_kbm_client().request(method, f"{KBM_BASE_URL}/kb/v2/{path}",
                                     headers=headers, json=body, params=params, timeout=12)
