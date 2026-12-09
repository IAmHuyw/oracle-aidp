"""Authentication endpoints: login (HttpOnly Cookie + Lockout), current session (/me), logout, and accounts."""

from __future__ import annotations

import os
from typing import Any, Optional
from fastapi import APIRouter, Cookie, Header, HTTPException, Response

from schemas.requests import LoginRequest
from services.rate_limiter import rate_limiter

AUTH_COOKIE_NAME = "vab_access_token"
IS_PRODUCTION = os.getenv("APP_ENV", "development").strip().lower() == "production"


def extract_token(
    cookie_token: Optional[str] = None,
    authorization: Optional[str] = None,
) -> Optional[str]:
    if cookie_token:
        return cookie_token.strip()
    if authorization:
        parts = authorization.strip().split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer":
            return parts[1].strip()
    return None


def create_auth_router(auth_svc: Any) -> APIRouter:
    router = APIRouter(prefix="/api/auth", tags=["Authentication"])

    @router.post("/login")
    def login(req: LoginRequest, response: Response):
        locked, retry_sec = rate_limiter.is_locked_out(req.username)
        if locked:
            mins = max(1, (retry_sec + 59) // 60)
            raise HTTPException(
                status_code=429,
                detail=f"Tài khoản tạm khóa do nhập sai mật khẩu quá 5 lần. Vui lòng thử lại sau {mins} phút.",
            )

        res = auth_svc.authenticate(req.username, req.password)
        if not res:
            rate_limiter.record_login_failure(req.username)
            raise HTTPException(
                status_code=401,
                detail="Tên đăng nhập hoặc mật khẩu không chính xác.",
            )

        rate_limiter.record_login_success(req.username)
        # Set HttpOnly Cookie (ISS-06): JS cannot read token, browser attaches it automatically
        response.set_cookie(
            key=AUTH_COOKIE_NAME,
            value=res["access_token"],
            httponly=True,
            samesite="lax",
            secure=IS_PRODUCTION,
            max_age=86400,
            path="/",
        )
        return res

    @router.get("/me")
    def get_me(
        vab_access_token: Optional[str] = Cookie(default=None),
        authorization: Optional[str] = Header(default=None),
    ):
        token = extract_token(vab_access_token, authorization)
        user = auth_svc.verify_token(token)
        if not user:
            raise HTTPException(status_code=401, detail="Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")
        return {"user": user}

    @router.post("/logout")
    def logout(
        response: Response,
        vab_access_token: Optional[str] = Cookie(default=None),
        authorization: Optional[str] = Header(default=None),
    ):
        token = extract_token(vab_access_token, authorization)
        response.delete_cookie(key=AUTH_COOKIE_NAME, path="/", samesite="lax")
        return auth_svc.logout(token)

    @router.get("/accounts")
    def list_accounts():
        """Returns non-sensitive account directory (no passwords) for role-based demo convenience."""
        if IS_PRODUCTION:
            raise HTTPException(status_code=404, detail="Not found")
        return {"accounts": auth_svc.list_public_accounts()}

    return router
