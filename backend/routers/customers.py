"""Executive Dashboard, Customer List, Customer 360, Bulk Actions, and CSV Export endpoints."""

from __future__ import annotations

from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from app.modules.customers.action_catalog import list_actions
from app.modules.customers.offer_catalog import load_offer_catalog
from deps.auth_deps import get_current_user, require_capability
from schemas.requests import (
    BulkAssignRmRequest,
    BulkNoteRequest,
    CarePlanRequest,
    CloseIncidentRequest,
    ConsentUpdateRequest,
    FollowUpRequest,
    ResolveRetainedRequest,
)
from schemas.responses import CurrentUserDTO, CustomerListResponseDTO, DecisionHistoryDTO
from services.db import pg_connect


def create_customers_router(data_svc: Any) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["Dashboard & Customers"])

    @router.get("/dashboard")
    def get_dashboard(
        period: str = Query("12/2026"),
        branch_id: str = Query("ALL"),
        branch_ids: Optional[str] = Query(None),
        region: str = Query("ALL"),
        user: CurrentUserDTO = Depends(get_current_user),
    ):
        return data_svc.get_dashboard(
            user.username,
            period=period,
            branch_id=branch_id,
            branch_ids=branch_ids,
            region=region,
        )

    @router.get("/dashboard/export")
    def export_dashboard(
        period: str = Query("12/2026"),
        branch_id: str = Query("ALL"),
        user: CurrentUserDTO = Depends(get_current_user),
    ):
        csv_bytes = data_svc.export_dashboard_csv(user.username, period=period, branch_id=branch_id)
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="vietabank_dashboard_{branch_id}_{period.replace("/", "-")}.csv"'},
        )

    @router.get("/customers", response_model=CustomerListResponseDTO)
    def list_customers(
        search: str = Query(""),
        segment: str = Query("ALL"),
        nba: str = Query("ALL"),
        branch_id: str = Query("ALL"),
        rm_name: str = Query("ALL"),
        care_status: str = Query("ALL"),
        suppressed_only: bool = Query(False),
        page: Optional[int] = Query(None, ge=1),
        page_size: Optional[int] = Query(None, ge=1, le=200),
        user: CurrentUserDTO = Depends(get_current_user),
    ):
        return data_svc.list_customers(
            username=user.username,
            search=search,
            segment=segment,
            nba=nba,
            branch_id=branch_id,
            rm_name=rm_name,
            care_status=care_status,
            suppressed_only=suppressed_only,
            page=page,
            page_size=page_size,
        )

    @router.get("/customers/export")
    def export_customers(
        cifs: str = Query(""),
        search: str = Query(""),
        segment: str = Query("ALL"),
        branch_id: str = Query("ALL"),
        rm_name: str = Query("ALL"),
        care_status: str = Query("ALL"),
        suppressed_only: bool = Query(False),
        user: CurrentUserDTO = Depends(get_current_user),
    ):
        cif_list = [c.strip() for c in cifs.split(",") if c.strip()] if cifs else None
        csv_bytes = data_svc.export_customers_csv(
            username=user.username,
            cifs=cif_list,
            search=search,
            segment=segment,
            branch_id=branch_id,
            rm_name=rm_name,
            care_status=care_status,
            suppressed_only=suppressed_only,
        )
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="vietabank_customers.csv"'},
        )

    @router.post("/customers/bulk-note")
    def bulk_note(
        req: BulkNoteRequest,
        user: CurrentUserDTO = Depends(
            require_capability("create_smart_note", "Vai trò của bạn không có quyền ghi chú hàng loạt.")
        ),
    ):
        return data_svc.bulk_note(req.cifs, req.note, user.username)

    @router.post("/customers/bulk-assign-rm")
    def bulk_assign_rm(
        req: BulkAssignRmRequest,
        user: CurrentUserDTO = Depends(
            require_capability("manage_branch_users", "Chỉ Quản trị Hội sở hoặc Quản lý Chi nhánh mới có quyền phân bổ lại RM.")
        ),
    ):
        return data_svc.bulk_assign_rm(req.cifs, req.rm_name, user.username)

    @router.post("/customers/reevaluate-due")
    def reevaluate_due_customers(
        user: CurrentUserDTO = Depends(
            require_capability("manage_kb", "Chỉ Quản trị hoặc Quản lý có quyền chạy đánh giá lại định kỳ.")
        ),
    ):
        return data_svc.events.run_scheduled_sweep()

    @router.get("/customers/{cif}")
    def get_customer(cif: str, user: CurrentUserDTO = Depends(get_current_user)):
        detail, err = data_svc.get_customer_detail(cif, user.username, record_decision=True)
        if err == "NOT_FOUND":
            raise HTTPException(status_code=404, detail=f"Không tìm thấy khách hàng CIF {cif}")
        if err and err.startswith("FORBIDDEN"):
            raise HTTPException(status_code=403, detail=err)
        return detail

    @router.get("/customers/{cif}/decisions", response_model=DecisionHistoryDTO)
    def get_decisions(
        cif: str, limit: int = Query(20, ge=1, le=100), user: CurrentUserDTO = Depends(get_current_user)
    ):
        decisions, err = data_svc.customers.decision_history(cif, user.username, limit)
        if err:
            raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ trong phạm vi truy cập.")
        return {"decisions": decisions}

    @router.get("/customers/{cif}/decisions/{decision_id}/replay")
    def replay_customer_decision(
        cif: str, decision_id: str, user: CurrentUserDTO = Depends(get_current_user)
    ):
        replayed, err = data_svc.customers.replay_decision(cif, decision_id, user.username)
        if err:
            raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi quyết định trong phạm vi truy cập.")
        return replayed

    @router.post("/customers/{cif}/care-plan")
    def create_care_plan(
        cif: str,
        req: CarePlanRequest,
        user: CurrentUserDTO = Depends(
            require_capability("create_smart_note", "Vai trò của bạn không có quyền tạo kế hoạch chăm sóc.")
        ),
    ):
        res, err = data_svc.create_care_plan(cif, user.username, req.title, req.steps)
        if err:
            code = 403 if err.startswith("FORBIDDEN") else 400
            raise HTTPException(status_code=code, detail=err)
        return {"care_plan": res}

    @router.post("/customers/{cif}/incidents/close")
    def close_incident(
        cif: str,
        req: CloseIncidentRequest,
        user: CurrentUserDTO = Depends(
            require_capability("close_incident", "Vai trò của bạn không có quyền đóng phiếu sự cố.")
        ),
    ):
        res, err = data_svc.close_incident(
            cif=cif,
            ticket_id=req.ticket_id,
            resolution_note=req.resolution_note,
            cooling_off_passed=bool(req.cooling_off_passed),
            username=user.username,
        )
        if err:
            code = 403 if err.startswith("FORBIDDEN") else 404 if err.startswith("NOT_FOUND") else 400
            raise HTTPException(status_code=code, detail=err)
        return res

    @router.post("/customers/{cif}/cards/{card_id}/resolve-retained")
    def resolve_retained(
        cif: str, card_id: str, req: ResolveRetainedRequest,
        user: CurrentUserDTO = Depends(require_capability("close_incident", "Không có quyền xử lý thẻ bị giữ.")),
    ):
        res, err = data_svc.resolve_retained(cif, card_id, req.resolution, req.note, user.username)
        if err:
            code = 403 if err.startswith("FORBIDDEN") else 404 if err.startswith("NOT_FOUND") else 400
            raise HTTPException(status_code=code, detail=err)
        return res

    @router.get("/catalog/actions")
    def get_action_catalog(user: CurrentUserDTO = Depends(get_current_user)):
        return {"actions": list_actions()}

    @router.get("/catalog/offers")
    def get_offer_catalog(user: CurrentUserDTO = Depends(get_current_user)):
        with pg_connect() as conn:
            return {"offers": load_offer_catalog(conn)}

    @router.get("/customers/{cif}/consent")
    def get_customer_consent(cif: str, user: CurrentUserDTO = Depends(get_current_user)):
        res, err = data_svc.get_consent(cif, user.username)
        if err == "NOT_FOUND":
            raise HTTPException(status_code=404, detail=f"Không tìm thấy khách hàng CIF {cif}")
        if err and err.startswith("FORBIDDEN"):
            raise HTTPException(status_code=403, detail=err)
        return res

    @router.post("/customers/{cif}/consent")
    def update_customer_consent(
        cif: str,
        req: ConsentUpdateRequest,
        user: CurrentUserDTO = Depends(
            require_capability("create_smart_note", "Vai trò của bạn không có quyền cập nhật đồng ý liên hệ.")
        ),
    ):
        res, err = data_svc.update_consent(cif, req.model_dump(), user.username)
        if err:
            code = 403 if err.startswith("FORBIDDEN") else 404 if err.startswith("NOT_FOUND") else 400
            raise HTTPException(status_code=code, detail=err)
        return {"consent": res}

    @router.post("/customers/{cif}/follow-up")
    def record_followup(
        cif: str,
        req: FollowUpRequest,
        user: CurrentUserDTO = Depends(
            require_capability("close_incident", "Vai trò của bạn không có quyền ghi nhận cuộc gọi hỏi thăm.")
        ),
    ):
        res, err = data_svc.record_followup(cif, req.satisfied, req.note, user.username)
        if err:
            code = 403 if err.startswith("FORBIDDEN") else 404 if err.startswith("NOT_FOUND") else 400
            raise HTTPException(status_code=code, detail=err)
        return res

    return router
