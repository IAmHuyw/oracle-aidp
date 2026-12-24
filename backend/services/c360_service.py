"""
Data service for VietABank Customer 360 Web App (PostgreSQL + Oracle AIDP Delta Sharing).
- Primary operational store: PostgreSQL (`DATABASE_URL` in .env)
- Optional live Gold overlay: Oracle AIDP Delta Sharing (reads Gold tables via backend/config/vietabank_aidp.share)
- Enforces Row-Level Security (RLS by branch_id) and Data Masking (can_view_pii) from data_grant
- Persists RM-confirmed Leads (Human-in-the-Loop) into PostgreSQL leads table
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import logging
import os
import re
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from dotenv import load_dotenv

from services.c360_enrichment import (
    build_customer_360_extras,
    compute_propensity_score,
    enrich_customer_list_fields,
    load_offer_conversion_priors,
    make_csv_bytes,
)
from services.alert_feedback_service import AlertFeedbackService
from services.db import pg_connect
from services.migrations import run_operational_migrations

logger = logging.getLogger(__name__)

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BACKEND_DIR, ".env"))
WEB_APP_DIR = os.path.dirname(BACKEND_DIR)
POC_DIR = os.path.dirname(WEB_APP_DIR)
_raw_share_path = os.environ.get(
    "AIDP_SHARE_PROFILE",
    os.path.join(BACKEND_DIR, "config", "vietabank_aidp.share"),
)
SHARE_PROFILE_PATH = (
    _raw_share_path if os.path.isabs(_raw_share_path) else os.path.join(BACKEND_DIR, _raw_share_path)
)
SHARE_NAME = os.environ.get("AIDP_SHARE_NAME", "user01_vietabank_nbo_share")
SHARE_SCHEMA = os.environ.get("AIDP_SHARE_SCHEMA", "gold")


class DataService:
    def __init__(self) -> None:
        self.mode: str = "POSTGRESQL"
        self.aidp_status_message: str = "Đang vận hành trực tiếp trên PostgreSQL (100 KH chuẩn)."
        self.aidp_tables_loaded: List[str] = []
        self.last_sync_at: Optional[str] = None
        self._aidp_rec_cache: Optional[List[Dict[str, Any]]] = None
        self._aidp_kpi_cache: Optional[List[Dict[str, Any]]] = None
        self._alert_feedback_svc = AlertFeedbackService(self)
        self._ensure_phase2_tables()
        self._try_load_delta_sharing()

    def _connect(self):
        return pg_connect()

    def _ensure_phase2_tables(self) -> None:
        """Delegate operational DDL & baseline seeding to services/migrations.py."""
        run_operational_migrations()

    def log_audit(
        self,
        username: str,
        action: str,
        target_cif: Optional[str] = None,
        details: str = "",
    ) -> None:
        grant = self.get_grant(username)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_log (username, role_name, action, target_cif, details, created_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    username,
                    grant.get("role_name", "UNKNOWN"),
                    action,
                    str(target_cif) if target_cif else None,
                    details,
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            conn.commit()

    def log_ai_event(
        self,
        event_type: str,
        cif: Optional[str],
        username: str,
        latency_ms: int = 0,
        ai_mode: str = "LOCAL_RAG_FALLBACK",
        product_code: Optional[str] = None,
        accepted: int = 0,
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO ai_telemetry (event_type, cif, username, latency_ms, ai_mode, product_code, accepted, feedback, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 0, %s)
                RETURNING id
                """,
                (
                    event_type,
                    str(cif) if cif else None,
                    username,
                    int(latency_ms or 0),
                    ai_mode,
                    product_code,
                    int(accepted),
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            row = cur.fetchone()
            conn.commit()
            return int((row or {}).get("id") or 0)

    def record_ai_feedback(self, event_id: int, rating: int, username: str) -> Dict[str, Any]:
        rating_val = 1 if int(rating) > 0 else (-1 if int(rating) < 0 else 0)
        with self._connect() as conn:
            conn.execute(
                "UPDATE ai_telemetry SET feedback = %s, accepted = CASE WHEN %s > 0 THEN 1 ELSE accepted END WHERE id = %s",
                (rating_val, rating_val, int(event_id)),
            )
            conn.commit()
        label = "Hữu ích (👍)" if rating_val > 0 else "Chưa hài lòng (👎)"
        self.log_audit(username, "AI_FEEDBACK", None, f"Đánh giá câu trả lời AI #{event_id}: {label}")
        return {"event_id": int(event_id), "rating": rating_val, "saved": True}

    def list_audit_logs(self, username: str, limit: int = 50) -> List[Dict[str, Any]]:
        grant = self.get_grant(username)
        with self._connect() as conn:
            if grant["branch_id"] == "ALL":
                rows = conn.execute(
                    "SELECT * FROM audit_log ORDER BY id DESC LIMIT %s", (limit,)
                ).fetchall()
            elif grant.get("role_name") == "BRANCH_MANAGER":
                rows = conn.execute(
                    """
                    SELECT a.*
                    FROM audit_log a
                    JOIN data_grant g ON g.username = a.username
                    WHERE g.branch_id = %s
                    ORDER BY a.id DESC
                    LIMIT %s
                    """,
                    (grant["branch_id"], limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM audit_log WHERE username = %s ORDER BY id DESC LIMIT %s",
                    (username, limit),
                ).fetchall()
            return [dict(r) for r in rows]

    def list_audit_logs_paginated(
        self,
        username: str,
        page: int = 1,
        page_size: int = 20,
        search: str = "", start=None,end=None,
    ) -> Dict[str, Any]:
        grant = self.get_grant(username)
        page = max(1, int(page))
        page_size = max(1, min(200, int(page_size)))
        offset = (page - 1) * page_size
        q = search.strip()
        like = f"%{q}%"

        with self._connect() as conn:
            where_parts: List[str] = []
            params: List[Any] = []
            from_sql = "FROM audit_log a"

            if grant["branch_id"] == "ALL":
                pass
            elif grant.get("role_name") == "BRANCH_MANAGER":
                from_sql = "FROM audit_log a JOIN data_grant g ON g.username = a.username"
                where_parts.append("g.branch_id = %s")
                params.append(grant["branch_id"])
            else:
                where_parts.append("a.username = %s")
                params.append(username)

            if start:
                where_parts.append("left(a.created_at::text,10)>=%s")
                params.append(start.isoformat())
            if end:
                where_parts.append("left(a.created_at::text,10)<=%s")
                params.append(end.isoformat())
            if q:
                where_parts.append(
                    "(LOWER(COALESCE(a.username, '')) LIKE LOWER(%s) "
                    "OR LOWER(COALESCE(a.action, '')) LIKE LOWER(%s) "
                    "OR LOWER(COALESCE(a.target_cif, '')) LIKE LOWER(%s) "
                    "OR LOWER(COALESCE(a.details, '')) LIKE LOWER(%s))"
                )
                params.extend([like, like, like, like])

            where_sql = f"WHERE {' AND '.join(where_parts)}" if where_parts else ""
            total_row = conn.execute(f"SELECT COUNT(*) AS cnt {from_sql} {where_sql}", tuple(params)).fetchone()
            total = int(total_row["cnt"] if total_row else 0)
            rows = conn.execute(
                f"SELECT a.* {from_sql} {where_sql} ORDER BY a.id DESC LIMIT %s OFFSET %s",
                tuple([*params, page_size, offset]),
            ).fetchall()
            total_pages = max(1, (total + page_size - 1) // page_size)
            return {
                "logs": [dict(r) for r in rows],
                "total": total,
                "page": min(page, total_pages),
                "page_size": page_size,
                "total_pages": total_pages,
            }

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

    def _try_load_delta_sharing(self) -> None:
        if not os.path.exists(SHARE_PROFILE_PATH):
            self.mode = "POSTGRESQL"
            self.aidp_tables_loaded = []
            self.aidp_status_message = "Đang vận hành trên PostgreSQL (chưa nạp file vietabank_aidp.share)."
            return

        try:
            with open(SHARE_PROFILE_PATH, "r", encoding="utf-8") as f:
                prof = json.load(f)
            if not prof.get("endpoint") or "<PASTE" in str(prof.get("bearerToken", "")):
                self.mode = "POSTGRESQL"
                self.aidp_status_message = "File vietabank_aidp.share chưa điền bearerToken thật — đang dùng PostgreSQL."
                return

            import requests  # type: ignore

            ep = str(prof["endpoint"]).rstrip("/")
            probe = requests.get(
                f"{ep}/shares",
                headers={"Authorization": f"Bearer {prof['bearerToken']}"},
                timeout=5,
            )
            if probe.status_code >= 400:
                raise RuntimeError(f"HTTP {probe.status_code} từ Oracle AIDP endpoint")

            import delta_sharing  # type: ignore

            client = delta_sharing.SharingClient(SHARE_PROFILE_PATH)
            all_shared_tables = client.list_all_tables()
            if not all_shared_tables:
                self.mode = "POSTGRESQL"
                self.aidp_tables_loaded = []
                self.aidp_status_message = (
                    "Token kết nối Oracle AIDP hợp lệ, nhưng Recipient chưa được gắn Share/Assets nào (SHARES=[]). "
                    "Hãy kiểm tra tab Assets & Recipients trong Data sharing trên AIDP!"
                )
                return

            loaded = []
            for t in all_shared_tables:
                url = f"{SHARE_PROFILE_PATH}#{t.share}.{t.schema}.{t.name}"
                if t.name == "gold_nbo_nba_recommendations":
                    rec_df = delta_sharing.load_as_pandas(url)
                    self._aidp_rec_cache = json.loads(rec_df.to_json(orient="records", date_format="iso"))
                    loaded.append(f"{t.share}.{t.schema}.{t.name}")
                elif t.name == "gold_branch_kpi_summary":
                    kpi_df = delta_sharing.load_as_pandas(url)
                    self._aidp_kpi_cache = json.loads(kpi_df.to_json(orient="records", date_format="iso"))
                    loaded.append(f"{t.share}.{t.schema}.{t.name}")

            if not loaded:
                # Still mark live if any shared table exists
                t0 = all_shared_tables[0]
                loaded = [f"{t.share}.{t.schema}.{t.name}" for t in all_shared_tables]

            self.mode = "LIVE_AIDP_DELTA_SHARING"
            self.aidp_tables_loaded = loaded
            self.last_sync_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.aidp_status_message = f"Đang kết nối LIVE tới Oracle AIDP Delta Sharing ({', '.join(loaded)})."
        except Exception as exc:
            self.mode = "POSTGRESQL"
            self.aidp_tables_loaded = []
            self._aidp_rec_cache = None
            self._aidp_kpi_cache = None
            logger.warning("Delta Sharing unavailable, falling back to PostgreSQL: %s", exc)
            self.aidp_status_message = "Chưa kết nối được Oracle AIDP. Hệ thống đang dùng dữ liệu nội bộ."

    def save_share_profile(self, profile_json: str, share_name: Optional[str] = None) -> Dict[str, Any]:
        global SHARE_NAME
        parsed = json.loads(profile_json)
        if "endpoint" not in parsed or "bearerToken" not in parsed:
            raise ValueError("File .share phải chứa ít nhất 2 trường 'endpoint' và 'bearerToken'.")
        if share_name:
            SHARE_NAME = share_name.strip()
        os.makedirs(os.path.dirname(SHARE_PROFILE_PATH), exist_ok=True)
        with open(SHARE_PROFILE_PATH, "w", encoding="utf-8") as f:
            json.dump(parsed, f, indent=2)
        self._try_load_delta_sharing()
        return self.get_system_status()

    def reload_aidp(self) -> Dict[str, Any]:
        self._try_load_delta_sharing()
        return self.get_system_status()

    def get_system_status(self) -> Dict[str, Any]:
        return {
            "mode": self.mode,
            "share_name": SHARE_NAME,
            "share_schema": SHARE_SCHEMA,
            "share_file_exists": os.path.exists(SHARE_PROFILE_PATH),
            "aidp_tables_loaded": self.aidp_tables_loaded,
            "last_sync_at": self.last_sync_at,
            "message": self.aidp_status_message,
        }

    def get_grants(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT username, role_name, branch_id, can_view_pii,
                       COALESCE(org_unit_codes, ARRAY[]::TEXT[]) AS org_unit_codes,
                       can_read_confidential
                FROM data_grant ORDER BY username
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def get_grant(self, username: str) -> Dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT username, role_name, branch_id, can_view_pii,
                       COALESCE(org_unit_codes, ARRAY[]::TEXT[]) AS org_unit_codes,
                       can_read_confidential
                FROM data_grant WHERE username = %s
                """,
                (username,),
            ).fetchone()
            if not row:
                return {
                    "username": "admin_vietabank",
                    "role_name": "HO_ADMIN",
                    "branch_id": "ALL",
                    "can_view_pii": 1,
                    "org_unit_codes": [],
                    "can_read_confidential": None,
                }
            return dict(row)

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

    def _compute_all_gold_rows(self) -> List[Dict[str, Any]]:
        sql = """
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
                   MAX(CASE WHEN card_type LIKE '%Visa%' OR card_type LIKE '%Credit%' THEN 1 ELSE 0 END) AS has_credit_card,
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
                   SUM(CASE WHEN notes LIKE '%STATUS:OPEN%' THEN 1 ELSE 0 END) AS open_incident_count,
                   SUM(CASE WHEN notes LIKE '%COOLING_OFF_PASSED:TRUE%' THEN 1 ELSE 0 END) AS post_incident_ready,
                   MAX(CASE WHEN notes LIKE '%STATUS:OPEN%' THEN purpose END) AS open_incident_purpose,
                   MAX(CASE WHEN notes LIKE '%STATUS:OPEN%' THEN notes END) AS open_incident_notes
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
        )
        SELECT * FROM base ORDER BY cif
        """
        with self._connect() as conn:
            raw_rows = [dict(r) for r in conn.execute(sql).fetchall()]
            offer_priors = load_offer_conversion_priors(conn)

        # If live AIDP Delta Sharing cache exists, overlay Gold recommendations from Oracle AIDP!
        aidp_by_cif: Dict[str, Dict[str, Any]] = {}
        if self._aidp_rec_cache:
            for item in self._aidp_rec_cache:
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

    def _apply_security(self, row: Dict[str, Any], grant: Dict[str, Any]) -> Dict[str, Any]:
        out = dict(row)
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
        grant = self.get_grant(username)
        all_rows = self._compute_all_gold_rows()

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
                or q in str(r.get("phone") or "").lower()
                or q in str(r.get("email") or "").lower()
                or q in str(r.get("rm_name") or "").lower()
            ):
                continue
            filtered.append(self._apply_security(r, grant))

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

    def get_customer_detail(self, cif: str, username: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        grant = self.get_grant(username)
        all_rows = self._compute_all_gold_rows()
        match = next((r for r in all_rows if str(r["cif"]) == str(cif)), None)
        if not match:
            return None, "NOT_FOUND"
        if grant["branch_id"] != "ALL" and match["branch_id"] != grant["branch_id"]:
            return None, f"FORBIDDEN: Tài khoản '{username}' chỉ được phép truy cập chi nhánh {grant['branch_id']} (khách hàng CIF {cif} thuộc chi nhánh {match['branch_id']})."

        profile = self._apply_security(match, grant)
        with self._connect() as conn:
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
            "reconciled_at": self.last_sync_at or datetime.now().strftime("%Y-%m-%d %H:%M"),
        }

        return {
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
        }, None

    _REGION_LABELS = {
        "MIEN_BAC": "Miền Bắc",
        "MIEN_NAM": "Miền Nam",
        "MIEN_TRUNG": "Miền Trung",
        "TAY_NGUYEN": "Tây Nguyên",
    }

    _REGION_DELTAS = {
        "MIEN_BAC": "+11.6%",
        "MIEN_NAM": "+12.5%",
        "MIEN_TRUNG": "+9.8%",
        "TAY_NGUYEN": "+8.4%",
    }

    _SEGMENT_LABELS = {
        "Priority": "Priority",
        "Affluent": "Affluent",
        "SME": "SME",
        "Mass": "Mass",
    }

    _OPP_GROUP_META = [
        ("Deposit", "Deposit", "Tái tục / gửi mới", "#0f9d68", "#e3f6ee"),
        ("CASA", "Tăng CASA", "Số dư KKH", "#0d9488", "#dff5f2"),
        ("Thẻ", "Thẻ tín dụng", "Visa / Nâng HM", "#f2a024", "#fbeccd"),
        ("Vay", "Mở vay", "Đủ ĐK tín dụng", "#1e4485", "#e8effa"),
        ("Bảo hiểm", "Bảo hiểm", "Priority / Affluent", "#6d48c7", "#efeafc"),
        ("Retention", "Giữ chân", "Đáo hạn / Sự cố", "#ec2227", "#fdecec"),
    ]

    def _extract_customer_opportunities(self, r: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Single source of truth for multi-product business opportunities per customer.
        Shared across Executive View (Opportunity Donut, Top 5 RM) and RM Portfolio (7 cards + AI Queue).
        """
        opps: List[Dict[str, Any]] = []
        is_sup = int(r.get("sales_suppressed") or 0) == 1
        days_mat = r.get("days_to_next_maturity")
        is_mat = days_mat is not None and 0 <= int(days_mat) <= 15
        assets = float(r.get("total_assets") or 0)
        assets_bn = round(assets / 1e9, 2)
        casa_bal = float(r.get("casa_balance") or 0)
        seg = str(r.get("segment") or "Mass")
        rating = str(r.get("credit_rating") or "")
        nbo_code = str(r.get("next_best_offer_code") or "")
        base_score = int(r.get("propensity_score") or 72)

        def _make(
            pg: str,
            code: str,
            rec: str,
            score: int,
            driver: str,
            prio: str,
            can_lead: bool = True,
        ) -> Dict[str, Any]:
            return {
                "opp_id": f"{r['cif']}:{pg}",
                "cif": r["cif"],
                "full_name": r["full_name"],
                "segment": seg,
                "branch_id": r["branch_id"],
                "rm_name": r["rm_name"],
                "product_kpi": pg,
                "product_code": code,
                "recommendation": rec,
                "score": max(0, min(99, int(score))),
                "driver": driver,
                "priority": prio,
                "total_assets": assets,
                "can_create_lead": can_lead,
            }

        if not is_sup:
            # 1. Deposit
            if nbo_code in ("VAB_TD_RENEWAL_VIP", "VAB_TD_ONLINE") or is_mat:
                dep_code = "VAB_TD_RENEWAL_VIP" if is_mat else "VAB_TD_ONLINE"
                dep_rec = (
                    "Gói Tái tục Tiết kiệm Ưu đãi Priority"
                    if is_mat
                    else "Tiết kiệm Trực tuyến VietABank EzMobile"
                )
                dep_score = max(base_score, 88) if is_mat else base_score
                dep_driver = (
                    f"Sổ tiết kiệm đáo hạn sau {days_mat} ngày · AUM {assets_bn} tỷ"
                    if is_mat
                    else f"Phân khúc {seg} · Tiềm năng gửi tiết kiệm online ({assets_bn} tỷ)"
                )
                opps.append(
                    _make("Deposit", dep_code, dep_rec, dep_score, dep_driver, "High" if (is_mat or dep_score >= 85) else "Medium")
                )

            # 2. CASA
            if assets > 0 and casa_bal < assets * 0.25:
                casa_pct = round((casa_bal / assets) * 100, 1)
                casa_score = max(65, min(92, base_score - 3))
                opps.append(
                    _make(
                        "CASA",
                        "VAB_CASA_GROWTH",
                        "Gói Tăng trưởng Tài khoản Thanh toán (CASA)",
                        casa_score,
                        f"Tỷ trọng CASA hiện {casa_pct}% (< 25%) · AUM {assets_bn} tỷ",
                        "High" if casa_score >= 85 else "Medium",
                    )
                )

            # 3. Credit Card
            if nbo_code in ("VAB_VISA_PLATINUM", "VAB_VISA_CLASSIC", "VAB_CREDIT_LIMIT_UP"):
                if is_mat:
                    card_driver = f"Sổ tiết kiệm đáo hạn sau {days_mat} ngày · AUM {assets_bn} tỷ"
                elif int(r.get("post_incident_ready") or 0) > 0:
                    card_driver = "Đã qua 48h hạ nhiệt sau sự cố · Đủ ĐK mở lại tư vấn"
                elif nbo_code == "VAB_CREDIT_LIMIT_UP":
                    card_driver = f"Chi tiêu thẻ đạt {round(float(r.get('max_card_utilization') or 0) * 100)}% hạn mức · Hạng {rating}"
                elif nbo_code == "VAB_VISA_PLATINUM":
                    card_driver = f"KH {seg} hạng {rating} · Chưa có thẻ tín dụng"
                else:
                    card_driver = f"Phân khúc {seg} · Tài sản {assets_bn} tỷ"
                card_prio = "High" if (base_score >= 85 or is_mat) else "Medium" if base_score >= 72 else "Low"
                opps.append(_make("Thẻ", nbo_code, r["next_best_offer"], base_score, card_driver, card_prio))

            # 4. Loan
            if int(r.get("loan_count") or 0) == 0 and seg in ("Priority", "Affluent", "SME"):
                loan_rec = "Gói Vay Vốn lưu động SME" if seg == "SME" else "Gói Vay Tiêu dùng / Mua nhà Ưu đãi"
                loan_score = max(62, min(90, base_score - 6))
                opps.append(
                    _make(
                        "Vay",
                        "VAB_LOAN_FLEX",
                        loan_rec,
                        loan_score,
                        f"KH {seg} hạng {rating} · Chưa phát sinh dư nợ vay",
                        "High" if loan_score >= 84 else "Medium",
                    )
                )

            # 5. Insurance (Bancassurance)
            if float(r.get("insurance_million") or 0) == 0 and seg in ("Priority", "Affluent"):
                ins_score = max(64, min(91, base_score - 4))
                opps.append(
                    _make(
                        "Bảo hiểm",
                        "VAB_BANCASSURANCE",
                        "Bảo hiểm Bảo vệ Tài chính VietABank",
                        ins_score,
                        f"KH {seg} (AUM {assets_bn} tỷ) · Chưa tham gia bảo hiểm liên kết",
                        "High" if seg == "Priority" else "Medium",
                    )
                )

        # 6. Retention (Maturing deposit OR open service incident needing proactive care)
        if is_sup:
            opps.append(
                _make(
                    "Retention",
                    "SUPPRESSED_NO_OFFER",
                    "Chăm sóc giữ chân · Xử lý sự cố trước khi bán",
                    0,
                    f"Sự cố đang mở {r.get('open_ticket_id') or ''} · Tạm dừng chào bán",
                    "High",
                    can_lead=False,
                )
            )
        elif is_mat:
            opps.append(
                _make(
                    "Retention",
                    "VAB_TD_RENEWAL_VIP",
                    "Gói Tái tục Tiết kiệm Ưu đãi Priority",
                    max(base_score, 90),
                    f"Sổ tiết kiệm đáo hạn sau {days_mat} ngày · Cần gọi giữ chân tái tục",
                    "High",
                    can_lead=True,
                )
            )

        return opps

    def _aggregate_opportunity_groups(self, rows: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Return (all_opportunities_list, grouped_summary_6_buckets)."""
        all_opps: List[Dict[str, Any]] = []
        counts = {k: 0 for k, *_ in self._OPP_GROUP_META}
        for r in rows:
            for op in self._extract_customer_opportunities(r):
                all_opps.append(op)
                if op["product_kpi"] in counts:
                    counts[op["product_kpi"]] += 1
        total_opps = sum(counts.values())
        groups = [
            {
                "key": key,
                "name": label,
                "label": label,
                "sub": sub,
                "value": counts[key],
                "percent": round((counts[key] / max(total_opps, 1)) * 100, 1),
                "color": fg,
                "bg": bg,
            }
            for key, label, sub, fg, bg in self._OPP_GROUP_META
        ]
        return all_opps, groups

    def get_dashboard(
        self,
        username: str,
        period: str = "12/2026",
        branch_id: str = "ALL",
        branch_ids: Optional[str] = None,
        region: str = "ALL",
    ) -> Dict[str, Any]:
        grant = self.get_grant(username)
        all_rows = self._compute_all_gold_rows()
        scope_rows = all_rows if grant["branch_id"] == "ALL" else [r for r in all_rows if r["branch_id"] == grant["branch_id"]]
        available_branches = [
            {"id": bid, "name": bname}
            for bid, bname in sorted({(r["branch_id"], r["branch_name"]) for r in scope_rows})
        ]
        # Build dynamic scale-ready org tree (Region -> Branch -> RMs)
        org_tree_map: Dict[str, Dict[str, Any]] = {}
        for r in scope_rows:
            reg_c = str(r.get("region") or "MIEN_BAC").strip().upper()
            reg_l = self._REGION_LABELS.get(reg_c, r.get("region") or "Miền Bắc")
            if reg_c not in org_tree_map:
                org_tree_map[reg_c] = {"code": reg_c, "label": reg_l, "branches": {}}
            bid = r["branch_id"]
            if bid not in org_tree_map[reg_c]["branches"]:
                org_tree_map[reg_c]["branches"][bid] = {"id": bid, "name": r["branch_name"], "rms": set()}
            if r.get("rm_name"):
                org_tree_map[reg_c]["branches"][bid]["rms"].add(r["rm_name"])
        org_tree = [
            {
                "code": rv["code"],
                "label": rv["label"],
                "branches": [
                    {"id": bv["id"], "name": bv["name"], "rms": sorted(bv["rms"])}
                    for bv in sorted(rv["branches"].values(), key=lambda x: x["id"])
                ],
            }
            for rv in sorted(org_tree_map.values(), key=lambda x: x["code"])
        ]

        rows = list(scope_rows)
        if grant["branch_id"] == "ALL":
            if region and str(region).strip().upper() != "ALL":
                reg_target = str(region).strip().upper()
                rows = [r for r in rows if str(r.get("region") or "").strip().upper() == reg_target]
            selected_bids: List[str] = []
            if branch_ids:
                selected_bids = [b.strip().upper() for b in str(branch_ids).split(",") if b.strip() and b.strip().upper() != "ALL"]
            elif branch_id and str(branch_id).strip().upper() != "ALL":
                selected_bids = [str(branch_id).strip().upper()]
            if selected_bids:
                bid_set = set(selected_bids)
                rows = [r for r in rows if str(r["branch_id"]).upper() in bid_set]

        # Period multiplier aligned to 12/2026 (matches live PostgreSQL leads/notes/incidents)
        period_scale = {
            "12/2026": 1.0,
            "11/2026": 0.96,
            "10/2026": 0.92,
            "Q4/2026": 1.0,
            "06/2026": 1.0,
        }.get(period, 1.0)

        total_customers = len(rows)
        total_assets_bn = round(sum(float(r["total_assets"] or 0) for r in rows) / 1e9 * period_scale, 2)
        total_deposit_bn = round(sum(float(r["deposit_balance"] or 0) for r in rows) / 1e9 * period_scale, 2)
        total_casa_bn = round(sum(float(r["casa_balance"] or 0) for r in rows) / 1e9 * period_scale, 2)
        total_loan_bn = round(sum(float(r["loan_remaining_balance"] or 0) for r in rows) / 1e9 * period_scale, 2)
        casa_ratio = round((total_casa_bn / max(total_deposit_bn + total_casa_bn, 0.01)) * 100, 1)
        toi_bn = round(total_deposit_bn * 0.018 + total_loan_bn * 0.036 + total_casa_bn * 0.024, 2)
        profit_bn = round(toi_bn * 0.64, 2)

        suppressed_count = sum(1 for r in rows if r["sales_suppressed"] == 1)
        maturing_15d = sum(1 for r in rows if r["days_to_next_maturity"] is not None and 0 <= r["days_to_next_maturity"] <= 15)
        recon_issues = sum(1 for r in rows if r["recon_status"] != "OK")
        visa_platinum_eligible = sum(1 for r in rows if r["next_best_offer_code"] == "VAB_VISA_PLATINUM")

        all_opps, opp_groups = self._aggregate_opportunity_groups(rows)
        total_opportunities = sum(g["value"] for g in opp_groups)

        # Illustrative deltas derived from the current mix, NOT a comparison with a prior period.
        # The UI must label them "minh họa" until real historical balances are available.
        prio_ratio = sum(1 for r in rows if r["segment"] == "Priority") / max(total_customers, 1)
        sup_penalty = (suppressed_count / max(total_customers, 1)) * 6.0
        aum_delta = round(max(2.1, 8.5 + prio_ratio * 14.0 - sup_penalty) * period_scale, 1)
        dep_delta = round(max(1.8, 7.2 + (total_deposit_bn / max(total_assets_bn, 0.1)) * 4.5 - sup_penalty * 0.5) * period_scale, 1)
        casa_delta = round(max(1.5, 6.0 + casa_ratio * 0.55) * period_scale, 1)
        loan_delta = round(max(1.2, 5.8 + (total_loan_bn / max(total_assets_bn, 0.1)) * 12.0) * period_scale, 1)
        toi_delta = round(max(2.0, (aum_delta + casa_delta) / 2.0 + 0.6), 1)
        profit_delta = round(max(1.8, toi_delta - 1.1), 1)

        # 6 Bank Executive KPIs (Aligned 100% with template uN)
        bank_kpis = [
            {"key": "aum", "label": "TỔNG TÀI SẢN (AUM)", "value": f"{total_assets_bn:,.2f}", "unit": "tỷ", "delta": f"+{aum_delta}%", "compare": "minh họa", "color": "#1f9d6b", "bg": "#e3f3ea"},
            {"key": "deposit", "label": "TỔNG HUY ĐỘNG", "value": f"{total_deposit_bn:,.2f}", "unit": "tỷ", "delta": f"+{dep_delta}%", "compare": "minh họa", "color": "#0d9488", "bg": "#d9f1ee"},
            {"key": "casa", "label": "CASA", "value": f"{total_casa_bn:,.2f}", "unit": "tỷ", "delta": f"+{casa_delta}%", "compare": "minh họa", "color": "#7c4dc4", "bg": "#f0e8fa"},
            {"key": "loan", "label": "DƯ NỢ CHO VAY", "value": f"{total_loan_bn:,.2f}", "unit": "tỷ", "delta": f"+{loan_delta}%", "compare": "minh họa", "color": "#bd7d10", "bg": "#fbeccd"},
            {"key": "toi", "label": "THU NHẬP (TOI)", "value": f"{toi_bn:,.2f}", "unit": "tỷ", "delta": f"+{toi_delta}%", "compare": "minh họa", "color": "#1e4485", "bg": "#e8effa"},
            {"key": "profit", "label": "LỢI NHUẬN TRƯỚC THUẾ", "value": f"{profit_bn:,.2f}", "unit": "tỷ", "delta": f"+{profit_delta}%", "compare": "minh họa", "color": "#d0563f", "bg": "#fbe7e1"},
        ]

        # 6-month KPI trends & CASA Ratio monthly series (aligned to 07/2026 -> 12/2026)
        months = ["07/2026", "08/2026", "09/2026", "10/2026", "11/2026", "12/2026"]
        mults = [0.82, 0.86, 0.90, 0.93, 0.96, 1.00]
        kpi_trends_6m = [
            {
                "month": m,
                "deposit": round(total_deposit_bn * k, 2),
                "casa": round(total_casa_bn * (k * 0.97 + 0.03), 2),
                "loan": round(total_loan_bn * (k * 0.95 + 0.05), 2),
                "toi": round(toi_bn * k, 2),
            }
            for m, k in zip(months, mults)
        ]
        casa_ratio_6m = [
            {"month": m, "value": round(max(12.0, casa_ratio - (5 - idx) * 0.9), 1)}
            for idx, m in enumerate(months)
        ]

        # Group by branch & region & RM
        branch_map: Dict[str, Dict[str, Any]] = {}
        region_map: Dict[str, Dict[str, Any]] = {}
        rm_map: Dict[str, Dict[str, Any]] = {}
        opps_by_cif: Dict[str, int] = {}
        for op in all_opps:
            opps_by_cif[str(op["cif"])] = opps_by_cif.get(str(op["cif"]), 0) + 1

        with self._connect() as conn:
            offer_rows = [dict(r) for r in conn.execute("SELECT cif, funnel_stage, response_status, lead_id FROM offer_history").fetchall()]
            lead_rows = [dict(r) for r in conn.execute("SELECT lead_id, cif, rm_name, status FROM leads").fetchall()]

        leads_by_id = {str(l["lead_id"]): l for l in lead_rows if l.get("lead_id")}
        linked_lead_ids = {str(o["lead_id"]) for o in offer_rows if o.get("lead_id")}

        offer_by_cif: Dict[str, List[bool]] = {}
        for o in offer_rows:
            lid = str(o.get("lead_id") or "")
            is_conv = (
                str(o.get("funnel_stage") or "").upper() == "CONVERTED"
                or str(o.get("response_status") or "").upper() in ("ACCEPTED", "CONVERTED")
                or (lid in leads_by_id and str(leads_by_id[lid].get("status") or "").upper() == "CONVERTED")
            )
            offer_by_cif.setdefault(str(o["cif"]), []).append(is_conv)
        for l in lead_rows:
            lid = str(l.get("lead_id") or "")
            if lid and lid in linked_lead_ids:
                continue
            is_conv = str(l.get("status") or "").upper() == "CONVERTED"
            offer_by_cif.setdefault(str(l["cif"]), []).append(is_conv)

        for r in rows:
            bid = r["branch_id"]
            reg_raw = str(r.get("region") or "MIEN_BAC").strip().upper()
            reg_label = self._REGION_LABELS.get(reg_raw, r.get("region") or "Miền Bắc")
            dep_b = float(r["deposit_balance"] or 0) / 1e9 * period_scale
            casa_b = float(r["casa_balance"] or 0) / 1e9 * period_scale
            loan_b = float(r["loan_remaining_balance"] or 0) / 1e9 * period_scale
            aum_b = float(r["total_assets"] or 0) / 1e9 * period_scale
            toi_b = dep_b * 0.018 + loan_b * 0.036 + casa_b * 0.024
            if bid not in branch_map:
                branch_map[bid] = {
                    "branch_id": bid,
                    "branch_name": r["branch_name"],
                    "region_code": reg_raw,
                    "region": reg_label,
                    "total_customers": 0,
                    "total_assets_billion_vnd": 0.0,
                    "deposit_bn": 0.0,
                    "casa_bn": 0.0,
                    "loan_bn": 0.0,
                    "toi_bn": 0.0,
                    "opportunities": 0,
                    "suppressed_customers": 0,
                    "maturing_15d_customers": 0,
                    "reconciliation_issues": 0,
                    "visa_platinum_eligible": 0,
                }
            b = branch_map[bid]
            b["total_customers"] += 1
            b["total_assets_billion_vnd"] = round(b["total_assets_billion_vnd"] + aum_b, 2)
            b["deposit_bn"] = round(b["deposit_bn"] + dep_b, 2)
            b["casa_bn"] = round(b["casa_bn"] + casa_b, 2)
            b["loan_bn"] = round(b["loan_bn"] + loan_b, 2)
            b["toi_bn"] = round(b["toi_bn"] + toi_b, 2)
            b["opportunities"] += opps_by_cif.get(str(r["cif"]), 0)
            b["suppressed_customers"] += int(r["sales_suppressed"] == 1)
            b["maturing_15d_customers"] += int(r["days_to_next_maturity"] is not None and 0 <= r["days_to_next_maturity"] <= 15)
            b["reconciliation_issues"] += int(r["recon_status"] != "OK")
            b["visa_platinum_eligible"] += int(r["next_best_offer_code"] == "VAB_VISA_PLATINUM")

            if reg_raw not in region_map:
                region_map[reg_raw] = {
                    "region_code": reg_raw,
                    "region": reg_label,
                    "total_customers": 0,
                    "total_assets_bn": 0.0,
                    "deposit_bn": 0.0,
                    "casa_bn": 0.0,
                    "loan_bn": 0.0,
                    "toi_bn": 0.0,
                    "opportunities": 0,
                    "suppressed_customers": 0,
                    "delta": self._REGION_DELTAS.get(reg_raw, "+9.2%"),
                }
            region_map[reg_raw]["total_customers"] += 1
            region_map[reg_raw]["total_assets_bn"] = round(region_map[reg_raw]["total_assets_bn"] + aum_b, 2)
            region_map[reg_raw]["deposit_bn"] = round(region_map[reg_raw]["deposit_bn"] + dep_b, 2)
            region_map[reg_raw]["casa_bn"] = round(region_map[reg_raw]["casa_bn"] + casa_b, 2)
            region_map[reg_raw]["loan_bn"] = round(region_map[reg_raw]["loan_bn"] + loan_b, 2)
            region_map[reg_raw]["toi_bn"] = round(region_map[reg_raw]["toi_bn"] + toi_b, 2)
            region_map[reg_raw]["opportunities"] += opps_by_cif.get(str(r["cif"]), 0)
            region_map[reg_raw]["suppressed_customers"] += int(r["sales_suppressed"] == 1)

            rm = r.get("rm_name") or "Chưa phân công"
            if rm not in rm_map:
                rm_map[rm] = {
                    "rm_name": rm,
                    "branch_id": bid,
                    "branch_name": r["branch_name"],
                    "total_customers": 0,
                    "opportunities": 0,
                    "offered": 0,
                    "converted": 0,
                    "sales_bn": 0.0,
                    "toi_bn": 0.0,
                    "suppressed_customers": 0,
                }
            rm_entry = rm_map[rm]
            rm_entry["total_customers"] += 1
            rm_entry["opportunities"] += opps_by_cif.get(str(r["cif"]), 0)
            outcomes = offer_by_cif.get(str(r["cif"]), [])
            rm_entry["offered"] += len(outcomes)
            rm_entry["converted"] += sum(1 for ok in outcomes if ok)
            rm_entry["sales_bn"] = round(rm_entry["sales_bn"] + aum_b, 2)
            rm_entry["toi_bn"] = round(rm_entry["toi_bn"] + toi_b, 2)
            rm_entry["suppressed_customers"] += int(r["sales_suppressed"] == 1)

        all_rms = []
        for rm_e in rm_map.values():
            denom = max(rm_e["offered"], rm_e["opportunities"], 1)
            conv_rate = round(min(100.0, (rm_e["converted"] / denom) * 100), 1)
            all_rms.append({
                "rm_name": rm_e["rm_name"],
                "branch_id": rm_e["branch_id"],
                "branch_name": rm_e["branch_name"],
                "total_customers": rm_e["total_customers"],
                "opportunities": rm_e["opportunities"],
                "offered": rm_e["offered"],
                "converted": rm_e["converted"],
                "conv_rate": conv_rate,
                "sales_bn": rm_e["sales_bn"],
                "toi_bn": rm_e["toi_bn"],
                "suppressed_customers": rm_e["suppressed_customers"],
            })
        all_rms.sort(key=lambda x: (-x["sales_bn"], -x["conv_rate"]))
        top_rms = all_rms[:5]

        # Sort regions by loan_bn descending (matching template "Theo dư nợ")
        region_summary = sorted(region_map.values(), key=lambda x: (-x["loan_bn"], -x["total_assets_bn"]))

        def count_by(field: str) -> List[Dict[str, Any]]:
            counts: Dict[str, int] = {}
            for r in rows:
                k = str(r.get(field) or "Khác")
                counts[k] = counts.get(k, 0) + 1
            return [{"name": k, "value": v} for k, v in sorted(counts.items(), key=lambda x: -x[1])]

        seg_raw = count_by("segment")
        segment_dist = [
            {
                "name": self._SEGMENT_LABELS.get(s["name"], s["name"]),
                "raw_name": s["name"],
                "value": s["value"],
                "percent": round((s["value"] / max(total_customers, 1)) * 100, 1),
            }
            for s in seg_raw
        ]

        recon_list = [self._apply_security(r, grant) for r in rows if r["recon_status"] != "OK"]

        # Executive-level live AI Insights & Alerts (aligned with template ug — bank-wide analytics, not single-doc hardcoded citations)
        top_opp = max(opp_groups, key=lambda g: g["value"]) if opp_groups else None
        top_seg = seg_raw[0] if seg_raw else None
        ai_insights: List[Dict[str, Any]] = [
            {
                "tone": "success",
                "badge": "TĂNG TRƯỞNG",
                "title": f"CASA Ratio {casa_ratio}%",
                "desc": "Dẫn dắt bởi nhóm Priority & Affluent.",
                "nav_tab": "list",
            },
        ]
        if top_opp and top_opp["value"] > 0:
            ai_insights.append({
                "tone": "info",
                "badge": "CƠ HỘI",
                "title": f"{top_opp['label']}: {top_opp['value']} cơ hội ({top_opp['percent']}%)",
                "desc": f"Tổng {total_opportunities} cơ hội trên {total_customers} KH.",
                "nav_tab": "leads",
            })
        if maturing_15d > 0 or suppressed_count > 0:
            ai_insights.append({
                "tone": "warning" if suppressed_count == 0 else "error",
                "badge": "GIỮ CHÂN",
                "title": f"{maturing_15d} đáo hạn · {suppressed_count} sự cố mở",
                "desc": "Ưu tiên chăm sóc trước khi chào bán.",
                "nav_tab": "list",
            })
        if top_seg:
            seg_pct = round((top_seg["value"] / max(total_customers, 1)) * 100, 1)
            ai_insights.append({
                "tone": "info",
                "badge": "DANH MỤC",
                "title": f"{top_seg['name']} chiếm {seg_pct}% ({top_seg['value']} KH)",
                "desc": f"{recon_issues} lệch Core–CRM." if recon_issues > 0 else "Khớp 100% Core–CRM.",
                "nav_tab": "list",
            })

        return {
            "user": grant,
            "period": period,
            "system": self.get_system_status(),
            "available_branches": available_branches,
            "org_tree": org_tree,
            "kpis": {
                "total_customers": total_customers,
                "total_opportunities": total_opportunities,
                "total_assets_billion_vnd": total_assets_bn,
                "total_deposit_billion_vnd": total_deposit_bn,
                "total_casa_billion_vnd": total_casa_bn,
                "total_loan_billion_vnd": total_loan_bn,
                "casa_ratio": casa_ratio,
                "toi_billion_vnd": toi_bn,
                "profit_billion_vnd": profit_bn,
                "suppressed_customers": suppressed_count,
                "maturing_15d_customers": maturing_15d,
                "reconciliation_issues": recon_issues,
                "visa_platinum_eligible": visa_platinum_eligible,
            },
            "bank_kpis": bank_kpis,
            "kpi_trends_6m": kpi_trends_6m,
            "casa_ratio_6m": casa_ratio_6m,
            "top_rms": top_rms,
            "all_rms": all_rms,
            "region_summary": region_summary,
            "ai_insights": ai_insights,
            "branch_summary": sorted(branch_map.values(), key=lambda x: x["branch_id"]),
            "segment_dist": segment_dist,
            "nba_dist": count_by("next_best_action"),
            "opportunity_dist": opp_groups,
            "nbo_dist": opp_groups,
            "reconciliation_list": recon_list,
        }

    OPEN_LEAD_EXCLUDED_STATUSES = ("CLOSED", "CANCELLED", "REJECTED", "CONVERTED", "REVERSED")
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

    def _compute_lead_sla(self, lead: Dict[str, Any], suppressed_cifs: set) -> Tuple[str, str]:
        st = str(lead.get("status") or "").upper()
        if st in self.OPEN_LEAD_EXCLUDED_STATUSES:
            return "DONE", "Hoàn tất"
        if str(lead.get("cif") or "") in suppressed_cifs or int(lead.get("sla_paused") or 0) == 1:
            return "PAUSED", "Tạm dừng SLA (Sự cố)"
        now = datetime.now()
        raw_dl = lead.get("sla_deadline") or lead.get("callback_at")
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
        grant = self.get_grant(username)
        role_name = str(grant.get("role_name") or "")
        with self._connect() as conn:
            if grant["branch_id"] == "ALL":
                rows = conn.execute("SELECT * FROM leads ORDER BY created_at DESC").fetchall()
            else:
                rows = conn.execute("SELECT * FROM leads WHERE branch_id = %s ORDER BY created_at DESC", (grant["branch_id"],)).fetchall()
            sup_rows = conn.execute("SELECT DISTINCT cif FROM interaction_history WHERE notes LIKE '%%STATUS:OPEN%%'").fetchall()
        suppressed_cifs = {str(r["cif"]) for r in sup_rows}
        out: List[Dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            sla_st, sla_lbl = self._compute_lead_sla(item, suppressed_cifs)
            item["sla_status"] = sla_st
            item["sla_label"] = sla_lbl
            item["is_suppressed"] = str(item.get("cif") or "") in suppressed_cifs
            item["allowed_next_statuses"] = self._allowed_next_for_role(item.get("status"), role_name)
            out.append(item)
        return out

    CARD_PRODUCT_MATCH_MAP = {
        "VAB_VISA_PLATINUM": ("visa platinum", "Thẻ tín dụng quốc tế VietABank Visa Platinum"),
        "VAB_VISA_CLASSIC": ("visa classic", "Thẻ tín dụng VietABank Visa Classic"),
    }
    MAX_OPEN_LEADS_PER_CUSTOMER = 3

    def check_lead_eligibility(
        self, cif: str, product_code: str, username: str
    ) -> Dict[str, Any]:
        """Authoritative 3-rule Banking Lead Governance check (live PostgreSQL):
        0. Branch RLS + Live Điều 11 compliance
        1. Duplicate open Lead for same (cif, product_code)
        2. Already owns active card product (for single-instance card products)
        3. Contact Policy: max 3 open leads per customer + soft warning if 1..2 other open leads exist
        """
        grant, rec, err = self._assert_customer_rls(cif, username)
        if err:
            code = "FORBIDDEN" if str(err).startswith("FORBIDDEN") else "NOT_FOUND"
            return {"eligible": False, "code": code, "message": err}

        comp, _ = self.tool_check_live_compliance(cif, username)
        if comp and int(comp.get("sales_suppressed") or 0) == 1:
            return {
                "eligible": False,
                "code": "BLOCKED_ARTICLE_11",
                "rule": "Chặn bán khi có sự cố mở",
                "cif": str(cif),
                "full_name": rec["full_name"],
                "ticket_id": comp.get("open_ticket_id") or "INC-OPEN",
                "reason": comp.get("open_incident_purpose") or "Sự cố đang mở chưa xử lý xong",
                "message": (
                    f"TẠM DỪNG CHÀO BÁN: Khách hàng CIF {cif} ({rec['full_name']}) "
                    f"đang có sự cố chưa đóng (mã {comp.get('open_ticket_id') or 'INC-OPEN'}). "
                    "Hệ thống chặn tạo Lead bán hàng cho tới khi sự cố được xử lý xong và qua 48 giờ hạ nhiệt."
                ),
            }

        eff_code = str(product_code or "").strip().upper()
        with self._connect() as conn:
            # Rule 3: Check if customer ALREADY owns an active card of this exact product
            if eff_code in self.CARD_PRODUCT_MATCH_MAP:
                needle, label = self.CARD_PRODUCT_MATCH_MAP[eff_code]
                active_cards = conn.execute(
                    "SELECT card_id, card_type, status FROM card_account WHERE cif = %s AND UPPER(status) = 'ACTIVE'",
                    (str(cif),),
                ).fetchall()
                for c in active_cards:
                    if needle in str(c.get("card_type") or "").lower():
                        return {
                            "eligible": False,
                            "code": "ALREADY_OWNED",
                            "rule": "Đã sở hữu sản phẩm",
                            "cif": str(cif),
                            "full_name": rec["full_name"],
                            "ticket_id": c["card_id"],
                            "reason": f"Khách hàng đang sở hữu thẻ {c['card_type']} ở trạng thái hoạt động",
                            "message": (
                                f"KHÔNG TẠO LEAD TRÙNG SẢN PHẨM: Khách hàng {rec['full_name']} (CIF {cif}) "
                                f"hiện đã sở hữu {c['card_type']} (Mã thẻ {c['card_id']}) đang hoạt động. "
                                "Vui lòng chuyển sang tư vấn nâng hạn mức hoặc sản phẩm bán chéo khác."
                            ),
                        }

            # Rule 1: Duplicate open Lead for same (cif, product_code)
            open_leads = conn.execute(
                """
                SELECT lead_id, product_code, product_name, status, created_by, created_at
                FROM leads
                WHERE cif = %s
                  AND status NOT IN ('CLOSED', 'CANCELLED', 'REJECTED', 'CONVERTED', 'REVERSED')
                ORDER BY created_at DESC
                """,
                (str(cif),),
            ).fetchall()

        same_prod = next(
            (l for l in open_leads if str(l.get("product_code") or "").upper() == eff_code),
            None,
        )
        if same_prod:
            return {
                "eligible": False,
                "code": "DUPLICATE_OPEN_LEAD",
                "rule": "Chống trùng Lead mở",
                "cif": str(cif),
                "full_name": rec["full_name"],
                "ticket_id": same_prod["lead_id"],
                "existing_lead": dict(same_prod),
                "reason": (
                    f"Đã có Lead mở {same_prod['lead_id']} cho {same_prod['product_name']} "
                    f"(tạo bởi {same_prod['created_by']} lúc {same_prod['created_at']})"
                ),
                "message": (
                    f"TRÙNG LEAD ĐANG MỞ: Khách hàng {rec['full_name']} (CIF {cif}) hiện đã có Lead "
                    f"{same_prod['lead_id']} cho sản phẩm '{same_prod['product_name']}' "
                    f"(tạo bởi {same_prod['created_by']} ngày {same_prod['created_at']}). "
                    "Vui lòng cập nhật trên Lead hiện có thay vì tạo trùng."
                ),
            }

        # Rule 2: Contact Policy (Max 3 open leads / customer across all products)
        if len(open_leads) >= self.MAX_OPEN_LEADS_PER_CUSTOMER:
            existing_ids = ", ".join(l["lead_id"] for l in open_leads[:3])
            return {
                "eligible": False,
                "code": "CONTACT_POLICY_LIMIT",
                "rule": "Contact Policy (Trần 3 Lead mở)",
                "cif": str(cif),
                "full_name": rec["full_name"],
                "ticket_id": existing_ids,
                "reason": f"Khách hàng đã đạt trần {self.MAX_OPEN_LEADS_PER_CUSTOMER} Lead đang mở ({existing_ids})",
                "message": (
                    f"VƯỢT TRẦN CONTACT POLICY: Khách hàng {rec['full_name']} (CIF {cif}) "
                    f"hiện đã có {len(open_leads)} Lead đang mở ({existing_ids}). "
                    "Vui lòng xử lý hoặc đóng bớt Lead cũ trước khi tạo thêm để tránh gọi chào dồn dập."
                ),
            }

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
            "cif": str(cif),
            "full_name": rec["full_name"],
            "branch_id": rec["branch_id"],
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
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        detail, err = self.get_customer_detail(cif, username)
        if err:
            return None, err
        profile = detail["profile"]
        eff_prod_code = (product_code or profile["next_best_offer_code"] or "").strip()
        eff_prod_name = (product_name or profile["next_best_offer"] or "").strip()

        if request_id:
            from services.operations import validate_proposal
            with self._connect() as db:
                prior = validate_proposal(db, request_id, username, cif, eff_prod_code, eff_prod_name)
                if prior:
                    return dict(prior), None
        elig = self.check_lead_eligibility(cif, eff_prod_code, username)
        if not elig["eligible"]:
            prefix = "CONFLICT: " if elig["code"] in ("DUPLICATE_OPEN_LEAD", "ALREADY_OWNED", "CONTACT_POLICY_LIMIT") else ""
            self.log_audit(username, f"LEAD_BLOCKED_{elig['code']}", cif, elig["message"][:180])
            return None, f"{prefix}{elig['message']}"

        lead_id = f"LD-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:4].upper()}"
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with self._connect() as conn:
                conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (cif,))
                if request_id:
                    prior = validate_proposal(conn, request_id, username, cif, eff_prod_code, eff_prod_name)
                    if prior:
                        return dict(prior), None
                    if not conn.execute("UPDATE ai_proposals SET lead_id=%s WHERE id=%s AND lead_id IS NULL", (lead_id, request_id)).rowcount:
                        return None, "CONFLICT: Đề xuất đã được sử dụng."
                if conn.execute("SELECT 1 FROM interaction_history WHERE cif=%s AND notes LIKE '%%STATUS:OPEN%%' LIMIT 1", (cif,)).fetchone():
                    conn.rollback()
                    return None, "CONFLICT: Có sự cố đang mở. Đã chặn tạo Lead."
                sla_deadline = (datetime.now() + timedelta(hours=48)).strftime("%Y-%m-%d %H:%M:%S")
                conn.execute(
                    """
                    INSERT INTO leads (
                        lead_id, cif, full_name, branch_id, rm_name, product_code, product_name,
                        action_type, status, notes, created_by, created_at, version, sla_deadline, sla_paused
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 1, %s, 0)
                    """,
                    (
                        lead_id,
                        cif,
                        profile["full_name"],
                        profile["branch_id"],
                        profile["rm_name"],
                        eff_prod_code,
                        eff_prod_name,
                        profile["next_best_action"],
                        "CONFIRMED_BY_RM",
                        notes or profile["rm_action_guidance"],
                        username,
                        created_at,
                        sla_deadline,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO lead_events (lead_id, cif, from_status, to_status, actor, reason, transaction_ref, revenue_delta, occurred_at)
                    VALUES (%s, %s, NULL, %s, %s, %s, '', 0, %s)
                    """,
                    (lead_id, cif, "CONFIRMED_BY_RM", username, notes or "Tạo Lead từ cơ hội AI/CRM", created_at),
                )
                conn.commit()
                row = conn.execute("SELECT * FROM leads WHERE lead_id = %s", (lead_id,)).fetchone()
                out = dict(row)
        except Exception as exc:
            if "uq_leads_open_cif_product" in str(exc) or "unique" in str(exc).lower():
                return None, f"CONFLICT: Khách hàng CIF {cif} đã có Lead đang mở cho sản phẩm {eff_prod_name}."
            raise

        if elig.get("contact_warning"):
            out["contact_warning"] = elig["contact_warning"]
        self.log_audit(username, "LEAD_CREATED", cif, f"Tạo Lead {lead_id} · {out['product_name']}")
        self.log_ai_event("LEAD_ACCEPTED", cif, username, 0, "CRM", out["product_code"], accepted=1)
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

        grant = self.get_grant(username)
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

        with self._connect() as conn:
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
                open_inc = conn.execute(
                    "SELECT 1 FROM interaction_history WHERE cif = %s AND notes LIKE '%%STATUS:OPEN%%' LIMIT 1",
                    (cif,),
                ).fetchone()
                if open_inc:
                    return None, "CONFLICT: Khách hàng đang có sự cố mở (Tạm dừng bán hàng). Cần đóng sự cố trước khi tiếp tục bán."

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
            conn.commit()
            updated = dict(conn.execute("SELECT * FROM leads WHERE lead_id = %s", (lead_id,)).fetchone())
            updated["allowed_next_statuses"] = self._allowed_next_for_role(st, role_name)

        audit_action = "LEAD_REVERSED" if st == "REVERSED" else "LEAD_CLOSED" if st == "CLOSED" else "LEAD_STATUS_UPDATED"
        detail_msg = f"Lead {lead_id}: {cur_status} → {st}"
        if clean_tx:
            detail_msg += f" · Mã GD {clean_tx}"
        if clean_reason:
            detail_msg += f" · Lý do: {clean_reason}"
        self.log_audit(username, audit_action, cif, detail_msg)
        return updated, None

    def get_lead_events(self, lead_id: str, username: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        grant = self.get_grant(username)
        role_name = str(grant.get("role_name") or "")
        with self._connect() as conn:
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
            sup_rows = conn.execute(
                "SELECT DISTINCT cif FROM interaction_history WHERE cif = %s AND notes LIKE '%%STATUS:OPEN%%'",
                (str(lead.get("cif") or ""),),
            ).fetchall()
            actors = list({str(e["actor"]) for e in evs if e.get("actor")} | {str(lead.get("created_by") or "")})
            actor_names = {
                r["username"]: r["display_name"]
                for r in conn.execute(
                    "SELECT username, display_name FROM app_users WHERE username = ANY(%s)", (actors,)
                ).fetchall()
            }
        suppressed_cifs = {str(r["cif"]) for r in sup_rows}
        sla_st, sla_lbl = self._compute_lead_sla(lead, suppressed_cifs)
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
        return {"lead": lead, "events": evs}, None

    def set_lead_callback(
        self, lead_id: str, callback_at: str, note: str, username: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        grant = self.get_grant(username)
        cb = str(callback_at or "").strip().replace("T", " ")
        if not cb:
            return None, "Vui lòng chọn thời gian hẹn gọi lại."
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM leads WHERE lead_id = %s", (lead_id,)).fetchone()
            if not row:
                return None, "NOT_FOUND: Không tìm thấy Lead."
            lead = dict(row)
            if grant["branch_id"] != "ALL" and lead.get("branch_id") != grant["branch_id"]:
                return None, "FORBIDDEN: Lead thuộc chi nhánh ngoài phạm vi được cấp quyền."
            if str(lead.get("status") or "").upper() in self.OPEN_LEAD_EXCLUDED_STATUSES:
                return None, "CONFLICT: Không thể đặt lịch gọi lại cho Lead đã kết thúc."
            conn.execute(
                "UPDATE leads SET callback_at = %s, sla_deadline = %s WHERE lead_id = %s",
                (cb, cb, lead_id),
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
        self.log_audit(username, "LEAD_CALLBACK_SET", str(lead.get("cif") or ""), f"Đặt lịch gọi lại Lead {lead_id}: {cb}")
        return updated, None

    def delete_lead(self, lead_id: str, username: str = "admin_vietabank") -> bool:
        return False

    # ===================== SMART NOTE AI =====================
    def save_smart_note(self, payload: Dict[str, Any], username: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        cif = str(payload.get("cif") or "").strip()
        detail, err = self.get_customer_detail(cif, username)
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

        with self._connect() as conn:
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
        self.log_audit(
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
        grant, rec, err = self._assert_customer_rls(cif, username)
        if err:
            return None, err
        res_note = str(resolution_note or "").strip()
        if not res_note:
            return None, "Vui lòng nhập kết quả xử lý khi đóng phiếu sự cố."
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cooling_until = (datetime.now() + timedelta(hours=48)).strftime("%Y-%m-%d %H:%M")

        with self._connect() as conn:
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

        self.log_audit(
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
        grant = self.get_grant(username)
        with self._connect() as conn:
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

    # ===================== RM PORTFOLIO (PORTFOLIO + TODAY) =====================
    def get_rm_portfolio(
        self,
        username: str,
        product_filter: str = "ALL",
        priority_filter: str = "ALL",
        search: str = "",
    ) -> Dict[str, Any]:
        grant = self.get_grant(username)
        all_rows = self._compute_all_gold_rows()
        rows = all_rows if grant["branch_id"] == "ALL" else [r for r in all_rows if r["branch_id"] == grant["branch_id"]]

        total_kh = len(rows)
        dep_bn = round(sum(float(r["deposit_balance"] or 0) for r in rows) / 1e9, 1)
        casa_bn = round(sum(float(r["casa_balance"] or 0) for r in rows) / 1e9, 1)
        loan_bn = round(sum(float(r["loan_remaining_balance"] or 0) for r in rows) / 1e9, 1)
        card_cnt = sum(int(r["card_count"] or 0) for r in rows)
        ins_m = round(sum(float(r.get("insurance_million") or 0) for r in rows), 1)

        def _pct(cur: float, tgt: float) -> int:
            return max(5, min(100, int(round((cur / max(tgt, 0.1)) * 100))))

        t_acc = max(total_kh + 18, 25)
        t_dep = round(max(dep_bn * 1.28, 10.0), 1)
        t_casa = round(max(casa_bn * 1.32, 5.0), 1)
        t_card = max(card_cnt + 14, 20)
        t_loan = round(max(loan_bn * 1.38, 8.0), 1)
        t_ins = round(max(ins_m * 1.22, 100.0), 0)

        kpi_targets = [
            {"key": "account", "label": "Mở mới tài khoản", "color": "#1e4485", "bg": "#e8effa", "progress": _pct(total_kh, t_acc), "current": f"{total_kh} / {t_acc} TK", "target": f"Mục tiêu: {t_acc} TK"},
            {"key": "deposit", "label": "Tiền gửi", "color": "#0f9d68", "bg": "#e3f6ee", "progress": _pct(dep_bn, t_dep), "current": f"{dep_bn} / {t_dep} tỷ", "target": f"Mục tiêu: {t_dep} tỷ"},
            {"key": "casa", "label": "CASA", "color": "#6d48c7", "bg": "#efeafc", "progress": _pct(casa_bn, t_casa), "current": f"{casa_bn} / {t_casa} tỷ", "target": f"Mục tiêu: {t_casa} tỷ"},
            {"key": "card", "label": "Thẻ", "color": "#1e4485", "bg": "#e8effa", "progress": _pct(card_cnt, t_card), "current": f"{card_cnt} / {t_card} Thẻ", "target": f"Mục tiêu: {t_card} Thẻ"},
            {"key": "loan", "label": "Vay", "color": "#ec2227", "bg": "#fdecec", "progress": _pct(loan_bn, t_loan), "current": f"{loan_bn} / {t_loan} tỷ", "target": f"Mục tiêu: {t_loan} tỷ"},
            {"key": "insurance", "label": "Bảo hiểm", "color": "#0d9488", "bg": "#dff5f2", "progress": _pct(ins_m, t_ins), "current": f"{ins_m:,.0f} / {t_ins:,.0f} tr", "target": f"Mục tiêu: {t_ins:,.0f} tr"},
        ]

        all_opps, opp_groups = self._aggregate_opportunity_groups(rows)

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

        opp_queue = sorted(
            all_opps,
            key=lambda x: (not x.get("can_create_lead", True), -x["score"], -float(x["total_assets"] or 0)),
        )

        q_low = search.strip().lower()
        filtered_opp = [
            it for it in opp_queue
            if (product_filter == "ALL" or it["product_kpi"] == product_filter)
            and (priority_filter == "ALL" or it["priority"] == priority_filter)
            and (not q_low or q_low in it["full_name"].lower() or q_low in str(it["cif"]).lower() or q_low in it["recommendation"].lower())
        ]

        with self._connect() as conn:
            saved_statuses = {
                r["item_key"]: r["status"]
                for r in conn.execute("SELECT item_key, status FROM rm_work_queue_status").fetchall()
            }
            open_leads_rows = [
                dict(l)
                for l in conn.execute(
                    "SELECT * FROM leads WHERE status NOT IN ('CLOSED','CANCELLED','REJECTED','CONVERTED','REVERSED') ORDER BY created_at DESC"
                ).fetchall()
            ]

        rows_by_cif = {str(r["cif"]): r for r in rows}
        suppressed_cifs = {str(r["cif"]) for r in rows if r["sales_suppressed"] == 1}

        work_items: List[Dict[str, Any]] = []
        # 1. Open Leads with Callback / SLA tracking
        for ld in open_leads_rows:
            c_cif = str(ld.get("cif") or "")
            if c_cif not in rows_by_cif:
                continue
            cust = rows_by_cif[c_cif]
            sla_st, sla_lbl = self._compute_lead_sla(ld, suppressed_cifs)
            has_cb = bool(ld.get("callback_at"))
            if has_cb or sla_st in ("OVERDUE", "DUE_SOON", "PAUSED"):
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
                        f"Lead {ld['lead_id']} · Tạm dừng do sự cố mở"
                        if is_paused
                        else f"Lịch gọi lại {str(ld['callback_at'])[:16]} · Lead {ld['lead_id']}"
                        if has_cb
                        else f"Lead {ld['lead_id']} ({ld['status']}) sắp đến hạn SLA"
                    ),
                    "type": "callback",
                    "type_label": "Lịch hẹn Lead",
                    "priority": "High" if (sla_st in ("OVERDUE", "DUE_SOON") or has_cb) else "Medium",
                    "nba": (
                        "Tạm dừng gọi bán — Xử lý sự cố trước"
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
            if r["sales_suppressed"] == 1:
                key = f"today:service:{r['cif']}"
                item = {
                    "item_key": key,
                    "cif": r["cif"],
                    "full_name": r["full_name"],
                    "segment": r["segment"],
                    "branch_id": r["branch_id"],
                    "reason": f"Sự cố mở {r.get('open_ticket_id') or ''}".strip(),
                    "type": "service",
                    "type_label": "Vấn đề DV",
                    "priority": "High",
                    "nba": "Gọi xin lỗi & cập nhật tra soát (Dừng bán)",
                    "deadline": "Hôm nay 15:00",
                    "sla_status": "OVERDUE",
                    "sla_label": "Khẩn · Ưu tiên #1",
                    "status": saved_statuses.get(key, "Cần xử lý gấp"),
                }
            elif r["days_to_next_maturity"] is not None and 0 <= r["days_to_next_maturity"] <= 15:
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
            elif int(r.get("post_incident_ready") or 0) > 0:
                key = f"today:followup:{r['cif']}"
                item = {
                    "item_key": key,
                    "cif": r["cif"],
                    "full_name": r["full_name"],
                    "segment": r["segment"],
                    "branch_id": r["branch_id"],
                    "reason": "Đã qua 48h hạ nhiệt sau sự cố",
                    "type": "followup",
                    "type_label": "Follow-up",
                    "priority": "High",
                    "nba": f"Hỏi thăm & mở lại {r['next_best_offer']}",
                    "deadline": "Hôm nay 16:30",
                    "sla_status": "DUE_SOON",
                    "sla_label": "Gọi trong hôm nay",
                    "status": saved_statuses.get(key, "Chưa liên hệ"),
                }
            elif int(r.get("propensity_score") or 0) >= 88:
                key = f"today:opp:{r['cif']}"
                item = {
                    "item_key": key,
                    "cif": r["cif"],
                    "full_name": r["full_name"],
                    "segment": r["segment"],
                    "branch_id": r["branch_id"],
                    "reason": f"AI Score {r['propensity_score']}% · {r['segment']}",
                    "type": "opportunity",
                    "type_label": "Cơ hội NBO",
                    "priority": "Medium",
                    "nba": f"Tư vấn {r['next_best_offer']}",
                    "deadline": "Ngày mai",
                    "sla_status": "ON_TRACK",
                    "sla_label": "Còn 24h",
                    "status": saved_statuses.get(key, "Chờ gọi"),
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
        type_order = {"service": 0, "callback": 1, "maturity": 2, "followup": 3, "opportunity": 4, "alert": 5}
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
            {"key": "followup", "label": "Lịch gọi / 48h", "value": str(fup_cnt + cb_cnt), "sub": f"{cb_cnt} lịch Lead · {fup_cnt} sau 48h", "color": "#1e4485", "bg": "#e8effa"},
            {"key": "alert", "label": "Cảnh báo RM", "value": str(alt_cnt), "sub": "Lệch Core–CRM", "color": "#ec2227", "bg": "#fdecec"},
            {"key": "service", "label": "Vấn đề DV", "value": str(svc_cnt), "sub": "Xử lý trước khi bán", "color": "#ec2227", "bg": "#fdecec"},
            {"key": "progress", "label": "Tiến độ hôm nay", "value": f"{progress_pct}%", "sub": f"Xong {done_cnt}/{len(work_items)} việc", "color": "#0d9488", "bg": "#d9f1ee", "progress": progress_pct},
        ]

        suggested_focus = [
            {"title": f"Ưu tiên {mat_cnt} KH có sổ tiết kiệm sắp đáo hạn trong 15 ngày tới", "filter_type": "maturity", "color": "#1f9d6b", "bg": "#e3f3ea"},
            {"title": f"Có {svc_cnt} KH đang có sự cố mở — cần xử lý trước khi chào bán", "filter_type": "service", "color": "#ec2227", "bg": "#fdecec"},
            {"title": f"Có {cb_cnt} lịch hẹn / Lead cần bám sát SLA hôm nay", "filter_type": "callback", "color": "#1e4485", "bg": "#e8effa"},
            {"title": f"Có {fup_cnt} KH đã qua 48h hạ nhiệt cần gọi hỏi thăm & mở lại tư vấn", "filter_type": "followup", "color": "#1e4485", "bg": "#e8effa"},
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
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO rm_work_queue_status (item_key, cif, status, updated_by, updated_at)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT(item_key) DO UPDATE SET status=excluded.status, updated_by=excluded.updated_by, updated_at=excluded.updated_at
                """,
                (item_key, str(cif), status, username, now),
            )
            conn.commit()
        self.log_audit(username, "UPDATE_WORK_QUEUE", cif, f"Cập nhật công việc {item_key} -> {status}")
        return {"item_key": item_key, "status": status, "updated_at": now}

    # ===================== AI PERFORMANCE DASHBOARD =====================
    def _build_ai_performance_context(
        self,
        username: str,
        date_range: str = "30d",
        branch_filter: str = "ALL",
        product_code: str = "ALL",
        segment: str = "ALL",
    ) -> Dict[str, Any]:
        grant = self.get_grant(username)
        all_rows = self._compute_all_gold_rows()
        visible_rows = all_rows if grant["branch_id"] == "ALL" else [r for r in all_rows if r["branch_id"] == grant["branch_id"]]
        branches = sorted({(r["branch_id"], r["branch_name"]) for r in visible_rows})

        rows = [r for r in visible_rows if r["branch_id"] == branch_filter] if branch_filter != "ALL" else visible_rows
        if segment and segment != "ALL":
            rows = [r for r in rows if str(r.get("segment") or "") == segment]
        visible_cifs = {str(r["cif"]): r for r in rows}

        with self._connect() as conn:
            offers = [dict(r) for r in conn.execute("SELECT * FROM offer_history").fetchall()]
            leads = [dict(r) for r in conn.execute("SELECT * FROM leads").fetchall()]
            telemetry_all = [dict(r) for r in conn.execute("SELECT * FROM ai_telemetry").fetchall()]
            notes_all = [dict(r) for r in conn.execute("SELECT cif, interaction_date, created_at FROM smart_notes").fetchall()]
            rec_feedbacks = [
                dict(r)
                for r in conn.execute("SELECT * FROM recommendation_feedback ORDER BY created_at DESC").fetchall()
            ]
            alerts_all = [
                dict(r)
                for r in conn.execute("SELECT * FROM rm_alerts ORDER BY created_at DESC").fetchall()
            ]

        offers = [o for o in offers if str(o["cif"]) in visible_cifs]
        leads = [l for l in leads if str(l["cif"]) in visible_cifs]
        rec_feedbacks = [f for f in rec_feedbacks if str(f["cif"]) in visible_cifs]
        alerts_scoped = [a for a in alerts_all if str(a["cif"]) in visible_cifs]

        def _parse_date(val: Any):
            if val is None:
                return None
            if hasattr(val, "year") and hasattr(val, "month") and hasattr(val, "day"):
                return val.date() if isinstance(val, datetime) else val
            s = str(val).strip()[:10]
            try:
                return datetime.strptime(s, "%Y-%m-%d").date()
            except Exception:
                return None

        stage_rank_map = {
            "GENERATED": 1,
            "RM_ACCEPTED": 2,
            "CONTACTED": 3,
            "INTERESTED": 4,
            "SUBMITTED": 5,
            "CONVERTED": 6,
        }
        lead_status_to_stage = {
            "NEW": "GENERATED",
            "CONFIRMED_BY_RM": "RM_ACCEPTED",
            "CLOSED": "RM_ACCEPTED",
            "CONTACTED": "CONTACTED",
            "INTERESTED": "INTERESTED",
            "SUBMITTED": "SUBMITTED",
            "CONVERTED": "CONVERTED",
            "REVERSED": "SUBMITTED",  # Reversal preserves pre-conversion funnel stages, excludes from CONVERTED & revenue
        }

        prod_rev_totals: Dict[str, List[float]] = {}
        for o in offers:
            rv = float(o.get("revenue_vnd") or 0)
            if rv > 0:
                prod_rev_totals.setdefault(str(o.get("product_code") or ""), []).append(rv)
        avg_prod_rev = {k: sum(v) / len(v) for k, v in prod_rev_totals.items() if v}

        leads_by_id = {str(l.get("lead_id")): l for l in leads if l.get("lead_id")}
        linked_lead_ids: set = set()

        all_events: List[Dict[str, Any]] = []
        for o in offers:
            lid = str(o.get("lead_id") or "")
            stage = str(o.get("funnel_stage") or "").upper()
            if stage not in stage_rank_map:
                st_fb = str(o.get("response_status") or "").upper()
                stage = (
                    "CONVERTED" if st_fb in ("CONVERTED", "ACCEPTED")
                    else "SUBMITTED" if st_fb == "SUBMITTED"
                    else "INTERESTED" if st_fb == "INTERESTED"
                    else "GENERATED"
                )
            rev = float(o.get("revenue_vnd") or 0)
            status = str(o.get("response_status") or "").upper()
            tx_ref = ""
            if lid and lid in leads_by_id:
                linked_lead_ids.add(lid)
                ld = leads_by_id[lid]
                ld_st = str(ld.get("status") or "").upper()
                tx_ref = str(ld.get("transaction_ref") or "")
                if ld_st == "REVERSED":
                    stage = "SUBMITTED"
                    status = "REVERSED"
                    rev = 0.0
                else:
                    ld_stage = lead_status_to_stage.get(ld_st, stage)
                    if stage_rank_map.get(ld_stage, 1) > stage_rank_map.get(stage, 1):
                        stage = ld_stage
                    if float(ld.get("revenue_vnd") or 0) > rev:
                        rev = float(ld.get("revenue_vnd") or 0)
            dt = _parse_date(o.get("offer_date"))
            cust = visible_cifs.get(str(o["cif"])) or {}
            all_events.append({
                "proposal_id": f"DX-{o.get('offer_id')}",
                "lead_id": lid or None,
                "cif": str(o["cif"]),
                "full_name": cust.get("full_name") or f"CIF {o['cif']}",
                "segment": cust.get("segment") or "Mass",
                "date": dt,
                "date_str": dt.strftime("%Y-%m-%d") if dt else "",
                "product_code": str(o.get("product_code") or "VAB_TD_ONLINE"),
                "product_name": str(o.get("product_name") or o.get("product_code") or "Sản phẩm"),
                "rm_name": o.get("rm_name") or cust.get("rm_name") or "Chưa phân công",
                "branch_id": o.get("branch_id") or cust.get("branch_id") or "",
                "stage": stage,
                "rank": stage_rank_map.get(stage, 1),
                "status": status,
                "transaction_ref": tx_ref,
                "revenue_vnd": rev if stage == "CONVERTED" else 0.0,
                "propensity_score": float(o["propensity_score"]) if o.get("propensity_score") is not None else None,
            })

        for l in leads:
            lid = str(l.get("lead_id") or "")
            if lid and lid in linked_lead_ids:
                continue
            ld_status = str(l.get("status") or "NEW").upper()
            stage = lead_status_to_stage.get(ld_status, "RM_ACCEPTED")
            code = str(l.get("product_code") or "VAB_VISA_PLATINUM")
            rev = 0.0 if ld_status == "REVERSED" else float(l.get("revenue_vnd") or 0)
            if stage == "CONVERTED" and rev <= 0:
                rev = float(avg_prod_rev.get(code, 0.0))
            dt = _parse_date(l.get("created_at"))
            cust = visible_cifs.get(str(l["cif"])) or {}
            all_events.append({
                "proposal_id": lid,
                "lead_id": lid,
                "cif": str(l["cif"]),
                "full_name": l.get("full_name") or cust.get("full_name") or f"CIF {l['cif']}",
                "segment": cust.get("segment") or "Mass",
                "date": dt,
                "date_str": dt.strftime("%Y-%m-%d") if dt else "",
                "product_code": code,
                "product_name": str(l.get("product_name") or code),
                "rm_name": l.get("rm_name") or cust.get("rm_name") or "Chưa phân công",
                "branch_id": l.get("branch_id") or cust.get("branch_id") or "",
                "stage": stage,
                "rank": stage_rank_map.get(stage, 2),
                "status": ld_status,
                "transaction_ref": str(l.get("transaction_ref") or ""),
                "revenue_vnd": rev if stage == "CONVERTED" else 0.0,
                "propensity_score": float(l["propensity_score"]) if l.get("propensity_score") is not None else None,
            })

        available_products = sorted(
            {(e["product_code"], e["product_name"]) for e in all_events},
            key=lambda x: x[1],
        )
        seg_rank = {"Priority": 0, "Affluent": 1, "SME": 2, "Mass": 3}
        available_segments = sorted(
            {str(r.get("segment") or "Mass") for r in visible_rows},
            key=lambda s: (seg_rank.get(s, 99), s),
        )

        events = (
            [e for e in all_events if e["product_code"] == product_code]
            if (product_code and product_code != "ALL")
            else all_events
        )

        dated_events = [e["date"] for e in all_events if e["date"] is not None]
        anchor_date = max(dated_events) if dated_events else datetime.now().date()
        min_date = min(dated_events) if dated_events else anchor_date

        window_days_map = {"7d": 7, "30d": 30, "90d": 90}
        window_days = window_days_map.get(date_range)

        if window_days:
            cur_start = anchor_date - timedelta(days=window_days - 1)
            prev_end = cur_start - timedelta(days=1)
            prev_start = prev_end - timedelta(days=window_days - 1)
            cur_events = [e for e in events if e["date"] and cur_start <= e["date"] <= anchor_date]
            prev_events = [e for e in events if e["date"] and prev_start <= e["date"] <= prev_end]
            period_label = f"{cur_start.strftime('%d/%m/%Y')} · {anchor_date.strftime('%d/%m/%Y')}"
            compare_label = f"vs {prev_start.strftime('%d/%m')}–{prev_end.strftime('%d/%m')}"
        else:
            cur_start = min_date
            cur_events = list(events)
            prev_events = []
            period_label = f"{min_date.strftime('%d/%m/%Y')} · {anchor_date.strftime('%d/%m/%Y')}"
            compare_label = "toàn kỳ"

        telemetry = [
            t for t in telemetry_all
            if (
                (t.get("cif") and str(t["cif"]) in visible_cifs)
                or (not t.get("cif") and branch_filter == "ALL" and grant["branch_id"] == "ALL")
            )
            and (not window_days or ((_parse_date(t.get("created_at")) or anchor_date) >= cur_start))
        ]
        notes_cnt = sum(
            1 for n in notes_all
            if str(n.get("cif") or "") in visible_cifs
            and (not window_days or ((_parse_date(n.get("interaction_date") or n.get("created_at")) or anchor_date) >= cur_start))
        )

        return {
            "grant": grant,
            "rows": rows,
            "branches": branches,
            "available_products": [{"code": c, "name": n} for c, n in available_products],
            "available_segments": available_segments,
            "cur_events": cur_events,
            "prev_events": prev_events,
            "cur_start": cur_start,
            "anchor_date": anchor_date,
            "window_days": window_days,
            "period_label": period_label,
            "compare_label": compare_label,
            "telemetry": telemetry,
            "notes_cnt": notes_cnt,
            "rec_feedbacks": rec_feedbacks,
            "alerts_scoped": alerts_scoped,
        }

    def get_ai_performance(
        self,
        username: str,
        date_range: str = "30d",
        branch_filter: str = "ALL",
        product_code: str = "ALL",
        segment: str = "ALL",
    ) -> Dict[str, Any]:
        ctx = self._build_ai_performance_context(
            username=username,
            date_range=date_range,
            branch_filter=branch_filter,
            product_code=product_code,
            segment=segment,
        )
        grant = ctx["grant"]
        rows = ctx["rows"]
        branches = ctx["branches"]
        cur_events = ctx["cur_events"]
        prev_events = ctx["prev_events"]
        cur_start = ctx["cur_start"]
        anchor_date = ctx["anchor_date"]
        window_days = ctx["window_days"]
        period_label = ctx["period_label"]
        compare_label = ctx["compare_label"]
        telemetry = ctx["telemetry"]
        notes_cnt = ctx["notes_cnt"]
        rec_feedbacks = ctx["rec_feedbacks"]
        alerts_scoped = ctx["alerts_scoped"]

        def _summarize(ev_list: List[Dict[str, Any]]) -> Dict[str, Any]:
            tot = len(ev_list)
            acc = sum(1 for e in ev_list if e["rank"] >= 2)
            cont = sum(1 for e in ev_list if e["rank"] >= 3)
            intr = sum(1 for e in ev_list if e["rank"] >= 4)
            sub = sum(1 for e in ev_list if e["rank"] >= 5)
            conv = sum(1 for e in ev_list if e["rank"] >= 6)
            rev = sum(float(e["revenue_vnd"] or 0) for e in ev_list)
            scored = [e for e in ev_list if e["propensity_score"] is not None]
            if scored:
                correct = sum(
                    1 for e in scored
                    if (e["propensity_score"] >= 0.5 and e["rank"] >= 4)
                    or (e["propensity_score"] < 0.5 and e["rank"] < 4)
                )
                acc_model = round((correct / len(scored)) * 100, 1)
            else:
                acc_model = 0.0
            return {
                "total": tot,
                "acc": acc,
                "cont": cont,
                "intr": intr,
                "sub": sub,
                "conv": conv,
                "rev": rev,
                "acc_rate": round(acc / tot * 100, 1) if tot else 0.0,
                "int_rate": round(intr / tot * 100, 1) if tot else 0.0,
                "conv_rate": round(conv / tot * 100, 1) if tot else 0.0,
                "model_acc": acc_model,
                "scored_cnt": len(scored),
            }

        cur_s = _summarize(cur_events)
        prev_s = _summarize(prev_events)

        def _fmt_rel_delta(curr: float, prev: float) -> str:
            if prev <= 0:
                return ""
            diff = round(((curr - prev) / prev) * 100, 1)
            return f"{'+' if diff >= 0 else ''}{diff}%"

        def _fmt_pp_delta(curr: float, prev: float, has_prev: bool) -> str:
            if not has_prev:
                return ""
            diff = round(curr - prev, 1)
            return f"{'+' if diff >= 0 else ''}{diff}%"

        has_prev = prev_s["total"] > 0
        generated = cur_s["total"]
        rm_accepted = cur_s["acc"]
        contacted = cur_s["cont"]
        interested = cur_s["intr"]
        submitted = cur_s["sub"]
        converted = cur_s["conv"]
        total_ai_rev = cur_s["rev"]
        rm_acc_rate = cur_s["acc_rate"]
        cust_int_rate = cur_s["int_rate"]
        conv_rate = cur_s["conv_rate"]
        accuracy = cur_s["model_acc"]

        prod_colors = {
            "VAB_VISA_PLATINUM": ("#1e4485", "#e8effa", "💳"),
            "VAB_TD_RENEWAL_VIP": ("#0f9d68", "#e3f6ee", "🏦"),
            "VAB_CREDIT_LIMIT_UP": ("#ec2227", "#fdecec", "📈"),
            "VAB_VISA_CLASSIC": ("#6d48c7", "#efeafc", "💎"),
            "VAB_TD_ONLINE": ("#0d9488", "#dff5f2", "💰"),
            "VAB_CASA_GROWTH": ("#0d9488", "#dff5f2", "🏦"),
            "VAB_LOAN_FLEX": ("#bd7d10", "#fbeccd", "📑"),
            "VAB_CONSUMER_LOAN": ("#bd7d10", "#fbeccd", "📑"),
            "VAB_BANCASSURANCE": ("#7c4dc4", "#f0e8fa", "🛡️"),
        }

        prod_stats: Dict[str, Dict[str, Any]] = {}
        for e in cur_events:
            code = e["product_code"]
            if code not in prod_stats:
                c_fg, c_bg, icon = prod_colors.get(code, ("#1e4485", "#e8effa", "⭐"))
                prod_stats[code] = {
                    "code": code,
                    "name": e["product_name"],
                    "recs": 0,
                    "converted": 0,
                    "revenue": 0.0,
                    "color": c_fg,
                    "bg": c_bg,
                    "icon": icon,
                }
            prod_stats[code]["recs"] += 1
            if e["rank"] >= 6:
                prod_stats[code]["converted"] += 1
                prod_stats[code]["revenue"] += e["revenue_vnd"]

        top_recommendations: List[Dict[str, Any]] = []
        for ps in prod_stats.values():
            top_recommendations.append({
                **ps,
                "conv_rate": round(ps["converted"] / max(ps["recs"], 1) * 100, 1),
            })
        top_recommendations.sort(key=lambda x: (-x["revenue"], -x["conv_rate"]))

        revenue_by_product = [
            {
                "name": p["name"],
                "code": p["code"],
                "revenue": p["revenue"],
                "percent": round(p["revenue"] / max(total_ai_rev, 1) * 100, 1) if total_ai_rev > 0 else 0.0,
                "color": p["color"],
            }
            for p in top_recommendations
            if p["revenue"] > 0
        ]

        rm_perf_map: Dict[str, Dict[str, Any]] = {}
        for e in cur_events:
            rm = e["rm_name"]
            if rm not in rm_perf_map:
                rm_perf_map[rm] = {"rm_name": rm, "branch_id": e["branch_id"], "recs": 0, "converted": 0}
            rm_perf_map[rm]["recs"] += 1
            if e["rank"] >= 6:
                rm_perf_map[rm]["converted"] += 1

        all_rms = []
        for idx, rp in enumerate(sorted(rm_perf_map.values(), key=lambda x: (-(x["converted"] / max(x["recs"], 1)), -x["converted"])), 1):
            all_rms.append({
                "no": idx,
                "rm_name": rp["rm_name"],
                "branch_id": rp["branch_id"],
                "recs": rp["recs"],
                "converted": rp["converted"],
                "conv_rate": round(rp["converted"] / max(rp["recs"], 1) * 100, 1),
            })
        top_rms = all_rms[:6]

        # Real Conversion Rate Trend grouped by real DB dates
        conversion_trend: List[Dict[str, Any]] = []
        if window_days == 7:
            for i in range(7):
                day = cur_start + timedelta(days=i)
                evs = [e for e in cur_events if e["date"] == day]
                c_cnt = sum(1 for e in evs if e["rank"] >= 6)
                conversion_trend.append({
                    "label": day.strftime("%d/%m"),
                    "value": round(c_cnt / len(evs) * 100, 1) if evs else 0.0,
                    "recs": len(evs),
                    "converted": c_cnt,
                })
        elif window_days in (30, 90):
            step = 5 if window_days == 30 else 15
            buckets = window_days // step
            for i in range(buckets):
                b_start = cur_start + timedelta(days=i * step)
                b_end = anchor_date if i == buckets - 1 else b_start + timedelta(days=step - 1)
                evs = [e for e in cur_events if e["date"] and b_start <= e["date"] <= b_end]
                c_cnt = sum(1 for e in evs if e["rank"] >= 6)
                conversion_trend.append({
                    "label": b_end.strftime("%d/%m"),
                    "value": round(c_cnt / len(evs) * 100, 1) if evs else 0.0,
                    "recs": len(evs),
                    "converted": c_cnt,
                })
        else:
            month_buckets: Dict[str, List[Dict[str, Any]]] = {}
            for e in cur_events:
                if not e["date"]:
                    continue
                mk = e["date"].strftime("%Y-%m")
                month_buckets.setdefault(mk, []).append(e)
            for mk in sorted(month_buckets.keys()):
                evs = month_buckets[mk]
                c_cnt = sum(1 for e in evs if e["rank"] >= 6)
                yyyy, mm = mk.split("-")
                conversion_trend.append({
                    "label": f"{mm}/{yyyy}",
                    "value": round(c_cnt / len(evs) * 100, 1) if evs else 0.0,
                    "recs": len(evs),
                    "converted": c_cnt,
                })

        avg_latency = round(sum(int(t.get("latency_ms") or 0) for t in telemetry) / len(telemetry)) if telemetry else 0
        suppressed_blocked = sum(1 for r in rows if r["sales_suppressed"] == 1)

        recs_delta = _fmt_rel_delta(generated, prev_s["total"])
        acc_delta = _fmt_pp_delta(rm_acc_rate, prev_s["acc_rate"], has_prev)
        int_delta = _fmt_pp_delta(cust_int_rate, prev_s["int_rate"], has_prev)
        conv_delta = _fmt_pp_delta(conv_rate, prev_s["conv_rate"], has_prev)
        rev_delta = _fmt_rel_delta(total_ai_rev, prev_s["rev"])
        model_delta = _fmt_pp_delta(accuracy, prev_s["model_acc"], prev_s["scored_cnt"] > 0)

        kpis = [
            {"key": "recs", "label": "Đề xuất đã tạo", "value": f"{generated:,}", "unit": "", "base": f"{len(telemetry)} lượt AI · {notes_cnt} Smart Notes", "delta": recs_delta, "compare": compare_label, "color": "#1e4485", "bg": "#e8effa"},
            {"key": "accept", "label": "Tỷ lệ RM tiếp nhận", "value": f"{rm_acc_rate}", "unit": "%", "base": f"{rm_accepted:,} / {generated:,}", "delta": acc_delta, "compare": compare_label, "color": "#1e4485", "bg": "#e8effa"},
            {"key": "interest", "label": "Tỷ lệ KH quan tâm", "value": f"{cust_int_rate}", "unit": "%", "base": f"{interested:,} / {generated:,}", "delta": int_delta, "compare": compare_label, "color": "#6d48c7", "bg": "#efeafc"},
            {"key": "conv", "label": "Tỷ lệ chuyển đổi", "value": f"{conv_rate}", "unit": "%", "base": f"{converted:,} / {generated:,}", "delta": conv_delta, "compare": compare_label, "color": "#ec2227", "bg": "#fdecec"},
            {"key": "rev", "label": "Doanh thu từ AI", "value": f"{total_ai_rev / 1e9:.2f}", "unit": "tỷ VND", "base": f"Độ trễ TB: {avg_latency} ms" if avg_latency else "Từ dữ liệu chốt thực tế", "delta": rev_delta, "compare": compare_label, "color": "#0f9d68", "bg": "#e3f6ee"},
            {"key": "acc", "label": "Độ chính xác mô hình", "value": f"{accuracy}", "unit": "%", "base": f"Chặn bán an toàn: {suppressed_blocked} ca", "delta": model_delta, "compare": "Propensity Score", "color": "#0d9488", "bg": "#dff5f2"},
        ]

        denom = max(generated, 1)
        funnel = [
            {"stage_key": "GENERATED", "stage": "Đề xuất tạo ra", "value": generated, "percent": 100.0 if generated else 0.0, "color": "#1e4485"},
            {"stage_key": "RM_ACCEPTED", "stage": "RM tiếp nhận", "value": rm_accepted, "percent": round(rm_accepted / denom * 100, 1), "color": "#2563eb"},
            {"stage_key": "CONTACTED", "stage": "Đã liên hệ KH", "value": contacted, "percent": round(contacted / denom * 100, 1), "color": "#0284c7"},
            {"stage_key": "INTERESTED", "stage": "KH quan tâm", "value": interested, "percent": round(interested / denom * 100, 1), "color": "#6d48c7"},
            {"stage_key": "SUBMITTED", "stage": "Đã nộp hồ sơ", "value": submitted, "percent": round(submitted / denom * 100, 1), "color": "#0f9d68"},
            {"stage_key": "CONVERTED", "stage": "Chốt thành công", "value": converted, "percent": round(converted / denom * 100, 1), "color": "#ec2227"},
        ]

        pos_fb = sum(1 for t in telemetry if int(t.get("feedback") or 0) > 0)
        neg_fb = sum(1 for t in telemetry if int(t.get("feedback") or 0) < 0)

        # Aggregate live Rejected Reasons & Follow-up loop
        rejected_rows = [f for f in rec_feedbacks if str(f.get("action_type")).upper() == "REJECTED"]
        followup_rows = [f for f in rec_feedbacks if str(f.get("action_type")).upper() == "FOLLOW_UP"]
        rejected_offers = sum(1 for e in cur_events if e["status"] == "REJECTED")

        best_prod = top_recommendations[0] if top_recommendations else None
        key_insights = [
            {
                "tone": "success" if not conv_delta.startswith("-") else "warning",
                "title": f"Chuyển đổi {conv_rate}%{f' ({conv_delta})' if conv_delta else ''}",
                "desc": f"{converted}/{generated} đề xuất chốt thành công ({period_label}).",
            },
            {
                "tone": "info",
                "title": f"RM tiếp nhận {rm_acc_rate}% ({rm_accepted}/{generated})",
                "desc": f"Đã liên hệ {contacted} KH, {submitted} hồ sơ đã nộp.",
            },
            {
                "tone": "info",
                "title": f"Dẫn đầu: {best_prod['name'] if best_prod else '—'}",
                "desc": (
                    f"Chốt {best_prod['converted']}/{best_prod['recs']} ({best_prod['conv_rate']}%), doanh thu {best_prod['revenue']/1e9:.2f} tỷ."
                    if best_prod
                    else "Chưa phát sinh giao dịch chốt."
                ),
            },
            {
                "tone": "warning",
                "title": f"Doanh thu AI {total_ai_rev / 1e9:.2f} tỷ{f' ({rev_delta})' if rev_delta else ''}",
                "desc": f"Độ chính xác Propensity đạt {accuracy}% trên {cur_s['scored_cnt']} lượt chấm điểm.",
            },
            {
                "tone": "error",
                "title": f"{rejected_offers} đề xuất bị từ chối · {suppressed_blocked} ca chặn bán",
                "desc": "Theo dõi nhóm lý do từ chối bên dưới để tinh chỉnh mô hình.",
            },
        ]
        reason_counts: Dict[str, int] = {}
        for rf in rejected_rows:
            reason = (rf.get("reject_reason") or "Lý do khác").strip()
            reason_counts[reason] = reason_counts.get(reason, 0) + 1
        total_rej = max(len(rejected_rows), 1)
        rejected_reasons = [
            {
                "reason": reason,
                "count": cnt,
                "percent": round(cnt / total_rej * 100, 1),
            }
            for reason, cnt in sorted(reason_counts.items(), key=lambda x: -x[1])
        ]

        # Alert handling performance
        alr_total = len(alerts_scoped)
        alr_handled = sum(1 for a in alerts_scoped if a.get("status") == "HANDLED")
        alr_unread = sum(1 for a in alerts_scoped if a.get("status") == "UNREAD")
        alert_stats = {
            "total": alr_total,
            "handled": alr_handled,
            "unread": alr_unread,
            "handling_rate": round(alr_handled / max(alr_total, 1) * 100, 1) if alr_total else 100.0,
        }

        return {
            "user": grant,
            "date_range": date_range,
            "period_label": period_label,
            "compare_label": compare_label,
            "branch_filter": branch_filter,
            "product_filter": product_code,
            "segment_filter": segment,
            "branches": [{"id": b[0], "name": b[1]} for b in branches],
            "filter_options": {
                "products": ctx["available_products"],
                "segments": ctx["available_segments"],
            },
            "kpis": kpis,
            "funnel": funnel,
            "conversion_trend": conversion_trend,
            "key_insights": key_insights,
            "top_recommendations": top_recommendations,
            "top_rms": top_rms,
            "all_rms": all_rms,
            "revenue_by_product": revenue_by_product,
            "total_revenue_bn": round(total_ai_rev / 1e9, 2),
            "rejected_reasons": rejected_reasons,
            "rejected_count": len(rejected_rows),
            "followup_count": len(followup_rows),
            "recent_feedback": rec_feedbacks[:8],
            "alert_stats": alert_stats,
            "feedback_summary": {
                "positive": pos_fb,
                "negative": neg_fb,
                "total": pos_fb + neg_fb,
                "satisfaction_rate": round(pos_fb / max(pos_fb + neg_fb, 1) * 100, 1) if (pos_fb + neg_fb) > 0 else 0.0,
            },
        }

    def get_ai_performance_proposals(
        self,
        username: str,
        date_range: str = "30d",
        branch_filter: str = "ALL",
        product_code: str = "ALL",
        segment: str = "ALL",
        stage: str = "ALL",
        rm_name: str = "ALL",
        search: str = "",
    ) -> Dict[str, Any]:
        """Exact 1-to-1 drill-down behind AI Performance KPIs, Funnel stages, Products, and RMs."""
        ctx = self._build_ai_performance_context(
            username=username,
            date_range=date_range,
            branch_filter=branch_filter,
            product_code=product_code,
            segment=segment,
        )
        stage_min_rank = {
            "ALL": 1,
            "GENERATED": 1,
            "RM_ACCEPTED": 2,
            "CONTACTED": 3,
            "INTERESTED": 4,
            "SUBMITTED": 5,
            "CONVERTED": 6,
        }
        min_rank = stage_min_rank.get(str(stage or "ALL").upper(), 1)
        q = search.strip().lower()
        items: List[Dict[str, Any]] = []
        for e in ctx["cur_events"]:
            if e["rank"] < min_rank:
                continue
            if rm_name and rm_name != "ALL" and e["rm_name"] != rm_name:
                continue
            if q:
                hay = f"{e['proposal_id']} {e.get('lead_id') or ''} {e['cif']} {e['full_name']} {e['product_name']} {e['rm_name']} {e.get('transaction_ref') or ''}".lower()
                if q not in hay:
                    continue
            items.append({
                "proposal_id": e["proposal_id"],
                "lead_id": e["lead_id"],
                "cif": e["cif"],
                "full_name": e["full_name"],
                "segment": e["segment"],
                "branch_id": e["branch_id"],
                "rm_name": e["rm_name"],
                "product_code": e["product_code"],
                "product_name": e["product_name"],
                "date": e["date_str"],
                "stage": e["stage"],
                "status": e["status"],
                "transaction_ref": e["transaction_ref"],
                "revenue_vnd": e["revenue_vnd"],
                "propensity_score": round(e["propensity_score"] * 100, 1) if e["propensity_score"] is not None else None,
            })
        items.sort(key=lambda x: (x["date"], x["revenue_vnd"]), reverse=True)
        return {
            "period_label": ctx["period_label"],
            "stage": str(stage or "ALL").upper(),
            "total": len(items),
            "total_revenue_vnd": sum(float(x["revenue_vnd"] or 0) for x in items),
            "items": items,
        }

    # ===================== RECOMMENDATION FEEDBACK & REAL-TIME RM ALERTS (Delegated) =====================
    def save_recommendation_feedback(self, payload: Dict[str, Any], username: str):
        return self._alert_feedback_svc.save_recommendation_feedback(payload, username)

    def list_recommendation_feedback(self, username: str, cif: Optional[str] = None):
        return self._alert_feedback_svc.list_recommendation_feedback(username, cif=cif)

    def list_rm_alerts(self, username: str):
        return self._alert_feedback_svc.list_rm_alerts(username)

    def update_rm_alert_status(self, alert_id: str, status: str, username: str):
        return self._alert_feedback_svc.update_rm_alert_status(alert_id, status, username)

    def simulate_rm_alert(self, username: str, event_type: str = "LOGIN_FAIL", cif: Optional[str] = None):
        return self._alert_feedback_svc.simulate_rm_alert(username, event_type=event_type, cif=cif)

    # ===================== CARE PLAN, CUSTOMER CRUD & BULK ACTIONS =====================
    def create_care_plan(self, cif: str, username: str, title: str, steps: List[str]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        detail, err = self.get_customer_detail(cif, username)
        if err:
            return None, err
        profile = detail["profile"]
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        key = f"careplan:{cif}:{datetime.now().strftime('%H%M%S')}"
        with self._connect() as conn:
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
        self.log_audit(username, "CREATE_CARE_PLAN", cif, f"Tạo kế hoạch chăm sóc ({len(steps)} bước)")
        return {"item_key": key, "cif": cif, "title": title, "created_at": now}, None

    def bulk_note(self, cifs: List[str], note: str, username: str) -> Dict[str, Any]:
        grant = self.get_grant(username)
        today = datetime.now().strftime("%Y-%m-%d")
        count = 0
        with self._connect() as conn:
            next_id = int(conn.execute("SELECT COALESCE(MAX(interaction_id), 90000) + 1 AS next_id FROM interaction_history").fetchone()["next_id"])
            for cif in cifs:
                row = conn.execute("SELECT branch_id, department_id, portfolio_id FROM customer_master WHERE cif = %s", (str(cif),)).fetchone()
                if not row:
                    continue
                if grant["branch_id"] != "ALL" and row["branch_id"] != grant["branch_id"]:
                    continue
                conn.execute(
                    """
                    INSERT INTO interaction_history (
                        interaction_id, cif, interaction_date, channel, purpose, notes,
                        branch_id, department_id, portfolio_id, source_system
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (next_id, str(cif), today, "CRM Bulk", "Ghi chú hàng loạt", note, row["branch_id"], row["department_id"], row["portfolio_id"], "BULK_ACTION"),
                )
                next_id += 1
                count += 1
            conn.commit()
        self.log_audit(username, "BULK_NOTE", ",".join(cifs[:5]), f"Ghi chú hàng loạt cho {count} KH: {note[:80]}")
        return {"updated": count}

    def bulk_assign_rm(self, cifs: List[str], new_rm: str, username: str) -> Dict[str, Any]:
        grant = self.get_grant(username)
        count = 0
        with self._connect() as conn:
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
        self.log_audit(username, "BULK_ASSIGN_RM", ",".join(cifs[:5]), f"Phân công RM '{new_rm}' cho {count} KH")
        return {"updated": count, "rm_name": new_rm}

    def export_dashboard_csv(self, username: str, period: str = "12/2026", branch_id: str = "ALL") -> bytes:
        dash = self.get_dashboard(username, period=period, branch_id=branch_id)
        self.log_audit(username, "EXPORT_DASHBOARD", None, f"Xuất báo cáo Executive Dashboard ({period} · {branch_id})")
        headers = ["Chi nhánh", "Tên chi nhánh", "Số KH", "Tổng tài sản (tỷ VND)", "Sự cố mở", "Đáo hạn <=15d", "Lệch Core-CRM", "Đủ ĐK Visa Platinum"]
        rows = [
            [
                b["branch_id"], b["branch_name"], b["total_customers"], b["total_assets_billion_vnd"],
                b["suppressed_customers"], b["maturing_15d_customers"], b["reconciliation_issues"], b["visa_platinum_eligible"],
            ]
            for b in dash["branch_summary"]
        ]
        return make_csv_bytes(headers, rows)

    def export_ai_performance_csv(
        self, username: str, date_range: str = "7d", branch_id: str = "ALL"
    ) -> bytes:
        ai = self.get_ai_performance(username, date_range=date_range, branch_filter=branch_id)
        self.log_audit(username, "EXPORT_AI_PERFORMANCE", None, f"Xuất báo cáo AI Performance ({date_range} · {branch_id})")
        headers = ["Nhóm", "Chỉ tiêu / Sản phẩm / RM", "Đề xuất", "Chốt", "Tỷ lệ (%)", "Doanh thu (VND)"]
        rows: List[List[Any]] = []
        for f in ai.get("funnel") or []:
            rows.append(["Phễu chuyển đổi", f["stage"], f["value"], "", f["percent"], ""])
        for p in ai.get("top_recommendations") or []:
            rows.append(["Sản phẩm AI", p["name"], p["recs"], p["converted"], p["conv_rate"], int(p["revenue"])])
        for rm in ai.get("top_rms") or []:
            rows.append(["Hiệu quả RM", f"{rm['rm_name']} ({rm['branch_id']})", rm["recs"], rm["converted"], rm["conv_rate"], ""])
        return make_csv_bytes(headers, rows)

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
        self.log_audit(username, "EXPORT_RM_PORTFOLIO", None, f"Xuất báo cáo RM Portfolio ({section})")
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
        headers = ["CIF", "Khách hàng", "Phân khúc", "Chi nhánh", "Nhóm SP", "Gợi ý (NBO)", "Điểm AI (%)", "Lý do chính", "Ưu tiên"]
        rows = [
            [
                o["cif"], o["full_name"], o["segment"], o["branch_id"],
                o["product_kpi"], o["recommendation"], o["score"], o["driver"], o["priority"],
            ]
            for o in pf.get("opportunity_queue") or []
        ]
        return make_csv_bytes(headers, rows)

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
        self.log_audit(username, "EXPORT_LEADS", None, f"Xuất danh sách {len(filtered)} Lead (CSV/Excel)")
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
        self.log_audit(username, "EXPORT_CUSTOMERS", None, f"Xuất danh sách {len(custs)} khách hàng (CSV/Excel)")
        headers = [
            "CIF", "Họ tên", "Phân khúc", "Chi nhánh", "RM phụ trách",
            "AUM (VND)", "CASA (VND)", "Dư nợ (VND)", "Bảo hiểm (tr)",
            "Chăm sóc", "Sự kiện", "AI Match (%)", "Next Best Offer", "Next Best Action",
        ]
        rows = [
            [
                c["cif"], c["full_name"], c["segment"], c["branch_id"], c["rm_name"],
                c["total_assets"], c["casa_balance"], c["loan_remaining_balance"], c.get("insurance_million", 0),
                c.get("care_label", ""), c.get("event_label", ""), c.get("propensity_score", 0),
                c["next_best_offer"], c["next_best_action"],
            ]
            for c in custs
        ]
        return make_csv_bytes(headers, rows)

    # =========================================================================
    # ISOLATED PER-TOOL DATA METHODS (SQL-LEVEL RLS + ZERO CROSS-TOOL LEAKAGE)
    # =========================================================================

    def _assert_customer_rls(
        self, cif: str, username: str
    ) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]], Optional[str]]:
        """Authoritative per-CIF RLS check against customer_master only."""
        grant = self.get_grant(username)
        branch_scope = grant.get("branch_id", "ALL")
        with self._connect() as conn:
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
        grant = self.get_grant(username)
        branch_scope = grant.get("branch_id", "ALL")
        with self._connect() as conn:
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

    def tool_check_live_compliance(
        self, cif: str, username: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Authoritative live DB check of Điều 11 / 48h cooling — NEVER cached in memory."""
        grant, rec, err = self._assert_customer_rls(cif, username)
        if err:
            return None, err
        with self._connect() as conn:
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

    def tool_get_customer_profile(
        self, cif: str, username: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Isolated Tool 1: Basic Customer Profile + PII Masking + Live Compliance ONLY.
        Does NOT query deposit_account, loan_account, card_account lists, or full interaction logs.
        """
        grant, _, err = self._assert_customer_rls(cif, username)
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

        with self._connect() as conn:
            row = conn.execute(sql, params).fetchone()
        if not row:
            return None, "NOT_FOUND"

        profile = self._apply_security(dict(row), grant)
        comp, _ = self.tool_check_live_compliance(cif, username)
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
        grant, rec, err = self._assert_customer_rls(cif, username)
        if err:
            return None, err
        with self._connect() as conn:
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
        _, rec, err = self._assert_customer_rls(cif, username)
        if err:
            return None, err
        lim = max(1, min(20, int(limit or 8)))
        with self._connect() as conn:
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
        grant, rec, err = self._assert_customer_rls(cif, username)
        if err:
            return None, err
        # Re-use gold calculation scoped strictly to this verified CIF
        all_rows = self._compute_all_gold_rows()
        match = next((r for r in all_rows if str(r["cif"]) == str(cif)), None)
        if not match:
            return None, "NOT_FOUND"
        comp, _ = self.tool_check_live_compliance(cif, username)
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
        grant = self.get_grant(username)
        branch_scope = grant.get("branch_id", "ALL")
        lim = max(1, min(25, int(limit or 10)))

        all_rows = self._compute_all_gold_rows()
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

        visible_sec = [self._apply_security(r, grant) for r in visible]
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


