"""RM Copilot, Smart Note AI, RM Portfolio, AI Performance, Feedback, Alerts & Leads endpoints.

Upgraded to FastAPI DI (`Depends(get_current_user)`, `Depends(require_capability(...))`)
and strict Pydantic Response DTOs (`schemas/responses.py`).
"""

from __future__ import annotations

from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response

from deps.auth_deps import get_current_user, require_capability
from schemas.requests import (
    AlertStatusUpdateRequest,
    ChatRequest,
    CreateLeadRequest,
    LeadCallbackRequest,
    LeadStatusUpdateRequest,
    RecommendationFeedbackRequest,
    SimulateAlertRequest,
    SmartNoteAnalyzeRequest,
    SmartNoteSaveRequest,
    WorkQueueUpdateRequest,
)
from schemas.responses import (
    CurrentUserDTO,
    LeadListResponseDTO,
    LeadSingleResponseDTO,
    RecommendationFeedbackListDTO,
    RecommendationFeedbackResponseDTO,
    RmAlertListResponseDTO,
    RmAlertSingleResponseDTO,
)


def create_workspace_router(data_svc: Any, ai_svc: Any) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["RM Workspace & Analytics"])

    @router.post("/chat")
    def chat_ai(req: ChatRequest, request: Request, user: CurrentUserDTO = Depends(get_current_user)):
        detail, err = data_svc.get_customer_detail(req.cif, user.username)
        if err == "NOT_FOUND":
            raise HTTPException(status_code=404, detail=f"Không tìm thấy khách hàng CIF {req.cif}")
        if err and err.startswith("FORBIDDEN"):
            raise HTTPException(status_code=403, detail=err)
        resp = ai_svc.answer(
            req.question,
            detail,
            user=user.model_dump(),
            trace_id=getattr(request.state, "trace_id", ""),
        )
        data_svc.log_ai_event(
            "COPILOT_CHAT",
            req.cif,
            user.username,
            latency_ms=int(resp.get("latency_ms") or 0),
            ai_mode=str(resp.get("ai_mode") or "LOCAL_RAG_FALLBACK"),
            product_code=detail["profile"].get("next_best_offer_code"),
            accepted=1,
        )
        return resp

    @router.post("/smart-notes/analyze")
    def analyze_smart_note(
        req: SmartNoteAnalyzeRequest,
        user: CurrentUserDTO = Depends(
            require_capability("create_smart_note", "Vai trò của bạn chỉ có quyền đọc, không được tạo Smart Note.")
        ),
    ):
        detail, err = data_svc.get_customer_detail(req.cif, user.username)
        if err == "NOT_FOUND":
            raise HTTPException(status_code=404, detail=f"Không tìm thấy khách hàng CIF {req.cif}")
        if err and err.startswith("FORBIDDEN"):
            raise HTTPException(status_code=403, detail=err)
        res = ai_svc.analyze_smart_note(req.raw_content, detail)
        data_svc.log_ai_event(
            "SMART_NOTE_ANALYZE",
            req.cif,
            user.username,
            latency_ms=int(res.get("latency_ms") or 0),
            ai_mode=str(res.get("ai_mode") or "LOCAL_RAG_FALLBACK"),
            product_code=detail["profile"].get("next_best_offer_code"),
            accepted=1,
        )
        return res

    @router.get("/smart-notes")
    def list_smart_notes(
        cif: Optional[str] = Query(None),
        user: CurrentUserDTO = Depends(get_current_user),
    ):
        return {"notes": data_svc.list_smart_notes(user.username, cif=cif)}

    @router.post("/smart-notes")
    def save_smart_note(
        req: SmartNoteSaveRequest,
        user: CurrentUserDTO = Depends(
            require_capability("create_smart_note", "Vai trò của bạn chỉ có quyền đọc, không được lưu Smart Note.")
        ),
    ):
        note, err = data_svc.save_smart_note(req.model_dump(), user.username)
        if err:
            code = 403 if err.startswith("FORBIDDEN") else 400
            raise HTTPException(status_code=code, detail=err)
        return {"note": note}

    @router.get("/rm-portfolio")
    def get_rm_portfolio(
        product: str = Query("ALL"),
        priority: str = Query("ALL"),
        search: str = Query(""),
        user: CurrentUserDTO = Depends(get_current_user),
    ):
        return data_svc.get_rm_portfolio(
            username=user.username,
            product_filter=product,
            priority_filter=priority,
            search=search,
        )

    @router.get("/rm-portfolio/export")
    def export_rm_portfolio(
        product: str = Query("ALL"),
        priority: str = Query("ALL"),
        search: str = Query(""),
        section: str = Query("portfolio"),
        user: CurrentUserDTO = Depends(get_current_user),
    ):
        csv_bytes = data_svc.export_rm_portfolio_csv(
            username=user.username,
            product_filter=product,
            priority_filter=priority,
            search=search,
            section=section,
        )
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="vietabank_rm_{section}.csv"'},
        )

    @router.patch("/rm-portfolio/work-queue")
    def update_work_queue(
        req: WorkQueueUpdateRequest,
        user: CurrentUserDTO = Depends(
            require_capability("create_smart_note", "Vai trò của bạn chỉ có quyền đọc, không được cập nhật hàng đợi chăm sóc.")
        ),
    ):
        return data_svc.update_work_queue_status(req.item_key, req.cif, req.status, user.username)

    @router.get("/ai-performance")
    def get_ai_performance(
        date_range: str = Query("30d"),
        branch_id: str = Query("ALL"),
        product_code: str = Query("ALL"),
        segment: str = Query("ALL"),
        user: CurrentUserDTO = Depends(get_current_user),
    ):
        return data_svc.get_ai_performance(
            username=user.username,
            date_range=date_range,
            branch_filter=branch_id,
            product_code=product_code,
            segment=segment,
        )

    @router.get("/ai-performance/proposals")
    def get_ai_performance_proposals(
        date_range: str = Query("30d"),
        branch_id: str = Query("ALL"),
        product_code: str = Query("ALL"),
        segment: str = Query("ALL"),
        stage: str = Query("ALL"),
        rm_name: str = Query("ALL"),
        search: str = Query(""),
        user: CurrentUserDTO = Depends(get_current_user),
    ):
        return data_svc.get_ai_performance_proposals(
            username=user.username,
            date_range=date_range,
            branch_filter=branch_id,
            product_code=product_code,
            segment=segment,
            stage=stage,
            rm_name=rm_name,
            search=search,
        )

    @router.get("/ai-performance/export")
    def export_ai_performance(
        date_range: str = Query("7d"),
        branch_id: str = Query("ALL"),
        user: CurrentUserDTO = Depends(get_current_user),
    ):
        csv_bytes = data_svc.export_ai_performance_csv(
            username=user.username,
            date_range=date_range,
            branch_id=branch_id,
        )
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="vietabank_ai_performance_{branch_id}_{date_range}.csv"'},
        )

    @router.post("/recommendations/feedback", response_model=RecommendationFeedbackResponseDTO)
    def save_recommendation_feedback(
        req: RecommendationFeedbackRequest,
        user: CurrentUserDTO = Depends(
            require_capability("create_smart_note", "Vai trò của bạn chỉ có quyền đọc, không được phản hồi khuyến nghị.")
        ),
    ):
        fb, err = data_svc.save_recommendation_feedback(req.model_dump(), user.username)
        if err:
            code = 403 if err.startswith("FORBIDDEN") else 404 if err.startswith("NOT_FOUND") else 400
            raise HTTPException(status_code=code, detail=err)
        return {"feedback": fb}

    @router.get("/recommendations/feedback", response_model=RecommendationFeedbackListDTO)
    def list_recommendation_feedback(
        cif: Optional[str] = Query(None),
        user: CurrentUserDTO = Depends(get_current_user),
    ):
        return {"feedback": data_svc.list_recommendation_feedback(user.username, cif=cif)}

    @router.get("/alerts", response_model=RmAlertListResponseDTO)
    def list_alerts(user: CurrentUserDTO = Depends(get_current_user)):
        return data_svc.list_rm_alerts(user.username)

    @router.patch("/alerts/{alert_id}/status", response_model=RmAlertSingleResponseDTO)
    def update_alert_status(
        alert_id: str,
        req: AlertStatusUpdateRequest,
        user: CurrentUserDTO = Depends(require_capability("create_smart_note", "Không có quyền ghi cảnh báo.")),
    ):
        alert, err = data_svc.update_rm_alert_status(alert_id, req.status, user.username)
        if err:
            code = 403 if err.startswith("FORBIDDEN") else 404 if err.startswith("NOT_FOUND") else 400
            raise HTTPException(status_code=code, detail=err)
        return {"alert": alert}

    @router.post("/alerts/simulate", response_model=RmAlertSingleResponseDTO)
    def simulate_alert(
        req: SimulateAlertRequest,
        user: CurrentUserDTO = Depends(require_capability("create_smart_note", "Không có quyền ghi cảnh báo.")),
    ):
        alert, err = data_svc.simulate_rm_alert(user.username, event_type=req.event_type, cif=req.cif)
        if err:
            raise HTTPException(status_code=400, detail=err)
        return {"alert": alert}

    @router.get("/leads", response_model=LeadListResponseDTO)
    def list_leads(user: CurrentUserDTO = Depends(get_current_user)):
        return {"leads": data_svc.list_leads(user.username)}

    @router.get("/leads/export")
    def export_leads(
        status: str = Query("ALL"),
        branch_id: str = Query("ALL"),
        rm_name: str = Query("ALL"),
        search: str = Query(""),
        user: CurrentUserDTO = Depends(get_current_user),
    ):
        csv_bytes = data_svc.export_leads_csv(
            username=user.username,
            status_filter=status,
            branch_id=branch_id,
            rm_name=rm_name,
            search=search,
        )
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="vietabank_leads.csv"'},
        )

    @router.post("/leads", response_model=LeadSingleResponseDTO)
    def create_lead(
        req: CreateLeadRequest,
        user: CurrentUserDTO = Depends(
            require_capability("create_lead", "Vai trò của bạn không có quyền tạo Lead bán hàng.")
        ),
    ):
        lead, err = data_svc.create_lead(
            cif=req.cif,
            username=user.username,
            request_id=req.request_id,
            decision_id=req.decision_id,
            product_code=req.product_code,
            product_name=req.product_name,
            notes=req.notes,
            origin=req.origin,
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

    @router.get("/leads/{lead_id}/events")
    def get_lead_events(
        lead_id: str,
        user: CurrentUserDTO = Depends(get_current_user),
    ):
        res, err = data_svc.get_lead_events(lead_id, user.username)
        if err:
            code = 403 if err.startswith("FORBIDDEN") else 404 if err.startswith("NOT_FOUND") else 400
            raise HTTPException(status_code=code, detail=err)
        return res

    @router.put("/leads/{lead_id}/callback")
    def set_lead_callback(
        lead_id: str,
        req: LeadCallbackRequest,
        user: CurrentUserDTO = Depends(
            require_capability("create_lead", "Vai trò của bạn không có quyền đặt lịch gọi lại cho Lead.")
        ),
    ):
        lead, err = data_svc.set_lead_callback(lead_id, req.callback_at, req.note, username=user.username)
        if err:
            code = (
                403 if err.startswith("FORBIDDEN")
                else 404 if err.startswith("NOT_FOUND")
                else 409 if err.startswith("CONFLICT:")
                else 400
            )
            raise HTTPException(status_code=code, detail=err.replace("CONFLICT:", "", 1).strip())
        return {"lead": lead}

    @router.patch("/leads/{lead_id}/status", response_model=LeadSingleResponseDTO)
    def update_lead_status(
        lead_id: str,
        req: LeadStatusUpdateRequest,
        user: CurrentUserDTO = Depends(get_current_user),
    ):
        lead, err = data_svc.update_lead_status(
            lead_id,
            req.status,
            username=user.username,
            reason=req.reason,
            transaction_ref=req.transaction_ref,
            expected_version=req.expected_version,
        )
        if err:
            code = (
                403 if err.startswith("FORBIDDEN")
                else 404 if err.startswith("NOT_FOUND")
                else 409 if err.startswith("CONFLICT:")
                else 400
            )
            raise HTTPException(status_code=code, detail=err.replace("CONFLICT:", "", 1).strip())
        return {"lead": lead}

    @router.delete("/leads/{lead_id}")
    def delete_lead(
        lead_id: str,
        user: CurrentUserDTO = Depends(get_current_user),
    ):
        raise HTTPException(
            status_code=409,
            detail="Không được xóa Lead nghiệp vụ để đảm bảo kiểm toán KPI. Vui lòng dùng Đóng Lead (CLOSED) hoặc Đảo kết quả (REVERSED).",
        )

    return router
