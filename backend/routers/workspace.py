"""RM Copilot, Smart Note AI, RM Portfolio, AI Performance, and Leads endpoints."""

from __future__ import annotations

from typing import Any, Optional
from fastapi import APIRouter, HTTPException, Query

from schemas.requests import (
    ChatRequest,
    CreateLeadRequest,
    SmartNoteAnalyzeRequest,
    SmartNoteSaveRequest,
    WorkQueueUpdateRequest,
)


def create_workspace_router(data_svc: Any, ai_svc: Any) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["RM Workspace & Analytics"])

    @router.post("/chat")
    def chat_ai(req: ChatRequest):
        detail, err = data_svc.get_customer_detail(req.cif, req.username)
        if err == "NOT_FOUND":
            raise HTTPException(status_code=404, detail=f"Không tìm thấy khách hàng CIF {req.cif}")
        if err and err.startswith("FORBIDDEN"):
            raise HTTPException(status_code=403, detail=err)
        resp = ai_svc.answer(req.question, detail)
        data_svc.log_ai_event(
            "COPILOT_CHAT",
            req.cif,
            req.username,
            latency_ms=int(resp.get("latency_ms") or 0),
            ai_mode=str(resp.get("ai_mode") or "LOCAL_RAG_FALLBACK"),
            product_code=detail["profile"].get("next_best_offer_code"),
            accepted=1,
        )
        return resp

    @router.post("/smart-notes/analyze")
    def analyze_smart_note(req: SmartNoteAnalyzeRequest):
        detail, err = data_svc.get_customer_detail(req.cif, req.username)
        if err == "NOT_FOUND":
            raise HTTPException(status_code=404, detail=f"Không tìm thấy khách hàng CIF {req.cif}")
        if err and err.startswith("FORBIDDEN"):
            raise HTTPException(status_code=403, detail=err)
        res = ai_svc.analyze_smart_note(req.raw_content, detail)
        data_svc.log_ai_event(
            "SMART_NOTE_ANALYZE",
            req.cif,
            req.username,
            latency_ms=int(res.get("latency_ms") or 0),
            ai_mode=str(res.get("ai_mode") or "LOCAL_RAG_FALLBACK"),
            product_code=detail["profile"].get("next_best_offer_code"),
            accepted=1,
        )
        return res

    @router.get("/smart-notes")
    def list_smart_notes(
        username: str = Query("admin_vietabank"),
        cif: Optional[str] = Query(None),
    ):
        return {"notes": data_svc.list_smart_notes(username, cif=cif)}

    @router.post("/smart-notes")
    def save_smart_note(req: SmartNoteSaveRequest):
        note, err = data_svc.save_smart_note(req.model_dump(), req.username)
        if err:
            code = 403 if err.startswith("FORBIDDEN") else 400
            raise HTTPException(status_code=code, detail=err)
        return {"note": note}

    @router.get("/rm-portfolio")
    def get_rm_portfolio(
        username: str = Query("admin_vietabank"),
        product: str = Query("ALL"),
        priority: str = Query("ALL"),
        search: str = Query(""),
    ):
        return data_svc.get_rm_portfolio(
            username=username,
            product_filter=product,
            priority_filter=priority,
            search=search,
        )

    @router.patch("/rm-portfolio/work-queue")
    def update_work_queue(req: WorkQueueUpdateRequest):
        return data_svc.update_work_queue_status(req.item_key, req.cif, req.status, req.username)

    @router.get("/ai-performance")
    def get_ai_performance(
        username: str = Query("admin_vietabank"),
        date_range: str = Query("7d"),
        branch_id: str = Query("ALL"),
    ):
        return data_svc.get_ai_performance(
            username=username,
            date_range=date_range,
            branch_filter=branch_id,
        )

    @router.get("/leads")
    def list_leads(username: str = Query("admin_vietabank")):
        return {"leads": data_svc.list_leads(username)}

    @router.post("/leads")
    def create_lead(req: CreateLeadRequest):
        lead, err = data_svc.create_lead(
            cif=req.cif,
            username=req.username,
            product_code=req.product_code,
            product_name=req.product_name,
            notes=req.notes,
        )
        if err:
            if err.startswith("FORBIDDEN"):
                code = 403
                detail = err
            elif err.startswith("CONFLICT:"):
                code = 409
                detail = err.replace("CONFLICT:", "", 1).strip()
            else:
                code = 400
                detail = err
            raise HTTPException(status_code=code, detail=detail)
        return {"lead": lead, "warning": lead.get("contact_warning")}

    @router.delete("/leads/{lead_id}")
    def delete_lead(lead_id: str, username: str = Query("admin_vietabank")):
        ok = data_svc.delete_lead(lead_id, username=username)
        if not ok:
            raise HTTPException(status_code=404, detail="Không tìm thấy Lead")
        return {"deleted": True}

    return router
