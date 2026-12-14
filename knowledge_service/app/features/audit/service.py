"""Multi-tenant Audit query service for KBM Platform."""

from __future__ import annotations

from typing import Any, Dict, List

from app.database.db import get_conn


def list_audit(limit: int = 40, consumer_app_id: str = "") -> List[Dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            if consumer_app_id:
                cur.execute(
                    """
                    SELECT id, consumer_app_id, username, agent_id, action_type, doc_id, query_text,
                           rating, comment, latency_ms, detail_json, created_at
                    FROM kb_audit_feedback
                    WHERE consumer_app_id = %s
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    [consumer_app_id, limit],
                )
            else:
                cur.execute(
                    """
                    SELECT id, consumer_app_id, username, agent_id, action_type, doc_id, query_text,
                           rating, comment, latency_ms, detail_json, created_at
                    FROM kb_audit_feedback
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    [limit],
                )
            return [dict(r) for r in cur.fetchall()]
