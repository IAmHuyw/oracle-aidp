"""System, Identity, Policy PDF, and Audit Log endpoints."""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from schemas.requests import ShareConfigRequest
from services.copilot_service import PDF_PATH


def create_system_router(data_svc: Any, rag_svc: Any, ai_svc: Any) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["System & Governance"])

    @router.get("/system/status")
    def system_status():
        return {
            **data_svc.get_system_status(),
            **ai_svc.get_status(),
            "pdf_articles_loaded": len(rag_svc.list_articles()),
        }

    @router.post("/system/connect-aidp")
    def connect_aidp(req: ShareConfigRequest):
        try:
            return data_svc.save_share_profile(req.profile_json, req.share_name)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @router.post("/system/reload-aidp")
    def reload_aidp():
        return data_svc.reload_aidp()

    @router.get("/users")
    def list_users():
        return {"users": data_svc.get_grants()}

    @router.get("/audit-logs")
    def get_audit_logs(username: str = Query("admin_vietabank"), limit: int = Query(50)):
        return {"logs": data_svc.list_audit_logs(username, limit=limit)}

    @router.get("/policies")
    def list_policies():
        return {"articles": rag_svc.list_articles()}

    @router.get("/policies/pdf")
    def get_policy_pdf():
        return FileResponse(
            PDF_PATH,
            media_type="application/pdf",
            filename="Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf",
            headers={"Content-Disposition": 'inline; filename="Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf"'},
        )

    return router
