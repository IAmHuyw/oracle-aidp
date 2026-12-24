"""Authenticated Proxy Router (/api/kb/*) from Core AI (:8000) to KBM V2 Microservice (:8100).

Frontend only authenticates via HttpOnly Cookie to :8000; this router injects
trusted X-Service-Key + User ACL headers when forwarding to :8100 so Frontend
can never spoof roles, departments, or service keys.
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from schemas.responses import AccessDTO, GroupDTO, GrantDTO, SourceDTO, JobDTO, RunDTO, OperationDTO
from urllib.parse import quote

from routers.kbm_hub import get_kbm_svc
from services.kbm_client import kbm_operation
from services.db import pg_connect
from routers.operations import admin
from deps.auth_deps import get_current_user
from services.kb_qa_service import KbQaService
from services.kbm_client import KBM_BASE_URL, build_kbm_headers
from services.trace_service import get_turn_trace

router = APIRouter(prefix="/api/kb", tags=["Knowledge Base (KBM V2 Proxy)"])
_kb_qa_svc: Optional[KbQaService] = None


def configure_kb_qa_service(ai_svc: Any, data_svc: Any) -> None:
    """Bind shared Unified LLM Gateway (ai_svc) & telemetry service into KB Q&A router."""
    global _kb_qa_svc
    _kb_qa_svc = KbQaService(ai_svc=ai_svc, data_svc=data_svc)


def _handle_kbm_error(resp: httpx.Response) -> Any:
    if resp.status_code >= 400:
        try:
            detail = resp.json().get("detail", resp.text)
        except Exception:
            detail = resp.text or f"KBM HTTP {resp.status_code}"
        raise HTTPException(status_code=resp.status_code, detail=detail)
    return resp.json()


@router.get("/health")
def kb_health() -> Dict[str, Any]:
    try:
        with httpx.Client(timeout=4.0) as client:
            r = client.get(f"{KBM_BASE_URL}/health")
            return _handle_kbm_error(r)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"KBM Service (:8100) chưa sẵn sàng: {exc}") from exc


# --- Connected Consumer Apps & Taxonomy V2 Proxy ---

@router.get("/consumers")
def list_kb_consumers(
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    headers = build_kbm_headers(user)
    with httpx.Client(timeout=8.0) as client:
        r = client.get(f"{KBM_BASE_URL}/kb/v2/consumers", headers=headers)
        return _handle_kbm_error(r)


@router.post("/consumers")
def create_kb_consumer(
    payload: Dict[str, Any],
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    headers = build_kbm_headers(user)
    with httpx.Client(timeout=8.0) as client:
        r = client.post(f"{KBM_BASE_URL}/kb/v2/consumers", headers=headers, json=payload)
        return _handle_kbm_error(r)


@router.patch("/consumers/{app_id}")
def update_kb_consumer(
    app_id: str,
    payload: Dict[str, Any],
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    headers = build_kbm_headers(user)
    with httpx.Client(timeout=8.0) as client:
        r = client.patch(f"{KBM_BASE_URL}/kb/v2/consumers/{app_id}", headers=headers, json=payload)
        return _handle_kbm_error(r)


@router.get("/taxonomy")
def get_kb_taxonomy(
    include_inactive: bool = Query(default=False),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    headers = build_kbm_headers(user)
    with httpx.Client(timeout=8.0) as client:
        r = client.get(f"{KBM_BASE_URL}/kb/v2/taxonomy", headers=headers, params={"include_inactive": include_inactive})
        return _handle_kbm_error(r)


@router.post("/taxonomy/{kind}")
def create_kb_taxonomy_item(
    kind: str,
    payload: Dict[str, Any],
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    headers = build_kbm_headers(user)
    with httpx.Client(timeout=8.0) as client:
        r = client.post(f"{KBM_BASE_URL}/kb/v2/taxonomy/{kind}", headers=headers, json=payload)
        return _handle_kbm_error(r)


@router.patch("/taxonomy/{kind}/{item_id}")
def update_kb_taxonomy_item(
    kind: str,
    item_id: int,
    payload: Dict[str, Any],
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    headers = build_kbm_headers(user)
    with httpx.Client(timeout=8.0) as client:
        r = client.patch(f"{KBM_BASE_URL}/kb/v2/taxonomy/{kind}/{item_id}", headers=headers, json=payload)
        return _handle_kbm_error(r)


@router.delete("/taxonomy/{kind}/{item_id}")
def deprecate_kb_taxonomy_item(
    kind: str,
    item_id: int,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    headers = build_kbm_headers(user)
    with httpx.Client(timeout=8.0) as client:
        r = client.delete(f"{KBM_BASE_URL}/kb/v2/taxonomy/{kind}/{item_id}", headers=headers)
        return _handle_kbm_error(r)


# --- Documents & Versions V2 Proxy ---

@router.get("/documents")
def list_kb_documents(
    domain_code: str = Query(default="ALL"),
    topic_code: str = Query(default="ALL"),
    knowledge_type_code: str = Query(default="ALL"),
    document_type_code: str = Query(default="ALL"),
    org_unit_code: str = Query(default="ALL"),
    applicability_code: str = Query(default="ALL"),
    security_code: str = Query(default="ALL"),
    status: str = Query(default="ALL"),
    effective_at: str = Query(default=""),
    q: str = Query(default=""),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    headers = build_kbm_headers(user)
    try:
        with httpx.Client(timeout=10.0) as client:
            r = client.get(
                f"{KBM_BASE_URL}/kb/v2/documents",
                headers=headers,
                params={
                    "domain_code": domain_code,
                    "topic_code": topic_code,
                    "knowledge_type_code": knowledge_type_code,
                    "document_type_code": document_type_code,
                    "org_unit_code": org_unit_code,
                    "applicability_code": applicability_code,
                    "security_code": security_code,
                    "status": status,
                    "effective_at": effective_at,
                    "q": q,
                },
            )
            return _handle_kbm_error(r)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Không thể kết nối KBM Service: {exc}") from exc


@router.post("/documents")
def upload_kb_document(
    file: UploadFile = File(...),
    title: str = Form(default=""),
    doc_code: str = Form(default=""),
    document_type_code: str = Form(default=""),
    knowledge_type_code: str = Form(default=""),
    security_code: str = Form(default="PUBLIC"),
    source_type: str = Form(default="UPLOAD"),
    domain_codes: str = Form(default=""),
    topic_codes: str = Form(default=""),
    owner_unit_code: str = Form(default="TOAN_HANG"),
    units_json: str = Form(default=""),
    applicability_codes: str = Form(default=""),
    access_rules_json: str = Form(default=""),
    chunk_mode: str = Form(default="HYBRID"),
    language: str = Form(default=""),
    issued_at: str = Form(default=""),
    effective_from: str = Form(default=""),
    effective_to: str = Form(default=""),
    tags: str = Form(default=""),
    confirm_metadata: bool = Form(default=False),
    auto_activate: bool = Form(default=True),
    allow_duplicate: bool = Form(default=False),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    headers = build_kbm_headers(user)
    raw = file.file.read()
    files = {"file": (file.filename or "document.pdf", raw, file.content_type or "application/pdf")}
    data = {
        "title": title,
        "doc_code": doc_code,
        "document_type_code": document_type_code,
        "knowledge_type_code": knowledge_type_code,
        "security_code": security_code,
        "source_type": source_type,
        "domain_codes": domain_codes,
        "topic_codes": topic_codes,
        "owner_unit_code": owner_unit_code,
        "units_json": units_json,
        "applicability_codes": applicability_codes,
        "access_rules_json": access_rules_json,
        "chunk_mode": chunk_mode,
        "language": language,
        "issued_at": issued_at,
        "effective_from": effective_from,
        "effective_to": effective_to,
        "tags": tags,
        "confirm_metadata": str(confirm_metadata).lower(),
        "auto_activate": str(auto_activate).lower(),
        "allow_duplicate": str(allow_duplicate).lower(),
    }
    try:
        with httpx.Client(timeout=90.0) as client:
            r = client.post(f"{KBM_BASE_URL}/kb/v2/documents", headers=headers, files=files, data=data)
            return _handle_kbm_error(r)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Lỗi tải tài liệu lên KBM: {exc}") from exc


@router.get("/documents/{doc_id}/versions")
def list_kb_document_versions(
    doc_id: int,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    headers = build_kbm_headers(user)
    with httpx.Client(timeout=10.0) as client:
        r = client.get(f"{KBM_BASE_URL}/kb/v2/documents/{doc_id}/versions", headers=headers)
        return _handle_kbm_error(r)


@router.post("/documents/{doc_id}/versions")
def create_kb_document_version(
    doc_id: int,
    file: UploadFile = File(...),
    chunk_mode: str = Form(default="HYBRID"),
    issued_at: str = Form(default=""),
    effective_from: str = Form(default=""),
    effective_to: str = Form(default=""),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    headers = build_kbm_headers(user)
    raw = file.file.read()
    files = {"file": (file.filename or "document.pdf", raw, file.content_type or "application/pdf")}
    data = {
        "chunk_mode": chunk_mode,
        "issued_at": issued_at,
        "effective_from": effective_from,
        "effective_to": effective_to,
    }
    try:
        with httpx.Client(timeout=90.0) as client:
            r = client.post(f"{KBM_BASE_URL}/kb/v2/documents/{doc_id}/versions", headers=headers, files=files, data=data)
            return _handle_kbm_error(r)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Lỗi cập nhật phiên bản tài liệu: {exc}") from exc


def _hub_document(user: Any, doc_id: int) -> Optional[Dict[str, Any]]:
    """Hub documents cited by the AI are served from the Hub, under the Hub's permissions."""
    u = user.model_dump() if hasattr(user, "model_dump") else dict(user)
    try:
        return get_kbm_svc().get_indexed_document(u, doc_id)
    except (PermissionError, LookupError) as exc:
        raise HTTPException(status_code=404, detail="Không tìm thấy văn bản hoặc bạn không có quyền xem.") from exc


