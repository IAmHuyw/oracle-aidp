"""Lead lifecycle: eligibility, state machine, SLA and events."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from app.modules.audit.service import AuditService
from app.modules.care.service import CareService
from app.modules.customers.contact_policy import load_contact_policies
from app.modules.customers.decision import action_for_offer
from app.modules.customers.decision_history import record_event, resolve_decision
from app.modules.customers.offer_catalog import active_offers, load_offer_catalog
from app.modules.customers.policy_basis import citation
from app.modules.customers.product_rules import INACTIVE_LEAD_STATUSES, PRODUCTS, load_facts, product_name, product_need, refusal
from app.modules.customers.rule_registry import effective_parameters, load_release
from app.modules.customers.sales_block import blocked_cifs, sales_block
from app.modules.customers.service import CustomerService
from app.modules.identity.grants import GrantService
from app.modules.identity.pii import for_viewer
from services.c360_enrichment import make_csv_bytes
from services.db import pg_connect


class LeadService:
    OPEN_LEAD_EXCLUDED_STATUSES = INACTIVE_LEAD_STATUSES
    LEAD_TRANSITIONS: Dict[str, List[str]] = {
        "NEW": ["CONFIRMED_BY_RM", "CONTACTED", "CLOSED"],
        "CONFIRMED_BY_RM": ["CONTACTED", "CLOSED"],
        "CONTACTED": ["INTERESTED", "CLOSED"],
        "INTERESTED": ["SUBMITTED", "CLOSED"],
        "SUBMITTED": ["CONVERTED", "CLOSED"],
        "CONVERTED": ["REVERSED"],
        "CLOSED": [],
        "REVERSED": [],
    }
    _TX_REF_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{3,39}$")
    MAX_OPEN_LEADS_PER_CUSTOMER = 3

    def __init__(self, grants: GrantService, audit: AuditService, customers: CustomerService, care: CareService, events: Any = None) -> None:
        self.grants = grants
        self.audit = audit
        self.customers = customers
        self.care = care
        self.events = events

    def compute_sla(self, lead: Dict[str, Any], suppressed_cifs: set) -> Tuple[str, str]:
        st = str(lead.get("status") or "").upper()
        if st in self.OPEN_LEAD_EXCLUDED_STATUSES:
            return "DONE", "Hoàn tất"
        if str(lead.get("cif") or "") in suppressed_cifs or int(lead.get("sla_paused") or 0) == 1:
            return "PAUSED", "Tạm dừng SLA (Sự cố)"
        now = datetime.now()
        raw_dl = lead.get("sla_deadline")
        dl = None
        if raw_dl:
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
                try:
                    dl = datetime.strptime(str(raw_dl).strip()[:19], fmt)
                    break
                except Exception:
                    continue
        if dl is None:
            raw_cr = str(lead.get("created_at") or "").strip()[:19]
            try:
                dl = datetime.strptime(raw_cr, "%Y-%m-%d %H:%M:%S") + timedelta(hours=48)
            except Exception:
                dl = now + timedelta(hours=24)
        hrs = (dl - now).total_seconds() / 3600.0
        if hrs < 0:
            late = int(abs(hrs))
            return "OVERDUE", f"Quá hạn {late}h" if late < 48 else f"Quá hạn {late // 24} ngày"
        if hrs <= 8:
            return "DUE_SOON", f"Còn {max(1, int(round(hrs)))}h"
        if hrs <= 48:
            return "ON_TRACK", f"Còn {int(round(hrs))}h"
        return "ON_TRACK", f"Còn {int(round(hrs / 24))} ngày"

    def _allowed_next_for_role(self, status: str, role_name: str) -> List[str]:
        from services.rbac import has_capability
        st = str(status or "NEW").upper()
        candidates = list(self.LEAD_TRANSITIONS.get(st, []))
        out: List[str] = []
        for nxt in candidates:
            if nxt == "REVERSED":
                if has_capability(role_name, "reverse_lead"):
                    out.append(nxt)
            else:
                if has_capability(role_name, "create_lead"):
                    out.append(nxt)
        return out

    def list_leads(self, username: str) -> List[Dict[str, Any]]:
        grant = self.grants.get_grant(username)
        role_name = str(grant.get("role_name") or "")
        with pg_connect() as conn:
            if grant["branch_id"] == "ALL":
                rows = conn.execute("SELECT * FROM leads ORDER BY created_at DESC").fetchall()
            else:
                rows = conn.execute("SELECT * FROM leads WHERE branch_id = %s ORDER BY created_at DESC", (grant["branch_id"],)).fetchall()
            suppressed_cifs = blocked_cifs(conn)
        out: List[Dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            sla_st, sla_lbl = self.compute_sla(item, suppressed_cifs)
            item["sla_status"] = sla_st
            item["sla_label"] = sla_lbl
            item["is_suppressed"] = str(item.get("cif") or "") in suppressed_cifs
            item["allowed_next_statuses"] = self._allowed_next_for_role(item.get("status"), role_name)
            out.append(item)
        return for_viewer(out, grant)

    def check_lead_eligibility(
        self, cif: str, product_code: str, username: str, *, origin: str = "PROACTIVE"
    ) -> Dict[str, Any]:
        """Whether this user may create this Lead now: branch, sales block (Điều 11/12), contact policy, product & offer."""
        grant, rec, err = self.customers.assert_visible(cif, username)
        if err:
            code = "FORBIDDEN" if str(err).startswith("FORBIDDEN") else "NOT_FOUND"
            return {"eligible": False, "code": code, "message": err}

        comp, _ = self.care.check_live_compliance(cif, username)
        if comp and comp["sales_block_kind"]:
            basis = comp["policy_basis"]
            return {
                "eligible": False,
                "code": "BLOCKED_ARTICLE_11",
                "rule": f"Chặn bán theo {basis['article']}" if basis.get("version_id") else f"Chặn bán theo {basis['article']} {basis['clause']}",
                "cif": str(cif),
                "full_name": rec["full_name"],
                "ticket_id": comp["open_ticket_id"] or "",
                "reason": comp["open_incident_purpose"] or comp["sales_block_reason"],
                "sales_block_kind": comp["sales_block_kind"],
                "policy_basis": basis,
                "message": (
                    f"TẠM DỪNG CHÀO BÁN: Khách hàng CIF {cif} ({rec['full_name']}) chưa được chào bán. "
                    f"{comp['sales_block_reason']}. {citation(comp['sales_block_kind'], comp.get('policy_basis'))}"
                ),
            }

        with pg_connect() as conn:
            return self._check_product(conn, rec, product_code, origin=origin)

    def _check_product(
        self, conn: Any, rec: Dict[str, Any], product_code: str, *, origin: str = "PROACTIVE"
    ) -> Dict[str, Any]:
        """Product conditions (Điều 3-7), Contact Policy, active Offer Catalog, duplicate & open-Lead cap."""
        cif, code = str(rec["cif"]), str(product_code or "").strip().upper()

        def no(why: str, rule: str, reason: str, message: str, ref: str = "", **more: Any) -> Dict[str, Any]:
            return {
                "eligible": False, "code": why, "rule": rule, "cif": cif, "full_name": rec["full_name"],
                "ticket_id": ref, "reason": reason, "message": message, **more,
            }

        release = load_release(conn)
        if release["status"] == "BLOCKED":
            return no("POLICY_UNAVAILABLE", "Kiểm tra căn cứ KBM", release["notice"], release["notice"])

        if rec.get("rule_release") and release["release_id"] != rec["rule_release"]["release_id"]:
            return no("POLICY_CHANGED", "Kiểm tra căn cứ KBM", "Quy định đã thay đổi", "Vui lòng tải lại hồ sơ.")
        if code not in PRODUCTS:
            reason = f"Mã sản phẩm '{code}' không có trong danh mục"
            return no("UNKNOWN_PRODUCT", "Danh mục sản phẩm", reason, f"KHÔNG TẠO LEAD: {reason}.")

        eff_params = effective_parameters(release)
        max_open_leads = int(eff_params.get("max_open_leads", self.MAX_OPEN_LEADS_PER_CUSTOMER))

        # Contact Policy check (for proactive outreach; CUSTOMER_REQUEST still enforces hard product/service rules)
        if str(origin or "PROACTIVE").upper() != "CUSTOMER_REQUEST":
            cp = load_contact_policies(conn, cif, params=eff_params).get(cif) or {}
            if not cp.get("allowed_for_marketing", False):
                # Allow open_lead_cap to be reported by the dedicated CONTACT_POLICY_LIMIT check below
                non_lead_codes = [c for c in (cp.get("reason_codes") or []) if c != "MAX_OPEN_LEADS_REACHED"]
                if non_lead_codes:
                    reason = "; ".join(cp.get("reasons") or ["Khách hàng chưa cho phép liên hệ tiếp thị."])
                    return no(
                        "CONTACT_POLICY_BLOCKED",
                        "Chính sách liên hệ (Contact Policy)",
                        reason,
                        f"CHẶN THEO CHÍNH SÁCH LIÊN HỆ: {rec['full_name']} (CIF {cif}). {reason}",
                    )
            prod_sup = (cp.get("suppressed_products") or {}).get(code) or (cp.get("suppressed_products") or {}).get(product_need(code))
            if prod_sup:
                return no(
                    "CONTACT_POLICY_PRODUCT_SUPPRESSED",
                    "Chính sách liên hệ (Phản hồi KH)",
                    prod_sup["reason"],
                    f"TẠM DỪNG CHÀO SẢN PHẨM: {rec['full_name']} (CIF {cif}). {prod_sup['reason']}",
                )

        # Commercial Offer Catalog check (no Lead for expired commercial offer)
        offers = load_offer_catalog(conn)
        if offers and not active_offers(offers, code, segment=rec.get("segment")):
            reason = f"Hiện không có chương trình thương mại đang hiệu lực cho {product_name(code, rec.get('segment', ''))}"
            return no("OFFER_EXPIRED", "Hiệu lực chương trình ưu đãi", reason, f"CHƯƠNG TRÌNH HẾT HIỆU LỰC: {reason}.")

        refused = refusal(code, load_facts(conn, cif)[cif], params=eff_params)
        if refused:
            owned = refused.code == "ALREADY_OWNED"
            unknown = refused.code == "UNKNOWN_DATA"
            prefix = "KHÔNG TẠO LEAD TRÙNG SẢN PHẨM" if owned else ("CHƯA ĐỦ DỮ LIỆU ĐỂ ĐÁNH GIÁ" if unknown else "CHƯA ĐỦ ĐIỀU KIỆN")
            return no(
                refused.code,
                "Đã sở hữu sản phẩm" if owned else ("Thiếu dữ liệu đánh giá" if unknown else f"Điều kiện sản phẩm ({refused.article})"),
                refused.reason,
                f"{prefix}: {rec['full_name']} (CIF {cif}), "
                f"{product_name(code, rec['segment'])}. {refused.reason} ({refused.article}).",
                refused.ref,
            )

        open_leads = conn.execute(
            """
            SELECT lead_id, product_code, product_name, status, created_by, created_at
            FROM leads
            WHERE cif = %s
              AND status <> ALL(%s)
            ORDER BY created_at DESC, lead_id DESC
            """,
            (cif, list(INACTIVE_LEAD_STATUSES)),
        ).fetchall()

        same_prod = next(
            (l for l in open_leads if product_need(str(l.get("product_code") or "").upper()) == product_need(code)),
            None,
        )
        if same_prod:
            return no(
                "DUPLICATE_OPEN_LEAD",
                "Chống trùng Lead mở",
                f"Đã có Lead mở {same_prod['lead_id']} cho {same_prod['product_name']} "
                f"(tạo bởi {same_prod['created_by']} lúc {same_prod['created_at']})",
                f"TRÙNG LEAD ĐANG MỞ: Khách hàng {rec['full_name']} (CIF {cif}) hiện đã có Lead "
                f"{same_prod['lead_id']} cho sản phẩm '{same_prod['product_name']}' "
                f"(tạo bởi {same_prod['created_by']} ngày {same_prod['created_at']}). "
                "Vui lòng cập nhật trên Lead hiện có thay vì tạo trùng.",
                same_prod["lead_id"],
                existing_lead=dict(same_prod),
            )

        if len(open_leads) >= max_open_leads:
            existing_ids = ", ".join(l["lead_id"] for l in open_leads[:3])
            return no(
                "CONTACT_POLICY_LIMIT",
                f"Contact Policy (Trần {max_open_leads} Lead mở)",
                f"Khách hàng đã đạt trần {max_open_leads} Lead đang mở ({existing_ids})",
                f"VƯỢT TRẦN CONTACT POLICY: Khách hàng {rec['full_name']} (CIF {cif}) "
                f"hiện đã có {len(open_leads)} Lead đang mở ({existing_ids}). "
                "Vui lòng xử lý hoặc đóng bớt Lead cũ trước khi tạo thêm để tránh gọi chào dồn dập.",
                existing_ids,
            )

        contact_warning = None
        if open_leads:
            other_prods = ", ".join(f"{l['product_name']} ({l['lead_id']})" for l in open_leads)
            contact_warning = (
                f"Lưu ý Contact Policy: Khách hàng hiện đã có {len(open_leads)} Lead mở khác "
                f"[{other_prods}] — RM nên gộp tư vấn trong cùng 1 cuộc gọi để tránh làm phiền khách hàng."
            )

        return {
            "eligible": True,
            "code": "OK",
            "cif": cif,
            "full_name": rec["full_name"],
            "branch_id": rec["branch_id"],
            "product_code": code,
            "product_name": product_name(code, rec["segment"]),
            "open_leads_count": len(open_leads),
            "contact_warning": contact_warning,
        }

    def create_lead(
        self,
        cif: str,
        username: str,
        product_code: str,
        product_name: str,
        notes: str,
        request_id: Optional[str] = None,
        decision_id: Optional[str] = None,
        origin: str = "PROACTIVE",
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        inputs = {}
        detail, err = self.customers.get_customer_detail(cif, username, inputs=inputs)
        if err:
            return None, err
        profile = detail["profile"]
        eff_prod_code = (product_code or profile["next_best_offer_code"] or "").strip().upper()
        eff_prod_name = (product_name or profile["next_best_offer"] or "").strip()

        if request_id:
            from services.operations import validate_proposal
            with pg_connect() as db:
                prior = validate_proposal(db, request_id, username, cif, eff_prod_code, eff_prod_name)
                if prior:
                    return dict(prior), None
        elig = (
            self.check_lead_eligibility(cif, eff_prod_code, username)
            if origin == "PROACTIVE"
            else self.check_lead_eligibility(cif, eff_prod_code, username, origin=origin)
        )
        if not elig["eligible"]:
            prefix = "CONFLICT: " if elig["code"] in ("DUPLICATE_OPEN_LEAD", "ALREADY_OWNED", "CONTACT_POLICY_LIMIT", "POLICY_UNAVAILABLE") else ""
            self.audit.log_audit(username, f"LEAD_BLOCKED_{elig['code']}", cif, elig["message"][:180])
            return None, f"{prefix}{elig['message']}"

        lead_id = f"LD-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:4].upper()}"
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with pg_connect() as conn:
                conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (cif,))
                if request_id:
                    prior = validate_proposal(conn, request_id, username, cif, eff_prod_code, eff_prod_name)
                    if prior:
                        return dict(prior), None
                    if not conn.execute("UPDATE ai_proposals SET lead_id=%s WHERE id=%s AND lead_id IS NULL", (lead_id, request_id)).rowcount:
                        return None, "CONFLICT: Đề xuất đã được sử dụng."
                block = sales_block(conn, cif)
                if block["sales_suppressed"]:
                    conn.rollback()
                    return None, f"CONFLICT: Đã chặn tạo Lead. {block['sales_block_reason']}. {citation(block['sales_block_kind'], block.get('policy_basis'))}"
                # Re-check product eligibility, Contact Policy, and Offer Catalog inside the CIF lock.
                elig = self._check_product(conn, profile, eff_prod_code, origin=origin)
                if not elig["eligible"]:
                    conn.rollback()
                    return None, f"CONFLICT: {elig['message']}"
                action = action_for_offer(profile, elig["product_code"])
                decision_id = resolve_decision(conn, profile, elig["product_code"], decision_id, inputs=inputs)
                if not decision_id:
                    conn.rollback()
                    return None, "CONFLICT: Đề xuất không còn khớp với hồ sơ. Vui lòng tải lại."
                sla_deadline = (datetime.now() + timedelta(hours=48)).strftime("%Y-%m-%d %H:%M:%S")
                conn.execute(
                    """
                    INSERT INTO leads (
                        lead_id, cif, full_name, branch_id, rm_name, product_code, product_name,
                        action_type, status, notes, created_by, created_at, version, sla_deadline, sla_paused, decision_id
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 1, %s, 0, %s)
                    """,
                    (
                        lead_id,
                        cif,
                        profile["full_name"],
                        profile["branch_id"],
                        profile["rm_name"],
                        elig["product_code"],
                        elig["product_name"],
                        action["next_best_action"],
                        "CONFIRMED_BY_RM",
                        notes or action["rm_action_guidance"],
                        username,
                        created_at,
                        sla_deadline,
                        decision_id,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO lead_events (lead_id, cif, from_status, to_status, actor, reason, transaction_ref, revenue_delta, occurred_at)
                    VALUES (%s, %s, NULL, %s, %s, %s, '', 0, %s)
                    """,
                    (lead_id, cif, "CONFIRMED_BY_RM", username, notes or "Tạo Lead từ cơ hội AI/CRM", created_at),
                )
                record_event(conn, profile, decision_id, "LEAD_CREATED", lead_id)
                row = conn.execute("SELECT * FROM leads WHERE lead_id = %s", (lead_id,)).fetchone()
                out = dict(row)
        except Exception as exc:
            if "uq_leads_open_cif_product" in str(exc) or "unique" in str(exc).lower():
                return None, f"CONFLICT: Khách hàng CIF {cif} đã có Lead đang mở cho sản phẩm {eff_prod_name}."
            raise

        if elig.get("contact_warning"):
            out["contact_warning"] = elig["contact_warning"]
        self.audit.log_audit(username, "LEAD_CREATED", cif, f"Tạo Lead {lead_id} · {out['product_name']}")
        self.audit.log_ai_event("LEAD_ACCEPTED", cif, username, 0, "CRM", out["product_code"], accepted=1)
        if self.events:
            self.events.dispatch_event(cif, "LEAD_CHANGED", f"lead_created:{lead_id}")
        return out, None

    def update_lead_status(
        self,
        lead_id: str,
        status: str,
        username: str = "admin_vietabank",
        reason: str = "",
        transaction_ref: str = "",
        expected_version: Optional[int] = None,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        from services.rbac import has_capability

        st = str(status or "").strip().upper()
        if st not in self.LEAD_TRANSITIONS:
            return None, f"Trạng thái Lead không hợp lệ: {st}"

        grant = self.grants.get_grant(username)
        role_name = str(grant.get("role_name") or "")
        if st == "REVERSED":
            if not has_capability(role_name, "reverse_lead"):
                return None, "FORBIDDEN: Chỉ Quản trị Hội sở (HO_ADMIN) mới có quyền đảo kết quả Lead."
        else:
            if not has_capability(role_name, "create_lead"):
                return None, "FORBIDDEN: Vai trò của bạn chỉ có quyền giám sát, không được cập nhật tiến độ Lead."

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_reason = str(reason or "").strip()
        clean_tx = str(transaction_ref or "").strip().upper()

        with pg_connect() as conn:
            row = conn.execute("SELECT * FROM leads WHERE lead_id = %s FOR UPDATE", (lead_id,)).fetchone()
            if not row:
                return None, "NOT_FOUND: Không tìm thấy Lead."
            lead = dict(row)
            if grant["branch_id"] != "ALL" and lead.get("branch_id") != grant["branch_id"]:
                return None, "FORBIDDEN: Lead thuộc chi nhánh ngoài phạm vi được cấp quyền."

            cur_status = str(lead.get("status") or "NEW").upper()
            cur_ver = int(lead.get("version") or 1)
            if expected_version is not None and int(expected_version) != cur_ver:
                return None, f"CONFLICT: Lead đã được cập nhật (phiên bản hiện tại {cur_ver}). Vui lòng tải lại."

            allowed_next = self.LEAD_TRANSITIONS.get(cur_status, [])
            if st not in allowed_next:
                return None, (
                    f"CONFLICT: Không thể chuyển trạng thái từ '{cur_status}' sang '{st}'. "
                    f"Quy trình 1 chiều chỉ cho phép: {', '.join(allowed_next) or 'Không còn bước tiếp theo'}."
                )

            cif = str(lead.get("cif") or "")
            if st in ("CONTACTED", "INTERESTED", "SUBMITTED", "CONVERTED"):
                block = sales_block(conn, cif)
                if block["sales_suppressed"]:
                    return None, f"CONFLICT: Tạm dừng bán hàng. {block['sales_block_reason']}. {citation(block['sales_block_kind'], block.get('policy_basis'))}"

            if st not in ("CLOSED", "REVERSED"):
                release = load_release(conn)
                if release["status"] == "BLOCKED":
                    return None, f"CONFLICT: {release['notice']}"

            revenue_delta = 0.0
            new_revenue = float(lead.get("revenue_vnd") or 0)

            if st == "CLOSED":
                if not clean_reason:
                    return None, "Vui lòng nhập lý do khi đóng Lead."

            elif st == "CONVERTED":
                if not clean_tx or not self._TX_REF_RE.match(clean_tx):
                    return None, "Vui lòng nhập Mã giao dịch hợp lệ (4–40 ký tự chữ/số, gạch ngang/gạch dưới, bắt đầu bằng chữ hoặc số)."
                dup_lead = conn.execute(
                    "SELECT lead_id FROM leads WHERE UPPER(COALESCE(transaction_ref, '')) = %s AND lead_id <> %s LIMIT 1",
                    (clean_tx, lead_id),
                ).fetchone()
                dup_ev = conn.execute(
                    "SELECT lead_id FROM lead_events WHERE UPPER(COALESCE(transaction_ref, '')) = %s LIMIT 1",
                    (clean_tx,),
                ).fetchone()
                if dup_lead or dup_ev:
                    return None, f"CONFLICT: Mã giao dịch '{clean_tx}' đã được sử dụng trước đó (không được dùng trùng kể cả sau khi đảo)."
                if new_revenue <= 0:
                    avg_row = conn.execute(
                        "SELECT AVG(revenue_vnd) AS avg_rev FROM offer_history WHERE product_code = %s AND revenue_vnd > 0",
                        (str(lead.get("product_code") or ""),),
                    ).fetchone()
                    fallback_rev = {
                        "VAB_VISA_PLATINUM": 38_000_000.0,
                        "VAB_TD_RENEWAL_VIP": 52_000_000.0,
                        "VAB_CREDIT_LIMIT_UP": 24_000_000.0,
                        "VAB_VISA_CLASSIC": 16_000_000.0,
                        "VAB_TD_ONLINE": 21_000_000.0,
                        "VAB_CASA_GROWTH": 19_000_000.0,
                        "VAB_LOAN_FLEX": 45_000_000.0,
                        "VAB_BANCASSURANCE": 32_000_000.0,
                    }.get(str(lead.get("product_code") or ""), 20_000_000.0)
                    new_revenue = round(float(avg_row["avg_rev"]) if (avg_row and avg_row["avg_rev"]) else fallback_rev, 0)
                revenue_delta = new_revenue

            elif st == "REVERSED":
                if not clean_reason:
                    return None, "Vui lòng nhập lý do đảo kết quả chốt Lead."
                revenue_delta = -new_revenue
                new_revenue = 0.0

            new_ver = cur_ver + 1
            conn.execute(
                """
                UPDATE leads
                SET status = %s,
                    version = %s,
                    revenue_vnd = %s,
                    transaction_ref = CASE WHEN %s <> '' THEN %s ELSE transaction_ref END,
                    close_reason = CASE WHEN %s = 'CLOSED' THEN %s ELSE close_reason END,
                    reversed_reason = CASE WHEN %s = 'REVERSED' THEN %s ELSE reversed_reason END
                WHERE lead_id = %s
                """,
                (st, new_ver, new_revenue, clean_tx, clean_tx, st, clean_reason, st, clean_reason, lead_id),
            )
            conn.execute(
                """
                INSERT INTO lead_events (lead_id, cif, from_status, to_status, actor, reason, transaction_ref, revenue_delta, occurred_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    lead_id,
                    cif,
                    cur_status,
                    st,
                    username,
                    clean_reason,
                    clean_tx or str(lead.get("transaction_ref") or ""),
                    revenue_delta,
                    now_str,
                ),
            )
            if lead.get("decision_id"):
                record_event(conn, lead, lead["decision_id"], f"LEAD_{st}", lead_id)
            updated = dict(conn.execute("SELECT * FROM leads WHERE lead_id = %s", (lead_id,)).fetchone())
            updated["allowed_next_statuses"] = self._allowed_next_for_role(st, role_name)

        audit_action = "LEAD_REVERSED" if st == "REVERSED" else "LEAD_CLOSED" if st == "CLOSED" else "LEAD_STATUS_UPDATED"
        detail_msg = f"Lead {lead_id}: {cur_status} → {st}"
        if clean_tx:
            detail_msg += f" · Mã GD {clean_tx}"
        if clean_reason:
            detail_msg += f" · Lý do: {clean_reason}"
        self.audit.log_audit(username, audit_action, cif, detail_msg)
        return updated, None

    def get_lead_events(self, lead_id: str, username: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        grant = self.grants.get_grant(username)
        role_name = str(grant.get("role_name") or "")
        with pg_connect() as conn:
            row = conn.execute("SELECT * FROM leads WHERE lead_id = %s", (lead_id,)).fetchone()
            if not row:
                return None, "NOT_FOUND: Không tìm thấy Lead."
            lead = dict(row)
            if grant["branch_id"] != "ALL" and lead.get("branch_id") != grant["branch_id"]:
                return None, "FORBIDDEN: Lead thuộc chi nhánh ngoài phạm vi được cấp quyền."
            evs = [
                dict(e)
                for e in conn.execute(
                    "SELECT * FROM lead_events WHERE lead_id = %s ORDER BY id DESC", (lead_id,)
                ).fetchall()
            ]
            lead_cif = str(lead.get("cif") or "")
            suppressed_cifs = {lead_cif} if sales_block(conn, lead_cif)["sales_suppressed"] else set()
            actors = list({str(e["actor"]) for e in evs if e.get("actor")} | {str(lead.get("created_by") or "")})
            actor_names = {
                r["username"]: r["display_name"]
                for r in conn.execute(
                    "SELECT username, display_name FROM app_users WHERE username = ANY(%s)", (actors,)
                ).fetchall()
            }
        sla_st, sla_lbl = self.compute_sla(lead, suppressed_cifs)
        lead["sla_status"] = sla_st
        lead["sla_label"] = sla_lbl
        lead["is_suppressed"] = str(lead.get("cif") or "") in suppressed_cifs
        lead["allowed_next_statuses"] = self._allowed_next_for_role(lead.get("status"), role_name)
        if not evs:
            evs = [{
                "id": 0,
                "lead_id": lead_id,
                "cif": lead.get("cif"),
                "from_status": None,
                "to_status": lead.get("status"),
                "actor": lead.get("created_by") or "system",
                "reason": lead.get("notes") or "Khởi tạo Lead",
                "transaction_ref": lead.get("transaction_ref") or "",
                "revenue_delta": float(lead.get("revenue_vnd") or 0),
                "occurred_at": lead.get("created_at") or "",
            }]
        for e in evs:
            e["actor_name"] = actor_names.get(e.get("actor")) or e.get("actor")
        return for_viewer({"lead": lead, "events": evs}, grant), None

    def set_lead_callback(
        self, lead_id: str, callback_at: str, note: str, username: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        grant = self.grants.get_grant(username)
        cb = str(callback_at or "").strip().replace("T", " ")
        if not cb:
            return None, "Vui lòng chọn thời gian hẹn gọi lại."
        try:
            when = datetime.strptime(cb, "%Y-%m-%d %H:%M:%S" if cb.count(":") == 2 else "%Y-%m-%d %H:%M")
        except ValueError:
            return None, "Ngày giờ hẹn gọi không hợp lệ."
        if when <= datetime.now():
            return None, "Vui lòng chọn thời gian hẹn trong tương lai."
        cb = when.strftime("%Y-%m-%d %H:%M:%S")
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with pg_connect() as conn:
            row = conn.execute("SELECT * FROM leads WHERE lead_id = %s", (lead_id,)).fetchone()
            if not row:
                return None, "NOT_FOUND: Không tìm thấy Lead."
            lead = dict(row)
            if grant["branch_id"] != "ALL" and lead.get("branch_id") != grant["branch_id"]:
                return None, "FORBIDDEN: Lead thuộc chi nhánh ngoài phạm vi được cấp quyền."
            if str(lead.get("status") or "").upper() in self.OPEN_LEAD_EXCLUDED_STATUSES:
                return None, "CONFLICT: Không thể đặt lịch gọi lại cho Lead đã kết thúc."
            cif = str(lead["cif"])
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (cif,))
            block = sales_block(conn, cif)
            if block["sales_suppressed"]:
                return None, f"CONFLICT: Không thể hẹn gọi bán. {block['sales_block_reason']}. {citation(block['sales_block_kind'], block.get('policy_basis'))}"
            release = load_release(conn)
            if release["status"] == "BLOCKED":
                return None, f"CONFLICT: {release['notice']}"
            conn.execute(
                "UPDATE leads SET callback_at = %s WHERE lead_id = %s",
                (cb, lead_id),
            )
            conn.execute(
                """
                INSERT INTO lead_events (lead_id, cif, from_status, to_status, actor, reason, transaction_ref, revenue_delta, occurred_at)
                VALUES (%s, %s, %s, %s, %s, %s, '', 0, %s)
                """,
                (lead_id, str(lead.get("cif") or ""), lead.get("status"), "CALLBACK_SCHEDULED", username, f"Hẹn gọi lại: {cb}" + (f" · {note}" if note else ""), now_str),
            )
            conn.commit()
            updated = dict(conn.execute("SELECT * FROM leads WHERE lead_id = %s", (lead_id,)).fetchone())
        self.audit.log_audit(username, "LEAD_CALLBACK_SET", str(lead.get("cif") or ""), f"Đặt lịch gọi lại Lead {lead_id}: {cb}")
        return updated, None

    def delete_lead(self, lead_id: str, username: str = "admin_vietabank") -> bool:
        return False

    def export_leads_csv(
        self,
        username: str,
        status_filter: str = "ALL",
        branch_id: str = "ALL",
        rm_name: str = "ALL",
        search: str = "",
    ) -> bytes:
        leads = self.list_leads(username)
        q = search.strip().lower()
        closed_set = {"CONVERTED", "CLOSED", "CANCELLED", "REJECTED"}
        filtered = []
        for l in leads:
            st = str(l.get("status") or "").upper()
            if branch_id != "ALL" and l.get("branch_id") != branch_id:
                continue
            if rm_name != "ALL" and l.get("rm_name") != rm_name:
                continue
            if status_filter == "OPEN" and st in closed_set:
                continue
            if status_filter not in ("ALL", "OPEN") and st != status_filter.upper():
                continue
            if q:
                hay = f"{l.get('lead_id','')} {l.get('full_name','')} {l.get('cif','')} {l.get('product_name','')} {l.get('rm_name','')} {l.get('created_by','')}".lower()
                if q not in hay:
                    continue
            filtered.append(l)
        self.audit.log_audit(username, "EXPORT_LEADS", None, f"Xuất danh sách {len(filtered)} Lead (CSV/Excel)")
        headers = ["Mã Lead", "CIF", "Khách hàng", "Chi nhánh", "Sản phẩm", "RM phụ trách", "Người tạo", "Trạng thái", "Ngày tạo", "Ghi chú"]
        rows = [
            [
                l.get("lead_id", ""), l.get("cif", ""), l.get("full_name", ""), l.get("branch_id", ""),
                l.get("product_name", ""), l.get("rm_name", ""), l.get("created_by", ""),
                l.get("status", ""), l.get("created_at", ""), l.get("notes", ""),
            ]
            for l in filtered
        ]
        return make_csv_bytes(headers, rows)
