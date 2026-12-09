"""User & RBAC Administration endpoints (HO_ADMIN only)."""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, HTTPException, Request

from schemas.requests import (
    UserCreateRequest,
    UserResetPasswordRequest,
    UserStatusRequest,
    UserUpdateRequest,
)


def _raise_err(err: str) -> None:
    if err.startswith("FORBIDDEN"):
        raise HTTPException(status_code=403, detail=err)
    if err.startswith("NOT_FOUND"):
        raise HTTPException(status_code=404, detail=err)
    if err.startswith("CONFLICT"):
        raise HTTPException(status_code=409, detail=err)
    raise HTTPException(status_code=400, detail=err)


def _actor(request: Request) -> str:
    user = getattr(request.state, "user", None)
    if not user or not user.get("username"):
        raise HTTPException(status_code=401, detail="Chưa xác thực người dùng.")
    return str(user["username"])


def create_users_router(user_admin_svc: Any) -> APIRouter:
    router = APIRouter(prefix="/api/admin/users", tags=["User Administration"])

    @router.get("")
    def list_users(request: Request):
        users, err = user_admin_svc.list_users(_actor(request))
        if err:
            _raise_err(err)
        return {
            "users": users,
            "meta": user_admin_svc.get_meta(),
        }

    @router.post("")
    def create_user(req: UserCreateRequest, request: Request):
        user, err = user_admin_svc.create_user(req.model_dump(), _actor(request))
        if err:
            _raise_err(err)
        return {"user": user}

    @router.put("/{target_username}")
    def update_user(target_username: str, req: UserUpdateRequest, request: Request):
        user, err = user_admin_svc.update_user(target_username, req.model_dump(), _actor(request))
        if err:
            _raise_err(err)
        return {"user": user}

    @router.post("/{target_username}/status")
    def set_user_status(target_username: str, req: UserStatusRequest, request: Request):
        user, err = user_admin_svc.set_user_status(target_username, req.is_active, _actor(request))
        if err:
            _raise_err(err)
        return {"user": user}

    @router.post("/{target_username}/reset-password")
    def reset_password(target_username: str, req: UserResetPasswordRequest, request: Request):
        ok, err = user_admin_svc.reset_password(target_username, req.new_password, _actor(request))
        if err:
            _raise_err(err)
        return {"ok": ok, "username": target_username}

    return router
