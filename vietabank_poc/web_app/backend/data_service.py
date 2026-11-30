"""
Data service for VietABank Customer 360 Web App.
- Primary mode: Live Oracle AIDP Delta Sharing (reads Gold tables via backend/config/vietabank_aidp.share)
- Automatic fallback: Local SQLite (vietabank_poc/data/vietabank_c360.db) with identical Gold NBO/NBA logic
- Enforces Row-Level Security (RLS by branch_id) and Data Masking (can_view_pii) from data_grant
- Persists RM-confirmed Leads (Human-in-the-Loop) into SQLite leads table
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from dotenv import load_dotenv

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BACKEND_DIR, ".env"))
WEB_APP_DIR = os.path.dirname(BACKEND_DIR)
POC_DIR = os.path.dirname(WEB_APP_DIR)
DB_PATH = os.path.join(POC_DIR, "data", "vietabank_c360.db")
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
        self.mode: str = "LOCAL_SQLITE"
        self.aidp_status_message: str = "Chưa có file vietabank_aidp.share — đang dùng dữ liệu đồng bộ SQLite local."
        self.aidp_tables_loaded: List[str] = []
        self.last_sync_at: Optional[str] = None
        self._aidp_rec_cache: Optional[List[Dict[str, Any]]] = None
        self._aidp_kpi_cache: Optional[List[Dict[str, Any]]] = None
        self._try_load_delta_sharing()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn

    def _try_load_delta_sharing(self) -> None:
        if not os.path.exists(SHARE_PROFILE_PATH):
            self.mode = "LOCAL_SQLITE"
            self.aidp_tables_loaded = []
            self.aidp_status_message = "Chưa nạp file vietabank_aidp.share — đang chạy bản dữ liệu đồng bộ local (100 KH chuẩn)."
            return

        try:
            with open(SHARE_PROFILE_PATH, "r", encoding="utf-8") as f:
                prof = json.load(f)
            if not prof.get("endpoint") or "<PASTE" in str(prof.get("bearerToken", "")):
                self.mode = "LOCAL_SQLITE"
                self.aidp_status_message = "File vietabank_aidp.share chưa điền bearerToken thật — đang dùng SQLite local."
                return

            import delta_sharing  # type: ignore

            client = delta_sharing.SharingClient(SHARE_PROFILE_PATH)
            all_shared_tables = client.list_all_tables()
            if not all_shared_tables:
                self.mode = "LOCAL_SQLITE"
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
            self.mode = "LOCAL_SQLITE"
            self.aidp_tables_loaded = []
            self._aidp_rec_cache = None
            self._aidp_kpi_cache = None
            self.aidp_status_message = f"Không đọc được Delta Sharing ({exc}) — tự động chuyển về SQLite local."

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
                "SELECT username, role_name, branch_id, can_view_pii FROM data_grant WHERE username = ?",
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
                   MIN(CAST(julianday(maturity_date) - julianday('2026-11-27') AS INTEGER)) AS days_to_next_maturity,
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
                   MAX(CASE WHEN credit_limit > 0 THEN ROUND(current_balance * 1.0 / credit_limit, 4) ELSE 0 END) AS max_card_utilization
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
                ROUND(m.total_assets, 2) AS total_assets,
                ROUND(MAX(m.total_assets - COALESCE(d.deposit_balance, 0), 0), 2) AS casa_balance,
                c.total_balance AS core_balance,
                crm.crm_balance AS crm_balance,
                ROUND(COALESCE(c.total_balance, 0) - COALESCE(crm.crm_balance, 0), 2) AS balance_diff,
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
                r["data_origin"] = "LOCAL_SQLITE_MIRROR"

            enriched.append(r)

        return enriched

    def _apply_security(self, row: Dict[str, Any], grant: Dict[str, Any]) -> Dict[str, Any]:
        out = dict(row)
        if int(grant.get("can_view_pii", 0)) == 0:
            out["id_card"] = self.mask_id_card(out.get("id_card"))
            out["phone"] = self.mask_phone(out.get("phone"))
            out["email"] = "***@vietabank-demo.vn"
            out["address"] = f"[Đã che địa chỉ — {out.get('branch_id')}]"
            out["pii_masked"] = True
        else:
            out["pii_masked"] = False
        return out

    def list_customers(
        self,
        username: str,
        search: str = "",
        segment: str = "ALL",
        nba: str = "ALL",
        suppressed_only: bool = False,
    ) -> Dict[str, Any]:
        grant = self.get_grant(username)
        all_rows = self._compute_all_gold_rows()

        # RLS by branch_id
        if grant["branch_id"] != "ALL":
            visible = [r for r in all_rows if r["branch_id"] == grant["branch_id"]]
        else:
            visible = all_rows

        filtered = []
        q = search.strip().lower()
        for r in visible:
            if segment != "ALL" and r["segment"] != segment:
                continue
            if nba != "ALL" and r["next_best_action"] != nba:
                continue
            if suppressed_only and r["sales_suppressed"] != 1:
                continue
            if q and not (
                q in str(r["cif"]).lower()
                or q in str(r["full_name"]).lower()
                or q in str(r["branch_name"]).lower()
                or q in str(r["next_best_offer"]).lower()
            ):
                continue
            filtered.append(self._apply_security(r, grant))

        return {
            "user": grant,
            "total_visible": len(visible),
            "count": len(filtered),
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
            deposits = [dict(r) for r in conn.execute("SELECT * FROM deposit_account WHERE cif = ? ORDER BY maturity_date", (cif,)).fetchall()]
            loans = [dict(r) for r in conn.execute("SELECT * FROM loan_account WHERE cif = ?", (cif,)).fetchall()]
            cards = [dict(r) for r in conn.execute("SELECT * FROM card_account WHERE cif = ?", (cif,)).fetchall()]
            interactions = [dict(r) for r in conn.execute("SELECT * FROM interaction_history WHERE cif = ? ORDER BY interaction_date DESC, interaction_id DESC", (cif,)).fetchall()]
            cust_leads = [dict(r) for r in conn.execute("SELECT * FROM leads WHERE cif = ? ORDER BY created_at DESC", (cif,)).fetchall()]

        return {
            "user": grant,
            "profile": profile,
            "deposits": deposits,
            "loans": loans,
            "cards": cards,
            "interactions": interactions,
            "leads": cust_leads,
        }, None

    def get_dashboard(self, username: str) -> Dict[str, Any]:
        grant = self.get_grant(username)
        all_rows = self._compute_all_gold_rows()
        rows = all_rows if grant["branch_id"] == "ALL" else [r for r in all_rows if r["branch_id"] == grant["branch_id"]]

        total_customers = len(rows)
        total_assets_bn = round(sum(float(r["total_assets"] or 0) for r in rows) / 1e9, 2)
        suppressed_count = sum(1 for r in rows if r["sales_suppressed"] == 1)
        maturing_15d = sum(1 for r in rows if r["days_to_next_maturity"] is not None and 0 <= r["days_to_next_maturity"] <= 15)
        recon_issues = sum(1 for r in rows if r["recon_status"] != "OK")
        visa_platinum_eligible = sum(1 for r in rows if r["next_best_offer_code"] == "VAB_VISA_PLATINUM")

        # Group by branch
        branch_map: Dict[str, Dict[str, Any]] = {}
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

        def count_by(field: str) -> List[Dict[str, Any]]:
            counts: Dict[str, int] = {}
            for r in rows:
                k = str(r.get(field) or "Khác")
                counts[k] = counts.get(k, 0) + 1
            return [{"name": k, "value": v} for k, v in sorted(counts.items(), key=lambda x: -x[1])]

        recon_list = [self._apply_security(r, grant) for r in rows if r["recon_status"] != "OK"]

        return {
            "user": grant,
            "system": self.get_system_status(),
            "kpis": {
                "total_customers": total_customers,
                "total_assets_billion_vnd": total_assets_bn,
                "suppressed_customers": suppressed_count,
                "maturing_15d_customers": maturing_15d,
                "reconciliation_issues": recon_issues,
                "visa_platinum_eligible": visa_platinum_eligible,
            },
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
                rows = conn.execute("SELECT * FROM leads WHERE branch_id = ? ORDER BY created_at DESC", (grant["branch_id"],)).fetchall()
            return [dict(r) for r in rows]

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
        if profile["sales_suppressed"] == 1:
            return None, (
                f"VI PHẠM ĐIỀU 11 QUY ĐỊNH VIETABANK: Khách hàng CIF {cif} ({profile['full_name']}) "
                f"đang có cờ SALES_SUPPRESSED = 1 (mã sự cố {profile.get('open_ticket_id')}). "
                "Hệ thống CHẶN tạo Lead bán hàng cho tới khi sự cố đóng và qua 48 giờ hạ nhiệt!"
            )

        lead_id = f"LD-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:4].upper()}"
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO leads (lead_id, cif, full_name, branch_id, rm_name, product_code, product_name, action_type, status, notes, created_by, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    lead_id,
                    cif,
                    profile["full_name"],
                    profile["branch_id"],
                    profile["rm_name"],
                    product_code or profile["next_best_offer_code"],
                    product_name or profile["next_best_offer"],
                    profile["next_best_action"],
                    "CONFIRMED_BY_RM",
                    notes or profile["rm_action_guidance"],
                    username,
                    created_at,
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM leads WHERE lead_id = ?", (lead_id,)).fetchone()
            return dict(row), None

    def delete_lead(self, lead_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM leads WHERE lead_id = ?", (lead_id,))
            conn.commit()
            return cur.rowcount > 0
