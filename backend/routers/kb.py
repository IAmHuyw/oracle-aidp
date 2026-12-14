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
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from deps.auth_deps import get_current_user
from services.kbm_client import KBM_BASE_URL, build_kbm_headers, kbm_search
from services.privacy_gateway import scrub_for_llm

router = APIRouter(prefix="/api/kb", tags=["Knowledge Base (KBM V2 Proxy)"])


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
async def upload_kb_document(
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
    raw = await file.read()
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
async def create_kb_document_version(
    doc_id: int,
    file: UploadFile = File(...),
    chunk_mode: str = Form(default="HYBRID"),
    issued_at: str = Form(default=""),
    effective_from: str = Form(default=""),
    effective_to: str = Form(default=""),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    headers = build_kbm_headers(user)
    raw = await file.read()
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


@router.get("/documents/{doc_id}/chunks")
def preview_kb_chunks(
    doc_id: int,
    version_id: Optional[int] = Query(default=None),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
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
    query: str = Field(..., min_length=1, max_length=1200)
    history: List[KbChatTurn] = Field(default_factory=list)
    domain_code: Optional[str] = None
    topic_code: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=8)


def _call_gemini_kb_qa(system_prompt: str, user_prompt: str) -> Optional[str]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    raw_payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1024},
    }
    payload, privacy = scrub_for_llm(raw_payload)
    try:
        with httpx.Client(timeout=28.0) as client:
            resp = client.post(
                url,
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                return None
            parts = candidates[0].get("content", {}).get("parts") or []
            text = "".join(str(p.get("text") or "") for p in parts if not p.get("thought")).strip()
            return privacy.detokenize(text, allow_restore=True) if text else None
    except Exception:
        return None


@router.post("/chat")
def chat_with_kb(
    payload: KbChatRequest,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """Direct RAG Q&A Chatbot inside Knowledge Base — strictly ACL-filtered via KBM Platform (:8100)."""
    t0 = time.perf_counter()
    filters: Dict[str, Any] = {}
    if payload.domain_code and payload.domain_code.upper() != "ALL":
        filters["domain_codes"] = [payload.domain_code.strip().upper()]
    if payload.topic_code and payload.topic_code.upper() != "ALL":
        filters["topic_codes"] = [payload.topic_code.strip().upper()]

    search_res = kbm_search(
        user=user,
        query=payload.query.strip(),
        top_k=payload.top_k,
        agent_id="kb_chatbot",
        filters=filters or None,
    )
    if search_res is None:
        raise HTTPException(status_code=503, detail="Kho tri thức hiện chưa sẵn sàng để tra cứu.")

    hits = search_res.get("hits") or []
    if not hits:
        return {
            "answer": (
                "Mình chưa tìm thấy quy định hoặc tài liệu phù hợp với câu hỏi này "
                "trong phạm vi văn bản bạn được phép truy cập. Bạn thử đổi từ khóa hoặc tìm trên toàn kho nhé."
            ),
            "citations": [],
            "latency_ms": max(1, int((time.perf_counter() - t0) * 1000)),
        }

    context_blocks = []
    for idx, h in enumerate(hits, 1):
        context_blocks.append(
            f"[Nguồn {idx}] {h.get('doc_code', '')} — {h.get('title', '')} "
            f"(Mục: {h.get('section_title', '')} · Trang {h.get('page', 1)})\n"
            f"{(h.get('full_content') or h.get('snippet') or '')[:1500]}"
        )
    context_text = "\n\n---\n\n".join(context_blocks)

    history_lines = []
    for turn in (payload.history or [])[-4:]:
        who = "Người dùng" if turn.role == "user" else "Trợ lý"
        if turn.content.strip():
            history_lines.append(f"{who}: {turn.content.strip()[:400]}")
    history_text = ("\n".join(history_lines) + "\n\n") if history_lines else ""

    system_prompt = (
        "Bạn là Trợ lý Tra cứu Kho tri thức nội bộ của VietABank. "
        "CHỈ trả lời dựa trên các đoạn tài liệu được cung cấp bên dưới. "
        "Trình bày ngắn gọn, rõ ràng bằng tiếng Việt (dùng gạch đầu dòng nếu có nhiều ý). "
        "Luôn ghi rõ mã văn bản và số trang ở cuối ý trích dẫn, ví dụ: [KCNTT-1/2026 · tr.2]. "
        "Nếu tài liệu không có thông tin để trả lời chính xác, hãy nói rõ là không có trong tài liệu được cung cấp, tuyệt đối không suy đoán."
    )
    user_prompt = (
        f"{history_text}"
        f"Câu hỏi hiện tại: {payload.query.strip()}\n\n"
        f"=== TÀI LIỆU THAM KHẢO ĐƯỢC PHÉP TRUY CẬP ===\n{context_text}"
    )

    answer = _call_gemini_kb_qa(system_prompt, user_prompt)
    if not answer:
        # Clean deterministic fallback quoting top retrieved excerpts
        lines = ["Dựa trên các tài liệu phù hợp nhất trong kho tri thức:"]
        for h in hits[:3]:
            lines.append(f"- **{h.get('doc_code', '')} (tr.{h.get('page', 1)}):** {h.get('snippet', '')}")
        answer = "\n".join(lines)

    return {
        "answer": answer,
        "citations": hits,
        "latency_ms": max(1, int((time.perf_counter() - t0) * 1000)),
    }
