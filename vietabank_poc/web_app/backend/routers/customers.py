"""Executive Dashboard, Customer List, Customer 360, Bulk Actions, and CSV Export endpoints."""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from schemas.requests import (
    BulkAssignRmRequest,
    BulkNoteRequest,
    CarePlanRequest,
    CreateCustomerRequest,
)


def create_customers_router(data_svc: Any) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["Dashboard & Customers"])

    @router.get("/dashboard")
    def get_dashboard(
        username: str = Query("admin_vietabank"),
        period: str = Query("06/2026"),
    ):
        return data_svc.get_dashboard(username, period=period)

    @router.get("/dashboard/export")
    def export_dashboard(
        username: str = Query("admin_vietabank"),
        period: str = Query("06/2026"),
    ):
        csv_bytes = data_svc.export_dashboard_csv(username, period=period)
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="vietabank_dashboard_{period.replace("/", "-")}.csv"'},
        )

    @router.get("/customers")
    def list_customers(
        username: str = Query("admin_vietabank"),
        search: str = Query(""),
        segment: str = Query("ALL"),
        nba: str = Query("ALL"),
        branch_id: str = Query("ALL"),
        rm_name: str = Query("ALL"),
        care_status: str = Query("ALL"),
        suppressed_only: bool = Query(False),
    ):
        return data_svc.list_customers(
            username=username,
            search=search,
            segment=segment,
            nba=nba,
            branch_id=branch_id,
            rm_name=rm_name,
            care_status=care_status,
            suppressed_only=suppressed_only,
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

    @router.post("/customers")
    def create_customer(req: CreateCustomerRequest):
        cust, err = data_svc.create_customer(req.model_dump(), req.username)
        if err:
            code = 403 if err.startswith("FORBIDDEN") else 400
            raise HTTPException(status_code=code, detail=err)
        return {"customer": cust}

    @router.post("/customers/bulk-note")
    def bulk_note(req: BulkNoteRequest):
        return data_svc.bulk_note(req.cifs, req.note, req.username)

    @router.post("/customers/bulk-assign-rm")
    def bulk_assign_rm(req: BulkAssignRmRequest):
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
        res, err = data_svc.create_care_plan(cif, req.username, req.title, req.steps)
        if err:
            code = 403 if err.startswith("FORBIDDEN") else 400
            raise HTTPException(status_code=code, detail=err)
        return {"care_plan": res}

    return router
