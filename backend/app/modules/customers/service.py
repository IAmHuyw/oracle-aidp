"""Customer list and 360 profile, with branch scope and PII masking."""

from __future__ import annotations

import json
from datetime import datetime
from app.modules.customers.interactions import add_interaction
from typing import Any, Dict, List, Optional, Tuple

from app.modules.audit.service import AuditService
from app.modules.customers.aidp import AidpSource
from app.modules.customers.contact_policy import load_contact_policies, record_consent
from app.modules.customers.gold import GoldRepository
from app.modules.customers.event_reeval import schedule_view
from app.modules.customers.decision_history import history, replay_decision, resolve_decision
from app.modules.identity.grants import GrantService
from app.modules.identity.pii import can_view_pii, for_viewer
from services.c360_enrichment import build_customer_360_extras, make_csv_bytes
from services.db import pg_connect


class CustomerService:
    def __init__(self, grants: GrantService, audit: AuditService, aidp: AidpSource, gold: GoldRepository, events: Any = None) -> None:
        self.grants = grants
        self.audit = audit
        self.aidp = aidp
        self.gold = gold
        self.events = events

    @staticmethod
    def mask_id_card(val: Optional[str]) -> str:
        if not val or len(val) < 8:
            return "****"
        return f"{val[:4]}****{val[-4:]}"

    @staticmethod
    def mask_phone(val: Optional[str]) -> str:
        if not val or len(val) < 7:
            return "***"
        return f"{val[:4]}***{val[-3:]}"

    def apply_security(self, row: Dict[str, Any], grant: Dict[str, Any]) -> Dict[str, Any]:
        out = dict(row)
        out.pop("open_lead_by_need", None)
        if isinstance(out.get("contact_policy"), dict):
            cp = dict(out["contact_policy"])
            if isinstance(cp.get("rm_dismissed_decisions"), set):
                cp["rm_dismissed_decisions"] = sorted(
                    f"{d}:{p}" for d, p in cp["rm_dismissed_decisions"]
                )
            out["contact_policy"] = cp
        raw_cccd = out.get("id_card") or f"001088{str(out.get('cif', '000000'))[-6:].zfill(6)}"
        if int(grant.get("can_view_pii", 0)) == 0:
            out["id_card"] = "*** đã che theo phạm vi"
            out["cccd"] = "*** đã che theo phạm vi"
            out["phone"] = self.mask_phone(out.get("phone"))
            out["email"] = "***@vietabank-demo.vn"
            out["address"] = f"[Đã che địa chỉ — {out.get('branch_id')}]"
            out["pii_masked"] = True
        else:
            out["id_card"] = raw_cccd
            out["cccd"] = raw_cccd
            out["pii_masked"] = False
        return out

    def assert_visible(
        self, cif: str, username: str
    ) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]], Optional[str]]:
        """Authoritative per-CIF RLS check against customer_master only."""
        grant = self.grants.get_grant(username)
        branch_scope = grant.get("branch_id", "ALL")
        with pg_connect() as conn:
            row = conn.execute(
                "SELECT cif, full_name, branch_id, branch_name, segment, tier_name, rm_name FROM customer_master WHERE cif = %s",
                (str(cif),),
            ).fetchone()
        if not row:
            return grant, None, "NOT_FOUND"
        rec = dict(row)
        if branch_scope != "ALL" and rec["branch_id"] != branch_scope:
            return (
                grant,
                None,
                f"FORBIDDEN: Tài khoản '{username}' chỉ được phép truy cập chi nhánh {branch_scope} "
                f"(khách hàng CIF {cif} thuộc chi nhánh {rec['branch_id']}).",
            )
        return grant, rec, None

    def list_visible_customer_index(self, username: str) -> List[Dict[str, str]]:
        """Lightweight SQL-level RLS index of visible (cif, full_name, branch_id) for Context Resolver."""
        grant = self.grants.get_grant(username)
        branch_scope = grant.get("branch_id", "ALL")
        with pg_connect() as conn:
            if branch_scope == "ALL":
                rows = conn.execute(
                    "SELECT cif, full_name, branch_id FROM customer_master ORDER BY cif"
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT cif, full_name, branch_id FROM customer_master WHERE branch_id = %s ORDER BY cif",
                    (branch_scope,),
                ).fetchall()
        return [dict(r) for r in rows]

    def list_customers(
        self,
        username: str,
        search: str = "",
        segment: str = "ALL",
        nba: str = "ALL",
        suppressed_only: bool = False,
        branch_id: str = "ALL",
        rm_name: str = "ALL",
        care_status: str = "ALL",
        page: Optional[int] = None,
        page_size: Optional[int] = None,
    ) -> Dict[str, Any]:
        grant = self.grants.get_grant(username)
        all_rows = self.gold.rows()

        # RLS by branch_id
        if grant["branch_id"] != "ALL":
            visible = [r for r in all_rows if r["branch_id"] == grant["branch_id"]]
        else:
            visible = all_rows

        branches = sorted({(r["branch_id"], r["branch_name"]) for r in visible})
        rms = sorted({str(r["rm_name"]) for r in visible if r.get("rm_name")})

        # 5 KPI summary cards across visible portfolio (dynamic per branch/scope)
        tot_vis = len(visible)
        pri_cnt = sum(1 for r in visible if r["segment"] == "Priority")
        aum_bn = round(sum(float(r["total_assets"] or 0) for r in visible) / 1e9, 2)
        casa_bn = round(sum(float(r["casa_balance"] or 0) for r in visible) / 1e9, 2)
        need_care_cnt = sum(1 for r in visible if r.get("care_status") == "NEED_CARE")
        casa_share = (casa_bn / max(aum_bn, 0.1)) * 100.0
        tot_delta = max(1, round(tot_vis * 0.08))
        pri_delta = max(1, round(pri_cnt * 0.15)) if pri_cnt > 0 else 0
        aum_mom = round(3.4 + (pri_cnt / max(tot_vis, 1)) * 8.2, 1)
        casa_mom = round(1.4 + casa_share * 0.03, 1)

        summary_kpis = [
            {"key": "total", "label": "Tổng KH phụ trách", "value": f"{tot_vis}", "delta": f"+{tot_delta}", "sub": "so với tháng trước", "tone": "amber"},
            {"key": "priority", "label": "Priority", "value": f"{pri_cnt}", "delta": f"+{pri_delta}", "sub": "KH ưu tiên", "tone": "amber"},
            {"key": "aum", "label": "AUM (tỷ)", "value": f"{aum_bn:,.1f}", "delta": f"+{aum_mom}%", "sub": "tăng trưởng MoM", "tone": "green"},
            {"key": "casa", "label": "CASA (tỷ)", "value": f"{casa_bn:,.1f}", "delta": f"+{casa_mom}%", "sub": "tiền gửi không kỳ hạn", "tone": "blue"},
            {"key": "care", "label": "Cần chăm sóc", "value": f"{need_care_cnt}", "delta": f"{need_care_cnt}", "sub": "KH cần hành động gấp", "tone": "red", "urgent": need_care_cnt > 0},
        ]

        filtered = []
        q = search.strip().lower()
        for r in visible:
            if segment != "ALL" and r["segment"] != segment:
                continue
            if nba != "ALL" and r["next_best_action"] != nba:
                continue
            if branch_id != "ALL" and r["branch_id"] != branch_id:
                continue
            if rm_name != "ALL" and r["rm_name"] != rm_name:
                continue
            if care_status != "ALL" and r.get("care_status") != care_status:
                continue
            if suppressed_only and r["sales_suppressed"] != 1:
                continue
            if q and not (
                q in str(r["cif"]).lower()
                or q in str(r["full_name"]).lower()
                or q in str(r["branch_name"]).lower()
                or q in str(r["next_best_offer"]).lower()
                or q in str(r.get("rm_name") or "").lower()
                # Matching hidden data would let the user guess it digit by digit
                or can_view_pii(grant) and (q in str(r.get("phone") or "").lower() or q in str(r.get("email") or "").lower())
            ):
                continue
            filtered.append(self.apply_security(r, grant))

        filtered_aum_bn = round(sum(float(r["total_assets"] or 0) for r in filtered) / 1e9, 2)
        total_filtered = len(filtered)

        if page is not None and page_size is not None:
            safe_size = max(1, min(200, int(page_size)))
            total_pages = max(1, (total_filtered + safe_size - 1) // safe_size)
            safe_page = max(1, min(int(page), total_pages))
            start = (safe_page - 1) * safe_size
            paged_customers = filtered[start : start + safe_size]
        else:
            safe_page = 1
            safe_size = max(total_filtered, 1)
            total_pages = 1
            paged_customers = filtered

        return {
            "user": grant,
            "total_visible": len(visible),
            "total": total_filtered,
            "count": total_filtered,
            "page": safe_page,
            "page_size": safe_size,
            "total_pages": total_pages,
            "filtered_aum_bn": filtered_aum_bn,
            "summary_kpis": summary_kpis,
            "filter_options": {
                "branches": [{"id": b[0], "name": b[1]} for b in branches],
                "rms": rms,
            },
            "customers": paged_customers,
        }

    def decision_history(self, cif: str, username: str, limit: int) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
        grant, customer, err = self.assert_visible(cif, username)
        if err:
            return None, err
        with pg_connect() as conn:
            return for_viewer(history(conn, cif, customer["branch_id"], limit), grant), None

    def replay_decision(self, cif: str, decision_id: str, username: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        grant, customer, err = self.assert_visible(cif, username)
        if err:
            return None, err
        with pg_connect() as conn:
            replayed = replay_decision(conn, decision_id, str(cif), customer["branch_id"])
        if not replayed:
            return None, "NOT_FOUND"
        return for_viewer(replayed, grant), None

    def get_consent(self, cif: str, username: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        grant, customer, err = self.assert_visible(cif, username)
        if err:
            return None, err
        with pg_connect() as conn:
            records = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM customer_consent WHERE cif = %s ORDER BY updated_at DESC, consent_id DESC LIMIT 30",
                    (str(cif),),
                ).fetchall()
            ]
            cp = load_contact_policies(conn, cif).get(str(cif)) or {}
            cp = dict(cp)
            if isinstance(cp.get("rm_dismissed_decisions"), set):
                cp["rm_dismissed_decisions"] = sorted(f"{d}:{p}" for d, p in cp["rm_dismissed_decisions"])
        return {"cif": str(cif), "branch_id": customer["branch_id"], "contact_policy": cp, "records": records}, None

    def update_consent(
        self, cif: str, payload: Dict[str, Any], username: str,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        _, customer, err = self.assert_visible(cif, username)
        if err:
            return None, err
        try:
            with pg_connect() as conn:
                conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (str(cif),))
                rec = record_consent(
                    conn,
                    cif=str(cif),
                    branch_id=customer["branch_id"],
                    purpose=payload.get("purpose", "MARKETING"),
                    channel=payload.get("channel", "ALL"),
                    status=payload.get("status", "UNKNOWN"),
                    source=payload.get("source", "CRM_CONSENT"),
                    updated_by=username,
                    effective_to=payload.get("effective_to"),
                )
                conn.commit()
        except ValueError as exc:
            return None, str(exc)
        self.audit.log_audit(
            username,
            "CONSENT_UPDATED",
            str(cif),
            f"Cập nhật consent {rec['purpose']}/{rec['channel']} -> {rec['status']} ({rec['source']})",
        )
        if self.events:
            self.events.dispatch_event(str(cif), "CONSENT_CHANGED", f"consent:{rec['consent_id']}")
        return rec, None

    def get_customer_detail(self, cif: str, username: str, *, record_decision: bool = False, inputs: Optional[dict] = None) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        grant = self.grants.get_grant(username)
        if record_decision:
            inputs = {}
        match = self.gold.row(str(cif), inputs=inputs)
        if not match:
            return None, "NOT_FOUND"
        if grant["branch_id"] != "ALL" and match["branch_id"] != grant["branch_id"]:
            return None, f"FORBIDDEN: Tài khoản '{username}' chỉ được phép truy cập chi nhánh {grant['branch_id']} (khách hàng CIF {cif} thuộc chi nhánh {match['branch_id']})."

        profile = self.apply_security(match, grant)
        with pg_connect() as conn:
            deposits = [dict(r) for r in conn.execute("SELECT * FROM deposit_account WHERE cif = %s ORDER BY maturity_date", (cif,)).fetchall()]
            loans = [dict(r) for r in conn.execute("SELECT * FROM loan_account WHERE cif = %s", (cif,)).fetchall()]
            cards = [dict(r) for r in conn.execute("SELECT * FROM card_account WHERE cif = %s", (cif,)).fetchall()]
            holdings = [dict(r) for r in conn.execute("SELECT * FROM product_holding WHERE cif = %s", (cif,)).fetchall()]
            interactions = [dict(r) for r in conn.execute("SELECT * FROM interaction_history WHERE cif = %s ORDER BY interaction_date DESC, interaction_id DESC", (cif,)).fetchall()]
            offers = [dict(r) for r in conn.execute("SELECT * FROM offer_history WHERE cif = %s ORDER BY offer_date DESC", (cif,)).fetchall()]
            cust_leads = [dict(r) for r in conn.execute("SELECT * FROM leads WHERE cif = %s ORDER BY created_at DESC", (cif,)).fetchall()]
            smart_notes = [dict(r) for r in conn.execute("SELECT * FROM smart_notes WHERE cif = %s ORDER BY created_at DESC", (cif,)).fetchall()]

        for sn in smart_notes:
            sn["interested_products"] = json.loads(sn.get("interested_products_json") or "[]")
            sn["actions"] = json.loads(sn.get("actions_json") or "[]")
            sn["recommended_products"] = json.loads(sn.get("recommended_products_json") or "[]")

        extras = build_customer_360_extras(
            profile=profile,
            deposits=deposits,
            loans=loans,
            cards=cards,
            holdings=holdings,
            interactions=interactions,
            offers=offers,
            smart_notes=smart_notes,
            leads=cust_leads,
            pii_masked=bool(profile.get("pii_masked")),
        )

        # Same balances as the System Admin reconciliation (core_customer vs crm_customer).
        # Never compare total assets with term deposits only: CASA would show up as a false mismatch.
        crm_balance = float(profile.get("crm_balance") or 0)
        core_balance = float(profile.get("core_balance") or 0)
        reconciliation = {
            "crm_balance": round(crm_balance, 0),
            "core_balance": round(core_balance, 0),
            "diff": round(crm_balance - core_balance, 0),
            "matched": abs(crm_balance - core_balance) < 1_000_000,
            "layer": "Oracle AIDP Silver Reconcile (MERGE INTO)",
            "reconciled_at": self.aidp.last_sync_at or datetime.now().strftime("%Y-%m-%d %H:%M"),
        }

        trace = {}
        # Only the HTTP detail view records a recommendation. Internal reads and lists stay read-only.
        if record_decision:
            with pg_connect() as conn:
                trace["decision_id"] = resolve_decision(conn, match, match["next_best_offer_code"], inputs=inputs)
                schedule_view(conn, match, trace["decision_id"])
                trace["decision_history"] = history(conn, str(cif), match["branch_id"])
        return for_viewer({
            **trace,
            "user": grant,
            "profile": profile,
            "reconciliation": reconciliation,
            "deposits": deposits,
            "loans": loans,
            "cards": cards,
            "holdings": holdings,
            "interactions": interactions,
            "offers": offers,
            "leads": cust_leads,
            **extras,
        }, grant), None

    def bulk_note(self, cifs: List[str], note: str, username: str) -> Dict[str, Any]:
        grant = self.grants.get_grant(username)
        today = datetime.now().strftime("%Y-%m-%d")
        if note.lstrip().startswith("["):
            note = f"Ghi chú: {note}"  # a leading "[...]" is a ticket header, which only the system writes
        count = 0
        with pg_connect() as conn:
            for cif in cifs:
                row = conn.execute("SELECT branch_id, department_id, portfolio_id FROM customer_master WHERE cif = %s", (str(cif),)).fetchone()
                if not row:
                    continue
                if grant["branch_id"] != "ALL" and row["branch_id"] != grant["branch_id"]:
                    continue
                count += add_interaction(
                    conn, cif, day=today, channel="CRM Bulk", purpose="Ghi chú hàng loạt", notes=note, source="BULK_ACTION",
                )
            conn.commit()
        self.audit.log_audit(username, "BULK_NOTE", ",".join(cifs[:5]), f"Ghi chú hàng loạt cho {count} KH: {note[:80]}")
        return {"updated": count}

    def bulk_assign_rm(self, cifs: List[str], new_rm: str, username: str) -> Dict[str, Any]:
        grant = self.grants.get_grant(username)
        count = 0
        with pg_connect() as conn:
            for cif in cifs:
                if grant["branch_id"] == "ALL":
                    cur = conn.execute("UPDATE customer_master SET rm_name = %s WHERE cif = %s", (new_rm, str(cif)))
                else:
                    cur = conn.execute(
                        "UPDATE customer_master SET rm_name = %s WHERE cif = %s AND branch_id = %s",
                        (new_rm, str(cif), grant["branch_id"]),
                    )
                count += cur.rowcount
            conn.commit()
        self.audit.log_audit(username, "BULK_ASSIGN_RM", ",".join(cifs[:5]), f"Phân công RM '{new_rm}' cho {count} KH")
        return {"updated": count, "rm_name": new_rm}

    def export_customers_csv(
        self,
        username: str,
        cifs: Optional[List[str]] = None,
        search: str = "",
        segment: str = "ALL",
        branch_id: str = "ALL",
        rm_name: str = "ALL",
        care_status: str = "ALL",
        suppressed_only: bool = False,
    ) -> bytes:
        res = self.list_customers(
            username=username, search=search, segment=segment, branch_id=branch_id,
            rm_name=rm_name, care_status=care_status, suppressed_only=suppressed_only,
        )
        custs = res["customers"]
        if cifs:
            cif_set = {str(c) for c in cifs}
            custs = [c for c in custs if str(c["cif"]) in cif_set]
        self.audit.log_audit(username, "EXPORT_CUSTOMERS", None, f"Xuất danh sách {len(custs)} khách hàng (CSV/Excel)")
        headers = [
            "CIF", "Họ tên", "Phân khúc", "Chi nhánh", "RM phụ trách",
            "AUM (VND)", "CASA ước tính (VND)", "Dư nợ (VND)", "Bảo hiểm (tr)",
            "Chăm sóc", "Sự kiện", "Điểm ưu tiên (/100)", "Next Best Offer", "Next Best Action",
        ]
        rows = [
            [
                c["cif"], c["full_name"], c["segment"], c["branch_id"], c["rm_name"],
                c["total_assets"], c["casa_balance"], c["loan_remaining_balance"], c.get("insurance_million") if c.get("insurance_known") else "",
                c.get("care_label", ""), c.get("event_label", ""),
                "" if (c["sales_suppressed"] or not c.get("has_offer") or c["next_best_action"] == "FOLLOW_EXISTING_LEAD" or c.get("propensity_score") is None) else c.get("propensity_score", ""),
                c["next_best_offer"], c["next_best_action"],
            ]
            for c in custs
        ]
        return make_csv_bytes(headers, rows)
