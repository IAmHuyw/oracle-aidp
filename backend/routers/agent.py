"""AI Agent endpoints: catalog, multi-turn chat with SQL/RAG trace, and telemetry feedback."""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Query

from schemas.requests import AgentChatRequest, AgentFeedbackRequest
from services.agent_service import VietABankAgentService


def create_agent_router(data_svc: Any, rag_svc: Any, ai_svc: Any) -> APIRouter:
    router = APIRouter(prefix="/api/agent", tags=["AI Agent"])
    agent_svc = VietABankAgentService(data_svc, rag_svc, ai_svc)

    @router.get("/catalog")
    def get_agent_catalog(username: str = Query("admin_vietabank")):
        return agent_svc.get_catalog(username)

    @router.post("/chat")
    def agent_chat(req: AgentChatRequest):
        return agent_svc.run_turn(
            question=req.question,
            username=req.username,
            agent_id=req.agent_id,
            active_cif=req.active_cif,
            history=req.history,
            enabled_tools=req.enabled_tools,
            session_id=req.session_id,
        )

    @router.delete("/session/{session_id}")
    def clear_agent_session(session_id: str, username: str = Query("admin_vietabank")):
        cleared = agent_svc.conv_mgr.clear_session(session_id, username)
        return {"ok": True, "cleared": cleared, "session_id": session_id}

    @router.post("/feedback")
    def agent_feedback(req: AgentFeedbackRequest):
        return data_svc.record_ai_feedback(req.event_id, req.rating, req.username)

    return router
