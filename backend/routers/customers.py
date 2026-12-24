"""Executive Dashboard, Customer List, Customer 360, Bulk Actions, and CSV Export endpoints."""

from __future__ import annotations

from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from deps.auth_deps import get_current_user
from schemas.requests import (
    BulkAssignRmRequest,
    BulkNoteRequest,
    CarePlanRequest,
    CloseIncidentRequest,
)
from schemas.responses import CurrentUserDTO, CustomerListResponseDTO
from services.rbac import has_capability


def _require_cap(data_svc: Any, username: str, cap: str, msg: str) -> None:
    grant = data_svc.get_grant(username)
    if not has_capability(grant.get("role_name", ""), cap):
        raise HTTPException(status_code=403, detail=f"FORBIDDEN: {msg}")


def create_customers_router(data_svc: Any) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["Dashboard & Customers"])

    @router.get("/dashboard")
    def get_dashboard(
        username: str = Query("admin_vietabank"),
        period: str = Query("12/2026"),
        branch_id: str = Query("ALL"),
        branch_ids: Optional[str] = Query(None),
        region: str = Query("ALL"),
    ):
        return data_svc.get_dashboard(
            username,
            period=period,
            branch_id=branch_id,
            branch_ids=branch_ids,
            region=region,
        )

    @router.get("/dashboard/export")
    def export_dashboard(
        username: str = Query("admin_vietabank"),
        period: str = Query("12/2026"),
        branch_id: str = Query("ALL"),
    ):
        csv_bytes = data_svc.export_dashboard_csv(username, period=period, branch_id=branch_id)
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
        username: str = Query("admin_vietabank"),
        cifs: str = Query(""),
        search: str = Query(""),
        segment: str = Query("ALL"),
        branch_id: str = Query("ALL"),
        rm_name: str = Query("ALL"),
        care_status: str = Query("ALL"),
        suppressed_only: bool = Query(False),
    ):
        cif_list = [c.strip() for c in cifs.split(",") if c.strip()] if cifs else None
        csv_bytes = data_svc.export_customers_csv(
            username=username,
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
    def bulk_note(req: BulkNoteRequest):
        _require_cap(data_svc, req.username, "create_smart_note", "Vai trò của bạn không có quyền ghi chú hàng loạt.")
        return data_svc.bulk_note(req.cifs, req.note, req.username)

    @router.post("/customers/bulk-assign-rm")
    def bulk_assign_rm(req: BulkAssignRmRequest):
        _require_cap(data_svc, req.username, "manage_branch_users", "Chỉ Quản trị Hội sở hoặc Quản lý Chi nhánh mới có quyền phân bổ lại RM.")
        return data_svc.bulk_assign_rm(req.cifs, req.rm_name, req.username)

    @router.get("/customers/{cif}")
    def get_customer(cif: str, username: str = Query("admin_vietabank")):
        detail, err = data_svc.get_customer_detail(cif, username)
        if err == "NOT_FOUND":
            raise HTTPException(status_code=404, detail=f"Không tìm thấy khách hàng CIF {cif}")
        if err and err.startswith("FORBIDDEN"):
            raise HTTPException(status_code=403, detail=err)
        return detail

    @router.post("/customers/{cif}/care-plan")
    def create_care_plan(cif: str, req: CarePlanRequest):
        _require_cap(data_svc, req.username, "create_smart_note", "Vai trò của bạn không có quyền tạo kế hoạch chăm sóc.")
        res, err = data_svc.create_care_plan(cif, req.username, req.title, req.steps)
        if err:
            code = 403 if err.startswith("FORBIDDEN") else 400
            raise HTTPException(status_code=code, detail=err)
        return {"care_plan": res}

    @router.post("/customers/{cif}/incidents/close")
    def close_incident(
        cif: str,
        req: CloseIncidentRequest,
        user: CurrentUserDTO = Depends(get_current_user),
    ):
        _require_cap(data_svc, user.username, "close_incident", "Vai trò của bạn không có quyền đóng phiếu sự cố.")
        res, err = data_svc.close_incident(
            cif=cif,
            ticket_id=req.ticket_id,
            resolution_note=req.resolution_note,
            cooling_off_passed=req.cooling_off_passed,
            username=user.username,
        )
        if err:
            code = 403 if err.startswith("FORBIDDEN") else 404 if err.startswith("NOT_FOUND") else 400
            raise HTTPException(status_code=code, detail=err)
        return res

    return router
