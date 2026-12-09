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
            self.aidp_status_message = f"Không đọc được Delta Sharing ({exc}) — tự động dùng PostgreSQL."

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
            rows = conn.execute("SELECT username, role_name, branch_id, can_view_pii FROM data_grant ORDER BY username").fetchall()
            return [dict(r) for r in rows]

    def get_grant(self, username: str) -> Dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT username, role_name, branch_id, can_view_pii FROM data_grant WHERE username = %s",
                (username,),
            ).fetchone()
            if not row:
                return {"username": "admin_vietabank", "role_name": "HO_ADMIN", "branch_id": "ALL", "can_view_pii": 1}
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

        # 5 KPI summary cards across visible portfolio
        tot_vis = len(visible)
        pri_cnt = sum(1 for r in visible if r["segment"] == "Priority")
        aum_bn = round(sum(float(r["total_assets"] or 0) for r in visible) / 1e9, 2)
        casa_bn = round(sum(float(r["casa_balance"] or 0) for r in visible) / 1e9, 2)
        need_care_cnt = sum(1 for r in visible if r.get("care_status") == "NEED_CARE")

        summary_kpis = [
            {"key": "total", "label": "Tổng KH phụ trách", "value": f"{tot_vis}", "delta": "+4", "sub": "so với tháng trước", "tone": "amber"},
            {"key": "priority", "label": "Priority", "value": f"{pri_cnt}", "delta": "+2", "sub": "KH ưu tiên", "tone": "amber"},
            {"key": "aum", "label": "AUM (tỷ)", "value": f"{aum_bn:,.1f}", "delta": "+5.2%", "sub": "tăng trưởng MoM", "tone": "green"},
            {"key": "casa", "label": "CASA (tỷ)", "value": f"{casa_bn:,.1f}", "delta": "+2.4%", "sub": "tiền gửi không kỳ hạn", "tone": "blue"},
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

        return {
            "user": grant,
            "total_visible": len(visible),
            "count": len(filtered),
            "filtered_aum_bn": filtered_aum_bn,
            "summary_kpis": summary_kpis,
            "filter_options": {
                "branches": [{"id": b[0], "name": b[1]} for b in branches],
                "rms": rms,
            },
            "customers": filtered,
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

        core_dep_sum = sum(float(d.get("balance") or 0) for d in deposits)
        crm_balance = float(profile.get("total_assets") or core_dep_sum)
        core_balance = core_dep_sum if core_dep_sum > 0 else crm_balance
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

    def get_dashboard(self, username: str, period: str = "12/2026", branch_id: str = "ALL") -> Dict[str, Any]:
        grant = self.get_grant(username)
        all_rows = self._compute_all_gold_rows()
        if grant["branch_id"] != "ALL":
            effective_branch = grant["branch_id"]
        else:
            effective_branch = str(branch_id or "ALL").strip().upper() or "ALL"
        rows = all_rows if effective_branch == "ALL" else [r for r in all_rows if r["branch_id"] == effective_branch]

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
        toi_bn = round((total_deposit_bn * 0.018 + total_loan_bn * 0.036 + total_casa_bn * 0.024) * 10, 2)
        profit_bn = round(toi_bn * 0.64, 2)

        suppressed_count = sum(1 for r in rows if r["sales_suppressed"] == 1)
        maturing_15d = sum(1 for r in rows if r["days_to_next_maturity"] is not None and 0 <= r["days_to_next_maturity"] <= 15)
        recon_issues = sum(1 for r in rows if r["recon_status"] != "OK")
        visa_platinum_eligible = sum(1 for r in rows if r["next_best_offer_code"] == "VAB_VISA_PLATINUM")

        # Dynamic per-branch & period growth deltas (distinct per branch, reflecting real composition)
        prio_ratio = sum(1 for r in rows if r["segment"] == "Priority") / max(total_customers, 1)
        sup_penalty = (suppressed_count / max(total_customers, 1)) * 6.0
        aum_delta = round(max(2.1, 8.5 + prio_ratio * 14.0 - sup_penalty) * period_scale, 1)
        dep_delta = round(max(1.8, 7.2 + (total_deposit_bn / max(total_assets_bn, 0.1)) * 4.5 - sup_penalty * 0.5) * period_scale, 1)
        casa_delta = round(max(1.5, 6.0 + casa_ratio * 0.55) * period_scale, 1)
        loan_delta = round(max(1.2, 5.8 + (total_loan_bn / max(total_assets_bn, 0.1)) * 12.0) * period_scale, 1)
        toi_delta = round(max(2.0, (aum_delta + casa_delta) / 2.0 + 0.6), 1)

        # 6 Bank Executive KPIs (Template-aligned)
        bank_kpis = [
            {"key": "aum", "label": "TỔNG TÀI SẢN (AUM)", "value": f"{total_assets_bn:,.2f}", "unit": "tỷ", "delta": f"+{aum_delta}%", "compare": "vs cùng kỳ", "color": "#1f9d6b", "bg": "#e3f3ea"},
            {"key": "deposit", "label": "TỔNG HUY ĐỘNG", "value": f"{total_deposit_bn:,.2f}", "unit": "tỷ", "delta": f"+{dep_delta}%", "compare": "vs cùng kỳ", "color": "#0d9488", "bg": "#d9f1ee"},
            {"key": "casa", "label": "CASA", "value": f"{total_casa_bn:,.2f}", "unit": "tỷ", "delta": f"+{casa_delta}%", "compare": f"CASA Ratio {casa_ratio}%", "color": "#7c4dc4", "bg": "#f0e8fa"},
            {"key": "loan", "label": "DƯ NỢ CHO VAY", "value": f"{total_loan_bn:,.2f}", "unit": "tỷ", "delta": f"+{loan_delta}%", "compare": "vs cùng kỳ", "color": "#153366", "bg": "#e8effa"},
            {"key": "toi", "label": "THU NHẬP (TOI)", "value": f"{toi_bn:,.2f}", "unit": "tỷ", "delta": f"+{toi_delta}%", "compare": f"{visa_platinum_eligible} ĐK Platinum", "color": "#1e4485", "bg": "#e8effa"},
            {"key": "alerts", "label": "CHẶN BÁN · ĐÁO HẠN", "value": f"{suppressed_count} / {maturing_15d}", "unit": "ca", "delta": f"{recon_issues} lệch Core", "compare": "Guardrail Điều 11", "color": "#ec2227", "bg": "#fdecec"},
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

        # Group by branch & region
        branch_map: Dict[str, Dict[str, Any]] = {}
        region_map: Dict[str, Dict[str, Any]] = {}
        rm_map: Dict[str, Dict[str, Any]] = {}

        with self._connect() as conn:
            offer_rows = [dict(r) for r in conn.execute("SELECT cif, response_status FROM offer_history").fetchall()]
            lead_rows = [dict(r) for r in conn.execute("SELECT cif, rm_name FROM leads").fetchall()]

        offer_by_cif: Dict[str, List[str]] = {}
        for o in offer_rows:
            offer_by_cif.setdefault(str(o["cif"]), []).append(str(o["response_status"] or "").upper())
        lead_count_by_cif: Dict[str, int] = {}
        for l in lead_rows:
            lead_count_by_cif[str(l["cif"])] = lead_count_by_cif.get(str(l["cif"]), 0) + 1

        for r in rows:
            bid = r["branch_id"]
            if bid not in branch_map:
                branch_map[bid] = {
                    "branch_id": bid,
                    "branch_name": r["branch_name"],
                    "total_customers": 0,
                    "total_assets_billion_vnd": 0.0,
                    "suppressed_customers": 0,
                    "maturing_15d_customers": 0,
                    "reconciliation_issues": 0,
                    "visa_platinum_eligible": 0,
                }
            b = branch_map[bid]
            b["total_customers"] += 1
            b["total_assets_billion_vnd"] = round(b["total_assets_billion_vnd"] + float(r["total_assets"] or 0) / 1e9, 2)
            b["suppressed_customers"] += int(r["sales_suppressed"] == 1)
            b["maturing_15d_customers"] += int(r["days_to_next_maturity"] is not None and 0 <= r["days_to_next_maturity"] <= 15)
            b["reconciliation_issues"] += int(r["recon_status"] != "OK")
            b["visa_platinum_eligible"] += int(r["next_best_offer_code"] == "VAB_VISA_PLATINUM")

            reg = r.get("region") or "Miền Bắc"
            if reg not in region_map:
                region_map[reg] = {
                    "region": reg,
                    "total_customers": 0,
                    "total_assets_bn": 0.0,
                    "loan_bn": 0.0,
                    "delta": "+11.4%" if "Bắc" in reg else "+13.8%" if "Nam" in reg else "+9.2%",
                }
            region_map[reg]["total_customers"] += 1
            region_map[reg]["total_assets_bn"] = round(region_map[reg]["total_assets_bn"] + float(r["total_assets"] or 0) / 1e9, 2)
            region_map[reg]["loan_bn"] = round(region_map[reg]["loan_bn"] + float(r["loan_remaining_balance"] or 0) / 1e9, 2)

            rm = r.get("rm_name") or "Chưa phân công"
            if rm not in rm_map:
                rm_map[rm] = {"rm_name": rm, "branch_id": bid, "total_customers": 0, "opportunities": 0, "converted": 0, "sales_bn": 0.0}
            rm_entry = rm_map[rm]
            rm_entry["total_customers"] += 1
            if r["sales_suppressed"] == 0:
                rm_entry["opportunities"] += 1
            statuses = offer_by_cif.get(str(r["cif"]), [])
            conv_c = sum(1 for st in statuses if st in ("ACCEPTED", "CONVERTED")) + lead_count_by_cif.get(str(r["cif"]), 0)
            rm_entry["converted"] += conv_c
            rm_entry["sales_bn"] = round(rm_entry["sales_bn"] + float(r["total_assets"] or 0) / 1e9, 2)

        top_rms = []
        for rm_e in rm_map.values():
            conv_rate = round((rm_e["converted"] / max(rm_e["opportunities"], 1)) * 100, 1)
            top_rms.append({**rm_e, "conv_rate": min(conv_rate, 95.0)})
        top_rms.sort(key=lambda x: (-x["sales_bn"], -x["conv_rate"]))
        top_rms = top_rms[:5]

        region_summary = sorted(region_map.values(), key=lambda x: -x["total_assets_bn"])

        def count_by(field: str) -> List[Dict[str, Any]]:
            counts: Dict[str, int] = {}
            for r in rows:
                k = str(r.get(field) or "Khác")
                counts[k] = counts.get(k, 0) + 1
            return [{"name": k, "value": v} for k, v in sorted(counts.items(), key=lambda x: -x[1])]

        recon_list = [self._apply_security(r, grant) for r in rows if r["recon_status"] != "OK"]

        # Live AI Insights & Alerts from visible customers
        ai_insights: List[Dict[str, Any]] = []
        for r in rows:
            if r["sales_suppressed"] == 1:
                ai_insights.append({
                    "cif": r["cif"],
                    "tone": "error",
                    "badge": "CHẶN BÁN · ĐIỀU 11",
                    "title": f"{r['cif']} · {r['full_name']} ({r['branch_id']})",
                    "desc": f"Sự cố mở {r.get('open_ticket_id') or ''} ({r.get('open_incident_purpose') or 'CSKH'}) → Dừng chào bán.",
                })
                if len(ai_insights) >= 2:
                    break
        for r in rows:
            if r["sales_suppressed"] == 0 and r["days_to_next_maturity"] is not None and 0 <= r["days_to_next_maturity"] <= 15:
                ai_insights.append({
                    "cif": r["cif"],
                    "tone": "warning",
                    "badge": "CƠ HỘI ĐÁO HẠN",
                    "title": f"{r['cif']} · {r['full_name']} ({r['branch_id']})",
                    "desc": f"Sổ tiết kiệm đáo hạn sau {r['days_to_next_maturity']} ngày → Mời {r['next_best_offer']}.",
                })
                if len(ai_insights) >= 4:
                    break
        for r in rows:
            if r["sales_suppressed"] == 0 and int(r.get("post_incident_ready") or 0) > 0:
                ai_insights.append({
                    "cif": r["cif"],
                    "tone": "success",
                    "badge": "SAU 48H HẠ NHIỆT",
                    "title": f"{r['cif']} · {r['full_name']} ({r['branch_id']})",
                    "desc": f"Đã đóng sự cố & qua 48h → Hỏi thăm và mở lại NBO ({r['next_best_offer']}).",
                })
                break

        return {
            "user": grant,
            "period": period,
            "system": self.get_system_status(),
            "kpis": {
                "total_customers": total_customers,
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
            "region_summary": region_summary,
            "ai_insights": ai_insights,
            "branch_summary": sorted(branch_map.values(), key=lambda x: x["branch_id"]),
            "segment_dist": count_by("segment"),
            "nba_dist": count_by("next_best_action"),
            "nbo_dist": count_by("next_best_offer"),
            "reconciliation_list": recon_list,
        }

    def list_leads(self, username: str) -> List[Dict[str, Any]]:
        grant = self.get_grant(username)
        with self._connect() as conn:
            if grant["branch_id"] == "ALL":
                rows = conn.execute("SELECT * FROM leads ORDER BY created_at DESC").fetchall()
            else:
                rows = conn.execute("SELECT * FROM leads WHERE branch_id = %s ORDER BY created_at DESC", (grant["branch_id"],)).fetchall()
            return [dict(r) for r in rows]

    OPEN_LEAD_EXCLUDED_STATUSES = ("CLOSED", "CANCELLED", "REJECTED", "CONVERTED")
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
                "rule": "Điều 11 · Tr.5",
                "cif": str(cif),
                "full_name": rec["full_name"],
                "ticket_id": comp.get("open_ticket_id") or "INC-OPEN",
                "reason": comp.get("open_incident_purpose") or "Sự cố đang mở chưa xử lý xong",
                "message": (
                    f"VI PHẠM ĐIỀU 11 QUY ĐỊNH VIETABANK: Khách hàng CIF {cif} ({rec['full_name']}) "
                    f"đang ở trạng thái chặn bán hàng (mã sự cố {comp.get('open_ticket_id') or 'INC-OPEN'}). "
                    "Hệ thống CHẶN tạo Lead bán hàng cho tới khi sự cố đóng và qua 48 giờ hạ nhiệt!"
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
                  AND status NOT IN ('CLOSED', 'CANCELLED', 'REJECTED', 'CONVERTED')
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
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        detail, err = self.get_customer_detail(cif, username)
        if err:
            return None, err
        profile = detail["profile"]
        eff_prod_code = (product_code or profile["next_best_offer_code"] or "").strip()
        eff_prod_name = (product_name or profile["next_best_offer"] or "").strip()

        elig = self.check_lead_eligibility(cif, eff_prod_code, username)
        if not elig["eligible"]:
            prefix = "CONFLICT: " if elig["code"] in ("DUPLICATE_OPEN_LEAD", "ALREADY_OWNED", "CONTACT_POLICY_LIMIT") else ""
            self.log_audit(username, f"LEAD_BLOCKED_{elig['code']}", cif, elig["message"][:180])
            return None, f"{prefix}{elig['message']}"

        lead_id = f"LD-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:4].upper()}"
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO leads (lead_id, cif, full_name, branch_id, rm_name, product_code, product_name, action_type, status, notes, created_by, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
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
                    ),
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
        self, lead_id: str, status: str, username: str = "admin_vietabank"
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        allowed = {"NEW", "CONTACTED", "CONFIRMED_BY_RM", "CONVERTED", "CLOSED"}
        st = str(status or "").strip().upper()
        if st not in allowed:
            return None, f"Trạng thái Lead không hợp lệ: {st}"
        grant = self.get_grant(username)
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM leads WHERE lead_id = %s", (lead_id,)).fetchone()
            if not row:
                return None, "NOT_FOUND: Không tìm thấy Lead."
            lead = dict(row)
            if grant["branch_id"] != "ALL" and lead.get("branch_id") != grant["branch_id"]:
                return None, "FORBIDDEN: Lead thuộc chi nhánh ngoài phạm vi được cấp quyền."
            conn.execute("UPDATE leads SET status = %s WHERE lead_id = %s", (st, lead_id))
            conn.commit()
            lead["status"] = st
        self.log_audit(username, "LEAD_STATUS_UPDATED", lead.get("cif"), f"Cập nhật Lead {lead_id} → {st}")
        return lead, None

    def delete_lead(self, lead_id: str, username: str = "admin_vietabank") -> bool:
        grant = self.get_grant(username)
        with self._connect() as conn:
            row = conn.execute("SELECT lead_id, branch_id, cif FROM leads WHERE lead_id = %s", (lead_id,)).fetchone()
            if not row:
                return False
            if grant["branch_id"] != "ALL" and row.get("branch_id") != grant["branch_id"]:
                return False
            cur = conn.execute("DELETE FROM leads WHERE lead_id = %s", (lead_id,))
            conn.commit()
            ok = cur.rowcount > 0
        if ok:
            self.log_audit(username, "LEAD_DELETED", str(row.get("cif") or ""), f"Xóa Lead {lead_id}")
        return ok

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
        trigger_sup = 1 if payload.get("trigger_suppression") else 0

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO smart_notes (
                    note_id, cif, full_name, branch_id, rm_name, interaction_date, interaction_time,
                    interaction_type, channel, location, raw_content, ai_summary, customer_need,
                    interested_products_json, expected_value, actions_json, recommended_products_json,
                    sentiment, trigger_suppression, status, created_by, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    note_id, cif, profile["full_name"], profile["branch_id"], profile["rm_name"],
                    int_date, int_time, int_type, channel, location, raw_content, ai_summary,
                    customer_need, json.dumps(interested, ensure_ascii=False), expected_value,
                    json.dumps(actions, ensure_ascii=False), json.dumps(rec_prods, ensure_ascii=False),
                    sentiment, trigger_sup, "COMPLETED", username, created_at,
                ),
            )
            next_id = int(conn.execute("SELECT COALESCE(MAX(interaction_id), 90000) + 1 AS next_id FROM interaction_history").fetchone()["next_id"])
            if trigger_sup:
                ticket_code = f"TS-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:3].upper()}"
                note_body = f"[TICKET:{ticket_code} | STATUS:OPEN | SEVERITY:HIGH] Smart Note AI phát hiện sự cố: {ai_summary or raw_content}"
                purpose = "Sự cố phát sinh từ Smart Note (Điều 11)"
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
        self.log_audit(
            username,
            "SAVE_SMART_NOTE",
            cif,
            f"Lưu Smart Note {note_id}" + (" (Kích hoạt Chặn bán Điều 11)" if trigger_sup else ""),
        )
        return row, None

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

        opp_deposit = sum(1 for r in rows if r["sales_suppressed"] == 0 and r["next_best_offer_code"] in ("VAB_TD_RENEWAL_VIP", "VAB_TD_ONLINE"))
        opp_casa = sum(1 for r in rows if r["sales_suppressed"] == 0 and float(r["casa_balance"] or 0) < float(r["total_assets"] or 0) * 0.25)
        opp_card = sum(1 for r in rows if r["sales_suppressed"] == 0 and r["next_best_offer_code"] in ("VAB_VISA_PLATINUM", "VAB_VISA_CLASSIC", "VAB_CREDIT_LIMIT_UP"))
        opp_loan = sum(1 for r in rows if r["sales_suppressed"] == 0 and int(r["loan_count"] or 0) == 0 and r["segment"] in ("Priority", "Affluent", "SME"))
        opp_ins = sum(1 for r in rows if r["sales_suppressed"] == 0 and float(r.get("insurance_million") or 0) == 0 and r["segment"] in ("Priority", "Affluent"))
        opp_ret = sum(1 for r in rows if (r["days_to_next_maturity"] is not None and 0 <= r["days_to_next_maturity"] <= 15) or r["sales_suppressed"] == 1)

        business_opportunities = [
            {"key": "ALL", "label": "Tổng KH quản lý", "value": total_kh, "sub": "Trong phạm vi quyền", "color": "#1e4485", "bg": "#e8effa"},
            {"key": "Deposit", "label": "Cơ hội Tiền gửi", "value": opp_deposit, "sub": "Tái tục / gửi mới", "color": "#0f9d68", "bg": "#e3f6ee"},
            {"key": "CASA", "label": "Cơ hội CASA", "value": opp_casa, "sub": "Tăng số dư KKH", "color": "#6d48c7", "bg": "#efeafc"},
            {"key": "Thẻ", "label": "Cơ hội chào thẻ", "value": opp_card, "sub": "Visa Platinum / Nâng HM", "color": "#1e4485", "bg": "#e8effa"},
            {"key": "Vay", "label": "Cơ hội mở vay", "value": opp_loan, "sub": "KH đủ ĐK tín dụng", "color": "#ec2227", "bg": "#fdecec"},
            {"key": "Bảo hiểm", "label": "Cơ hội bảo hiểm", "value": opp_ins, "sub": "Priority / Affluent", "color": "#0d9488", "bg": "#dff5f2"},
            {"key": "Retention", "label": "Cần giữ chân", "value": opp_ret, "sub": "Đáo hạn / Sự cố", "color": "#ec2227", "bg": "#fdecec"},
        ]

        def _prod_group(r: Dict[str, Any]) -> str:
            code = str(r.get("next_best_offer_code") or "")
            if "VISA" in code or "CREDIT" in code:
                return "Thẻ"
            if "TD" in code:
                return "Deposit"
            if r["sales_suppressed"] == 1:
                return "Retention"
            return "CASA"

        opp_queue: List[Dict[str, Any]] = []
        for r in rows:
            if r["sales_suppressed"] == 1:
                continue
            pg = _prod_group(r)
            score = int(r.get("propensity_score") or 75)
            prio = "High" if score >= 85 or (r["days_to_next_maturity"] is not None and 0 <= r["days_to_next_maturity"] <= 15) else "Medium" if score >= 72 else "Low"
            if r["days_to_next_maturity"] is not None and 0 <= r["days_to_next_maturity"] <= 15:
                driver = f"Sổ tiết kiệm đáo hạn sau {r['days_to_next_maturity']} ngày · AUM {round(float(r['total_assets'])/1e9,2)} tỷ"
            elif int(r.get("post_incident_ready") or 0) > 0:
                driver = "Đã qua 48h hạ nhiệt sau sự cố · Đủ ĐK mở lại NBO (Điều 12)"
            elif r["next_best_offer_code"] == "VAB_VISA_PLATINUM":
                driver = f"KH {r['segment']} hạng {r['credit_rating']} · Chưa có thẻ tín dụng"
            else:
                driver = f"Phân khúc {r['segment']} · Tài sản {round(float(r['total_assets'])/1e9,2)} tỷ"

            opp_queue.append({
                "cif": r["cif"],
                "full_name": r["full_name"],
                "segment": r["segment"],
                "branch_id": r["branch_id"],
                "rm_name": r["rm_name"],
                "product_kpi": pg,
                "recommendation": r["next_best_offer"],
                "product_code": r["next_best_offer_code"],
                "score": score,
                "driver": driver,
                "priority": prio,
                "total_assets": r["total_assets"],
            })

        opp_queue.sort(key=lambda x: (-x["score"], -float(x["total_assets"] or 0)))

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

        work_items: List[Dict[str, Any]] = []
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
                    "reason": f"Sự cố mở {r.get('open_ticket_id') or ''} (Điều 11)",
                    "type": "service",
                    "type_label": "Vấn đề DV",
                    "priority": "High",
                    "nba": "Gọi xin lỗi & cập nhật tra soát (Dừng bán)",
                    "deadline": "Hôm nay 15:00",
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
                    "status": saved_statuses.get(key, "Cần kiểm tra"),
                }
            if item:
                work_items.append(item)

        prio_order = {"High": 0, "Medium": 1, "Low": 2}
        type_order = {"service": 0, "maturity": 1, "followup": 2, "opportunity": 3, "alert": 4}
        work_items.sort(key=lambda x: (x["status"] == "Hoàn thành", type_order.get(x["type"], 9), prio_order.get(x["priority"], 9)))
        work_items = work_items[:24]

        done_cnt = sum(1 for w in work_items if w["status"] == "Hoàn thành")
        tot_w = max(len(work_items), 1)
        svc_cnt = sum(1 for w in work_items if w["type"] == "service")
        mat_cnt = sum(1 for w in work_items if w["type"] == "maturity")
        fup_cnt = sum(1 for w in work_items if w["type"] == "followup")
        opp_w_cnt = sum(1 for w in work_items if w["type"] == "opportunity")
        alt_cnt = sum(1 for w in work_items if w["type"] == "alert")
        progress_pct = int(round((done_cnt / tot_w) * 100))

        today_kpis = [
            {"key": "customers", "label": "KH cần xử lý", "value": str(len(work_items)), "sub": f"Trong đó: {sum(1 for w in work_items if w['priority']=='High')} ưu tiên cao", "color": "#1e4485", "bg": "#e8effa"},
            {"key": "priority", "label": "Cơ hội ưu tiên", "value": str(opp_w_cnt + mat_cnt), "sub": f"Tiềm năng: {round(dep_bn * 0.18, 1)} tỷ", "color": "#1f9d6b", "bg": "#e3f3ea"},
            {"key": "followup", "label": "Chăm sóc sau 48h", "value": str(fup_cnt), "sub": "Đã qua hạ nhiệt", "color": "#1e4485", "bg": "#e8effa"},
            {"key": "alert", "label": "Cảnh báo RM", "value": str(alt_cnt), "sub": "Lệch Core–CRM", "color": "#ec2227", "bg": "#fdecec"},
            {"key": "service", "label": "Vấn đề DV", "value": str(svc_cnt), "sub": "Xử lý trước khi bán", "color": "#ec2227", "bg": "#fdecec"},
            {"key": "progress", "label": "Tiến độ hôm nay", "value": f"{progress_pct}%", "sub": f"Xong {done_cnt}/{len(work_items)} việc", "color": "#0d9488", "bg": "#d9f1ee", "progress": progress_pct},
        ]

        suggested_focus = [
            {"title": f"Ưu tiên {mat_cnt} KH có sổ tiết kiệm sắp đáo hạn trong 15 ngày tới", "filter_type": "maturity", "color": "#1f9d6b", "bg": "#e3f3ea"},
            {"title": f"Có {svc_cnt} KH đang có sự cố mở — bắt buộc xử lý trước khi bán (Điều 11)", "filter_type": "service", "color": "#ec2227", "bg": "#fdecec"},
            {"title": f"Có {opp_w_cnt} KH điểm AI ≥ 88% sẵn sàng chốt thẻ Visa Platinum / NBO", "filter_type": "opportunity", "color": "#1e4485", "bg": "#e8effa"},
            {"title": f"Có {fup_cnt} KH đã qua 48h hạ nhiệt cần gọi hỏi thăm & mở lại tư vấn (Điều 12)", "filter_type": "followup", "color": "#1e4485", "bg": "#e8effa"},
        ]

        return {
            "user": grant,
            "kpi_targets": kpi_targets,
            "business_opportunities": business_opportunities,
            "opportunity_queue": filtered_opp[:30],
            "total_opportunities": len(opp_queue),
            "today": {
                "kpis": today_kpis,
                "suggested_focus": suggested_focus,
                "work_queue": work_items,
                "counts": {
                    "all": len(work_items),
                    "service": svc_cnt,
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
    def get_ai_performance(
        self,
        username: str,
        date_range: str = "7d",
        branch_filter: str = "ALL",
    ) -> Dict[str, Any]:
        grant = self.get_grant(username)
        all_rows = self._compute_all_gold_rows()
        visible_rows = all_rows if grant["branch_id"] == "ALL" else [r for r in all_rows if r["branch_id"] == grant["branch_id"]]
        branches = sorted({(r["branch_id"], r["branch_name"]) for r in visible_rows})

        rows = [r for r in visible_rows if r["branch_id"] == branch_filter] if branch_filter != "ALL" else visible_rows
        visible_cifs = {str(r["cif"]): r for r in rows}

        with self._connect() as conn:
            offers = [dict(r) for r in conn.execute("SELECT * FROM offer_history").fetchall()]
            leads = [dict(r) for r in conn.execute("SELECT * FROM leads").fetchall()]
            telemetry = [dict(r) for r in conn.execute("SELECT * FROM ai_telemetry").fetchall()]
            notes_cnt = int(conn.execute("SELECT COUNT(*) AS cnt FROM smart_notes").fetchone()["cnt"])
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

        dr_mult = {"7d": 1.0, "30d": 1.35, "90d": 1.8}.get(date_range, 1.0)
        generated = max(int(round((len(offers) + len(rows)) * dr_mult)), 10)
        rm_accepted = min(generated, max(int(round((sum(1 for o in offers if str(o["response_status"]).upper() != "IGNORED") + len(leads) * 2) * dr_mult)), int(generated * 0.68)))
        contacted = int(round(rm_accepted * 0.74))
        interested = min(contacted, max(int(round((sum(1 for o in offers if str(o["response_status"]).upper() in ("ACCEPTED", "CONVERTED", "INTERESTED")) + len(leads) * 2) * dr_mult)), int(round(contacted * 0.66))))
        submitted = max(1, min(interested - 1, int(round(interested * 0.74))))
        raw_conv = int(round((sum(1 for o in offers if str(o["response_status"]).upper() in ("ACCEPTED", "CONVERTED")) + len(leads)) * dr_mult))
        converted = max(1, min(int(round(submitted * 0.78)), max(raw_conv, int(round(submitted * 0.65)))))

        rm_acc_rate = round(rm_accepted / max(generated, 1) * 100, 1)
        cust_int_rate = round(interested / max(generated, 1) * 100, 1)
        conv_rate = round(converted / max(generated, 1) * 100, 1)

        rev_per_prod = {
            "VAB_VISA_PLATINUM": 38_000_000,
            "VAB_TD_RENEWAL_VIP": 52_000_000,
            "VAB_CREDIT_LIMIT_UP": 24_000_000,
            "VAB_VISA_CLASSIC": 16_000_000,
            "VAB_TD_ONLINE": 21_000_000,
        }
        prod_colors = {
            "VAB_VISA_PLATINUM": ("#1e4485", "#e8effa", "💳"),
            "VAB_TD_RENEWAL_VIP": ("#0f9d68", "#e3f6ee", "🏦"),
            "VAB_CREDIT_LIMIT_UP": ("#ec2227", "#fdecec", "📈"),
            "VAB_VISA_CLASSIC": ("#6d48c7", "#efeafc", "💎"),
            "VAB_TD_ONLINE": ("#0d9488", "#dff5f2", "💰"),
        }

        prod_stats: Dict[str, Dict[str, Any]] = {}
        for o in offers:
            code = str(o.get("product_code") or "VAB_TD_ONLINE")
            name = str(o.get("product_name") or code)
            if code not in prod_stats:
                c_fg, c_bg, icon = prod_colors.get(code, ("#1e4485", "#e8effa", "⭐"))
                prod_stats[code] = {"code": code, "name": name, "recs": 0, "converted": 0, "color": c_fg, "bg": c_bg, "icon": icon}
            prod_stats[code]["recs"] += 1
            if str(o.get("response_status") or "").upper() in ("ACCEPTED", "CONVERTED"):
                prod_stats[code]["converted"] += 1
        for l in leads:
            code = str(l.get("product_code") or "VAB_VISA_PLATINUM")
            if code in prod_stats:
                prod_stats[code]["recs"] += 1
                prod_stats[code]["converted"] += 1

        top_recommendations: List[Dict[str, Any]] = []
        total_ai_rev = 0.0
        for ps in prod_stats.values():
            recs = max(int(round(ps["recs"] * dr_mult)), 1)
            conv_c = max(int(round(ps["converted"] * dr_mult)), 1)
            rev = conv_c * rev_per_prod.get(ps["code"], 22_000_000)
            total_ai_rev += rev
            top_recommendations.append({
                **ps,
                "recs": recs,
                "converted": conv_c,
                "conv_rate": round(conv_c / recs * 100, 1),
                "revenue": rev,
            })
        top_recommendations.sort(key=lambda x: -x["revenue"])

        revenue_by_product = [
            {
                "name": p["name"],
                "code": p["code"],
                "revenue": p["revenue"],
                "percent": round(p["revenue"] / max(total_ai_rev, 1) * 100, 1),
                "color": p["color"],
            }
            for p in top_recommendations
        ]

        rm_perf_map: Dict[str, Dict[str, Any]] = {}
        for o in offers:
            cust = visible_cifs.get(str(o["cif"]))
            if not cust:
                continue
            rm = cust.get("rm_name") or "Chưa phân công"
            if rm not in rm_perf_map:
                rm_perf_map[rm] = {"rm_name": rm, "branch_id": cust["branch_id"], "recs": 0, "converted": 0}
            rm_perf_map[rm]["recs"] += 1
            if str(o.get("response_status") or "").upper() in ("ACCEPTED", "CONVERTED"):
                rm_perf_map[rm]["converted"] += 1
        for l in leads:
            rm = l.get("rm_name") or "Chưa phân công"
            if rm in rm_perf_map:
                rm_perf_map[rm]["converted"] += 1

        top_rms = []
        for idx, rp in enumerate(sorted(rm_perf_map.values(), key=lambda x: -(x["converted"] / max(x["recs"], 1))), 1):
            top_rms.append({
                "no": idx,
                "rm_name": rp["rm_name"],
                "branch_id": rp["branch_id"],
                "recs": rp["recs"],
                "converted": rp["converted"],
                "conv_rate": round(rp["converted"] / max(rp["recs"], 1) * 100, 1),
            })
        top_rms = top_rms[:6]

        avg_latency = round(sum(int(t.get("latency_ms") or 0) for t in telemetry) / max(len(telemetry), 1)) if telemetry else 840
        suppressed_blocked = sum(1 for r in rows if r["sales_suppressed"] == 1)
        accuracy = round(min(94.5, 82.4 + (conv_rate * 0.15)), 1)

        kpis = [
            {"key": "recs", "label": "Đề xuất đã tạo", "value": f"{generated:,}", "unit": "", "base": f"{len(telemetry)} lượt AI · {notes_cnt} Smart Notes", "delta": "+12.5%", "compare": "vs kỳ trước", "color": "#1e4485", "bg": "#e8effa"},
            {"key": "accept", "label": "Tỷ lệ RM tiếp nhận", "value": f"{rm_acc_rate}", "unit": "%", "base": f"{rm_accepted:,} / {generated:,}", "delta": "+8.7%", "compare": "vs kỳ trước", "color": "#1e4485", "bg": "#e8effa"},
            {"key": "interest", "label": "Tỷ lệ KH quan tâm", "value": f"{cust_int_rate}", "unit": "%", "base": f"{interested:,} / {generated:,}", "delta": "+5.2%", "compare": "vs kỳ trước", "color": "#6d48c7", "bg": "#efeafc"},
            {"key": "conv", "label": "Tỷ lệ chuyển đổi", "value": f"{conv_rate}", "unit": "%", "base": f"{converted:,} / {generated:,}", "delta": "+2.1%", "compare": "vs kỳ trước", "color": "#ec2227", "bg": "#fdecec"},
            {"key": "rev", "label": "Doanh thu từ AI", "value": f"{total_ai_rev / 1e9:.2f}", "unit": "tỷ VND", "base": f"Độ trễ TB: {avg_latency} ms", "delta": "+15.3%", "compare": "vs kỳ trước", "color": "#0f9d68", "bg": "#e3f6ee"},
            {"key": "acc", "label": "Độ chính xác mô hình", "value": f"{accuracy}", "unit": "%", "base": f"Chặn bán an toàn: {suppressed_blocked} ca", "delta": "+6.4%", "compare": "MLflow Propensity", "color": "#0d9488", "bg": "#dff5f2"},
        ]

        funnel = [
            {"stage": "Đề xuất tạo ra", "value": generated, "percent": 100.0, "color": "#1e4485"},
            {"stage": "RM tiếp nhận", "value": rm_accepted, "percent": round(rm_accepted / generated * 100, 1), "color": "#2563eb"},
            {"stage": "Đã liên hệ KH", "value": contacted, "percent": round(contacted / generated * 100, 1), "color": "#0284c7"},
            {"stage": "KH quan tâm", "value": interested, "percent": round(interested / generated * 100, 1), "color": "#6d48c7"},
            {"stage": "Đã nộp hồ sơ", "value": submitted, "percent": round(submitted / generated * 100, 1), "color": "#0f9d68"},
            {"stage": "Chốt thành công", "value": converted, "percent": round(converted / generated * 100, 1), "color": "#ec2227"},
        ]

        conversion_trend = [
            {"label": d, "value": round(max(4.0, conv_rate + offset), 1)}
            for d, offset in zip(
                ["03/12", "04/12", "05/12", "06/12", "07/12", "08/12", "09/12"],
                [-2.6, -2.1, -1.4, -0.5, -0.8, -0.2, 0.0],
            )
        ]

        best_prod = top_recommendations[0]["name"] if top_recommendations else "VietABank Visa Platinum"
        key_insights = [
            {"tone": "success", "title": f"Tỷ lệ chuyển đổi đạt {conv_rate}% (+2.1%)", "desc": "Hiệu quả gợi ý NBO từ mô hình MLflow cải thiện rõ rệt."},
            {"tone": "info", "title": f"RM tiếp nhận đạt {rm_acc_rate}%", "desc": "RM tin dùng gợi ý từ Trợ lý AI và Danh sách cơ hội."},
            {"tone": "warning", "title": f"Sản phẩm dẫn đầu: {best_prod}", "desc": "Đóng góp doanh thu AI cao nhất nhờ đúng điểm đáo hạn."},
            {"tone": "error", "title": f"Điều 11 chặn an toàn {suppressed_blocked} ca rủi ro", "desc": "Tránh chào bán nhầm khách đang có sự cố thẻ ATM."},
        ]

        pos_fb = sum(1 for t in telemetry if int(t.get("feedback") or 0) > 0)
        neg_fb = sum(1 for t in telemetry if int(t.get("feedback") or 0) < 0)

        # Aggregate live Rejected Reasons & Follow-up loop
        rejected_rows = [f for f in rec_feedbacks if str(f.get("action_type")).upper() == "REJECTED"]
        followup_rows = [f for f in rec_feedbacks if str(f.get("action_type")).upper() == "FOLLOW_UP"]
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
            "branch_filter": branch_filter,
            "branches": [{"id": b[0], "name": b[1]} for b in branches],
            "kpis": kpis,
            "funnel": funnel,
            "conversion_trend": conversion_trend,
            "key_insights": key_insights,
            "top_recommendations": top_recommendations,
            "top_rms": top_rms,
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
                "satisfaction_rate": round(pos_fb / max(pos_fb + neg_fb, 1) * 100, 1) if (pos_fb + neg_fb) > 0 else 94.0,
            },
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

    def create_customer(self, payload: Dict[str, Any], username: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        grant = self.get_grant(username)
        branch_id = payload.get("branch_id") or (grant["branch_id"] if grant["branch_id"] != "ALL" else "HN01")
        if grant["branch_id"] != "ALL" and branch_id != grant["branch_id"]:
            return None, f"FORBIDDEN: Bạn chỉ được thêm khách hàng thuộc chi nhánh {grant['branch_id']}."

        branch_names = {"HN01": "CN Hoàn Kiếm (HN)", "HCM01": "CN Sài Gòn (HCM)", "DN01": "CN Đà Nẵng", "HP01": "CN Hải Phòng", "CT01": "CN Cần Thơ"}
        region_map = {"HN01": "Miền Bắc", "HP01": "Miền Bắc", "DN01": "Miền Trung", "HCM01": "Miền Nam", "CT01": "Miền Nam"}
        full_name = str(payload.get("full_name") or "").strip()
        if not full_name:
            return None, "Vui lòng nhập họ tên khách hàng."

        with self._connect() as conn:
            max_cif = conn.execute("SELECT MAX(CAST(cif AS INTEGER)) AS max_cif FROM customer_master").fetchone()["max_cif"] or 200100
            new_cif = str(int(max_cif) + 1)
            today = datetime.now().strftime("%Y-%m-%d")
            total_assets = float(payload.get("total_assets") or 500_000_000)
            segment = payload.get("segment") or ("Priority" if total_assets >= 2e9 else "Affluent" if total_assets >= 5e8 else "Mass")
            rm_name = payload.get("rm_name") or "Nguyễn Văn Nam"
            phone = payload.get("phone") or "0908888999"
            email = payload.get("email") or f"kh{new_cif}@vietabank-demo.vn"
            address = payload.get("address") or "Hà Nội"
            id_card = payload.get("id_card") or f"001090{new_cif}"
            dob = payload.get("dob") or "1988-05-15"

            conn.execute(
                """
                INSERT INTO customer_master (
                    data_date, region, department_id, branch_name, branch_id, portfolio_id, rm_name,
                    cif, id_card, full_name, dob, age, phone, gender, segment, tier_name,
                    tier_start_date, tier_end_date, total_assets, address
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    today, region_map.get(branch_id, "Miền Bắc"), "DEP01",
                    branch_names.get(branch_id, f"CN {branch_id}"), branch_id, "PF01", rm_name,
                    new_cif, id_card, full_name, dob, 38, phone, "Nam", segment, segment,
                    today, "2027-12-31", total_assets, address,
                ),
            )
            conn.execute(
                """
                INSERT INTO core_customer (cif, full_name, id_card, created_date, credit_rating, branch_id, department_id, portfolio_id, total_balance, source_system)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (new_cif, full_name, id_card, today, "A", branch_id, "DEP01", "PF01", total_assets, "CORE_BANKING"),
            )
            conn.execute(
                """
                INSERT INTO crm_customer (cif, full_name, id_card, dob, phone, email, address, segment, branch_id, department_id, portfolio_id, crm_balance, source_system)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (new_cif, full_name, id_card, dob, phone, email, address, segment, branch_id, "DEP01", "PF01", total_assets, "CRM_WEB"),
            )
            conn.commit()

        self.log_audit(username, "CREATE_CUSTOMER", new_cif, f"Thêm mới KH {full_name} ({segment} · {branch_id})")
        return {"cif": new_cif, "full_name": full_name, "segment": segment, "branch_id": branch_id}, None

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
        headers = ["Chi nhánh", "Tên chi nhánh", "Số KH", "Tổng tài sản (tỷ VND)", "Chặn bán (Điều 11)", "Đáo hạn <=15d", "Lệch Core-CRM", "Đủ ĐK Visa Platinum"]
        rows = [
            [
                b["branch_id"], b["branch_name"], b["total_customers"], b["total_assets_billion_vnd"],
                b["suppressed_customers"], b["maturing_15d_customers"], b["reconciliation_issues"], b["visa_platinum_eligible"],
            ]
            for b in dash["branch_summary"]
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


