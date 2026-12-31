"""RM portfolio and daily work queue."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

from fastapi import HTTPException

from app.modules.audit.service import AuditService
from app.modules.customers.gold import GoldRepository
from app.modules.customers.product_rules import INACTIVE_LEAD_STATUSES, PRODUCTS, product_need
from app.modules.identity.grants import GrantService
from app.modules.sales.leads import LeadService
from app.modules.sales.opportunities import aggregate_opportunity_groups, has_open_lead
from services.c360_enrichment import make_csv_bytes
from services.db import pg_connect


class PortfolioService:
    def __init__(self, grants: GrantService, audit: AuditService, gold: GoldRepository, leads: LeadService) -> None:
        self.grants = grants
        self.audit = audit
        self.gold = gold
        self.leads = leads

    def get_rm_portfolio(
        self,
        username: str,
        product_filter: str = "ALL",
        priority_filter: str = "ALL",
        search: str = "",
    ) -> Dict[str, Any]:
        grant = self.grants.get_grant(username)
        all_rows = self.gold.rows()
        rows = all_rows if grant["branch_id"] == "ALL" else [r for r in all_rows if r["branch_id"] == grant["branch_id"]]

        total_kh = len(rows)
        dep_bn = round(sum(float(r["deposit_balance"] or 0) for r in rows) / 1e9, 1)
        casa_bn = round(sum(float(r["casa_balance"] or 0) for r in rows) / 1e9, 1)
        loan_bn = round(sum(float(r["loan_remaining_balance"] or 0) for r in rows) / 1e9, 1)
        card_cnt = sum(int(r["card_count"] or 0) for r in rows)

        def _pct(cur: float, tgt: float) -> int:
            return max(5, min(100, int(round((cur / max(tgt, 0.1)) * 100))))

        t_acc = max(total_kh + 18, 25)
        t_dep = round(max(dep_bn * 1.28, 10.0), 1)
        t_casa = round(max(casa_bn * 1.32, 5.0), 1)
        t_card = max(card_cnt + 14, 20)
        t_loan = round(max(loan_bn * 1.38, 8.0), 1)

        kpi_targets = [
            {"key": "account", "label": "Mở mới tài khoản", "color": "#1e4485", "bg": "#e8effa", "progress": _pct(total_kh, t_acc), "current": f"{total_kh} / {t_acc} TK", "target": f"Mục tiêu: {t_acc} TK"},
            {"key": "deposit", "label": "Tiền gửi", "color": "#0f9d68", "bg": "#e3f6ee", "progress": _pct(dep_bn, t_dep), "current": f"{dep_bn} / {t_dep} tỷ", "target": f"Mục tiêu: {t_dep} tỷ"},
            {"key": "casa", "label": "CASA", "color": "#6d48c7", "bg": "#efeafc", "progress": _pct(casa_bn, t_casa), "current": f"{casa_bn} / {t_casa} tỷ", "target": f"Mục tiêu: {t_casa} tỷ"},
            {"key": "card", "label": "Thẻ", "color": "#1e4485", "bg": "#e8effa", "progress": _pct(card_cnt, t_card), "current": f"{card_cnt} / {t_card} Thẻ", "target": f"Mục tiêu: {t_card} Thẻ"},
            {"key": "loan", "label": "Vay", "color": "#ec2227", "bg": "#fdecec", "progress": _pct(loan_bn, t_loan), "current": f"{loan_bn} / {t_loan} tỷ", "target": f"Mục tiêu: {t_loan} tỷ"},
        ]
        # A partial sum or placeholder zero cannot represent the portfolio.
        if rows and all(r.get("insurance_known") is True and r.get("insurance_million") is not None for r in rows):
            ins_m = round(sum(float(r["insurance_million"]) for r in rows), 1)
            t_ins = round(max(ins_m * 1.22, 100.0), 0)
            kpi_targets.append({
                "key": "insurance", "label": "Bảo hiểm", "color": "#0d9488", "bg": "#dff5f2",
                "progress": _pct(ins_m, t_ins) if ins_m else 0, "current": f"{ins_m:,.0f} / {t_ins:,.0f} tr",
                "target": f"Mục tiêu: {t_ins:,.0f} tr",
            })

        all_opps, opp_groups = aggregate_opportunity_groups(rows, include_aliases=True)

        business_opportunities = [
            {"key": "ALL", "label": "Tổng KH quản lý", "value": total_kh, "sub": "Trong phạm vi quyền", "color": "#1e4485", "bg": "#e8effa"},
            *[
                {
                    "key": g["key"],
                    "label": g["label"],
                    "value": g["value"],
                    "sub": g["sub"],
                    "color": g["color"],
                    "bg": g["bg"],
                }
                for g in opp_groups
            ],
        ]

        rows_by_cif = {str(r["cif"]): r for r in rows}
        service_order = {"incident": 0, "card": 1, "followup": 2, "cooling": 3}
        opp_queue = sorted(
            all_opps,
            key=lambda x: (
                x["can_create_lead"],
                service_order.get(rows_by_cif[str(x["cif"])].get("sales_block_kind"), 4),
                -x["score"],
                -float(x["total_assets"] or 0),
            ),
        )

        q_low = search.strip().lower()
        filtered_opp = [
            (it if product_filter == "ALL" else {**it, "product_kpi": product_filter})
            for it in opp_queue
            if (product_filter == "ALL" or product_filter in it["product_groups"])
            and (priority_filter == "ALL" or it["priority"] == priority_filter)
            and (not q_low or q_low in it["full_name"].lower() or q_low in str(it["cif"]).lower() or q_low in it["recommendation"].lower())
        ]

        with pg_connect() as conn:
            saved_statuses = {
                r["item_key"]: r["status"]
                for r in conn.execute("SELECT item_key, status FROM rm_work_queue_status").fetchall()
            }
            open_leads_rows = [
                dict(l)
                for l in conn.execute(
                    "SELECT * FROM leads WHERE status <> ALL(%s) ORDER BY created_at DESC, lead_id DESC",
                    (list(INACTIVE_LEAD_STATUSES),),
                ).fetchall()
            ]

        suppressed_cifs = {str(r["cif"]) for r in rows if r["sales_suppressed"] == 1}

        work_items: List[Dict[str, Any]] = []
        # 1. Open Leads with Callback / SLA tracking
        for ld in open_leads_rows:
            c_cif = str(ld.get("cif") or "")
            if c_cif not in rows_by_cif:
                continue
            cust = rows_by_cif[c_cif]
            sla_st, sla_lbl = self.leads.compute_sla(ld, suppressed_cifs)
            has_cb = bool(ld.get("callback_at"))
            primary_need = product_need(cust["next_best_offer_code"])
            follows_lead = ld["lead_id"] == (cust.get("open_lead_by_need") or {}).get(primary_need)
            if cust.get("next_best_action") == "VERIFY_POLICY":
                continue
            if has_cb or sla_st in ("OVERDUE", "DUE_SOON", "PAUSED") or follows_lead:
                key = f"today:lead:{ld['lead_id']}"
                is_paused = sla_st == "PAUSED"
                work_items.append({
                    "item_key": key,
                    "lead_id": ld["lead_id"],
                    "cif": c_cif,
                    "full_name": cust["full_name"],
                    "segment": cust["segment"],
                    "branch_id": cust["branch_id"],
                    "reason": (
                        f"Lead {ld['lead_id']} · {cust['sales_block_reason'] or 'Tạm dừng do sự cố'}"
                        if is_paused
                        else f"Lịch gọi lại {str(ld['callback_at'])[:16]} · Lead {ld['lead_id']}"
                        if has_cb
                        else f"Lead {ld['lead_id']} ({ld['status']}) · {sla_lbl}"
                    ),
                    "type": "callback",
                    "type_label": "Lịch hẹn Lead",
                    "priority": "High" if (sla_st in ("OVERDUE", "DUE_SOON") or has_cb) else "Medium",
                    "nba": (
                        "Tạm dừng gọi bán — Gọi hỏi thăm trước"
                        if cust["sales_block_kind"] == "followup"
                        else "Tạm dừng gọi bán — Xử lý sự cố trước"
                        if is_paused
                        else f"Theo dõi {ld['product_name']}"
                    ),
                    "deadline": str(ld.get("callback_at") or ld.get("sla_deadline") or "")[:16] or "Hôm nay",
                    "sla_status": sla_st,
                    "sla_label": sla_lbl,
                    "status": saved_statuses.get(key, "Tạm dừng" if is_paused else "Chưa liên hệ"),
                })

        for r in rows:
            item = None
            if r["sales_block_kind"] == "followup":
                key = f"today:followup:{r['cif']}"
                item = {
                    "item_key": key,
                    "cif": r["cif"],
                    "full_name": r["full_name"],
                    "segment": r["segment"],
                    "branch_id": r["branch_id"],
                    "reason": r["sales_block_reason"],
                    "type": "followup",
                    "type_label": "Follow-up",
                    "priority": "High",
                    "nba": "Gọi hỏi thăm, khách hài lòng thì mới mở lại tư vấn",
                    "deadline": "Hôm nay 16:30",
                    "sla_status": "DUE_SOON",
                    "sla_label": "Gọi trong hôm nay",
                    "status": saved_statuses.get(key, "Chưa liên hệ"),
                }
            elif r["sales_suppressed"] == 1:
                key = f"today:service:{r['cif']}"
                item = {
                    "item_key": key,
                    "cif": r["cif"],
                    "full_name": r["full_name"],
                    "segment": r["segment"],
                    "branch_id": r["branch_id"],
                    "reason": r.get("sales_block_reason") or "Tạm dừng chào bán",
                    "type": "service",
                    "type_label": "Vấn đề DV",
                    "priority": "High",
                    "nba": r.get("rm_action_guidance") or (
                        "Gọi xin lỗi & cập nhật tra soát (Dừng bán)"
                        if r["open_incident_count"]
                        else "Chỉ chăm sóc, chưa chào bán"
                    ),
                    "deadline": "Hôm nay 15:00",
                    "sla_status": "OVERDUE",
                    "sla_label": "Khẩn · Ưu tiên #1",
                    "status": saved_statuses.get(key, "Cần xử lý gấp"),
                }
            elif has_open_lead(r, r["next_best_offer_code"]):
                # The existing Lead already owns the next interaction.
                continue
            elif r.get("next_best_action") == "PROACTIVE_RETENTION_CALL" and r.get("next_best_offer_code") in PRODUCTS:
                key = f"today:maturity:{r['cif']}"
                item = {
                    "item_key": key,
                    "cif": r["cif"],
                    "full_name": r["full_name"],
                    "segment": r["segment"],
                    "branch_id": r["branch_id"],
                    "reason": f"Đáo hạn sổ TK sau {r['days_to_next_maturity']} ngày",
                    "type": "maturity",
                    "type_label": "Đáo hạn",
                    "priority": "High",
                    "nba": f"Gọi giữ chân & mời {r['next_best_offer']}",
                    "deadline": "Hôm nay 17:00",
                    "sla_status": "DUE_SOON" if int(r["days_to_next_maturity"]) <= 7 else "ON_TRACK",
                    "sla_label": f"Còn {r['days_to_next_maturity']} ngày",
                    "status": saved_statuses.get(key, "Chưa liên hệ"),
                }
            elif (
                r.get("next_best_action") == "STANDARD_SALES_OUTREACH"
                and r.get("next_best_offer_code") in PRODUCTS
                and r.get("has_offer", True)
                and str(r.get("contact_policy_status") or "ALLOWED") == "ALLOWED"
                and r.get("propensity_score") is not None
                and int(r.get("propensity_score") or 0) >= 88
            ):
                key = f"today:opp:{r['cif']}"
                item = {
                    "item_key": key,
                    "cif": r["cif"],
                    "full_name": r["full_name"],
                    "segment": r["segment"],
                    "branch_id": r["branch_id"],
                    "reason": f"Điểm ưu tiên {r['propensity_score']}/100 · {r['segment']}",
                    "type": "opportunity",
                    "type_label": "Cơ hội NBO",
                    "priority": "Medium",
                    "nba": f"Tư vấn {r['next_best_offer']}",
                    "deadline": "Ngày mai",
                    "sla_status": "ON_TRACK",
                    "sla_label": "Còn 24h",
                    "status": saved_statuses.get(key, "Chờ gọi"),
                }
            elif r.get("next_best_action") == "COLLECT_INFORMATION":
                key = f"today:alert:{r['cif']}"
                item = {
                    "item_key": key,
                    "cif": r["cif"],
                    "full_name": r["full_name"],
                    "segment": r["segment"],
                    "branch_id": r["branch_id"],
                    "reason": "Thiếu dữ liệu bắt buộc để đánh giá sản phẩm",
                    "type": "alert",
                    "type_label": "Bổ sung hồ sơ",
                    "priority": "Medium",
                    "nba": r.get("rm_action_guidance") or "Cập nhật hồ sơ khách hàng",
                    "deadline": "Trong tuần",
                    "sla_status": "ON_TRACK",
                    "sla_label": "Nội bộ",
                    "status": saved_statuses.get(key, "Cần kiểm tra"),
                }
            elif r.get("recon_status") != "OK":
                key = f"today:alert:{r['cif']}"
                item = {
                    "item_key": key,
                    "cif": r["cif"],
                    "full_name": r["full_name"],
                    "segment": r["segment"],
                    "branch_id": r["branch_id"],
                    "reason": f"Lệch số dư Core–CRM ({r['recon_status']})",
                    "type": "alert",
                    "type_label": "Cảnh báo",
                    "priority": "Medium",
                    "nba": "Kiểm tra đối soát dữ liệu KH",
                    "deadline": "Trong tuần",
                    "sla_status": "ON_TRACK",
                    "sla_label": "Trong tuần",
                    "status": saved_statuses.get(key, "Cần kiểm tra"),
                }
            if item:
                work_items.append(item)

        prio_order = {"High": 0, "Medium": 1, "Low": 2}
        type_order = {"service": 0, "followup": 1, "callback": 2, "maturity": 3, "opportunity": 4, "alert": 5}
        work_items.sort(key=lambda x: (x["status"] == "Hoàn thành", type_order.get(x["type"], 9), prio_order.get(x["priority"], 9)))

        done_cnt = sum(1 for w in work_items if w["status"] == "Hoàn thành")
        tot_w = max(len(work_items), 1)
        high_cnt = sum(1 for w in work_items if w["priority"] == "High")
        svc_cnt = sum(1 for w in work_items if w["type"] == "service")
        cb_cnt = sum(1 for w in work_items if w["type"] == "callback")
        mat_cnt = sum(1 for w in work_items if w["type"] == "maturity")
        fup_cnt = sum(1 for w in work_items if w["type"] == "followup")
        opp_w_cnt = sum(1 for w in work_items if w["type"] == "opportunity")
        alt_cnt = sum(1 for w in work_items if w["type"] == "alert")
        progress_pct = int(round((done_cnt / tot_w) * 100))

        today_kpis = [
            {"key": "customers", "label": "KH cần xử lý", "value": str(len(work_items)), "sub": f"Trong đó: {high_cnt} ưu tiên cao", "color": "#1e4485", "bg": "#e8effa"},
            {"key": "priority", "label": "Cơ hội ưu tiên", "value": str(opp_w_cnt + mat_cnt), "sub": f"Tiềm năng: {round(dep_bn * 0.18, 1)} tỷ", "color": "#1f9d6b", "bg": "#e3f3ea"},
            {"key": "followup", "label": "Lịch gọi / Hạ nhiệt", "value": str(fup_cnt + cb_cnt), "sub": f"{cb_cnt} lịch Lead · {fup_cnt} sau hạ nhiệt", "color": "#1e4485", "bg": "#e8effa"},
            {"key": "alert", "label": "Cảnh báo RM", "value": str(alt_cnt), "sub": "Lệch Core–CRM", "color": "#ec2227", "bg": "#fdecec"},
            {"key": "service", "label": "Vấn đề DV", "value": str(svc_cnt), "sub": "Xử lý trước khi bán", "color": "#ec2227", "bg": "#fdecec"},
            {"key": "progress", "label": "Tiến độ hôm nay", "value": f"{progress_pct}%", "sub": f"Xong {done_cnt}/{len(work_items)} việc", "color": "#0d9488", "bg": "#d9f1ee", "progress": progress_pct},
        ]

        suggested_focus = [
            {"title": f"Ưu tiên {mat_cnt} KH có sổ tiết kiệm sắp đáo hạn trong cửa sổ chăm sóc", "filter_type": "maturity", "color": "#1f9d6b", "bg": "#e3f3ea"},
            {"title": f"Có {svc_cnt} KH đang có sự cố mở — cần xử lý trước khi chào bán", "filter_type": "service", "color": "#ec2227", "bg": "#fdecec"},
            {"title": f"Có {cb_cnt} lịch hẹn / Lead cần bám sát SLA hôm nay", "filter_type": "callback", "color": "#1e4485", "bg": "#e8effa"},
            {"title": f"Có {fup_cnt} KH đã qua thời gian hạ nhiệt cần gọi hỏi thăm & mở lại tư vấn", "filter_type": "followup", "color": "#1e4485", "bg": "#e8effa"},
        ]

        return {
            "user": grant,
            "kpi_targets": kpi_targets,
            "business_opportunities": business_opportunities,
            "opportunity_queue": filtered_opp,
            "total_opportunities": len(opp_queue),
            "today": {
                "kpis": today_kpis,
                "suggested_focus": suggested_focus,
                "work_queue": work_items,
                "counts": {
                    "all": len(work_items),
                    "high": high_cnt,
                    "service": svc_cnt,
                    "callback": cb_cnt,
                    "maturity": mat_cnt,
                    "followup": fup_cnt,
                    "opportunity": opp_w_cnt,
                    "alert": alt_cnt,
                },
            },
        }

    def update_work_queue_status(self, item_key: str, cif: str, status: str, username: str) -> Dict[str, Any]:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with pg_connect() as conn:
            branch = self.grants.get_grant(username)["branch_id"]
            customer = conn.execute("SELECT branch_id FROM customer_master WHERE cif=%s", (cif,)).fetchone()
            if not customer or branch not in ("ALL", customer["branch_id"]):
                raise HTTPException(403, "Khách hàng ngoài phạm vi được cấp quyền.")
            if item_key.startswith("today:lead:"):
                valid = conn.execute("SELECT 1 FROM leads WHERE lead_id=%s AND cif=%s",
                                     (item_key.removeprefix("today:lead:"), cif)).fetchone()
            else:
                valid = item_key in {f"today:{kind}:{cif}" for kind in ("followup", "service", "maturity", "opp", "alert")}
            if not valid:
                raise HTTPException(403, "Công việc không thuộc khách hàng này.")
            updated = conn.execute(
                """
                INSERT INTO rm_work_queue_status (item_key, cif, status, updated_by, updated_at)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT(item_key) DO UPDATE SET status=excluded.status, updated_by=excluded.updated_by, updated_at=excluded.updated_at
                WHERE rm_work_queue_status.cif=excluded.cif
                """,
                (item_key, str(cif), status, username, now),
            )
            if not updated.rowcount:
                raise HTTPException(403, "Công việc không thuộc khách hàng này.")
            conn.commit()
        self.audit.log_audit(username, "UPDATE_WORK_QUEUE", cif, f"Cập nhật công việc {item_key} -> {status}")
        return {"item_key": item_key, "status": status, "updated_at": now}

    def export_rm_portfolio_csv(
        self,
        username: str,
        product_filter: str = "ALL",
        priority_filter: str = "ALL",
        search: str = "",
        section: str = "portfolio",
    ) -> bytes:
        pf = self.get_rm_portfolio(
            username=username,
            product_filter=product_filter,
            priority_filter=priority_filter,
            search=search,
        )
        self.audit.log_audit(username, "EXPORT_RM_PORTFOLIO", None, f"Xuất báo cáo RM Portfolio ({section})")
        if section == "today":
            headers = ["CIF", "Khách hàng", "Phân khúc", "Chi nhánh", "Loại", "Lý do", "NBO / NBA", "Hạn xử lý", "Trạng thái"]
            rows = [
                [
                    w["cif"], w["full_name"], w["segment"], w["branch_id"],
                    w["type_label"], w["reason"], w["nba"], w.get("deadline", ""), w["status"],
                ]
                for w in (pf.get("today") or {}).get("work_queue") or []
            ]
            return make_csv_bytes(headers, rows)
        headers = ["CIF", "Khách hàng", "Phân khúc", "Chi nhánh", "Nhóm SP", "Gợi ý (NBO)", "Điểm ưu tiên /100", "Lý do chính", "Ưu tiên"]
        rows = [
            [
                o["cif"], o["full_name"], o["segment"], o["branch_id"],
                o["product_kpi"], o["recommendation"], o["score"], o["driver"], o["priority"],
            ]
            for o in pf.get("opportunity_queue") or []
        ]
        return make_csv_bytes(headers, rows)
