"""HTTP endpoints for Enterprise Knowledge Data Platform Connected Consumer Apps."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.database.security import require_kbm_admin, verify_service_context
from app.features.consumers.service import (
    create_consumer_app,
    list_consumer_apps,
    update_consumer_app,
)
from app.settings import get_settings

router = APIRouter(prefix="/kb/v2/consumers", tags=["Connected Consumer Apps"])


class ConsumerAppCreateDTO(BaseModel):
    app_id: str = Field(..., min_length=2, max_length=49)
    name: str = Field(..., min_length=1, max_length=160)
    description: str = ""
    allowed_domains: List[str] = Field(default_factory=lambda: ["ALL"])
    allowed_units: List[str] = Field(default_factory=lambda: ["ALL"])
    max_security_code: str = "PUBLIC"
    can_write: bool = False


class ConsumerAppUpdateDTO(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    allowed_domains: Optional[List[str]] = None
    allowed_units: Optional[List[str]] = None
    max_security_code: Optional[str] = None
    can_write: Optional[bool] = None
    status: Optional[str] = None


@router.get("")
def get_consumers(ctx: Dict[str, Any] = Depends(verify_service_context)) -> Dict[str, Any]:
    return {
        "org_name": get_settings().kbm_org_name,
        "current_app_id": ctx["consumer_app_id"],
        "consumers": list_consumer_apps(),
    }


@router.post("")
def post_consumer(
    req: ConsumerAppCreateDTO,
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> Dict[str, Any]:
    require_kbm_admin(ctx)
    item = create_consumer_app(
        app_id=req.app_id,
        name=req.name,
        description=req.description,
        allowed_domains=req.allowed_domains,
        allowed_units=req.allowed_units,
        max_security_code=req.max_security_code,
        can_write=req.can_write,
    )
    return {"status": "created", "consumer": item}


@router.patch("/{app_id}")
def patch_consumer(
    app_id: str,
    req: ConsumerAppUpdateDTO,
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> Dict[str, Any]:
    require_kbm_admin(ctx)
    item = update_consumer_app(
        app_id,
        name=req.name,
        description=req.description,
        allowed_domains=req.allowed_domains,
        allowed_units=req.allowed_units,
        max_security_code=req.max_security_code,
        can_write=req.can_write,
        status=req.status,
    )
    return {"status": "updated", "consumer": item}