@router.get("/documents/{doc_id}/chunks")
def preview_kb_chunks(
    doc_id: int,
    version_id: Optional[int] = Query(default=None),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    hub_doc = _hub_document(user, doc_id)
    if hub_doc:
        return {"document": hub_doc["document"], "chunks": hub_doc["chunks"], "total": len(hub_doc["chunks"])}
    headers = build_kbm_headers(user)
    params = {"version_id": version_id} if version_id is not None else {}
    with httpx.Client(timeout=10.0) as client:
        r = client.get(f"{KBM_BASE_URL}/kb/v2/documents/{doc_id}/chunks", headers=headers, params=params)
        return _handle_kbm_error(r)


@router.patch("/documents/{doc_id}")
def update_kb_document(
    doc_id: int,
    payload: Dict[str, Any],
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    headers = build_kbm_headers(user)
    with httpx.Client(timeout=10.0) as client:
        r = client.patch(f"{KBM_BASE_URL}/kb/v2/documents/{doc_id}", headers=headers, json=payload)
        return _handle_kbm_error(r)


@router.post("/documents/{doc_id}/approve")
def approve_kb_document(
    doc_id: int,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    headers = build_kbm_headers(user)
    with httpx.Client(timeout=10.0) as client:
        r = client.post(f"{KBM_BASE_URL}/kb/v2/documents/{doc_id}/approve", headers=headers)
        return _handle_kbm_error(r)


@router.get("/documents/{doc_id}/file")
def download_kb_file(
    doc_id: int,
    version_id: Optional[int] = Query(default=None),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Response:
    hub_doc = _hub_document(user, doc_id)
    if hub_doc:
        return Response(
            content=hub_doc["data"],
            media_type=hub_doc["document"]["mime_type"],
            headers={"Content-Disposition": f"inline; filename*=UTF-8''{quote(hub_doc['document']['file_name'])}"},
        )
    headers = build_kbm_headers(user)
    params = {"version_id": version_id} if version_id is not None else {}
    with httpx.Client(timeout=20.0) as client:
        r = client.get(f"{KBM_BASE_URL}/kb/v2/documents/{doc_id}/file", headers=headers, params=params)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail="Không thể tải tệp từ KBM.")
        return Response(
            content=r.content,
            media_type=r.headers.get("content-type", "application/pdf"),
            headers={"Content-Disposition": r.headers.get("content-disposition", "inline")},
        )


@router.delete("/documents/{doc_id}")
def delete_kb_document(
    doc_id: int,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    headers = build_kbm_headers(user)
    with httpx.Client(timeout=10.0) as client:
        r = client.delete(f"{KBM_BASE_URL}/kb/v2/documents/{doc_id}", headers=headers)
        return _handle_kbm_error(r)


class KbFeedbackPayload(BaseModel):
    query_text: str = ""
    chunk_ids: list[int] = []
    rating: str
    comment: str = ""
    agent_id: str = ""


@router.post("/feedback")
def submit_kb_feedback(
    payload: KbFeedbackPayload,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    headers = build_kbm_headers(user)
    with httpx.Client(timeout=8.0) as client:
        r = client.post(f"{KBM_BASE_URL}/kb/v2/feedback", headers=headers, json=payload.model_dump())
        return _handle_kbm_error(r)


@router.get("/audit")
def list_kb_audit(
    limit: int = Query(default=40, ge=1, le=200),
    consumer_app_id: str = Query(default=""),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    headers = build_kbm_headers(user)
    params: Dict[str, Any] = {"limit": limit}
    if consumer_app_id:
        params["consumer_app_id"] = consumer_app_id
    with httpx.Client(timeout=8.0) as client:
        r = client.get(f"{KBM_BASE_URL}/kb/v2/audit", headers=headers, params=params)
        return _handle_kbm_error(r)


class KbChatTurn(BaseModel):
    role: str = "user"
    content: str = ""


class KbChatRequest(BaseModel):
    doc_id: Optional[int] = None
    query: str = Field(..., min_length=1, max_length=1200)
    history: List[KbChatTurn] = Field(default_factory=list)
    domain_code: Optional[str] = None
    topic_code: Optional[str] = None
    include_historical: bool = False
    effective_at: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=8)


@router.get("/traces/{trace_id}")
def get_kb_turn_trace(
    trace_id: str,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    role = str(getattr(user, "role_name", "") or (user.get("role_name") if isinstance(user, dict) else "")).upper()
    if role != "HO_ADMIN":
        raise HTTPException(status_code=403, detail="FORBIDDEN: Chỉ Quản trị Hội sở (HO_ADMIN) mới được xem AI turn trace.")
    row = get_turn_trace(trace_id)
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy trace_id.")
    return {"trace": row}


@router.post("/chat")
def chat_with_kb(
    payload: KbChatRequest,
    request: Request,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """Direct RAG Q&A Chatbot inside Knowledge Base — strictly ACL-filtered via KBM Platform (:8100)."""
    qa_svc = _kb_qa_svc or KbQaService()
    trace_id = str(getattr(request.state, "trace_id", "") or "")
    res = qa_svc.answer_question(
        query=payload.query.strip(),
        user=user,
        history=[t.model_dump() for t in (payload.history or [])],
        doc_id=payload.doc_id,
        domain_code=payload.domain_code,
        topic_code=payload.topic_code,
        include_historical=payload.include_historical,
        effective_at=payload.effective_at,
        top_k=payload.top_k,
        trace_id=trace_id,
    )
    if res.get("status") == "UNAVAILABLE":
        raise HTTPException(status_code=503, detail=res.get("error") or "Kho tri thức hiện chưa sẵn sàng để tra cứu.")
    return {
        "answer": res["answer"],
        "citations": res.get("citations") or [],
        "latency_ms": res.get("latency_ms", 1),
        "abstained": bool(res.get("abstained", False)),
        "trace_id": res.get("trace_id", trace_id),
    }


def operation(*args, **kwargs):
    try:
        return _handle_kbm_error(kbm_operation(*args, **kwargs))
    except httpx.HTTPError:
        raise HTTPException(503, "Không kết nối được dịch vụ tri thức")


@router.get("/groups", response_model=list[GroupDTO])
def groups(user=Depends(admin)):
    return operation("groups", user)


@router.put("/groups", response_model=OperationDTO)
def set_group(body: GroupDTO, user=Depends(admin)):
    return operation("groups", user, "PUT", body.model_dump())


@router.get("/grants", response_model=list[GrantDTO])
def grants(user=Depends(admin)):
    return operation("grants", user)


@router.put("/grants", response_model=OperationDTO)
def set_grant(body: GrantDTO, user=Depends(admin)):
    return operation("grants", user, "PUT", body.model_dump())


@router.get("/effective-access", response_model=list[AccessDTO])
def access(target: str, doc_id: int, agent_id: str = "", user=Depends(admin)):
    with pg_connect() as db:
        subject = db.execute(
            """SELECT g.username,g.role_name,g.org_unit_codes,g.can_read_confidential
            FROM data_grant g JOIN app_users u USING(username) WHERE g.username=%s AND u.is_active=1""",
            (target,),
        ).fetchone()
        if not subject:
            raise HTTPException(404, "Không tìm thấy tài khoản hoạt động")
        scope = None
        if agent_id:
            agent = db.execute(
                """SELECT kb_scope FROM ai_agents a WHERE agent_id=%s
                AND (status='PUBLISHED' OR created_by=%s)
                AND tools_json::jsonb ? 'policy_rag_search'
                AND NOT EXISTS(SELECT FROM ai_tools t WHERE NOT enabled AND a.tools_json::jsonb ? t.code)""",
                (agent_id, target),
            ).fetchone()
            if not agent:
                raise HTTPException(
                    409, "Agent không khả dụng hoặc thiếu công cụ tra cứu"
                )
            scope = agent["kb_scope"]
    return operation(
        "effective-access", subject, params={"doc_id": doc_id}, scope=scope
    )


@router.get("/ingestion/sources", response_model=list[SourceDTO])
def sources(user=Depends(admin)):
    return operation("ingestion/sources", user)


@router.get("/ingestion/jobs", response_model=list[JobDTO])
def jobs(user=Depends(admin)):
    return operation("ingestion/jobs", user)


@router.get("/ingestion/runs", response_model=list[RunDTO])
def runs(user=Depends(admin)):
    return operation("ingestion/runs", user)


@router.get("/ingestion/pipeline", response_model=SourceDTO)
def pipeline(user=Depends(admin)):
    return operation("ingestion/pipeline", user)


@router.put("/ingestion/pipeline", response_model=OperationDTO)
def configure_pipeline(body: dict, user=Depends(admin)):
    return operation("ingestion/pipeline", user, "PUT", body)


@router.post("/ingestion/runs", response_model=OperationDTO)
def start_run(user=Depends(admin)):
    return operation("ingestion/runs", user, "POST")


@router.post("/ingestion/jobs/{job_id}/retry", response_model=OperationDTO)
def retry_job(job_id: int, user=Depends(admin)):
    return operation(f"ingestion/jobs/{job_id}/retry", user, "POST")


@router.get("/ingestion/config")
def get_ingestion_config(user=Depends(admin)):
    with pg_connect() as db:
        row = db.execute(
            "SELECT value FROM ai_settings WHERE key='ingestion_config'"
        ).fetchone()
    val = row["value"] if row and isinstance(row["value"], dict) else {}
    return {
        "sources": val.get("sources") if isinstance(val.get("sources"), list) else [],
        "pipeline": val.get("pipeline") if isinstance(val.get("pipeline"), dict) else {},
    }


@router.put("/ingestion/config", response_model=OperationDTO)
def save_ingestion_config(body: dict, user=Depends(admin)):
    from routers.operations import save as save_setting

    clean = {
        "sources": body.get("sources") if isinstance(body.get("sources"), list) else [],
        "pipeline": body.get("pipeline") if isinstance(body.get("pipeline"), dict) else {},
    }
    return save_setting("ingestion_config", clean, user)
