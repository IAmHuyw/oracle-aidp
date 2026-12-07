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

JWT_SECRET = os.getenv("VAB_AUTH_SECRET", "vietabank-c360-aidp-2026-jwt-secret-key")
JWT_ALGORITHM = "HS256"
JWT_ISSUER = "vietabank-c360-aidp"
JWT_AUDIENCE = "vietabank-c360-web"
TOKEN_TTL_SECONDS = 60 * 60 * 24  # 24 hours
DEFAULT_PASSWORD = os.getenv("VAB_DEMO_PASSWORD", "VietABank@2026")

USER_PROFILES: Dict[str, Dict[str, str]] = {
    "admin_vietabank": {
        "display_name": "Nguyễn Quốc Anh",
        "title": "Quản trị Hội sở",
        "department": "Khối Khách hàng Cá nhân · Hội sở",
    },
    "rm_hn01": {
        "display_name": "Nguyễn Thu Hà",
        "title": "Chuyên viên QHKH",
        "department": "Sở Giao dịch Hà Nội (HN01)",
    },
    "rm_hcm01": {
        "display_name": "Võ Hoàng Yến",
        "title": "Chuyên viên QHKH",
        "department": "Sở Giao dịch TP.HCM (HCM01)",
    },
    "analyst_c360": {
        "display_name": "Trần Minh Đức",
        "title": "Chuyên viên Phân tích",
        "department": "Trung tâm Dữ liệu & AI · Hội sở",
    },
    "telesales_dn01": {
        "display_name": "Lê Thị Mai",
        "title": "Telesales Chi nhánh",
        "department": "Chi nhánh Đà Nẵng (DN01)",
    },
}


def _hash_password(password: str, salt: str) -> str:
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return dk.hex()


class AuthService:
    def __init__(self, data_svc: Any) -> None:
        self.data_svc = data_svc
        self._revoked_jtis: Set[str] = set()
        self._password_hashes: Dict[str, str] = {}
        self._init_credentials()

    def _init_credentials(self) -> None:
        for grant in self.data_svc.get_grants():
            uname = grant["username"]
            self._password_hashes[uname] = _hash_password(DEFAULT_PASSWORD, uname)

    def _enrich_user(self, grant: Dict[str, Any]) -> Dict[str, Any]:
        uname = grant["username"]
        meta = USER_PROFILES.get(
            uname,
            {
                "display_name": uname,
                "title": grant.get("role_name", "Người dùng"),
                "department": f"Chi nhánh {grant.get('branch_id', 'ALL')}",
            },
        )
        return {
            **grant,
            "display_name": meta["display_name"],
            "title": meta["title"],
            "department": meta["department"],
        }

    def list_public_accounts(self) -> List[Dict[str, Any]]:
        """Non-sensitive account directory for demo role-testing helper."""
        out = []
        for g in self.data_svc.get_grants():
            u = self._enrich_user(g)
            out.append(
                {
                    "username": u["username"],
                    "display_name": u["display_name"],
                    "title": u["title"],
                    "role_name": u["role_name"],
                    "branch_id": u["branch_id"],
                    "can_view_pii": u["can_view_pii"],
                }
            )
        return out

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
            grant = self.data_svc.get_grant(uname)
            return self._enrich_user(grant)
        except Exception:
            return None

    def authenticate(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        uname = str(username or "").strip()
        if uname not in self._password_hashes:
            self._init_credentials()
        expected_hash = self._password_hashes.get(uname)
        if not expected_hash:
            self.data_svc.log_audit(uname or "anonymous", "USER_LOGIN_FAILED", None, "Tài khoản không tồn tại")
            return None
        given_hash = _hash_password(str(password or ""), uname)
        if not hmac.compare_digest(given_hash, expected_hash):
            self.data_svc.log_audit(uname, "USER_LOGIN_FAILED", None, "Sai mật khẩu đăng nhập")
            return None

        grant = self.data_svc.get_grant(uname)
        user = self._enrich_user(grant)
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
