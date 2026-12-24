"""Data-access grants: which branch a user may see and whether PII is shown."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import HTTPException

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
        """Grant of a known user. Anyone without one gets no access at all."""
        grant = self.find_grant(username)
        if grant is None:
            raise HTTPException(403, "Tài khoản chưa được cấp phạm vi dữ liệu.")
        return grant

    def find_grant(self, username: str) -> Optional[Dict[str, Any]]:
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
            return dict(row) if row else None
