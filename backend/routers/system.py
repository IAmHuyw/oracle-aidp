"""System, Identity, Policy PDF, and Audit Log endpoints (with HO_ADMIN & SSRF protection)."""

from __future__ import annotations

import json
from datetime import date
from typing import Any
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from deps.auth_deps import get_current_user
from schemas.requests import ShareConfigRequest
from schemas.responses import CurrentUserDTO
from services.copilot_service import PDF_PATH
from services.db import is_db_rls_enabled


def _assert_ho_admin(user: CurrentUserDTO) -> None:
    if user.role_name != "HO_ADMIN":
        raise HTTPException(status_code=403, detail="FORBIDDEN: Chỉ Quản trị Hội sở (HO_ADMIN) mới có quyền cấu hình hệ thống.")


def _validate_aidp_endpoint_ssrf(profile_json: str) -> None:
    """Prevent SSRF by enforcing HTTPS Oracle Cloud / public endpoints (blocks loopback/private/metadata IPs)."""
    try:
        parsed = json.loads(profile_json)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"JSON cấu hình .share không hợp lệ: {exc}")
    endpoint = str(parsed.get("endpoint") or "").strip()
    if not endpoint:
        raise HTTPException(status_code=400, detail="Thiếu trường endpoint trong cấu hình .share.")
    u = urlparse(endpoint)
    host = (u.hostname or "").lower()
    if u.scheme != "https":
        raise HTTPException(status_code=400, detail="Endpoint AIDP bắt buộc sử dụng HTTPS.")
    blocked_prefixes = ("127.", "10.", "192.168.", "169.254.", "0.", "localhost")
    if not host or any(host.startswith(p) for p in blocked_prefixes):
        raise HTTPException(status_code=400, detail="Endpoint không hợp lệ (chặn địa chỉ nội bộ / SSRF).")


def create_system_router(data_svc: Any, rag_svc: Any, ai_svc: Any) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["System & Governance"])

    @router.get("/system/status")
    def system_status():
        return {
            **data_svc.get_system_status(),
            **ai_svc.get_status(),
            "pdf_articles_loaded": len(rag_svc.list_articles()),
            "db_rls_enabled": is_db_rls_enabled(),
            "llm_privacy_gateway": True,
            "auth_cookie_httponly": True,
        }

    @router.post("/system/connect-aidp")
    def connect_aidp(req: ShareConfigRequest, user: CurrentUserDTO = Depends(get_current_user)):
        _assert_ho_admin(user)
        _validate_aidp_endpoint_ssrf(req.profile_json)
        try:
            res = data_svc.save_share_profile(req.profile_json, req.share_name)
            data_svc.log_audit(user.username, "AIDP_CONFIG_UPDATED", None, f"Cập nhật cấu hình AIDP share: {req.share_name}")
            return res
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @router.post("/system/reload-aidp")
    def reload_aidp(user: CurrentUserDTO = Depends(get_current_user)):
        _assert_ho_admin(user)
        return data_svc.reload_aidp()

    @router.get("/users")
    def list_users(user: CurrentUserDTO = Depends(get_current_user)):
        if user.role_name not in ("HO_ADMIN", "BRANCH_MANAGER"):
            raise HTTPException(status_code=403, detail="FORBIDDEN: Bạn không có quyền xem danh sách phân quyền.")
        return {"users": data_svc.get_grants()}

    @router.get("/audit-logs")
    def get_audit_logs(
        limit: int = Query(50, ge=1, le=500),
        page: int = Query(1, ge=1),
        page_size: int = Query(0, ge=0, le=200),
        search: str = Query(""),
        start: date | None = None, end: date | None = None,
        user: CurrentUserDTO = Depends(get_current_user),
    ):
        if user.role_name not in ("HO_ADMIN","BRANCH_MANAGER"):
            raise HTTPException(403,"Không có quyền đọc nhật ký")
        if page_size > 0 or start or end:
            return data_svc.list_audit_logs_paginated(
                user.username,
                page=page,
                page_size=page_size or limit,
                search=search,start=start,end=end,
            )
        logs = data_svc.list_audit_logs(user.username, limit=limit)
        return {"logs": logs, "total": len(logs), "page": 1, "page_size": limit}

    @router.get("/policies")
    def list_policies(user: CurrentUserDTO = Depends(get_current_user)):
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
