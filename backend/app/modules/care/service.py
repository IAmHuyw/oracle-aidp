"""Smart notes, incidents, care plans and the live Điều 11/12 sales block."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from app.modules.audit.service import AuditService
from app.modules.customers.service import CustomerService
from app.modules.identity.grants import GrantService
from services.db import pg_connect


class CareService:
    def __init__(self, grants: GrantService, audit: AuditService, customers: CustomerService) -> None:
        self.grants = grants
        self.audit = audit
        self.customers = customers

    def check_live_compliance(
        self, cif: str, username: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Authoritative live DB check of Điều 11 / 48h cooling — NEVER cached in memory."""
        grant, rec, err = self.customers.assert_visible(cif, username)
        if err:
            return None, err
        with pg_connect() as conn:
            inc = conn.execute(
                """
                SELECT
                    SUM(CASE WHEN notes LIKE '%%STATUS:OPEN%%' THEN 1 ELSE 0 END) AS open_incident_count,
                    SUM(CASE WHEN notes LIKE '%%COOLING_OFF_PASSED:TRUE%%' THEN 1 ELSE 0 END) AS post_incident_ready,
                    MAX(CASE WHEN notes LIKE '%%STATUS:OPEN%%' THEN purpose END) AS open_incident_purpose,
                    MAX(CASE WHEN notes LIKE '%%STATUS:OPEN%%' THEN notes END) AS open_incident_notes
                FROM interaction_history
                WHERE cif = %s
                """,
                (str(cif),),
            ).fetchone()
            retained = conn.execute(
                "SELECT MAX(CASE WHEN status = 'LOCKED_ATM_RETAINED' THEN 1 ELSE 0 END) AS r FROM card_account WHERE cif = %s",
                (str(cif),),
            ).fetchone()
        open_inc = int((inc["open_incident_count"] if inc else 0) or 0)
        post_ready = int((inc["post_incident_ready"] if inc else 0) or 0)
        has_retained = int((retained["r"] if retained else 0) or 0)
        open_notes = (inc["open_incident_notes"] if inc else "") or ""
        m_ticket = re.search(r"TICKET:([A-Z0-9-]+)", open_notes)
        sales_suppressed = 1 if (open_inc > 0 or has_retained > 0) else 0
        return {
            "cif": str(cif),
            "full_name": rec["full_name"],
            "branch_id": rec["branch_id"],
            "sales_suppressed": sales_suppressed,
            "open_incident_count": open_inc,
            "open_ticket_id": m_ticket.group(1) if m_ticket else None,
            "open_incident_purpose": (inc["open_incident_purpose"] if inc else None),
            "post_incident_ready": post_ready,
            "has_retained_card": has_retained,
            "checked_live_at": datetime.now().isoformat(timespec="seconds"),
        }, None

    def save_smart_note(self, payload: Dict[str, Any], username: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        cif = str(payload.get("cif") or "").strip()
        detail, err = self.customers.get_customer_detail(cif, username)
        if err:
            return None, err
        profile = detail["profile"]
        note_id = f"SN-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:4].upper()}"
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        int_date = payload.get("interaction_date") or datetime.now().strftime("%Y-%m-%d")
        int_time = payload.get("interaction_time") or datetime.now().strftime("%H:%M")
        int_type = payload.get("interaction_type") or "Gặp mặt"
        channel = payload.get("channel") or "Chi nhánh"
        location = payload.get("location") or profile.get("branch_name") or ""
        raw_content = payload.get("raw_content") or ""
        ai_summary = payload.get("ai_summary") or ""
        customer_need = payload.get("customer_need") or ""
        interested = payload.get("interested_products") or []
        expected_value = float(payload.get("expected_value") or 0)
        actions = payload.get("actions") or []
        rec_prods = payload.get("recommended_products") or []
        sentiment = payload.get("sentiment") or "Tích cực"
        sev_rank = {"INCIDENT": 3, "VERIFY": 2, "GUIDE": 1}
        raw_cls = str(payload.get("classification") or "").strip().upper()
        if raw_cls not in sev_rank:
            raw_cls = "INCIDENT" if payload.get("trigger_suppression") else "GUIDE"
        ai_init_cls = str(payload.get("ai_initial_classification") or "").strip().upper()
        override_reason = str(payload.get("override_reason") or "").strip()
        if ai_init_cls in sev_rank and sev_rank[raw_cls] < sev_rank[ai_init_cls] and not override_reason:
            return None, "Vui lòng nhập lý do khi hạ mức cảnh báo sự cố so với phân tích AI."
        # Server-side authoritative suppression decision
        trigger_sup = 1 if raw_cls in ("INCIDENT", "VERIFY") else 0
        ticket_code = None

        with pg_connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (cif,))
            conn.execute(
                """
                INSERT INTO smart_notes (
                    note_id, cif, full_name, branch_id, rm_name, interaction_date, interaction_time,
                    interaction_type, channel, location, raw_content, ai_summary, customer_need,
                    interested_products_json, expected_value, actions_json, recommended_products_json,
                    sentiment, trigger_suppression, classification, override_reason, status, created_by, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    note_id, cif, profile["full_name"], profile["branch_id"], profile["rm_name"],
                    int_date, int_time, int_type, channel, location, raw_content, ai_summary,
                    customer_need, json.dumps(interested, ensure_ascii=False), expected_value,
                    json.dumps(actions, ensure_ascii=False), json.dumps(rec_prods, ensure_ascii=False),
                    sentiment, trigger_sup, raw_cls, override_reason, "COMPLETED", username, created_at,
                ),
            )
            next_id = int(conn.execute("SELECT COALESCE(MAX(interaction_id), 90000) + 1 AS next_id FROM interaction_history").fetchone()["next_id"])
            if trigger_sup:
                prefix = "TS" if raw_cls == "INCIDENT" else "XM"
                sev_txt = "HIGH" if raw_cls == "INCIDENT" else "MEDIUM"
                ticket_code = f"{prefix}-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:3].upper()}"
                note_body = f"[TICKET:{ticket_code} | STATUS:OPEN | SEVERITY:{sev_txt}] Smart Note AI ({raw_cls}): {ai_summary or raw_content}"
                purpose = "Sự cố khẩn từ Smart Note" if raw_cls == "INCIDENT" else "Cần xác minh từ Smart Note"
                # Pause SLA on open leads for this customer while incident is active
                conn.execute(
                    "UPDATE leads SET sla_paused = 1 WHERE cif = %s AND status NOT IN ('CLOSED','CANCELLED','REJECTED','CONVERTED','REVERSED')",
                    (cif,),
                )
            else:
                note_body = f"[STAGE:IN_PROGRESS] {ai_summary or raw_content}"
                purpose = f"Smart Note · {customer_need or int_type}"
            conn.execute(
                """
                INSERT INTO interaction_history (
                    interaction_id, cif, interaction_date, channel, purpose, notes,
                    branch_id, department_id, portfolio_id, source_system
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    next_id, cif, int_date, channel, purpose, note_body,
                    profile["branch_id"], profile.get("department_id", "DEP01"),
                    profile.get("portfolio_id", "PF01"), "SMART_NOTE_AI",
                ),
            )
            conn.commit()
            row = dict(conn.execute("SELECT * FROM smart_notes WHERE note_id = %s", (note_id,)).fetchone())

        row["interested_products"] = interested
        row["actions"] = actions
        row["recommended_products"] = rec_prods
        row["ticket_id"] = ticket_code
        self.audit.log_audit(
            username,
            "SAVE_SMART_NOTE",
            cif,
            f"Lưu Smart Note {note_id} [{raw_cls}]" + (f" · Mở phiếu {ticket_code}" if ticket_code else ""),
        )
        return row, None

    def close_incident(
        self,
        cif: str,
        ticket_id: str,
        resolution_note: str,
        cooling_off_passed: bool,
        username: str,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        grant, rec, err = self.customers.assert_visible(cif, username)
        if err:
            return None, err
        res_note = str(resolution_note or "").strip()
        if not res_note:
            return None, "Vui lòng nhập kết quả xử lý khi đóng phiếu sự cố."
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cooling_until = (datetime.now() + timedelta(hours=48)).strftime("%Y-%m-%d %H:%M")

        with pg_connect() as conn:
            rows = conn.execute(
                "SELECT interaction_id, notes FROM interaction_history WHERE cif = %s AND notes LIKE '%%STATUS:OPEN%%'",
                (str(cif),),
            ).fetchall()
            targets = [
                dict(r) for r in rows
                if not ticket_id or str(ticket_id).strip().upper() in str(r["notes"] or "").upper()
            ]
            if not targets:
                return None, "NOT_FOUND: Không tìm thấy phiếu sự cố đang mở cho khách hàng này."

            closed_count = 0
            for t in targets:
                old_notes = str(t["notes"] or "")
                replacement = (
                    "STATUS:CLOSED | COOLING_OFF_PASSED:TRUE"
                    if cooling_off_passed
                    else f"STATUS:CLOSED | COOLING_OFF_UNTIL:{cooling_until}"
                )
                new_notes = old_notes.replace("STATUS:OPEN", replacement) + f" | Đã đóng ({now_str} bởi {username}): {res_note}"
                conn.execute(
                    "UPDATE interaction_history SET notes = %s WHERE interaction_id = %s",
                    (new_notes, t["interaction_id"]),
                )
                closed_count += 1

            still_open = conn.execute(
                "SELECT COUNT(*) AS cnt FROM interaction_history WHERE cif = %s AND notes LIKE '%%STATUS:OPEN%%'",
                (str(cif),),
            ).fetchone()["cnt"]
            if int(still_open or 0) == 0:
                conn.execute("UPDATE leads SET sla_paused = 0 WHERE cif = %s", (str(cif),))
            conn.commit()

        self.audit.log_audit(
            username,
            "INCIDENT_CLOSED",
            str(cif),
            f"Đóng {closed_count} phiếu sự cố {ticket_id or ''} · {'Đã qua 48h hạ nhiệt' if cooling_off_passed else f'Hạ nhiệt tới {cooling_until}'} · {res_note[:120]}",
        )
        return {
            "cif": str(cif),
            "closed_count": closed_count,
            "ticket_id": ticket_id or "OPEN",
            "cooling_off_passed": bool(cooling_off_passed),
            "cooling_off_until": None if cooling_off_passed else cooling_until,
            "sla_resumed": int(still_open or 0) == 0,
        }, None

    def list_smart_notes(self, username: str, cif: Optional[str] = None) -> List[Dict[str, Any]]:
        grant = self.grants.get_grant(username)
        with pg_connect() as conn:
            q = "SELECT * FROM smart_notes WHERE 1=1"
            params: List[Any] = []
            if grant["branch_id"] != "ALL":
                q += " AND branch_id = %s"
                params.append(grant["branch_id"])
            if cif:
                q += " AND cif = %s"
                params.append(str(cif))
            q += " ORDER BY created_at DESC LIMIT 50"
            rows = [dict(r) for r in conn.execute(q, params).fetchall()]
        for sn in rows:
            sn["interested_products"] = json.loads(sn.get("interested_products_json") or "[]")
            sn["actions"] = json.loads(sn.get("actions_json") or "[]")
            sn["recommended_products"] = json.loads(sn.get("recommended_products_json") or "[]")
        return rows

    def create_care_plan(self, cif: str, username: str, title: str, steps: List[str]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        detail, err = self.customers.get_customer_detail(cif, username)
        if err:
            return None, err
        profile = detail["profile"]
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        key = f"careplan:{cif}:{datetime.now().strftime('%H%M%S')}"
        with pg_connect() as conn:
            conn.execute(
                "INSERT INTO rm_work_queue_status (item_key, cif, status, updated_by, updated_at) VALUES (%s, %s, %s, %s, %s)",
                (key, str(cif), "Đang triển khai", username, now),
            )
            next_id = int(conn.execute("SELECT COALESCE(MAX(interaction_id), 90000) + 1 AS next_id FROM interaction_history").fetchone()["next_id"])
            conn.execute(
                """
                INSERT INTO interaction_history (
                    interaction_id, cif, interaction_date, channel, purpose, notes,
                    branch_id, department_id, portfolio_id, source_system
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    next_id, str(cif), datetime.now().strftime("%Y-%m-%d"), "CRM",
                    f"Kế hoạch chăm sóc: {title}",
                    "[STAGE:IN_PROGRESS] " + " | ".join(steps[:5]),
                    profile["branch_id"], profile.get("department_id", "DEP01"),
                    profile.get("portfolio_id", "PF01"), "CARE_PLAN",
                ),
            )
            conn.commit()
        self.audit.log_audit(username, "CREATE_CARE_PLAN", cif, f"Tạo kế hoạch chăm sóc ({len(steps)} bước)")
        return {"item_key": key, "cif": cif, "title": title, "created_at": now}, None
