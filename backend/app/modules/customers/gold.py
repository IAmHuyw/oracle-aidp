"""Customer Gold rows: balances, incidents, next best offer and propensity."""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional

from app.modules.customers.aidp import AidpSource
from services.c360_enrichment import compute_propensity_score, enrich_customer_list_fields, load_offer_conversion_priors
from services.db import pg_connect


class GoldRepository:
    def __init__(self, aidp: AidpSource) -> None:
        self.aidp = aidp

    @staticmethod
    def _stable_hash(seed: str, mod: int = 100) -> int:
        return int(hashlib.md5(seed.encode("utf-8")).hexdigest()[:8], 16) % mod

    def _compute_propensity_score(self, r: Dict[str, Any], aidp_src: Optional[Dict[str, Any]] = None) -> int:
        """Compute ML-style propensity score (0-99). Reads live MLflow score from AIDP Gold if available."""
        if aidp_src and aidp_src.get("propensity_score") is not None:
            try:
                return max(0, min(99, int(round(float(aidp_src["propensity_score"])))))
            except Exception:
                pass
        if int(r.get("sales_suppressed") or 0) == 1:
            return 0
        score = 62.0
        seg = r.get("segment") or "Mass"
        if seg == "Priority":
            score += 14
        elif seg == "Affluent":
            score += 9
        elif seg == "SME":
            score += 7
        rating = r.get("credit_rating") or ""
        if rating == "AA":
            score += 8
        elif rating == "A":
            score += 5
        days_mat = r.get("days_to_next_maturity")
        if days_mat is not None and 0 <= int(days_mat) <= 15:
            score += 9
        if int(r.get("post_incident_ready") or 0) > 0:
            score += 4
        if float(r.get("total_assets") or 0) >= 2_000_000_000:
            score += 5
        elif float(r.get("total_assets") or 0) >= 500_000_000:
            score += 2
        if float(r.get("max_card_utilization") or 0) >= 0.75:
            score += 4
        # Deterministic micro-variance per CIF from feature hash
        jitter = (self._stable_hash(f"prop-{r['cif']}", 9) - 4)
        return max(42, min(97, int(round(score + jitter))))

    def row(self, cif: str) -> Optional[Dict[str, Any]]:
        """Gold row of one customer, without computing everyone else's."""
        return next(iter(self.rows(cif)), None)

    def rows(self, cif: Optional[str] = None) -> List[Dict[str, Any]]:
        scope = "WHERE m.cif = %(cif)s" if cif is not None else ""
        sql = f"""
        WITH dep_agg AS (
            SELECT cif,
                   COUNT(*) AS deposit_count,
                   COALESCE(SUM(balance), 0) AS deposit_balance,
                   MIN(CAST((maturity_date::date - DATE '2026-11-27') AS INTEGER)) AS days_to_next_maturity,
                   MIN(maturity_date) AS next_maturity_date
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
                   MAX(CASE WHEN card_type LIKE '%%Visa%%' OR card_type LIKE '%%Credit%%' THEN 1 ELSE 0 END) AS has_credit_card,
                   MAX(CASE WHEN status = 'LOCKED_ATM_RETAINED' THEN 1 ELSE 0 END) AS has_retained_card,
                   MAX(CASE WHEN credit_limit > 0 THEN ROUND((current_balance * 1.0 / credit_limit)::numeric, 4) ELSE 0 END) AS max_card_utilization
            FROM card_account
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
                   MAX(interaction_date) AS last_interaction_date,
                   SUM(CASE WHEN notes LIKE '%%STATUS:OPEN%%' THEN 1 ELSE 0 END) AS open_incident_count,
                   SUM(CASE WHEN notes LIKE '%%COOLING_OFF_PASSED:TRUE%%' THEN 1 ELSE 0 END) AS post_incident_ready,
                   MAX(CASE WHEN notes LIKE '%%STATUS:OPEN%%' THEN purpose END) AS open_incident_purpose,
                   MAX(CASE WHEN notes LIKE '%%STATUS:OPEN%%' THEN notes END) AS open_incident_notes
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
                d.next_maturity_date,
                COALESCE(l.loan_count, 0) AS loan_count,
                COALESCE(l.loan_remaining_balance, 0) AS loan_remaining_balance,
                COALESCE(ca.card_count, 0) AS card_count,
                COALESCE(ca.has_credit_card, 0) AS has_credit_card,
                COALESCE(ca.has_retained_card, 0) AS has_retained_card,
                COALESCE(ca.max_card_utilization, 0) AS max_card_utilization,
                COALESCE(h.active_product_count, 0) AS active_product_count,
                COALESCE(i.total_interactions, 0) AS total_interactions,
                i.last_interaction_date,
                COALESCE(i.open_incident_count, 0) AS open_incident_count,
                COALESCE(i.post_incident_ready, 0) AS post_incident_ready,
                i.open_incident_purpose,
                i.open_incident_notes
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
        with pg_connect() as conn:
            raw_rows = [dict(r) for r in conn.execute(sql, {"cif": cif}).fetchall()]
            offer_priors = load_offer_conversion_priors(conn)

        # If live AIDP Delta Sharing cache exists, overlay Gold recommendations from Oracle AIDP!
        aidp_by_cif: Dict[str, Dict[str, Any]] = {}
        if self.aidp.recommendations:
            for item in self.aidp.recommendations:
                aidp_by_cif[str(item.get("cif"))] = item

        enriched: List[Dict[str, Any]] = []
        for r in raw_rows:
            cif = str(r["cif"])
            open_inc = int(r["open_incident_count"] or 0)
            post_ready = int(r["post_incident_ready"] or 0)
            days_mat = r["days_to_next_maturity"]
            seg = r["segment"]
            assets = float(r["total_assets"] or 0)
            rating = r["credit_rating"]
            has_cc = int(r["has_credit_card"] or 0)
            max_util = float(r["max_card_utilization"] or 0)
            age = int(r["age"] or 0)

            # Extract ticket ID if present
            ticket_id = None
            notes_txt = r.get("open_incident_notes") or ""
            if "TICKET:" in notes_txt:
                try:
                    ticket_id = notes_txt.split("TICKET:")[1].split("|")[0].strip()
                except Exception:
                    ticket_id = None
            r["open_ticket_id"] = ticket_id

            if cif in aidp_by_cif:
                src = aidp_by_cif[cif]
                r["sales_suppressed"] = int(src.get("sales_suppressed", 0))
                r["next_best_action"] = src.get("next_best_action")
                r["next_best_offer_code"] = src.get("next_best_offer_code")
                r["next_best_offer"] = src.get("next_best_offer")
                r["secondary_offer"] = src.get("secondary_offer")
                r["policy_citation"] = src.get("policy_citation")
                r["rm_action_guidance"] = src.get("rm_action_guidance")
                if src.get("propensity_score") is not None:
                    r["propensity_score"] = src.get("propensity_score")
                r["data_origin"] = "ORACLE_AIDP_LIVE"
            else:
                r["sales_suppressed"] = 1 if open_inc > 0 else 0
                if open_inc > 0:
                    r["next_best_action"] = "SERVICE_RECOVERY"
                    r["next_best_offer_code"] = "SUPPRESSED_NO_OFFER"
                    r["next_best_offer"] = "TẠM DỪNG CHÀO BÁN (Đang có sự cố mở)"
                    r["secondary_offer"] = None
                    r["policy_citation"] = "Điều 8, Điều 10 & Điều 11 (VAB-CSKH-C360-2026-01): Cấm chào bán khi có sự cố OPEN, ưu tiên xử lý thẻ 3-5 ngày miễn phí nếu lỗi kỹ thuật."
                    r["rm_action_guidance"] = f"CHẶN BÁN HÀNG! Gọi xin lỗi và cập nhật tiến độ mã tra soát {ticket_id or 'N/A'} (Hotline 1900 555 590)."
                else:
                    if post_ready > 0:
                        r["next_best_action"] = "POST_INCIDENT_FOLLOWUP_AND_RESUME_NBO"
                    elif days_mat is not None and 0 <= days_mat <= 15:
                        r["next_best_action"] = "PROACTIVE_RETENTION_CALL"
                    else:
                        r["next_best_action"] = "STANDARD_SALES_OUTREACH"

                    if seg in ("Priority", "Affluent") and assets >= 1_000_000_000 and rating in ("AA", "A") and has_cc == 0:
                        r["next_best_offer_code"] = "VAB_VISA_PLATINUM"
                        r["next_best_offer"] = "Thẻ tín dụng Quốc tế VietABank Visa Platinum"
                    elif days_mat is not None and 0 <= days_mat <= 15:
                        r["next_best_offer_code"] = "VAB_TD_RENEWAL_VIP"
                        r["next_best_offer"] = "Gói Tái tục Tiết kiệm Ưu đãi Priority"
                    elif has_cc == 1 and max_util >= 0.75 and rating in ("AA", "A", "BB"):
                        r["next_best_offer_code"] = "VAB_CREDIT_LIMIT_UP"
                        r["next_best_offer"] = "Nâng hạn mức Thẻ tín dụng VietABank"
                    elif age >= 18 and assets >= 100_000_000 and has_cc == 0:
                        r["next_best_offer_code"] = "VAB_VISA_CLASSIC"
                        r["next_best_offer"] = "Thẻ tín dụng Quốc tế VietABank Visa Classic"
                    else:
                        r["next_best_offer_code"] = "VAB_TD_ONLINE"
                        r["next_best_offer"] = "Tiết kiệm Trực tuyến VietABank EzMobile"

                    if days_mat is not None and 0 <= days_mat <= 15 and r["next_best_offer_code"] != "VAB_TD_RENEWAL_VIP":
                        r["secondary_offer"] = "Gói Tái tục Tiết kiệm Ưu đãi Priority"
                    else:
                        r["secondary_offer"] = None

                    if post_ready > 0:
                        r["policy_citation"] = "Điều 12 (VAB-CSKH-C360-2026-01): Đã đóng sự cố và qua 48h hạ nhiệt -> Gọi hỏi thăm trước khi nối lại tư vấn NBO."
                        r["rm_action_guidance"] = "Gọi hỏi thăm xác nhận thẻ mới cấp lại hoạt động ổn định; nếu khách hài lòng thì nối lại tư vấn Thẻ VietABank Visa Platinum kèm ưu đãi tri ân."
                    elif days_mat is not None and 0 <= days_mat <= 15:
                        r["policy_citation"] = "Điều 3-6 (VAB-CSKH-C360-2026-01): Chủ động gọi trước đáo hạn 7-15 ngày kết hợp bán chéo thẻ Visa Platinum (phí thường niên 800k, miễn năm đầu nếu đạt điều kiện)."
                        r["rm_action_guidance"] = f"Gọi trước ngày đáo hạn (còn {days_mat} ngày) để giữ chân tái tục sổ tiết kiệm và mời mở thêm {r['next_best_offer']}."
                    else:
                        r["policy_citation"] = "Điều 3-7 (VAB-CSKH-C360-2026-01): Khách hàng sạch sự cố, đủ điều kiện tiếp cận bán chéo chuẩn."
                        r["rm_action_guidance"] = f"Chủ động liên hệ tư vấn {r['next_best_offer']} theo phân khúc {seg}."
                r["data_origin"] = "POSTGRESQL_MIRROR"

            # Phase 2 enriched fields (Propensity Score, Care Status, Event, Insurance)
            r["propensity_score"] = self._compute_propensity_score(r, aidp_by_cif.get(cif))
            seg_ins_base = {"Priority": 85, "Affluent": 42, "SME": 35, "Mass": 12}.get(seg, 10)
            has_ins = self._stable_hash(f"ins-{cif}", 10) < 6
            r["insurance_value_million"] = (seg_ins_base + self._stable_hash(f"insv-{cif}", 30)) if has_ins else 0

            if r["sales_suppressed"] == 1:
                r["care_status"] = "URGENT"
                r["care_label"] = "Cần xử lý sự cố"
                r["event_label"] = f"Sự cố {ticket_id or 'OPEN'}"
                r["event_tone"] = "error"
            elif days_mat is not None and 0 <= days_mat <= 15:
                r["care_status"] = "NEED_CARE"
                r["care_label"] = "Cần chăm sóc"
                r["event_label"] = f"Đáo hạn sau {days_mat} ngày"
                r["event_tone"] = "warning"
            elif post_ready > 0:
                r["care_status"] = "FOLLOW_UP"
                r["care_label"] = "Hỏi thăm sau 48h"
                r["event_label"] = "Đã qua 48h hạ nhiệt"
                r["event_tone"] = "success"
            elif float(r.get("max_card_utilization") or 0) >= 0.75:
                r["care_status"] = "NEED_CARE"
                r["care_label"] = "Cần chăm sóc"
                r["event_label"] = "Chi tiêu thẻ > 75% HM"
                r["event_tone"] = "blue"
            else:
                r["care_status"] = "HEALTHY"
                r["care_label"] = "Đã chăm sóc"
                r["event_label"] = "Đủ ĐK Visa Platinum" if r["next_best_offer_code"] == "VAB_VISA_PLATINUM" else "Ổn định"
                r["event_tone"] = "success" if r["next_best_offer_code"] == "VAB_VISA_PLATINUM" else "neutral"

            propensity = compute_propensity_score(r, offer_priors)
            enriched.append(enrich_customer_list_fields(r, propensity))

        return enriched
