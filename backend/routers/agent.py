"""AI Agent endpoints: catalog, multi-turn chat with SQL/RAG trace, and telemetry feedback."""

from __future__ import annotations

from typing import Any
from deps.auth_deps import require_capability, get_current_user
from fastapi import Depends, APIRouter, HTTPException, Request

from schemas.requests import (
    AgentChatRequest,
    AgentFeedbackRequest,
    AgentPublishRequest,
    AgentUpsertRequest,
)
from schemas.responses import CurrentUserDTO
from services.agent_service import VietABankAgentService


def _raise_err(err: str) -> None:
    if err.startswith("FORBIDDEN"):
        raise HTTPException(status_code=403, detail=err)
    if err.startswith("NOT_FOUND"):
        raise HTTPException(status_code=404, detail=err)
    raise HTTPException(status_code=400, detail=err)


def create_agent_router(data_svc: Any, rag_svc: Any, ai_svc: Any) -> APIRouter:
    router = APIRouter(prefix="/api/agent", tags=["AI Agent"], dependencies=[Depends(get_current_user)])
    agent_svc = VietABankAgentService(data_svc, rag_svc, ai_svc)
    agent_owner = require_capability("manage_own_agent")

    @router.get("/catalog")
    def get_agent_catalog(user: CurrentUserDTO = Depends(get_current_user)):
        return agent_svc.get_catalog(user.username)

    @router.get("/agents")
    def list_agents(user: CurrentUserDTO = Depends(agent_owner)):
        return {
            "agents": agent_svc.registry.list_agents(user.username, include_drafts=True),
            "meta": agent_svc.registry.get_builder_meta(),
            "user_grant": data_svc.get_grant(user.username),
        }

    @router.post("/agents")
    def create_agent(req: AgentUpsertRequest, user: CurrentUserDTO = Depends(agent_owner)):
        ag, err = agent_svc.registry.create_agent(req.model_dump(), user.username)
        if err:
            _raise_err(err)
        return {"agent": ag}

    @router.put("/agents/{agent_id}")
    def update_agent(agent_id: str, req: AgentUpsertRequest, user: CurrentUserDTO = Depends(agent_owner)):
        ag, err = agent_svc.registry.update_agent(agent_id, req.model_dump(), user.username)
        if err:
            _raise_err(err)
        return {"agent": ag}

    @router.post("/agents/{agent_id}/publish")
    def publish_agent(agent_id: str, req: AgentPublishRequest, user: CurrentUserDTO = Depends(agent_owner)):
        ag, err = agent_svc.registry.toggle_publish(agent_id, req.status, user.username)
        if err:
            _raise_err(err)
        return {"agent": ag}

    @router.post("/agents/{agent_id}/clone")
    def clone_agent(agent_id: str, user: CurrentUserDTO = Depends(agent_owner)):
        ag, err = agent_svc.registry.clone_agent(agent_id, user.username)
        if err:
            _raise_err(err)
        return {"agent": ag}

    @router.delete("/agents/{agent_id}")
    def delete_agent(agent_id: str, user: CurrentUserDTO = Depends(agent_owner)):
        ok, err = agent_svc.registry.delete_agent(agent_id, user.username)
        if err:
            _raise_err(err)
        return {"deleted": ok, "agent_id": agent_id}

    @router.post("/chat")
    def agent_chat(req: AgentChatRequest, request: Request, user: CurrentUserDTO = Depends(get_current_user)):
        from services.gateway import gateway_agent
        token = gateway_agent.set(req.agent_id)
        try:
            return agent_svc.run_turn(
                question=req.question,
                username=user.username,
                agent_id=req.agent_id,
                active_cif=req.active_cif,
                history=req.history,
                enabled_tools=req.enabled_tools,
                session_id=req.session_id,
                trace_id=str(getattr(request.state, "trace_id", "") or ""),
            )
        finally:
            gateway_agent.reset(token)

    @router.delete("/session/{session_id}")
    def clear_agent_session(session_id: str, user: CurrentUserDTO = Depends(get_current_user)):
        cleared = agent_svc.conv_mgr.clear_session(session_id, user.username)
        return {"ok": True, "cleared": cleared, "session_id": session_id}

    @router.post("/feedback")
    def agent_feedback(req: AgentFeedbackRequest, user: CurrentUserDTO = Depends(get_current_user)):
        return data_svc.record_ai_feedback(req.event_id, req.rating, user.username)

    return router
