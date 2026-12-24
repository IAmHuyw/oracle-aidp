"""
Authentication & JWT Session Service for VietABank Customer 360.
- Issues standard RFC 7519 JWT (HS256) access tokens via PyJWT with 24-hour TTL and `jti` revocation.
- Verifies passwords with PBKDF2-HMAC-SHA256 against enterprise accounts mapped to `data_grant`.
- Prevents client-side username spoofing by resolving the authenticated principal from JWT `sub`.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import time
import uuid
from typing import Any, Dict, List, Optional, Set

import jwt

from services.rbac import get_role_permissions
from services.user_admin_service import USER_PROFILES, UserAdminService, hash_password

JWT_SECRET = os.getenv("VAB_AUTH_SECRET", "vietabank-c360-aidp-2026-jwt-secret-key")
JWT_ALGORITHM = "HS256"
JWT_ISSUER = "vietabank-c360-aidp"
JWT_AUDIENCE = "vietabank-c360-web"
TOKEN_TTL_SECONDS = 60 * 60 * 24  # 24 hours


def _password_mark(password_hash: Any) -> str:
    """Ties a session to the password it was opened with, so a password reset ends it."""
    return hmac.new(JWT_SECRET.encode(), str(password_hash or "").encode(), hashlib.sha256).hexdigest()[:16]


class AuthService:
    def __init__(self, data_svc: Any, user_admin_svc: Optional[UserAdminService] = None) -> None:
        self.data_svc = data_svc
        self.user_admin = user_admin_svc or UserAdminService(data_svc)
        self._revoked_jtis: Set[str] = set()

    def _enrich_user(self, record: Dict[str, Any]) -> Dict[str, Any]:
        from services.db import pg_connect
        permissions = get_role_permissions(record["role_name"])
        with pg_connect() as db:
            row = db.execute("SELECT value FROM ai_settings WHERE key=%s", ("menu:"+record["role_name"],)).fetchone()
        if row:
            permissions["tabs"] = [t for t in permissions["tabs"] if t not in row["value"]]
        uname = record["username"]
        meta = USER_PROFILES.get(
            uname,
            {
                "display_name": uname,
                "title": record.get("role_name", "Người dùng"),
                "department": f"Chi nhánh {record.get('branch_id', 'ALL')}",
            },
        )
        return {
            "username": uname,
            "role_name": record["role_name"],
            "branch_id": record["branch_id"],
            "can_view_pii": int(record.get("can_view_pii") or 0),
            "display_name": record.get("display_name") or meta["display_name"],
            "title": record.get("title") or meta["title"],
            "department": record.get("department") or meta["department"],
            "permissions": permissions,
            "org_unit_codes": record.get("org_unit_codes") or [],
            "can_read_confidential": record.get("can_read_confidential"),
        }

    def list_public_accounts(self) -> List[Dict[str, Any]]:
        """Non-sensitive active account directory for demo role-testing helper."""
        return self.user_admin.list_public_active_accounts()

    def _sign_jwt(self, payload: Dict[str, Any]) -> str:
        return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

    def _decode_jwt(self, token: Optional[str]) -> Optional[Dict[str, Any]]:
        if not token:
            return None
        try:
            payload = jwt.decode(
                token,
                JWT_SECRET,
                algorithms=[JWT_ALGORITHM],
                issuer=JWT_ISSUER,
                audience=JWT_AUDIENCE,
            )
            jti = str(payload.get("jti") or "")
            if jti and jti in self._revoked_jtis:
                return None
            return payload
        except jwt.PyJWTError:
            return None

    def verify_token(self, token: Optional[str]) -> Optional[Dict[str, Any]]:
        payload = self._decode_jwt(token)
        if not payload:
            return None
        uname = str(payload.get("sub") or "")
        if not uname:
            return None
        try:
            rec = self.user_admin.get_auth_record(uname)
            if not rec or not rec.get("is_active"):
                return None
            if not hmac.compare_digest(str(payload.get("pwd") or ""), _password_mark(rec.get("password_hash"))):
                return None
            return self._enrich_user(rec)
        except Exception:
            return None

    def authenticate(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        uname = str(username or "").strip().lower()
        rec = self.user_admin.get_auth_record(uname)
        if not rec or not rec.get("password_hash"):
            self.data_svc.log_audit(uname or "anonymous", "USER_LOGIN_FAILED", None, "Tài khoản không tồn tại")
            return None
        if not rec.get("is_active"):
            self.data_svc.log_audit(uname, "USER_LOGIN_BLOCKED", None, "Tài khoản đang bị khóa bởi quản trị viên")
            return None
        given_hash = hash_password(str(password or ""), uname)
        if not hmac.compare_digest(given_hash, str(rec["password_hash"])):
            self.data_svc.log_audit(uname, "USER_LOGIN_FAILED", None, "Sai mật khẩu đăng nhập")
            return None

        user = self._enrich_user(rec)
        now = int(time.time())
        token = self._sign_jwt(
            {
                "iss": JWT_ISSUER,
                "aud": JWT_AUDIENCE,
                "sub": uname,
                "jti": uuid.uuid4().hex,
                "role": user["role_name"],
                "branch": user["branch_id"],
                "can_view_pii": bool(user.get("can_view_pii")),
                "pwd": _password_mark(rec["password_hash"]),
                "iat": now,
                "exp": now + TOKEN_TTL_SECONDS,
            }
        )
        self.data_svc.log_audit(
            uname,
            "USER_LOGIN",
            None,
            f"Đăng nhập thành công ({user['title']} · Phạm vi: {user['branch_id']})",
        )
        return {
            "access_token": token,
            "token_type": "bearer",
            "expires_in": TOKEN_TTL_SECONDS,
            "user": user,
        }

    def logout(self, token: Optional[str]) -> Dict[str, Any]:
        payload = self._decode_jwt(token)
        if payload:
            jti = str(payload.get("jti") or "")
            if jti:
                self._revoked_jtis.add(jti)
            uname = str(payload.get("sub") or "")
            if uname:
                self.data_svc.log_audit(uname, "USER_LOGOUT", None, "Đăng xuất khỏi hệ thống")
        return {"logged_out": True}
