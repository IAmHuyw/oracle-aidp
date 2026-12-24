"""
PostgreSQL User & RBAC Administration Service (HO_ADMIN only).
- Manages `app_users` (display profile, PBKDF2 password hash, active/locked flag) synced 1-1 with `data_grant` (RBAC role, branch RLS, PII visibility).
- Auto-creates `app_users` and seeds existing `data_grant` accounts on backend startup.
- Enforces bank-grade guardrails: HO_ADMIN only, no self-lock, cannot lock/demote the last active HO_ADMIN, full `audit_log` trail.
"""

from __future__ import annotations

import hashlib
import os
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from services.db import pg_connect

DEFAULT_PASSWORD = os.getenv("VAB_DEMO_PASSWORD", "VietABank@2026")

USER_PROFILES: Dict[str, Dict[str, str]] = {
    "admin_vietabank": {
        "display_name": "Nguyễn Quốc Anh",
        "title": "Quản trị Hội sở",
        "department": "Khối Khách hàng Cá nhân · Hội sở",
    },
    "bm_hn01": {
        "display_name": "Phạm Quang Minh",
        "title": "Quản lý Chi nhánh",
        "department": "Sở Giao dịch Hà Nội (HN01)",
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
    "bm_hcm01": {
        "display_name": "Lê Hoàng Nam",
        "title": "Quản lý Chi nhánh",
        "department": "Sở Giao dịch TP.HCM (HCM01)",
    },
    "analyst_c360": {
        "display_name": "Trần Minh Đức",
        "title": "Chuyên viên Phân tích",
        "department": "Trung tâm Dữ liệu & AI · Hội sở",
    },
}

VALID_ROLES = [
    {"id": "HO_ADMIN", "label": "Quản trị Hội sở"},
    {"id": "BRANCH_MANAGER", "label": "Quản lý Chi nhánh"},
    {"id": "BRANCH_RM", "label": "Chuyên viên QHKH"},
    {"id": "DATA_ANALYST", "label": "Chuyên viên Phân tích"},
]

VALID_BRANCHES = [
    {"id": "ALL", "label": "Toàn hàng (ALL)"},
    {"id": "HN01", "label": "Sở Giao dịch Hà Nội (HN01)"},
    {"id": "HCM01", "label": "Sở Giao dịch TP.HCM (HCM01)"},
]

_VALID_ROLE_IDS = {r["id"] for r in VALID_ROLES}
_VALID_BRANCH_IDS = {b["id"] for b in VALID_BRANCHES}
_USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{2,31}$")


def hash_password(password: str, salt: str) -> str:
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return dk.hex()


class UserAdminService:
    def __init__(self, data_svc: Any) -> None:
        self.data_svc = data_svc
        self._ensure_table_and_seed()

    @staticmethod
    def _now() -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def _ensure_table_and_seed(self) -> None:
        now = self._now()
        with pg_connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS app_users (
                    username TEXT PRIMARY KEY,
                    display_name TEXT NOT NULL,
                    title TEXT NOT NULL DEFAULT '',
                    department TEXT NOT NULL DEFAULT '',
                    password_hash TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            # Seed default Branch Managers (bm_hn01, bm_hcm01) if missing
            conn.execute(
                """
                INSERT INTO data_grant (username, role_name, branch_id, can_view_pii)
                VALUES ('bm_hn01', 'BRANCH_MANAGER', 'HN01', 1),
                       ('bm_hcm01', 'BRANCH_MANAGER', 'HCM01', 1)
                ON CONFLICT (username) DO NOTHING
                """
            )
            grants = conn.execute("SELECT username, role_name, branch_id FROM data_grant").fetchall()
            for g in grants:
                uname = str(g["username"])
                meta = USER_PROFILES.get(
                    uname,
                    {
                        "display_name": uname,
                        "title": str(g.get("role_name") or "Người dùng"),
                        "department": f"Chi nhánh {g.get('branch_id') or 'ALL'}",
                    },
                )
                conn.execute(
                    """
                    INSERT INTO app_users (
                        username, display_name, title, department,
                        password_hash, is_active, created_at, updated_at
                    ) VALUES (%s, %s, %s, %s, %s, 1, %s, %s)
                    ON CONFLICT (username) DO NOTHING
                    """,
                    (
                        uname,
                        meta["display_name"],
                        meta["title"],
                        meta["department"],
                        hash_password(DEFAULT_PASSWORD, uname),
                        now,
                        now,
                    ),
                )
            conn.commit()

    def _get_manager_scope(self, actor_username: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Allows HO_ADMIN (ALL branches) or BRANCH_MANAGER (own branch, BRANCH_RM targets only)."""
        grant = self.data_svc.get_grant(actor_username)
        role = grant.get("role_name")
        if role not in ("HO_ADMIN", "BRANCH_MANAGER"):
            return None, "FORBIDDEN: Chỉ Quản trị Hội sở hoặc Quản lý Chi nhánh mới có quyền quản trị người dùng."
        return grant, None

    def _check_branch_manager_target(
        self, actor_grant: Dict[str, Any], target_branch: str, target_role: str
    ) -> Optional[str]:
        if actor_grant.get("role_name") == "HO_ADMIN":
            return None
        actor_branch = str(actor_grant.get("branch_id") or "")
        if str(target_branch) != actor_branch:
            return f"FORBIDDEN: Quản lý Chi nhánh {actor_branch} chỉ được quản trị tài khoản thuộc chi nhánh {actor_branch}."
        if str(target_role) != "BRANCH_RM":
            return "FORBIDDEN: Quản lý Chi nhánh chỉ được tạo/chỉnh sửa tài khoản BRANCH_RM."
        return None

    def _count_active_admins(self, conn: Any) -> int:
        row = conn.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM data_grant g
            JOIN app_users u ON u.username = g.username
            WHERE g.role_name = 'HO_ADMIN' AND COALESCE(u.is_active, 1) = 1
            """
        ).fetchone()
        return int(row["cnt"]) if row else 0

    def get_auth_record(self, username: str) -> Optional[Dict[str, Any]]:
        """Internal lookup for AuthService (includes password_hash & is_active)."""
        with pg_connect() as conn:
            row = conn.execute(
                """
                SELECT g.username, g.role_name, g.branch_id, g.can_view_pii,
                       COALESCE(g.org_unit_codes, ARRAY[]::TEXT[]) AS org_unit_codes,
                       g.can_read_confidential,
                       u.display_name, u.title, u.department, u.password_hash,
                       COALESCE(u.is_active, 1) AS is_active
                FROM data_grant g
                LEFT JOIN app_users u ON u.username = g.username
                WHERE g.username = %s
                """,
                (username,),
            ).fetchone()
        if not row:
            return None
        r = dict(row)
        r["can_view_pii"] = int(r.get("can_view_pii") or 0)
        r["is_active"] = int(r.get("is_active") if r.get("is_active") is not None else 1)
        r["org_unit_codes"] = list(r.get("org_unit_codes") or [])
        r["can_read_confidential"] = r.get("can_read_confidential")
        if not r.get("display_name"):
            meta = USER_PROFILES.get(username, {})
            r["display_name"] = meta.get("display_name", username)
            r["title"] = meta.get("title", r["role_name"])
            r["department"] = meta.get("department", f"Chi nhánh {r['branch_id']}")
        return r

    def _format_public_row(self, row: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "username": row["username"],
            "display_name": row.get("display_name") or row["username"],
            "title": row.get("title") or row.get("role_name") or "",
            "department": row.get("department") or "",
            "role_name": row["role_name"],
            "branch_id": row["branch_id"],
            "can_view_pii": bool(int(row.get("can_view_pii") or 0)),
            "org_unit_codes": list(row.get("org_unit_codes") or []),
            "can_read_confidential": row.get("can_read_confidential"),
            "is_active": bool(int(row.get("is_active") if row.get("is_active") is not None else 1)),
            "created_at": row.get("created_at") or "",
            "updated_at": row.get("updated_at") or "",
        }

    def list_public_active_accounts(self) -> List[Dict[str, Any]]:
        """Active non-sensitive account directory for login helper."""
        with pg_connect() as conn:
            rows = conn.execute(
                """
                SELECT g.username, g.role_name, g.branch_id, g.can_view_pii,
                       u.display_name, u.title, u.department, COALESCE(u.is_active, 1) AS is_active
                FROM data_grant g
                LEFT JOIN app_users u ON u.username = g.username
                WHERE COALESCE(u.is_active, 1) = 1
                ORDER BY CASE g.role_name WHEN 'HO_ADMIN' THEN 0 ELSE 1 END, g.username
                """
            ).fetchall()
        return [
            {
                "username": r["username"],
                "display_name": r.get("display_name") or r["username"],
                "title": r.get("title") or r["role_name"],
                "role_name": r["role_name"],
                "branch_id": r["branch_id"],
                "can_view_pii": int(r.get("can_view_pii") or 0),
            }
            for r in rows
        ]

    def list_users(self, actor_username: str) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
        actor_grant, err = self._get_manager_scope(actor_username)
        if err or not actor_grant:
            return None, err
        with pg_connect() as conn:
            if actor_grant.get("role_name") == "HO_ADMIN":
                rows = conn.execute(
                    """
                    SELECT g.username, g.role_name, g.branch_id, g.can_view_pii,
                           g.org_unit_codes, g.can_read_confidential,
                           u.display_name, u.title, u.department,
                           COALESCE(u.is_active, 1) AS is_active,
                           u.created_at, u.updated_at
                    FROM data_grant g
                    LEFT JOIN app_users u ON u.username = g.username
                    ORDER BY COALESCE(u.is_active, 1) DESC,
                             CASE g.role_name
                               WHEN 'HO_ADMIN' THEN 0
                               WHEN 'BRANCH_MANAGER' THEN 1
                               WHEN 'BRANCH_RM' THEN 2
                               ELSE 3 END,
                             g.username
                    """
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT g.username, g.role_name, g.branch_id, g.can_view_pii,
                           g.org_unit_codes, g.can_read_confidential,
                           u.display_name, u.title, u.department,
                           COALESCE(u.is_active, 1) AS is_active,
                           u.created_at, u.updated_at
                    FROM data_grant g
                    LEFT JOIN app_users u ON u.username = g.username
                    WHERE g.branch_id = %s
                    ORDER BY COALESCE(u.is_active, 1) DESC,
                             CASE g.role_name WHEN 'BRANCH_MANAGER' THEN 0 ELSE 1 END,
                             g.username
                    """,
                    (actor_grant.get("branch_id"),),
                ).fetchall()
        return [self._format_public_row(dict(r)) for r in rows], None

    def get_user(self, target_username: str) -> Optional[Dict[str, Any]]:
        with pg_connect() as conn:
            row = conn.execute(
                """
                SELECT g.username, g.role_name, g.branch_id, g.can_view_pii,
                       g.org_unit_codes, g.can_read_confidential,
                       u.display_name, u.title, u.department,
                       COALESCE(u.is_active, 1) AS is_active,
                       u.created_at, u.updated_at
                FROM data_grant g
                LEFT JOIN app_users u ON u.username = g.username
                WHERE g.username = %s
                """,
                (target_username,),
            ).fetchone()
        return self._format_public_row(dict(row)) if row else None

    def create_user(
        self, payload: Dict[str, Any], actor_username: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        actor_grant, err = self._get_manager_scope(actor_username)
        if err or not actor_grant:
            return None, err

        uname = str(payload.get("target_username") or "").strip().lower()
        if not _USERNAME_RE.match(uname):
            return None, "Tên đăng nhập chỉ gồm chữ thường, số, dấu `_`, `.`, `-` (3–32 ký tự)."

        password = str(payload.get("password") or "")
        if len(password) < 6:
            return None, "Mật khẩu phải có ít nhất 6 ký tự."

        display_name = str(payload.get("display_name") or "").strip()
        if len(display_name) < 2:
            return None, "Họ và tên phải có ít nhất 2 ký tự."

        role_name = str(payload.get("role_name") or "BRANCH_RM").strip().upper()
        if role_name not in _VALID_ROLE_IDS:
            return None, f"Vai trò không hợp lệ: {role_name}"

        branch_id = str(payload.get("branch_id") or actor_grant.get("branch_id") or "HN01").strip().upper()
        if branch_id not in _VALID_BRANCH_IDS:
            return None, f"Mã chi nhánh không hợp lệ: {branch_id}"
        if branch_id == "ALL" and role_name in ("BRANCH_MANAGER", "BRANCH_RM"):
            return None, "Vai trò cấp chi nhánh phải gắn với một chi nhánh cụ thể, không dùng phạm vi Toàn hàng."

        scope_err = self._check_branch_manager_target(actor_grant, branch_id, role_name)
        if scope_err:
            return None, scope_err

        can_view_pii = 1 if bool(payload.get("can_view_pii", False)) else 0
        title = str(payload.get("title") or "").strip() or role_name
        department = str(payload.get("department") or "").strip() or f"Chi nhánh {branch_id}"
        now = self._now()

        with pg_connect() as conn:
            exists = conn.execute("SELECT 1 FROM data_grant WHERE username = %s", (uname,)).fetchone()
            if exists:
                return None, f"CONFLICT: Tài khoản '{uname}' đã tồn tại trong hệ thống."

            conn.execute(
                """
                INSERT INTO data_grant (username, role_name, branch_id, can_view_pii, org_unit_codes, can_read_confidential)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    uname,
                    role_name,
                    branch_id,
                    can_view_pii,
                    [str(x).strip().upper() for x in (payload.get("org_unit_codes") or []) if str(x).strip()],
                    payload.get("can_read_confidential"),
                ),
            )
            conn.execute(
                """
                INSERT INTO app_users (
                    username, display_name, title, department,
                    password_hash, is_active, created_at, updated_at
                ) VALUES (%s, %s, %s, %s, %s, 1, %s, %s)
                """,
                (uname, display_name, title, department, hash_password(password, uname), now, now),
            )
            conn.commit()

        self.data_svc.log_audit(
            actor_username,
            "USER_CREATED",
            None,
            f"Tạo tài khoản {uname} ({role_name} · Chi nhánh {branch_id} · PII={'Xem' if can_view_pii else 'Che'})",
        )
        return self.get_user(uname), None

    def update_user(
        self, target_username: str, payload: Dict[str, Any], actor_username: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        actor_grant, err = self._get_manager_scope(actor_username)
        if err or not actor_grant:
            return None, err

        existing = self.get_user(target_username)
        if not existing:
            return None, f"NOT_FOUND: Không tìm thấy tài khoản '{target_username}'."

        scope_err = self._check_branch_manager_target(actor_grant, existing["branch_id"], existing["role_name"])
        if scope_err:
            return None, scope_err

        display_name = str(payload.get("display_name") or existing["display_name"]).strip()
        if len(display_name) < 2:
            return None, "Họ và tên phải có ít nhất 2 ký tự."

        role_name = str(payload.get("role_name") or existing["role_name"]).strip().upper()
        if role_name not in _VALID_ROLE_IDS:
            return None, f"Vai trò không hợp lệ: {role_name}"

        branch_id = str(payload.get("branch_id") or existing["branch_id"]).strip().upper()
        if branch_id not in _VALID_BRANCH_IDS:
            return None, f"Mã chi nhánh không hợp lệ: {branch_id}"
        if branch_id == "ALL" and role_name in ("BRANCH_MANAGER", "BRANCH_RM"):
            return None, "Vai trò cấp chi nhánh phải gắn với một chi nhánh cụ thể, không dùng phạm vi Toàn hàng."

        scope_err2 = self._check_branch_manager_target(actor_grant, branch_id, role_name)
        if scope_err2:
            return None, scope_err2

        can_view_pii = 1 if bool(payload.get("can_view_pii", existing["can_view_pii"])) else 0
        title = str(payload.get("title") or existing["title"]).strip()
        department = str(payload.get("department") or existing["department"]).strip()
        now = self._now()

        with pg_connect() as conn:
            if existing["role_name"] == "HO_ADMIN" and role_name != "HO_ADMIN":
                if self._count_active_admins(conn) <= 1:
                    return None, "Không thể hạ quyền Quản trị Hội sở (HO_ADMIN) hoạt động cuối cùng."

            org_unit_codes = (
                [str(x).strip().upper() for x in payload["org_unit_codes"] if str(x).strip()]
                if payload.get("org_unit_codes") is not None
                else list(existing.get("org_unit_codes") or [])
            )
            can_read_conf = (
                payload["can_read_confidential"]
                if "can_read_confidential" in payload and payload["can_read_confidential"] is not None
                else existing.get("can_read_confidential")
            )
            conn.execute(
                """
                UPDATE data_grant
                SET role_name = %s, branch_id = %s, can_view_pii = %s,
                    org_unit_codes = %s, can_read_confidential = %s
                WHERE username = %s
                """,
                (role_name, branch_id, can_view_pii, org_unit_codes, can_read_conf, target_username),
            )
            conn.execute(
                """
                UPDATE app_users
                SET display_name = %s, title = %s, department = %s, updated_at = %s
                WHERE username = %s
                """,
                (display_name, title, department, now, target_username),
            )
            conn.commit()

        self.data_svc.log_audit(
            actor_username,
            "USER_UPDATED",
            None,
            f"Cập nhật {target_username} → {role_name} · Chi nhánh {branch_id} · PII={'Xem' if can_view_pii else 'Che'}",
        )
        return self.get_user(target_username), None

    def set_user_status(
        self, target_username: str, is_active: bool, actor_username: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        actor_grant, err = self._get_manager_scope(actor_username)
        if err or not actor_grant:
            return None, err

        existing = self.get_user(target_username)
        if not existing:
            return None, f"NOT_FOUND: Không tìm thấy tài khoản '{target_username}'."

        if not is_active and target_username == actor_username:
            return None, "Không thể tự khóa tài khoản đang đăng nhập."

        scope_err = self._check_branch_manager_target(actor_grant, existing["branch_id"], existing["role_name"])
        if scope_err:
            return None, scope_err

        now = self._now()
        with pg_connect() as conn:
            if not is_active and existing["role_name"] == "HO_ADMIN":
                if self._count_active_admins(conn) <= 1:
                    return None, "Không thể khóa Quản trị Hội sở (HO_ADMIN) hoạt động cuối cùng."
            conn.execute(
                "UPDATE app_users SET is_active = %s, updated_at = %s WHERE username = %s",
                (1 if is_active else 0, now, target_username),
            )
            conn.commit()

        self.data_svc.log_audit(
            actor_username,
            "USER_UNLOCKED" if is_active else "USER_LOCKED",
            None,
            f"{'Mở khóa' if is_active else 'Khóa'} tài khoản {target_username}",
        )
        return self.get_user(target_username), None

    def reset_password(
        self, target_username: str, new_password: str, actor_username: str
    ) -> Tuple[bool, Optional[str]]:
        actor_grant, err = self._get_manager_scope(actor_username)
        if err or not actor_grant:
            return False, err

        existing = self.get_user(target_username)
        if not existing:
            return False, f"NOT_FOUND: Không tìm thấy tài khoản '{target_username}'."

        scope_err = self._check_branch_manager_target(actor_grant, existing["branch_id"], existing["role_name"])
        if scope_err:
            return False, scope_err

        if len(str(new_password or "")) < 6:
            return False, "Mật khẩu mới phải có ít nhất 6 ký tự."

        now = self._now()
        with pg_connect() as conn:
            conn.execute(
                "UPDATE app_users SET password_hash = %s, updated_at = %s WHERE username = %s",
                (hash_password(str(new_password), target_username), now, target_username),
            )
            conn.commit()

        self.data_svc.log_audit(
            actor_username,
            "USER_PASSWORD_RESET",
            None,
            f"Đặt lại mật khẩu cho tài khoản {target_username}",
        )
        return True, None

    def get_meta(self) -> Dict[str, Any]:
        return {
            "roles": VALID_ROLES,
            "branches": VALID_BRANCHES,
        }
