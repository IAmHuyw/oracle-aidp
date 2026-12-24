"""FastAPI HTTP routes for KBM V2 Search & Feedback feature (/kb/v2/search, /kb/v2/feedback)."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, Header

from app.database.security import require_external_owner, verify_service_context
from app.features.search import service
from app.features.search.schema import FeedbackRequest, SearchRequest, SearchResponseDTO

router = APIRouter(prefix="/kb/v2", tags=["RAG Search & Feedback V2"])


@router.post("/search", response_model=SearchResponseDTO)
def search_view(
    payload: SearchRequest,
    x_trace_id: str = Header(default=""),
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> SearchResponseDTO:
    if payload.external_refs or payload.external_only:
        require_external_owner(ctx)
    res = service.search_knowledge(
        query=payload.query,
        username=ctx["username"],
        role=ctx["role"],
        user_departments=ctx["user_departments"],
        can_read_confidential=ctx["can_read_confidential"],
        consumer_app=ctx.get("consumer_app"),
        agent_id=payload.agent_id,
        agent_departments=ctx["agent_departments"],
        agent_domains=ctx.get("agent_domains"),
        agent_scopes=ctx.get("agent_scopes"),
        filters=payload.filters.model_dump() if payload.filters else None,
        top_k=payload.top_k,
        external_refs=payload.external_refs,
        external_only=payload.external_only,
        expand_neighbors=payload.expand_neighbors,
        trace_id=(x_trace_id or "").strip(),
    )
    return SearchResponseDTO(**res)


@router.post("/feedback")
def submit_feedback_view(
    payload: FeedbackRequest,
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> Dict[str, Any]:
    row = service.submit_feedback(
        ctx,
        query_text=payload.query_text,
        chunk_ids=payload.chunk_ids,
        rating=payload.rating,
        comment=payload.comment,
        agent_id=payload.agent_id,
    )
    return {"ok": True, "feedback": row}
