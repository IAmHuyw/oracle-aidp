"""Customer Gold rows: balances, incidents, consent, signals, eligibility, and unified NBA/NBO."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from app.modules.customers.aidp import AidpSource
from app.modules.customers.contact_policy import load_contact_policies
from app.modules.customers.decision import decide
from app.modules.customers.decision_history import capture_inputs
from app.modules.customers.features import build_features, detect_signals
from app.modules.customers.offer_catalog import load_offer_catalog
from app.modules.customers.product_rules import (
    has_credit_card,
    load_facts,
    product_eligibility,
    refused_products,
)
from app.modules.customers.rule_registry import effective_parameters, load_release, parameter_provenance
from app.modules.customers.sales_block import COOLING_HOURS, evaluate, load_sales_blocks
from services.c360_enrichment import enrich_customer_list_fields
from services.db import pg_connect


class GoldRepository:
    def __init__(self, aidp: AidpSource) -> None:
        self.aidp = aidp

    def row(self, cif: str, *, inputs: Optional[dict] = None) -> Optional[Dict[str, Any]]:
        """Gold row of one customer, without computing everyone else's."""
        return next(iter(self.rows(cif, inputs=inputs)), None)

    def rows(self, cif: Optional[str] = None, *, inputs: Optional[dict] = None) -> List[Dict[str, Any]]:
        scope = "WHERE m.cif = %(cif)s" if cif is not None else ""
        sql = f"""
        WITH dep_agg AS (
            SELECT cif,
                   COUNT(*) AS deposit_count,
                   COALESCE(SUM(balance), 0) AS deposit_balance,
                   (array_agg(account_id ORDER BY maturity_date::date, account_id)
                    FILTER (WHERE maturity_date::date >= %(today)s))[1] AS maturity_account_id,
                   MIN(maturity_date::date) FILTER (WHERE maturity_date::date >= %(today)s) - %(today)s AS days_to_next_maturity,
                   MIN(maturity_date::date) FILTER (WHERE maturity_date::date >= %(today)s) AS next_maturity_date
            FROM deposit_account
            WHERE status = 'ACTIVE'
            GROUP BY cif
        ),
        loan_agg AS (
            SELECT cif,
                   COUNT(*) AS loan_count,
                   COALESCE(SUM(remaining_balance), 0) AS loan_remaining_balance
            FROM loan_account
            WHERE status = 'ACTIVE'
            GROUP BY cif
        ),
        card_agg AS (
            SELECT cif,
                   COUNT(*) AS card_count,
                   MAX(
                       CASE
                           WHEN (
                               LOWER(COALESCE(card_type, '')) LIKE '%%visa%%'
                               OR LOWER(COALESCE(card_type, '')) LIKE '%%credit%%'
                               OR LOWER(COALESCE(card_type, '')) LIKE '%%tín dụng%%'
                           )
                           AND LOWER(COALESCE(card_type, '')) NOT LIKE '%%debit%%'
                           AND LOWER(COALESCE(card_type, '')) NOT LIKE '%%ghi nợ%%'
                           THEN 1 ELSE 0
                       END
                   ) AS has_credit_card,
                   (array_agg(card_id ORDER BY (current_balance::numeric / NULLIF(credit_limit, 0)) DESC, card_id)
                    FILTER (
                        WHERE UPPER(COALESCE(status, '')) = 'ACTIVE'
                          AND credit_limit > 0
                          AND current_balance IS NOT NULL
                          AND (
                              LOWER(COALESCE(card_type, '')) LIKE '%%visa%%'
                              OR LOWER(COALESCE(card_type, '')) LIKE '%%credit%%'
                              OR LOWER(COALESCE(card_type, '')) LIKE '%%tín dụng%%'
                          )
                          AND LOWER(COALESCE(card_type, '')) NOT LIKE '%%debit%%'
                          AND LOWER(COALESCE(card_type, '')) NOT LIKE '%%ghi nợ%%'
                    ))[1] AS utilization_card_id,
                   MAX(
                       CASE
                           WHEN UPPER(COALESCE(status, '')) = 'ACTIVE'
                             AND credit_limit > 0
                             AND (
                                 LOWER(COALESCE(card_type, '')) LIKE '%%visa%%'
                                 OR LOWER(COALESCE(card_type, '')) LIKE '%%credit%%'
                                 OR LOWER(COALESCE(card_type, '')) LIKE '%%tín dụng%%'
                             )
                             AND LOWER(COALESCE(card_type, '')) NOT LIKE '%%debit%%'
                             AND LOWER(COALESCE(card_type, '')) NOT LIKE '%%ghi nợ%%'
                           THEN ROUND((current_balance * 1.0 / credit_limit)::numeric, 4)
                           ELSE 0
                       END
                   ) AS max_card_utilization
            FROM card_account
            WHERE UPPER(COALESCE(status, '')) NOT IN ('CLOSED', 'CANCELLED', 'EXPIRED')
            GROUP BY cif
        ),
        hold_agg AS (
            SELECT cif, COUNT(*) AS active_product_count
            FROM product_holding
            WHERE status = 'ACTIVE'
            GROUP BY cif
        ),
        inc_agg AS (
            SELECT cif,
                   COUNT(*) AS total_interactions,
                   MAX(interaction_date) AS last_interaction_date
            FROM interaction_history
            GROUP BY cif
        ),
        base AS (
            SELECT
                m.cif, m.full_name, m.id_card, m.dob, m.age, m.gender, m.phone,
                crm.email, m.address, m.region, m.branch_id, m.branch_name,
                m.department_id, m.portfolio_id, m.rm_name, m.segment, m.tier_name,
                COALESCE(c.credit_rating, 'UNKNOWN') AS credit_rating,
                ROUND(m.total_assets::numeric, 2) AS total_assets,
                ROUND(GREATEST(m.total_assets - COALESCE(d.deposit_balance, 0), 0)::numeric, 2) AS casa_balance,
                c.total_balance AS core_balance,
                crm.crm_balance AS crm_balance,
                ROUND((COALESCE(c.total_balance, 0) - COALESCE(crm.crm_balance, 0))::numeric, 2) AS balance_diff,
                CASE
                    WHEN c.cif IS NULL THEN 'MISSING_IN_CORE'
                    WHEN ABS(COALESCE(c.total_balance, 0) - COALESCE(crm.crm_balance, 0)) > 1000000 THEN 'BALANCE_MISMATCH'
                    ELSE 'OK'
                END AS recon_status,
                COALESCE(d.deposit_count, 0) AS deposit_count,
                COALESCE(d.deposit_balance, 0) AS deposit_balance,
                d.days_to_next_maturity,
                d.next_maturity_date, d.maturity_account_id, ca.utilization_card_id,
                COALESCE(l.loan_count, 0) AS loan_count,
                COALESCE(l.loan_remaining_balance, 0) AS loan_remaining_balance,
                COALESCE(ca.card_count, 0) AS card_count,
                COALESCE(ca.has_credit_card, 0) AS has_credit_card,
                COALESCE(ca.max_card_utilization, 0) AS max_card_utilization,
                COALESCE(h.active_product_count, 0) AS active_product_count,
                COALESCE(i.total_interactions, 0) AS total_interactions,
                i.last_interaction_date
            FROM customer_master m
            LEFT JOIN core_customer c ON m.cif = c.cif
            LEFT JOIN crm_customer crm ON m.cif = crm.cif
            LEFT JOIN dep_agg d ON m.cif = d.cif
            LEFT JOIN loan_agg l ON m.cif = l.cif
            LEFT JOIN card_agg ca ON m.cif = ca.cif
            LEFT JOIN hold_agg h ON m.cif = h.cif
            LEFT JOIN inc_agg i ON m.cif = i.cif
            {scope}
        )
        SELECT * FROM base ORDER BY cif
        """
        # Refresh outside the transaction to avoid waiting for Delta while holding a DB connection.
        self.aidp.refresh_if_due()
        now = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh"))
        aidp_by_cif = self.aidp.candidates(now)
        with pg_connect() as conn:
            release = load_release(conn)
            eff_params = effective_parameters(release)
            cooling_hours = int(eff_params.get("cooling_hours", COOLING_HOURS))
            public_release = {
                "release_id": release.get("release_id"),
                "status": release["status"],
                "is_demo": release["is_demo"],
                "parameters": eff_params,
                "parameter_provenance": parameter_provenance(release),
                "basis": {"version_id": (release.get("basis") or {}).get("version_id")},
            }
            raw_rows = [dict(r) for r in conn.execute(sql, {"cif": cif, "today": now.date()}).fetchall()]
            blocks = load_sales_blocks(conn, cif, cooling_hours=cooling_hours, release=release)
            facts = load_facts(conn, cif)
            contacts = load_contact_policies(conn, cif, now=now, params=eff_params)
            offers_catalog = load_offer_catalog(conn)

        enriched: List[Dict[str, Any]] = []
        for r in raw_rows:
            cid = str(r["cif"])
            cust_facts = facts[cid]
            owned_card = has_credit_card(cust_facts)
            r.update(blocks.get(cid) or evaluate([], False, cooling_hours=cooling_hours))
            r["rule_release"] = public_release
            r["evaluation_date"] = now.date()
            r["has_credit_card"] = int(owned_card)
            r["features"] = build_features(r, now)
            r.pop("maturity_account_id", None)
            r.pop("utilization_card_id", None)
            r["decision_signals"] = detect_signals(r, has_card=owned_card)
            r["eligibility"] = product_eligibility(cust_facts, today=now.date(), params=eff_params)
            r["refused_products"] = refused_products(cust_facts, today=now.date(), params=eff_params)
            r["open_lead_by_need"] = cust_facts.get("open_lead_by_need", {})
            r["contact_policy"] = contacts.get(cid)
            r["offers_catalog"] = offers_catalog
            if inputs is not None and cif is not None:
                inputs.update(capture_inputs(r, aidp_by_cif.get(cid, [])))
            r.update(decide(r, owned_card, aidp_by_cif.get(cid)))
            r.pop("offers_catalog", None)
            r.pop("evaluation_date", None)
            r.pop("eligibility", None)
            enriched.append(enrich_customer_list_fields(r, r["propensity_score"]))

        return enriched
