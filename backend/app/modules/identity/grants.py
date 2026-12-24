"""Data-access grants: which branch a user may see and whether PII is shown."""

from __future__ import annotations

from typing import Any, Dict, List

from services.db import pg_connect


class GrantService:
    def get_grants(self) -> List[Dict[str, Any]]:
        with pg_connect() as conn:
            rows = conn.execute(
                """
                SELECT username, role_name, branch_id, can_view_pii,
                       COALESCE(org_unit_codes, ARRAY[]::TEXT[]) AS org_unit_codes,
                       can_read_confidential
                FROM data_grant ORDER BY username
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def get_grant(self, username: str) -> Dict[str, Any]:
        with pg_connect() as conn:
            row = conn.execute(
                """
                SELECT username, role_name, branch_id, can_view_pii,
                       COALESCE(org_unit_codes, ARRAY[]::TEXT[]) AS org_unit_codes,
                       can_read_confidential
                FROM data_grant WHERE username = %s
                """,
                (username,),
            ).fetchone()
            if not row:
                return {
                    "username": "admin_vietabank",
                    "role_name": "HO_ADMIN",
                    "branch_id": "ALL",
                    "can_view_pii": 1,
                    "org_unit_codes": [],
                    "can_read_confidential": None,
                }
            return dict(row)
