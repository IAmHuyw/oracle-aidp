"""Authentication endpoints: login, current session (/me), logout, and role accounts directory."""

from __future__ import annotations

from typing import Any, Optional
from fastapi import APIRouter, Header, HTTPException

from schemas.requests import LoginRequest


def _extract_bearer(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


def create_auth_router(auth_svc: Any) -> APIRouter:
    router = APIRouter(prefix="/api/auth", tags=["Authentication"])

    @router.post("/login")
    def login(req: LoginRequest):
        res = auth_svc.authenticate(req.username, req.password)
        if not res:
            raise HTTPException(
                status_code=401,
                detail="Tên đăng nhập hoặc mật khẩu không chính xác.",
            )
        return res

    @router.get("/me")
    def get_me(authorization: Optional[str] = Header(default=None)):
        token = _extract_bearer(authorization)
        user = auth_svc.verify_token(token)
        if not user:
            raise HTTPException(status_code=401, detail="Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")
        return {"user": user}

    @router.post("/logout")
    def logout(authorization: Optional[str] = Header(default=None)):
        token = _extract_bearer(authorization)
        return auth_svc.logout(token)

    @router.get("/accounts")
    def list_accounts():
        """Returns non-sensitive account directory (no passwords) for role-based demo convenience."""
        return {"accounts": auth_svc.list_public_accounts()}

    return router
