"""Read-only customer data for agent tools. Each tool returns only its own fields."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from app.modules.care.service import CareService
from app.modules.customers.gold import GoldRepository
from app.modules.customers.service import CustomerService
from app.modules.identity.grants import GrantService
from services.db import pg_connect


class CustomerTools:
    def __init__(self, grants: GrantService, gold: GoldRepository, customers: CustomerService, care: CareService) -> None:
        self.grants = grants
        self.gold = gold
        self.customers = customers
        self.care = care

    def tool_get_customer_profile(
        self, cif: str, username: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Isolated Tool 1: Basic Customer Profile + PII Masking + Live Compliance ONLY.
        Does NOT query deposit_account, loan_account, card_account lists, or full interaction logs.
        """
        grant, _, err = self.customers.assert_visible(cif, username)
        if err:
            return None, err
        branch_scope = grant.get("branch_id", "ALL")
        sql = """
            SELECT
                m.cif, m.full_name, m.id_card, m.dob, m.age, m.gender, m.phone,
                crm.email, m.address, m.region, m.branch_id, m.branch_name,
                m.department_id, m.portfolio_id, m.rm_name, m.segment, m.tier_name,
                COALESCE(c.credit_rating, 'UNKNOWN') AS credit_rating,
                ROUND(m.total_assets::numeric, 2) AS total_assets
            FROM customer_master m
            LEFT JOIN core_customer c ON m.cif = c.cif
            LEFT JOIN crm_customer crm ON m.cif = crm.cif
            WHERE m.cif = %s
        """
        params: List[Any] = [str(cif)]
        if branch_scope != "ALL":
            sql += " AND m.branch_id = %s"
            params.append(branch_scope)

        with pg_connect() as conn:
            row = conn.execute(sql, params).fetchone()
        if not row:
            return None, "NOT_FOUND"

        profile = self.customers.apply_security(dict(row), grant)
        comp, _ = self.care.check_live_compliance(cif, username)
        if comp:
            profile.update(
                {
                    "sales_suppressed": comp["sales_suppressed"],
                    "open_incident_count": comp["open_incident_count"],
                    "open_ticket_id": comp["open_ticket_id"],
                    "open_incident_purpose": comp["open_incident_purpose"],
                    "post_incident_ready": comp["post_incident_ready"],
                }
            )
        return profile, None

    def tool_get_holdings_and_cards(
        self, cif: str, username: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Isolated Tool 2: Deposits, Loans, Cards, Holdings & Core-CRM Reconciliation ONLY."""
        grant, rec, err = self.customers.assert_visible(cif, username)
        if err:
            return None, err
        with pg_connect() as conn:
            deposits = [
                dict(r)
                for r in conn.execute(
                    "SELECT account_id, product_name, balance, currency, interest_rate, open_date, maturity_date, status "
                    "FROM deposit_account WHERE cif = %s ORDER BY maturity_date",
                    (str(cif),),
                ).fetchall()
            ]
            loans = [
                dict(r)
                for r in conn.execute(
                    "SELECT loan_id, loan_type, principal_amount, remaining_balance, interest_rate, status "
                    "FROM loan_account WHERE cif = %s",
                    (str(cif),),
                ).fetchall()
            ]
            cards = [
                dict(r)
                for r in conn.execute(
                    "SELECT card_id, card_type, credit_limit, current_balance, status "
                    "FROM card_account WHERE cif = %s",
                    (str(cif),),
                ).fetchall()
            ]
            core = conn.execute(
                "SELECT total_balance FROM core_customer WHERE cif = %s", (str(cif),)
            ).fetchone()
            crm = conn.execute(
                "SELECT crm_balance FROM crm_customer WHERE cif = %s", (str(cif),)
            ).fetchone()

        core_bal = float((core["total_balance"] if core else 0) or 0)
        crm_bal = float((crm["crm_balance"] if crm else 0) or 0)
        diff = round(core_bal - crm_bal, 2)
        return {
            "cif": str(cif),
            "full_name": rec["full_name"],
            "branch_id": rec["branch_id"],
            "deposits": deposits,
            "loans": loans,
            "cards": cards,
            "reconciliation": {
                "core_balance": core_bal,
                "crm_balance": crm_bal,
                "diff": diff,
                "matched": abs(diff) < 1_000_000,
            },
        }, None

    def tool_get_interaction_history(
        self, cif: str, username: str, limit: int = 8
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Isolated Tool 3: Interaction History & Smart Notes ONLY."""
        _, rec, err = self.customers.assert_visible(cif, username)
        if err:
            return None, err
        lim = max(1, min(20, int(limit or 8)))
        with pg_connect() as conn:
            interactions = [
                dict(r)
                for r in conn.execute(
                    "SELECT interaction_id, interaction_date, channel, purpose, notes "
                    "FROM interaction_history WHERE cif = %s ORDER BY interaction_date DESC, interaction_id DESC LIMIT %s",
                    (str(cif), lim),
                ).fetchall()
            ]
            smart_notes = [
                dict(r)
                for r in conn.execute(
                    "SELECT note_id, interaction_date, channel, ai_summary, customer_need, sentiment "
                    "FROM smart_notes WHERE cif = %s ORDER BY created_at DESC LIMIT 5",
                    (str(cif),),
                ).fetchall()
            ]
        return {
            "cif": str(cif),
            "full_name": rec["full_name"],
            "branch_id": rec["branch_id"],
            "interactions": interactions,
            "smart_notes": smart_notes,
        }, None

    def tool_get_nbo_nba(
        self, cif: str, username: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Isolated Tool 4: NBO / NBA Recommendation with Authoritative Live Điều 11 Gate."""
        grant, rec, err = self.customers.assert_visible(cif, username)
        if err:
            return None, err
        # Re-use gold calculation scoped strictly to this verified CIF
        match = self.gold.row(str(cif))
        if not match:
            return None, "NOT_FOUND"
        comp, _ = self.care.check_live_compliance(cif, username)
        suppressed = int((comp or {}).get("sales_suppressed", match.get("sales_suppressed") or 0))
        return {
            "cif": str(cif),
            "full_name": rec["full_name"],
            "branch_id": rec["branch_id"],
            "segment": rec["segment"],
            "sales_suppressed": suppressed,
            "open_ticket_id": (comp or {}).get("open_ticket_id") or match.get("open_ticket_id"),
            "open_incident_purpose": (comp or {}).get("open_incident_purpose") or match.get("open_incident_purpose"),
            "post_incident_ready": int((comp or {}).get("post_incident_ready", match.get("post_incident_ready") or 0)),
            "next_best_offer_code": "SUPPRESSED" if suppressed else match.get("next_best_offer_code"),
            "next_best_offer": "TẠM DỪNG BÁN HÀNG (Điều 11)" if suppressed else match.get("next_best_offer"),
            "secondary_offer": None if suppressed else match.get("secondary_offer"),
            "next_best_action": "SERVICE_RECOVERY" if suppressed else match.get("next_best_action"),
            "propensity_score": 0 if suppressed else match.get("propensity_score", 78),
            "days_to_next_maturity": match.get("days_to_next_maturity"),
            "next_maturity_date": match.get("next_maturity_date"),
            "rm_action_guidance": match.get("rm_action_guidance"),
        }, None

    def tool_query_portfolio(
        self,
        username: str,
        filter_type: str = "top_assets",
        segment: Optional[str] = None,
        branch_filter: Optional[str] = None,
        ascending: bool = False,
        limit: int = 10,
    ) -> Dict[str, Any]:
        """Isolated Tool 5: Portfolio Analytics strictly bounded by user's RLS branch scope."""
        grant = self.grants.get_grant(username)
        branch_scope = grant.get("branch_id", "ALL")
        lim = max(1, min(25, int(limit or 10)))

        all_rows = self.gold.rows()
        # Hard RLS enforcement: branch-scoped users can NEVER override branch_filter to see another branch
        if branch_scope != "ALL":
            visible = [r for r in all_rows if r["branch_id"] == branch_scope]
            applied_branch = branch_scope
        else:
            bf = (branch_filter or "").strip().upper()
            if bf and bf != "ALL":
                visible = [r for r in all_rows if str(r.get("branch_id") or "").upper() == bf]
                applied_branch = bf
            else:
                visible = list(all_rows)
                applied_branch = "ALL"

        visible_sec = [self.customers.apply_security(r, grant) for r in visible]
        total_scope_count = len(visible_sec)
        total_scope_aum = sum(float(r.get("total_assets") or 0) for r in visible_sec)
        suppressed_count = sum(1 for r in visible_sec if int(r.get("sales_suppressed") or 0) == 1)
        maturing_count = sum(
            1
            for r in visible_sec
            if r.get("days_to_next_maturity") is not None and 0 <= int(r["days_to_next_maturity"]) <= 15
        )

        filtered = list(visible_sec)
        if segment and segment.upper() != "ALL":
            seg_low = segment.strip().lower()
            filtered = [r for r in filtered if str(r.get("segment") or "").lower() == seg_low]

        ft = (filter_type or "top_assets").lower()
        if ft == "maturing_15d":
            filtered = [
                r
                for r in filtered
                if r.get("days_to_next_maturity") is not None and 0 <= int(r["days_to_next_maturity"]) <= 15
            ]
            filtered.sort(key=lambda x: int(x.get("days_to_next_maturity") or 99))
        elif ft == "suppressed":
            filtered = [r for r in filtered if int(r.get("sales_suppressed") or 0) == 1]
            filtered.sort(key=lambda x: float(x.get("total_assets") or 0), reverse=not ascending)
        else:
            filtered.sort(key=lambda x: float(x.get("total_assets") or 0), reverse=not ascending)

        rows_out = [
            {
                "cif": r["cif"],
                "full_name": r["full_name"],
                "segment": r["segment"],
                "branch_id": r["branch_id"],
                "rm_name": r["rm_name"],
                "total_assets": r.get("total_assets", 0),
                "sales_suppressed": int(r.get("sales_suppressed") or 0),
                "open_ticket_id": r.get("open_ticket_id"),
                "days_to_next_maturity": r.get("days_to_next_maturity"),
                "next_best_offer": r.get("next_best_offer"),
                "propensity_score": r.get("propensity_score", 0),
            }
            for r in filtered[:lim]
        ]

        return {
            "scope_branch": branch_scope,
            "applied_branch_filter": applied_branch,
            "pii_masked": int(grant.get("can_view_pii", 0)) == 0,
            "filter_type": ft,
            "limit": lim,
            "matched_total": len(filtered),
            "summary": {
                "total_customers_in_scope": total_scope_count,
                "total_aum_vnd": round(total_scope_aum, 2),
                "suppressed_customers": suppressed_count,
                "maturing_15d_customers": maturing_count,
            },
            "rows": rows_out,
        }
