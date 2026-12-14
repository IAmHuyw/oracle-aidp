"""Service layer for Enterprise Knowledge Data Platform Connected Consumer Apps."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from fastapi import HTTPException

from app.database.db import get_conn

APP_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_\-]{1,48}$")
VALID_MAX_SEC = ("PUBLIC", "INTERNAL", "RESTRICTED", "CONFIDENTIAL")
VALID_APP_STATUS = ("ACTIVE", "SUSPENDED")


def _serialize_app(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "app_id": row["app_id"],
        "name": row["name"],
        "description": row.get("description") or "",
        "allowed_domains": list(row.get("allowed_domains") or ["ALL"]),
        "allowed_units": list(row.get("allowed_units") or ["ALL"]),
        "max_security_code": (row.get("max_security_code") or "CONFIDENTIAL").upper(),
        "can_write": bool(row.get("can_write")),
        "status": (row.get("status") or "ACTIVE").upper(),
        "created_at": str(row["created_at"]) if row.get("created_at") else None,
        "updated_at": str(row["updated_at"]) if row.get("updated_at") else None,
    }


def get_consumer_app(app_id: str) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM kb_consumer_apps WHERE app_id = %s", (app_id,))
            row = cur.fetchone()
    return _serialize_app(row) if row else None


def list_consumer_apps() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT a.*,
                       (SELECT COUNT(*) FROM kb_audit_feedback f WHERE f.consumer_app_id = a.app_id) AS audit_events
                FROM kb_consumer_apps a
                ORDER BY (a.app_id = 'vietabank_c360') DESC, a.created_at ASC
                """
            )
            rows = cur.fetchall()
    out: List[Dict[str, Any]] = []
    for r in rows:
        item = _serialize_app(r)
        item["audit_events"] = int(r.get("audit_events") or 0)
        out.append(item)
    return out


def create_consumer_app(
    *,
    app_id: str,
    name: str,
    description: str = "",
    allowed_domains: Optional[List[str]] = None,
    allowed_units: Optional[List[str]] = None,
    max_security_code: str = "PUBLIC",
    can_write: bool = False,
) -> Dict[str, Any]:
    aid = (app_id or "").strip().lower()
    if not APP_ID_RE.match(aid):
        raise HTTPException(status_code=400, detail="Mã ứng dụng chỉ gồm chữ thường, số, gạch dưới/ngang (2-49 ký tự).")
    clean_name = (name or "").strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="Tên ứng dụng không được để trống.")
    sec = (max_security_code or "PUBLIC").strip().upper()
    if sec not in VALID_MAX_SEC:
        raise HTTPException(status_code=400, detail=f"Độ mật tối đa không hợp lệ: {sec}")
    doms = [d.strip().upper() for d in (allowed_domains or ["ALL"]) if d.strip()] or ["ALL"]
    units = [u.strip().upper() for u in (allowed_units or ["ALL"]) if u.strip()] or ["ALL"]

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM kb_consumer_apps WHERE app_id = %s", (aid,))
            if cur.fetchone():
                raise HTTPException(status_code=409, detail=f"Ứng dụng '{aid}' đã tồn tại.")
            cur.execute(
                """
                INSERT INTO kb_consumer_apps (
                    app_id, name, description, allowed_domains, allowed_units,
                    max_security_code, can_write, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'ACTIVE')
                RETURNING *
                """,
                (aid, clean_name, (description or "").strip(), doms, units, sec, bool(can_write)),
            )
            row = cur.fetchone()
        conn.commit()
    item = _serialize_app(row)
    item["audit_events"] = 0
    return item


def update_consumer_app(
    app_id: str,
    *,
    name: Optional[str] = None,
    description: Optional[str] = None,
    allowed_domains: Optional[List[str]] = None,
    allowed_units: Optional[List[str]] = None,
    max_security_code: Optional[str] = None,
    can_write: Optional[bool] = None,
    status: Optional[str] = None,
) -> Dict[str, Any]:
    aid = (app_id or "").strip().lower()
    sets: List[str] = ["updated_at = NOW()"]
    params: List[Any] = []

    if name is not None:
        clean_name = name.strip()
        if not clean_name:
            raise HTTPException(status_code=400, detail="Tên ứng dụng không được để trống.")
        sets.append("name = %s")
        params.append(clean_name)
    if description is not None:
        sets.append("description = %s")
        params.append(description.strip())
    if allowed_domains is not None:
        doms = [d.strip().upper() for d in allowed_domains if d.strip()] or ["ALL"]
        sets.append("allowed_domains = %s")
        params.append(doms)
    if allowed_units is not None:
        units = [u.strip().upper() for u in allowed_units if u.strip()] or ["ALL"]
        sets.append("allowed_units = %s")
        params.append(units)
    if max_security_code is not None:
        sec = max_security_code.strip().upper()
        if sec not in VALID_MAX_SEC:
            raise HTTPException(status_code=400, detail=f"Độ mật tối đa không hợp lệ: {sec}")
        sets.append("max_security_code = %s")
        params.append(sec)
    if can_write is not None:
        sets.append("can_write = %s")
        params.append(bool(can_write))
    if status is not None:
        st = status.strip().upper()
        if st not in VALID_APP_STATUS:
            raise HTTPException(status_code=400, detail=f"Trạng thái không hợp lệ: {st}")
        sets.append("status = %s")
        params.append(st)

    params.append(aid)
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE kb_consumer_apps SET {', '.join(sets)} WHERE app_id = %s RETURNING *",
                params,
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail=f"Không tìm thấy ứng dụng '{aid}'.")
        conn.commit()
    return _serialize_app(row)
