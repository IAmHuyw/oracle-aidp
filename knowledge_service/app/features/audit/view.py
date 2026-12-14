"""FastAPI HTTP routes for KBM V2 Audit feature (/kb/v2/audit)."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, Query

from app.database.security import require_kbm_admin, verify_service_context
from app.features.audit import service
from app.features.audit.schema import AuditListResponseDTO

router = APIRouter(prefix="/kb/v2/audit", tags=["Audit V2"])


@router.get("", response_model=AuditListResponseDTO)
def list_audit_view(
    limit: int = Query(default=40, ge=1, le=200),
    consumer_app_id: str = Query(default=""),
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> AuditListResponseDTO:
    require_kbm_admin(ctx)
    logs = service.list_audit(limit=limit, consumer_app_id=consumer_app_id.strip().lower())
    return AuditListResponseDTO(logs=logs, total=len(logs))
