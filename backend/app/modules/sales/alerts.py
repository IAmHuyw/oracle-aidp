"""Recommendation feedback and real-time RM alerts."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from app.modules.audit.service import AuditService
from app.modules.customers.gold import GoldRepository
from app.modules.customers.service import CustomerService
from app.modules.identity.grants import GrantService
from services.db import pg_connect


class AlertFeedbackService:
    def __init__(self, grants: GrantService, audit: AuditService, gold: GoldRepository, customers: CustomerService) -> None:
        self.grants = grants
        self.audit = audit
        self.gold = gold
        self.customers = customers

    def save_recommendation_feedback(
        self, payload: Dict[str, Any], username: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        cif = str(payload.get("cif") or "").strip()
        detail, err = self.customers.get_customer_detail(cif, username)
        if err:
            return None, err
        profile = detail["profile"]
        action_type = str(payload.get("action_type") or "REJECTED").upper()
        if action_type not in ("ACCEPTED", "REJECTED", "FOLLOW_UP"):
            return None, "action_type phải là ACCEPTED, REJECTED hoặc FOLLOW_UP."
        reject_reason = str(payload.get("reject_reason") or "").strip()
        followup_date = str(payload.get("followup_date") or "").strip()
        note = str(payload.get("note") or "").strip()
        if action_type == "REJECTED" and not reject_reason:
            return None, "Vui lòng chọn lý do từ chối khuyến nghị."

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        fb_id = f"FB-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{str(cif)[-3:]}"
        product_code = str(payload.get("product_code") or profile.get("next_best_offer_code") or "")
        product_name = str(payload.get("product_name") or profile.get("next_best_offer_name") or "Khuyến nghị NBO")
        item_key = str(payload.get("item_key") or "").strip()

        with pg_connect() as conn:
            conn.execute(
                """
                INSERT INTO recommendation_feedback
                (feedback_id, cif, full_name, branch_id, rm_name, product_code, product_name,
                 action_type, reject_reason, followup_date, note, created_by, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    fb_id,
                    cif,
                    profile.get("full_name", ""),
                    profile.get("branch_id", ""),
                    profile.get("rm_name", ""),
                    product_code,
                    product_name,
                    action_type,
                    reject_reason,
                    followup_date,
                    note,
                    username,
                    now,
                ),
            )
            if item_key:
                wq_status = (
                    f"Hẹn gọi {followup_date}" if action_type == "FOLLOW_UP" and followup_date
                    else "Đã từ chối NBO" if action_type == "REJECTED"
                    else "Đã tiếp nhận"
                )
                conn.execute(
                    """
                    INSERT INTO rm_work_queue_status (item_key, cif, status, updated_by, updated_at)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (item_key) DO UPDATE SET
                        status = EXCLUDED.status,
                        updated_by = EXCLUDED.updated_by,
                        updated_at = EXCLUDED.updated_at
                    """,
                    (item_key, cif, wq_status, username, now),
                )
            conn.commit()

        detail_msg = (
            f"Từ chối NBO ({product_name}): {reject_reason}"
            if action_type == "REJECTED"
            else f"Hẹn follow-up ({product_name}) ngày {followup_date or 'sắp tới'}"
            if action_type == "FOLLOW_UP"
            else f"Tiếp nhận NBO ({product_name})"
        )
        self.audit.log_audit(username, "RECOMMENDATION_FEEDBACK", cif, detail_msg)
        return {
            "feedback_id": fb_id,
            "cif": cif,
            "full_name": profile.get("full_name", ""),
            "branch_id": profile.get("branch_id", ""),
            "rm_name": profile.get("rm_name", ""),
            "action_type": action_type,
            "product_code": product_code,
            "product_name": product_name,
            "reject_reason": reject_reason,
            "followup_date": followup_date,
            "note": note,
            "created_by": username,
            "created_at": now,
        }, None

    def list_recommendation_feedback(
        self, username: str, cif: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        grant = self.grants.get_grant(username)
        with pg_connect() as conn:
            rows = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM recommendation_feedback ORDER BY created_at DESC LIMIT 100"
                ).fetchall()
            ]
        if grant["branch_id"] != "ALL":
            rows = [r for r in rows if r.get("branch_id") == grant["branch_id"]]
        if cif:
            rows = [r for r in rows if str(r.get("cif")) == str(cif)]
        return rows

    def list_rm_alerts(self, username: str) -> Dict[str, Any]:
        grant = self.grants.get_grant(username)
        with pg_connect() as conn:
            rows = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM rm_alerts ORDER BY created_at DESC LIMIT 50"
                ).fetchall()
            ]
        if grant["branch_id"] != "ALL":
            rows = [r for r in rows if r.get("branch_id") == grant["branch_id"]]
        unread_count = sum(1 for r in rows if r.get("status") == "UNREAD")
        handled_count = sum(1 for r in rows if r.get("status") == "HANDLED")
        return {
            "alerts": rows,
            "unread_count": unread_count,
            "total": len(rows),
            "handled_count": handled_count,
            "handling_rate": round(handled_count / max(len(rows), 1) * 100, 1) if rows else 100.0,
        }

    def update_rm_alert_status(
        self, alert_id: str, status: str, username: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        st = str(status or "HANDLED").upper()
        if st not in ("UNREAD", "READ", "HANDLED"):
            return None, "Trạng thái Alert không hợp lệ."
        grant = self.grants.get_grant(username)
        with pg_connect() as conn:
            row = conn.execute("SELECT * FROM rm_alerts WHERE alert_id = %s", (alert_id,)).fetchone()
            if not row:
                return None, f"NOT_FOUND: Không tìm thấy cảnh báo {alert_id}"
            alert = dict(row)
            if grant["branch_id"] != "ALL" and alert.get("branch_id") != grant["branch_id"]:
                return None, "FORBIDDEN: Bạn không có quyền xử lý cảnh báo của chi nhánh khác."
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            handled_by = username if st == "HANDLED" else alert.get("handled_by")
            handled_at = now if st == "HANDLED" else alert.get("handled_at")
            conn.execute(
                "UPDATE rm_alerts SET status = %s, handled_by = %s, handled_at = %s WHERE alert_id = %s",
                (st, handled_by, handled_at, alert_id),
            )
            conn.commit()
        if st == "HANDLED":
            self.audit.log_audit(username, "ALERT_HANDLED", str(alert.get("cif")), f"Đã xử lý cảnh báo {alert_id}: {alert.get('title')}")
        alert["status"] = st
        alert["handled_by"] = handled_by
        alert["handled_at"] = handled_at
        return alert, None

    def simulate_rm_alert(
        self, username: str, event_type: str = "LOGIN_FAIL", cif: Optional[str] = None
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        grant = self.grants.get_grant(username)
        all_rows = self.gold.rows()
        visible_rows = (
            all_rows if grant["branch_id"] == "ALL" else [r for r in all_rows if r["branch_id"] == grant["branch_id"]]
        )
        if not visible_rows:
            return None, "Không tìm thấy khách hàng trong phạm vi quyền."

        target = None
        if cif:
            target = next((r for r in visible_rows if str(r["cif"]) == str(cif)), None)
        if not target:
            priority_rows = [r for r in visible_rows if r.get("segment") in ("Priority", "Affluent")]
            pool = priority_rows or visible_rows
            idx = int(datetime.now().timestamp()) % len(pool)
            target = pool[idx]

        ev_map = {
            "LOGIN_FAIL": (
                "HIGH",
                "Đăng nhập Mobile Banking thất bại 5 lần liên tiếp",
                f"Hệ thống SmartBanking ghi nhận 5 lần xác thực thất bại cho KH {target['full_name']} ({target['segment']}).",
                "Gọi xác minh chủ tài khoản & hỗ trợ mở khóa ngay",
            ),
            "CARD_LOCKED": (
                "HIGH",
                "Thẻ tín dụng quốc tế bị từ chối giao dịch",
                f"Giao dịch thanh toán trực tuyến của KH {target['full_name']} bị tạm chặn bảo mật.",
                "Liên hệ KH xác nhận giao dịch & hỗ trợ mở lại hạn mức",
            ),
            "COMPLAINT": (
                "HIGH",
                "Phát sinh phản ánh dịch vụ từ Contact Center",
                f"Tổng đài vừa tiếp nhận yêu cầu khẩn từ KH {target['full_name']} — cần ưu tiên xử lý trước khi chào bán.",
                "Tạm dừng chào bán chéo & gọi chăm sóc khôi phục trải nghiệm",
            ),
            "LARGE_INFLOW": (
                "MEDIUM",
                "Biến động dòng tiền ghi có lớn (+850 triệu VND)",
                f"Tài khoản thanh toán của KH {target['full_name']} vừa nhận dòng tiền lớn chưa phân bổ tiết kiệm.",
                "Tư vấn gói Tiết kiệm kỳ hạn ưu đãi / Chứng chỉ tiền gửi",
            ),
            "CASA_DROP": (
                "MEDIUM",
                "Cảnh báo suy giảm số dư CASA (-38%)",
                f"Số dư không kỳ hạn của KH {target['full_name']} giảm nhanh trong 48 giờ qua.",
                "Gọi thăm hỏi nhu cầu sử dụng vốn & đề xuất giải pháp giữ chân",
            ),
        }
        ev_key = str(event_type or "LOGIN_FAIL").upper()
        severity, title, desc, nba = ev_map.get(ev_key, ev_map["LOGIN_FAIL"])
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        alert_id = f"ALR-{datetime.now().strftime('%Y%m%d-%H%M%S')}"

        with pg_connect() as conn:
            conn.execute(
                """
                INSERT INTO rm_alerts
                (alert_id, cif, full_name, branch_id, rm_name, event_type, severity,
                 title, description, suggested_nba, status, handled_by, handled_at, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'UNREAD', NULL, NULL, %s)
                """,
                (
                    alert_id,
                    str(target["cif"]),
                    target["full_name"],
                    target["branch_id"],
                    target.get("rm_name", ""),
                    ev_key,
                    severity,
                    title,
                    desc,
                    nba,
                    now,
                ),
            )
            conn.commit()
        self.audit.log_audit(username, "REALTIME_EVENT_ALERT", str(target["cif"]), f"Mô phỏng sự kiện {ev_key}: {title}")
        return {
            "alert_id": alert_id,
            "cif": str(target["cif"]),
            "full_name": target["full_name"],
            "branch_id": target["branch_id"],
            "rm_name": target.get("rm_name", ""),
            "event_type": ev_key,
            "severity": severity,
            "title": title,
            "description": desc,
            "suggested_nba": nba,
            "status": "UNREAD",
            "handled_by": None,
            "handled_at": None,
            "created_at": now,
        }, None
