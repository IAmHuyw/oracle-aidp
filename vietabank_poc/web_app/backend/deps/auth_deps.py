"""Standard FastAPI Authentication & RBAC Dependencies (`Depends(...)`).

Replaces ad-hoc `username: str = Query("admin_vietabank")` defaults with strongly-typed
`CurrentUserDTO` resolved strictly from verified JWT/Cookie session (`request.state.user`).
"""

from __future__ import annotations

from typing import Callable
from fastapi import Depends, HTTPException, Request

from schemas.responses import CurrentUserDTO
from services.rbac import has_capability


def get_current_user(request: Request) -> CurrentUserDTO:
    """Return authenticated user DTO from request.state.user (populated by auth middleware)."""
    raw = getattr(request.state, "user", None)
    if not raw or not isinstance(raw, dict):
        raise HTTPException(
            status_code=401,
            detail="Vui lòng đăng nhập để truy cập hệ thống VietABank Customer 360.",
        )
    return CurrentUserDTO.model_validate(raw)


def require_capability(cap: str, message: str = "Bạn không có quyền thực hiện thao tác này.") -> Callable[..., CurrentUserDTO]:
    """Dependency factory enforcing RBAC capability on any endpoint."""

    def _checker(user: CurrentUserDTO = Depends(get_current_user)) -> CurrentUserDTO:
        if not has_capability(user.role_name, cap):
            raise HTTPException(status_code=403, detail=f"FORBIDDEN: {message}")
        return user

    return _checker
