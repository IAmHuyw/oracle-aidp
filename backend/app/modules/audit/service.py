"""Audit log and AI telemetry."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from app.modules.identity.grants import GrantService
from services.db import pg_connect


class AuditService:
    def __init__(self, grants: GrantService) -> None:
        self.grants = grants

    def log_audit(
        self,
        username: str,
        action: str,
        target_cif: Optional[str] = None,
        details: str = "",
    ) -> None:
        grant = self.grants.find_grant(username) or {}  # failed logins name unknown users
        with pg_connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_log (username, role_name, action, target_cif, details, created_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    username,
                    grant.get("role_name", "UNKNOWN"),
                    action,
                    str(target_cif) if target_cif else None,
                    details,
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            conn.commit()

    def log_ai_event(
        self,
        event_type: str,
        cif: Optional[str],
        username: str,
        latency_ms: int = 0,
        ai_mode: str = "LOCAL_RAG_FALLBACK",
        product_code: Optional[str] = None,
        accepted: int = 0,
    ) -> int:
        with pg_connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO ai_telemetry (event_type, cif, username, latency_ms, ai_mode, product_code, accepted, feedback, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 0, %s)
                RETURNING id
                """,
                (
                    event_type,
                    str(cif) if cif else None,
                    username,
                    int(latency_ms or 0),
                    ai_mode,
                    product_code,
                    int(accepted),
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            row = cur.fetchone()
            conn.commit()
            return int((row or {}).get("id") or 0)

    def record_ai_feedback(self, event_id: int, rating: int, username: str) -> Dict[str, Any]:
        rating_val = 1 if int(rating) > 0 else (-1 if int(rating) < 0 else 0)
        with pg_connect() as conn:
            conn.execute(
                "UPDATE ai_telemetry SET feedback = %s, accepted = CASE WHEN %s > 0 THEN 1 ELSE accepted END WHERE id = %s",
                (rating_val, rating_val, int(event_id)),
            )
            conn.commit()
        label = "Hữu ích (👍)" if rating_val > 0 else "Chưa hài lòng (👎)"
        self.log_audit(username, "AI_FEEDBACK", None, f"Đánh giá câu trả lời AI #{event_id}: {label}")
        return {"event_id": int(event_id), "rating": rating_val, "saved": True}

    def list_audit_logs(self, username: str, limit: int = 50) -> List[Dict[str, Any]]:
        grant = self.grants.get_grant(username)
        with pg_connect() as conn:
            if grant["branch_id"] == "ALL":
                rows = conn.execute(
                    "SELECT * FROM audit_log ORDER BY id DESC LIMIT %s", (limit,)
                ).fetchall()
            elif grant.get("role_name") == "BRANCH_MANAGER":
                rows = conn.execute(
                    """
                    SELECT a.*
                    FROM audit_log a
                    JOIN data_grant g ON g.username = a.username
                    WHERE g.branch_id = %s
                    ORDER BY a.id DESC
                    LIMIT %s
                    """,
                    (grant["branch_id"], limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM audit_log WHERE username = %s ORDER BY id DESC LIMIT %s",
                    (username, limit),
                ).fetchall()
            return [dict(r) for r in rows]

    def list_audit_logs_paginated(
        self,
        username: str,
        page: int = 1,
        page_size: int = 20,
        search: str = "", start=None,end=None,
    ) -> Dict[str, Any]:
        grant = self.grants.get_grant(username)
        page = max(1, int(page))
        page_size = max(1, min(200, int(page_size)))
        offset = (page - 1) * page_size
        q = search.strip()
        like = f"%{q}%"

        with pg_connect() as conn:
            where_parts: List[str] = []
            params: List[Any] = []
            from_sql = "FROM audit_log a"

            if grant["branch_id"] == "ALL":
                pass
            elif grant.get("role_name") == "BRANCH_MANAGER":
                from_sql = "FROM audit_log a JOIN data_grant g ON g.username = a.username"
                where_parts.append("g.branch_id = %s")
                params.append(grant["branch_id"])
            else:
                where_parts.append("a.username = %s")
                params.append(username)

            if start:
                where_parts.append("left(a.created_at::text,10)>=%s")
                params.append(start.isoformat())
            if end:
                where_parts.append("left(a.created_at::text,10)<=%s")
                params.append(end.isoformat())
            if q:
                where_parts.append(
                    "(LOWER(COALESCE(a.username, '')) LIKE LOWER(%s) "
                    "OR LOWER(COALESCE(a.action, '')) LIKE LOWER(%s) "
                    "OR LOWER(COALESCE(a.target_cif, '')) LIKE LOWER(%s) "
                    "OR LOWER(COALESCE(a.details, '')) LIKE LOWER(%s))"
                )
                params.extend([like, like, like, like])

            where_sql = f"WHERE {' AND '.join(where_parts)}" if where_parts else ""
            total_row = conn.execute(f"SELECT COUNT(*) AS cnt {from_sql} {where_sql}", tuple(params)).fetchone()
            total = int(total_row["cnt"] if total_row else 0)
            rows = conn.execute(
                f"SELECT a.* {from_sql} {where_sql} ORDER BY a.id DESC LIMIT %s OFFSET %s",
                tuple([*params, page_size, offset]),
            ).fetchall()
            total_pages = max(1, (total + page_size - 1) // page_size)
            return {
                "logs": [dict(r) for r in rows],
                "total": total,
                "page": min(page, total_pages),
                "page_size": page_size,
                "total_pages": total_pages,
            }
