"""Smart notes, incidents, care plans and the live Điều 11/12 sales block."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from app.modules.audit.service import AuditService
from app.modules.care.incident_signals import detect
from app.modules.customers.interactions import add_interaction
from app.modules.customers.rule_registry import load_release
from app.modules.customers.sales_block import (
    COOLING_HOURS,
    close_header,
    confirm_header,
    load_tickets,
    local_now,
    make_card_incident_header,
    sales_block,
)
from app.modules.customers.service import CustomerService
from app.modules.identity.grants import GrantService
from app.modules.identity.pii import for_viewer
from services.db import pg_connect


class CareService:
    def __init__(self, grants: GrantService, audit: AuditService, customers: CustomerService, events: Any = None) -> None:
        self.grants = grants
        self.audit = audit
        self.customers = customers
        self.events = events

    def check_live_compliance(
        self, cif: str, username: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Live DB check of Điều 11 and the configured cooling-off. Never cached in memory."""
        grant, rec, err = self.customers.assert_visible(cif, username)
        if err:
            return None, err
        with pg_connect() as conn:
            cooling_hours = int(load_release(conn)["parameters"].get("cooling_hours", COOLING_HOURS))
            block = sales_block(conn, cif, cooling_hours=cooling_hours)
        return {
            "cif": str(cif),
            "full_name": rec["full_name"],
            "branch_id": rec["branch_id"],
            **block,
            "checked_live_at": local_now().isoformat(timespec="seconds"),
        }, None

    @staticmethod
    def _classify_note(payload: Dict[str, Any]) -> Tuple[str, bool, List[str], Optional[str]]:
        """(level, decided by the server, incident signs found in the text, error).

        The text is checked on every save: an incident written as an ordinary note must not stay unnoticed.
        """
        rank = {"INCIDENT": 3, "VERIFY": 2, "GUIDE": 1}
        chosen = str(payload.get("classification") or "").strip().upper()
        if chosen not in rank and payload.get("trigger_suppression"):
            chosen = "INCIDENT"
        ai_level = str(payload.get("ai_initial_classification") or "").strip().upper()
        reason = str(payload.get("override_reason") or "").strip()
        signs = detect(payload.get("raw_content") or payload.get("ai_summary"))["matched"]
        if rank.get(chosen, 1) < rank.get(ai_level, 1) and not reason:
            return chosen, False, signs, "Vui lòng nhập lý do khi hạ mức cảnh báo sự cố so với phân tích AI."
        if chosen in ("INCIDENT", "VERIFY"):
            return chosen, False, signs, None
        if signs and not reason:
            if ai_level not in rank:
                return "VERIFY", True, signs, None
            return chosen, False, signs, (
                f"Ghi chú có dấu hiệu sự cố ({', '.join(signs)}). Hãy chọn mức \"Sự cố khẩn\" hoặc \"Cần xác minh\", "
                "hoặc nhập lý do giữ mức \"Hướng dẫn DV\"."
            )
        return "GUIDE", chosen not in rank, signs, None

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
        override_reason = str(payload.get("override_reason") or "").strip()
        raw_cls, auto_classified, signs, err = self._classify_note(payload)
        if err:
            return None, err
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
            if trigger_sup:
                prefix = "TS" if raw_cls == "INCIDENT" else "XM"
                sev_txt = "HIGH" if raw_cls == "INCIDENT" else "MEDIUM"
                open_ticket = next((t["ticket_id"] for t in load_tickets(conn, cif) if t["kind"] == "incident"), None)
                if auto_classified and open_ticket:
                    ticket_code = open_ticket  # most likely about the incident already being handled
                else:
                    ticket_code = f"{prefix}-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:3].upper()}"
                note_body = f"[TICKET:{ticket_code} | STATUS:OPEN | SEVERITY:{sev_txt}] Smart Note AI ({raw_cls}): {ai_summary or raw_content}"
                purpose = "Sự cố khẩn từ Smart Note" if raw_cls == "INCIDENT" else "Cần xác minh từ Smart Note"
                # Pause SLA on open leads for this customer while incident is active
                conn.execute(
                    """WITH paused AS (
                           UPDATE leads SET sla_paused=1 WHERE cif=%s AND sla_paused=0
                           AND status NOT IN ('CLOSED','CANCELLED','REJECTED','CONVERTED','REVERSED')
                           RETURNING lead_id, cif, status
                       )
                       INSERT INTO lead_events (lead_id, cif, from_status, to_status, actor, reason,
                                                transaction_ref, revenue_delta, occurred_at)
                       SELECT lead_id, cif, status, 'SLA_PAUSED', %s, %s, '', 0, %s FROM paused""",
                    (cif, username, f"Tạm dừng SLA do phiếu {ticket_code}", str(datetime.now().replace(microsecond=0))),
                )
            else:
                note_body = f"[STAGE:IN_PROGRESS] {ai_summary or raw_content}"
                purpose = f"Smart Note · {customer_need or int_type}"
            add_interaction(
                conn, cif, day=int_date, channel=channel, purpose=purpose, notes=note_body, source="SMART_NOTE_AI",
            )
            conn.commit()
            row = dict(conn.execute("SELECT * FROM smart_notes WHERE note_id = %s", (note_id,)).fetchone())

        row["interested_products"] = interested
        row["actions"] = actions
        row["recommended_products"] = rec_prods
        row["ticket_id"] = ticket_code
        row["auto_classified"] = auto_classified
        details = [f"Lưu Smart Note {note_id} [{raw_cls}]"]
        if ticket_code:
            details.append(f"Ghi vào phiếu {ticket_code}" if ticket_code == open_ticket else f"Mở phiếu {ticket_code}")
        if signs:
            details.append(f"{'Hệ thống tự nhận diện' if auto_classified else 'Dấu hiệu trong ghi chú'}: {', '.join(signs)}")
        if override_reason:
            details.append(f"Lý do hạ mức: {override_reason[:200]}")
        self.audit.log_audit(username, "SAVE_SMART_NOTE", cif, " · ".join(details))
        if self.events and trigger_sup:
            self.events.dispatch_event(cif, "INCIDENT_OPENED", f"smart_note:{note_id}")
        return row, None

    def close_incident(
        self,
        cif: str,
        ticket_id: str,
        resolution_note: str,
        cooling_off_passed: bool,
        username: str,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Close one ticket and start the effective cooling period."""
        if cooling_off_passed:
            with pg_connect() as conn:
                hours = load_release(conn)["parameters"].get("cooling_hours", COOLING_HOURS)
            return None, f"Không thể bỏ qua {hours} giờ hạ nhiệt. Hãy đóng phiếu và gọi hỏi thăm khi hết thời gian chờ."
        grant, rec, err = self.customers.assert_visible(cif, username)
        if err:
            return None, err
        res_note = str(resolution_note or "").strip()
        if not res_note:
            return None, "Vui lòng nhập kết quả xử lý khi đóng phiếu sự cố."
        code = str(ticket_id or "").strip().upper()
        now = local_now()

        with pg_connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (str(cif),))
            cooling_hours = int(load_release(conn)["parameters"].get("cooling_hours", COOLING_HOURS))
            open_tickets = {t["ticket_id"]: t for t in load_tickets(conn, cif, cooling_hours=cooling_hours) if t["kind"] == "incident"}
            if open_tickets and not code:
                return None, f"Vui lòng chọn mã phiếu cần đóng. Phiếu đang mở: {', '.join(open_tickets)}."
            if code not in open_tickets:
                return None, f"NOT_FOUND: Không tìm thấy phiếu sự cố đang mở{f' mã {code}' if code else ''} của khách hàng này."

            for row in open_tickets.pop(code)["rows"]:
                conn.execute(
                    "UPDATE interaction_history SET notes = %s WHERE interaction_id = %s",
                    (f"{close_header(row['notes'], now, cooling_hours=cooling_hours)} | Đã đóng ({now:%Y-%m-%d %H:%M:%S} bởi {username}): {res_note}", row["interaction_id"]),
                )
            conn.commit()
            block = sales_block(conn, cif, cooling_hours=cooling_hours)

        self.audit.log_audit(
            username, "INCIDENT_CLOSED", str(cif),
            f"Đóng phiếu sự cố {code} · Chờ {cooling_hours} giờ, đến {block['cooling_off_until']} · {res_note[:120]}",
        )
        if self.events:
            self.events.dispatch_event(str(cif), "INCIDENT_CLOSED", f"close:{code}:{now.strftime('%Y%m%d%H%M%S')}")
        return {
            "cif": str(cif),
            "closed_count": 1,
            "ticket_id": code,
            "cooling_off_passed": False,
            "sla_resumed": not block["sales_suppressed"],
            **block,
        }, None

    @staticmethod
    def _pause_open_lead_sla(conn: Any, cif: str, username: str, reason: str) -> None:
        conn.execute(
            """WITH paused AS (
                   UPDATE leads SET sla_paused=1 WHERE cif=%s AND sla_paused=0
                   AND status NOT IN ('CLOSED','CANCELLED','REJECTED','CONVERTED','REVERSED')
                   RETURNING lead_id, cif, status
               )
               INSERT INTO lead_events (lead_id, cif, from_status, to_status, actor, reason,
                                        transaction_ref, revenue_delta, occurred_at)
               SELECT lead_id, cif, status, 'SLA_PAUSED', %s, %s, '', 0, %s FROM paused""",
            (cif, username, reason, str(local_now().replace(microsecond=0))),
        )

    @staticmethod
    def _resume_if_clear(conn, cif, cooling_hours: int = COOLING_HOURS):
        block = sales_block(conn, cif, cooling_hours=cooling_hours)
        if block["sales_suppressed"]:
            return block
        now = local_now().replace(microsecond=0)
        rows = conn.execute(
            """SELECT l.lead_id, l.created_at, l.sla_deadline,
                      (SELECT occurred_at FROM lead_events e WHERE e.lead_id=l.lead_id
                       AND e.to_status='SLA_PAUSED' ORDER BY e.id DESC LIMIT 1) AS paused_at
               FROM leads l WHERE cif=%s AND sla_paused=1 FOR UPDATE""", (cif,),
        ).fetchall()
        for row in rows:
            deadline = row["sla_deadline"]
            # Legacy pauses have no reliable timestamp. Preserve their deadline.
            if row["paused_at"]:
                try:
                    original = datetime.fromisoformat(str(deadline))
                except ValueError:
                    original = datetime.fromisoformat(str(row["created_at"])[:19]) + timedelta(hours=48)
                elapsed = now - datetime.fromisoformat(str(row["paused_at"]))
                deadline = str(original + max(elapsed, timedelta()))
            conn.execute("UPDATE leads SET sla_paused=0, sla_deadline=%s WHERE lead_id=%s",
                         (deadline, row["lead_id"]))
        return block

    def resolve_retained(self, cif: str, card_id: str, resolution: str, note: str, username: str):
        _, rec, err = self.customers.assert_visible(cif, username)
        if err:
            return None, err
        clean_note = str(note or "").strip()
        if not clean_note or resolution not in ("RETURNED", "REISSUED"):
            return None, "Cần ghi rõ kết quả và ghi chú nhận thẻ."
        now = local_now()
        with pg_connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (cif,))
            changed = conn.execute(
                """UPDATE card_account SET status=%s WHERE cif=%s AND card_id=%s
                   AND status='LOCKED_ATM_RETAINED' RETURNING branch_id""", (resolution, cif, card_id),
            ).fetchone()
            if not changed:
                return None, "Không tìm thấy thẻ đang bị giữ của khách hàng này."
            cooling_hours = int(load_release(conn)["parameters"].get("cooling_hours", COOLING_HOURS))
            active_tickets = [t for t in load_tickets(conn, cif, cooling_hours=cooling_hours) if t["kind"] is not None]
            claimed_tickets = {
                r["ticket_id"]
                for r in conn.execute(
                    "SELECT ticket_id FROM card_retention_incidents WHERE cif=%s AND card_id<>%s",
                    (cif, card_id),
                ).fetchall()
            }
            # Match a ticket explicitly bound to this card, or an unclaimed real TS- incident ticket (never XM- or another card's ATM- ticket).
            linked_ticket = next(
                (t for t in active_tickets if t.get("card_id") == card_id),
                None,
            ) or next(
                (
                    t for t in active_tickets
                    if not t["ticket_id"].startswith(("XM-", "ATM-"))
                    and not t.get("card_id")
                    and t["ticket_id"] not in claimed_tickets
                ),
                None,
            )
            action = "Đã trả thẻ" if resolution == "RETURNED" else "Đã cấp lại thẻ"
            branch_id = changed["branch_id"] or rec["branch_id"]
            if linked_ticket:
                ticket_code = linked_ticket["ticket_id"]
                cooling_until_str = linked_ticket["cooling_end"].strftime("%Y-%m-%d %H:%M") if linked_ticket["cooling_end"] else None
                add_interaction(
                    conn, cif, channel="CRM", purpose=action, source="CARD_RESOLUTION",
                    notes=f"{action} · {card_id} · {clean_note}",
                )
            else:
                ticket_code = f"ATM-{now.strftime('%Y%m%d')}-{str(uuid.uuid4())[:4].upper()}"
                header, cooling_until_str = make_card_incident_header(ticket_code, card_id, now, cooling_hours=cooling_hours)
                self._pause_open_lead_sla(conn, cif, username, f"Tạm dừng SLA do sự cố nuốt thẻ {ticket_code}")
                add_interaction(
                    conn, cif, channel="CRM", purpose=f"Xử lý thẻ bị giữ ({action})", source="CARD_RESOLUTION",
                    notes=f"{header} {action} · {card_id} · {clean_note}",
                )
            incident_id = f"CRI-{uuid.uuid4().hex[:12].upper()}"
            conn.execute(
                """INSERT INTO card_retention_incidents
                   (incident_id, cif, branch_id, card_id, ticket_id, resolution, status,
                    card_resolved_at, cooling_off_until, resolution_note, resolved_by)
                   VALUES (%s, %s, %s, %s, %s, %s, 'COOLING', %s, %s, %s, %s)""",
                (
                    incident_id, cif, branch_id, card_id, ticket_code, resolution,
                    now.strftime("%Y-%m-%d %H:%M:%S"), cooling_until_str, clean_note, username,
                ),
            )
            block = self._resume_if_clear(conn, cif, cooling_hours=cooling_hours)
            conn.commit()
        self.audit.log_audit(username, "RESOLVE_RETAINED_CARD", cif, f"{action} · {card_id} · {ticket_code} · {clean_note[:120]}")
        if self.events:
            self.events.dispatch_event(cif, "CARD_RETAINED_RESOLVED", f"card_resolve:{incident_id}")
        return {"cif": cif, "card_id": card_id, "ticket_id": ticket_code, "resolution": resolution, **block}, None

    def record_followup(self, cif: str, satisfied: bool, note: str, username: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """The call after an incident (Điều 12 khoản 2). One call covers every ticket of the customer that waits for it."""
        grant, rec, err = self.customers.assert_visible(cif, username)
        if err:
            return None, err
        text = str(note or "").strip()
        if not text:
            return None, "Vui lòng ghi lại nội dung cuộc gọi hỏi thăm."
        cif, now = str(cif), local_now()

        with pg_connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (cif,))
            cooling_hours = int(load_release(conn)["parameters"].get("cooling_hours", COOLING_HOURS))
            block = sales_block(conn, cif, cooling_hours=cooling_hours)
            if block["sales_block_kind"] != "followup":
                why = block["sales_block_reason"] or "Khách hàng không có phiếu nào đang chờ gọi hỏi thăm"
                return None, f"Chưa thể ghi nhận cuộc gọi hỏi thăm. {why}."
            waiting = [t for t in load_tickets(conn, cif, cooling_hours=cooling_hours) if t["kind"] == "followup"]
            codes = [t["ticket_id"] for t in waiting]
            for row in [row for t in waiting for row in t["rows"]] if satisfied else []:
                conn.execute(
                    "UPDATE interaction_history SET notes = %s WHERE interaction_id = %s",
                    (confirm_header(row["notes"], now), row["interaction_id"]),
                )
            if satisfied and codes:
                conn.execute(
                    """UPDATE card_retention_incidents
                       SET followup_confirmed_at = %s, status = 'COMPLETED'
                       WHERE cif = %s AND ticket_id = ANY(%s) AND followup_confirmed_at IS NULL""",
                    (now.strftime("%Y-%m-%d %H:%M:%S"), cif, codes),
                )
            answer = "hài lòng" if satisfied else "chưa hài lòng"
            add_interaction(
                conn, cif, channel="Điện thoại", purpose="Gọi hỏi thăm sau sự cố", source="FOLLOW_UP",
                notes=f"Hỏi thăm sau phiếu {', '.join(codes)} · Khách {answer}: {text}",
            )
            block = self._resume_if_clear(conn, cif, cooling_hours=cooling_hours)
            conn.commit()

        self.audit.log_audit(username, "INCIDENT_FOLLOWUP", cif, f"Gọi hỏi thăm sau phiếu {', '.join(codes)} · Khách {answer} · {text[:120]}")
        if self.events:
            self.events.dispatch_event(cif, "FOLLOWUP_RECORDED", f"followup:{cif}:{now.strftime('%Y%m%d%H%M%S')}:{int(satisfied)}")
        return {"cif": cif, "satisfied": satisfied, "tickets": codes, **block}, None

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
        return for_viewer(rows, grant)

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
            add_interaction(
                conn, cif, channel="CRM", purpose=f"Kế hoạch chăm sóc: {title}",
                notes="[STAGE:IN_PROGRESS] " + " | ".join(steps[:5]), source="CARE_PLAN",
            )
            conn.commit()
        self.audit.log_audit(username, "CREATE_CARE_PLAN", cif, f"Tạo kế hoạch chăm sóc ({len(steps)} bước)")
        return {"item_key": key, "cif": cif, "title": title, "created_at": now}, None
