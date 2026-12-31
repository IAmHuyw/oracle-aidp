"""Dedicated PostgreSQL operational schema migrations & initial seed data.

Separated from `DataService` business logic so DDL & seed routines are explicit,
idempotent, and easy to evolve into versioned Alembic migrations in Production.
"""

from __future__ import annotations

from app.modules.customers.contact_policy import ensure_contact_policy_schema
from app.modules.customers.decision_history import ensure_history_schema
from app.modules.customers.event_reeval import ensure_event_reeval_schema
from app.modules.customers.offer_catalog import ensure_offer_catalog_schema
from app.modules.customers.rule_registry import ensure_rule_schema
from services.db import pg_connect


def run_operational_migrations() -> None:
    """Create Phase 2/3 operational tables & seed baseline demo rows if empty (non-destructive)."""
    with pg_connect(bypass_rls=True) as conn:
        # Read by the dashboard and AI Performance but missing from the base SQL dump.
        for table, columns in {
            "offer_history": "branch_id text, rm_name text, lead_id text, funnel_stage text, "
            "propensity_score double precision, revenue_vnd double precision",
            "leads": "propensity_score double precision, revenue_vnd double precision",
        }.items():
            for column in columns.split(", "):
                conn.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column}")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS ai_tools(code text primary key, kind text not null default 'Function', enabled boolean not null default true);
            CREATE TABLE IF NOT EXISTS ai_proposals(id text primary key, actor text not null, cif text not null,
                agent text not null, version int not null, products jsonb not null, created_at timestamptz default now(), lead_id text);
            CREATE TABLE IF NOT EXISTS ai_settings(key text primary key, value jsonb not null);
            CREATE TABLE IF NOT EXISTS gateway_attempts(id bigserial primary key, request_id text, trace_id text,
                feature text, model text, attempt int, status int, latency_ms int, tokens int, created_at timestamptz default now());
            ALTER TABLE gateway_attempts ADD COLUMN IF NOT EXISTS reason text, ADD COLUMN IF NOT EXISTS masked jsonb NOT NULL DEFAULT '{}';
            CREATE TABLE IF NOT EXISTS lead_events(
                id bigserial primary key,
                lead_id text not null,
                cif text,
                from_status text,
                to_status text not null,
                actor text not null,
                reason text default '',
                transaction_ref text default '',
                revenue_delta double precision default 0,
                occurred_at text not null
            );
            CREATE INDEX IF NOT EXISTS idx_lead_events_lead_id ON lead_events(lead_id);
        """)
        # Idempotent schema extensions for leads (1-way lifecycle, transaction_ref, SLA, callback) & smart_notes (3-level classification)
        for ddl in (
            "ALTER TABLE leads ADD COLUMN IF NOT EXISTS version INTEGER NOT NULL DEFAULT 1",
            "ALTER TABLE leads ADD COLUMN IF NOT EXISTS transaction_ref TEXT",
            "ALTER TABLE leads ADD COLUMN IF NOT EXISTS close_reason TEXT",
            "ALTER TABLE leads ADD COLUMN IF NOT EXISTS reversed_reason TEXT",
            "ALTER TABLE leads ADD COLUMN IF NOT EXISTS callback_at TEXT",
            "ALTER TABLE leads ADD COLUMN IF NOT EXISTS sla_deadline TEXT",
            "ALTER TABLE leads ADD COLUMN IF NOT EXISTS sla_paused INTEGER NOT NULL DEFAULT 0",
        ):
            conn.execute(ddl)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS smart_notes (
                note_id TEXT PRIMARY KEY,
                cif TEXT NOT NULL,
                full_name TEXT,
                branch_id TEXT,
                rm_name TEXT,
                interaction_date TEXT,
                interaction_time TEXT,
                interaction_type TEXT,
                channel TEXT,
                location TEXT,
                raw_content TEXT,
                ai_summary TEXT,
                customer_need TEXT,
                interested_products_json TEXT,
                expected_value DOUBLE PRECISION DEFAULT 0,
                actions_json TEXT,
                recommended_products_json TEXT,
                sentiment TEXT,
                trigger_suppression INTEGER DEFAULT 0,
                classification TEXT DEFAULT 'GUIDE',
                override_reason TEXT DEFAULT '',
                status TEXT DEFAULT 'COMPLETED',
                created_by TEXT,
                created_at TEXT
            )
            """
        )
        conn.execute("ALTER TABLE smart_notes ADD COLUMN IF NOT EXISTS classification TEXT DEFAULT 'GUIDE'")
        conn.execute("ALTER TABLE smart_notes ADD COLUMN IF NOT EXISTS override_reason TEXT DEFAULT ''")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS rm_work_queue_status (
                item_key TEXT PRIMARY KEY,
                cif TEXT NOT NULL,
                status TEXT NOT NULL,
                updated_by TEXT,
                updated_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_telemetry (
                id SERIAL PRIMARY KEY,
                event_type TEXT NOT NULL,
                cif TEXT,
                username TEXT,
                latency_ms INTEGER DEFAULT 0,
                ai_mode TEXT,
                product_code TEXT,
                accepted INTEGER DEFAULT 0,
                feedback INTEGER DEFAULT 0,
                created_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_log (
                id SERIAL PRIMARY KEY,
                username TEXT NOT NULL,
                role_name TEXT,
                action TEXT NOT NULL,
                target_cif TEXT,
                details TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS recommendation_feedback (
                feedback_id TEXT PRIMARY KEY,
                cif TEXT NOT NULL,
                full_name TEXT,
                branch_id TEXT,
                rm_name TEXT,
                product_code TEXT,
                product_name TEXT,
                action_type TEXT NOT NULL,
                reject_reason TEXT,
                followup_date TEXT,
                note TEXT,
                created_by TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS rm_alerts (
                alert_id TEXT PRIMARY KEY,
                cif TEXT NOT NULL,
                full_name TEXT,
                branch_id TEXT,
                rm_name TEXT,
                event_type TEXT NOT NULL,
                severity TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT,
                suggested_nba TEXT,
                status TEXT DEFAULT 'UNREAD',
                handled_by TEXT,
                handled_at TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute("ALTER TABLE ai_telemetry ADD COLUMN IF NOT EXISTS feedback INTEGER DEFAULT 0")
        conn.execute("ALTER TABLE data_grant ADD COLUMN IF NOT EXISTS org_unit_codes TEXT[] DEFAULT '{}'")
        conn.execute("ALTER TABLE data_grant ADD COLUMN IF NOT EXISTS can_read_confidential BOOLEAN")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_turn_traces (
                trace_id               TEXT PRIMARY KEY,
                endpoint               TEXT NOT NULL,
                username               TEXT NOT NULL,
                role_name              TEXT NOT NULL DEFAULT '',
                agent_id               TEXT NOT NULL DEFAULT '',
                question_masked        TEXT NOT NULL DEFAULT '',
                rewritten_query        TEXT NOT NULL DEFAULT '',
                active_model           TEXT NOT NULL DEFAULT '',
                inference_params_json  TEXT NOT NULL DEFAULT '{}',
                retrieved_chunks_json  TEXT NOT NULL DEFAULT '[]',
                prompt_snapshot_masked TEXT NOT NULL DEFAULT '',
                answer_masked          TEXT NOT NULL DEFAULT '',
                citations_json         TEXT NOT NULL DEFAULT '[]',
                citation_valid         INTEGER NOT NULL DEFAULT 1,
                outcome_status         TEXT NOT NULL DEFAULT 'ANSWERED',
                error_detail           TEXT NOT NULL DEFAULT '',
                latency_ms             INTEGER NOT NULL DEFAULT 0,
                tokens_in              INTEGER NOT NULL DEFAULT 0,
                tokens_out             INTEGER NOT NULL DEFAULT 0,
                created_at             TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_ai_turn_traces_created
            ON ai_turn_traces (created_at DESC)
            """
        )
        try:
            conn.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS uq_leads_open_cif_product
                ON leads (cif, product_code)
                WHERE status NOT IN ('CLOSED', 'CANCELLED', 'REJECTED', 'CONVERTED')
                """
            )
        except Exception:
            pass

        # Seed initial recommendation_feedback if empty
        fb_cnt = int(conn.execute("SELECT COUNT(*) AS cnt FROM recommendation_feedback").fetchone()["cnt"])
        if fb_cnt == 0:
            seed_fb = [
                ("FB-20261208-001", "200021", "Hoàng Bích Chi", "HN01", "Nguyễn Thu Hà", "VAB_CREDIT_LIMIT_UP", "Nâng hạn mức Thẻ tín dụng", "REJECTED", "Khách hàng chưa có nhu cầu", "", "KH vừa đi công tác nước ngoài về, hẹn trao đổi sau Tết.", "rm_hn01", "2026-12-08 09:30:00"),
                ("FB-20261208-002", "200026", "Ngô Hoàng Việt", "HN01", "Nguyễn Thu Hà", "VAB_VISA_PLATINUM", "Thẻ tín dụng VietABank Visa Platinum", "FOLLOW_UP", "", "2026-12-15", "KH quan tâm ưu đãi phòng chờ sân bay, hẹn gọi lại đầu tuần sau.", "rm_hn01", "2026-12-08 11:15:00"),
                ("FB-20261208-003", "200034", "Dương Diệu Chi", "HCM01", "Trần Quốc Bảo", "VAB_VISA_PLATINUM", "Thẻ tín dụng VietABank Visa Platinum", "REJECTED", "Đã dùng sản phẩm ở NH khác", "", "KH đang dùng thẻ Priority của NH khác, cân nhắc ưu đãi hoàn tiền.", "rm_hcm01", "2026-12-08 14:20:00"),
                ("FB-20261208-004", "200035", "Trịnh Hữu Tuấn", "HCM01", "Trần Quốc Bảo", "VAB_TD_ONLINE", "Tiết kiệm Trực tuyến Lãi suất Ưu đãi", "REJECTED", "Hạn mức / lãi suất chưa phù hợp", "", "KH so sánh kỳ hạn 6 tháng, chờ chương trình ưu đãi tháng 12.", "rm_hcm01", "2026-12-08 16:05:00"),
                ("FB-20261209-005", "200020", "Vũ Quang Dũng", "DN01", "Phan Thảo Vy", "VAB_VISA_PLATINUM", "Thẻ tín dụng VietABank Visa Platinum", "FOLLOW_UP", "", "2026-12-12", "KH yêu cầu gửi trước Sales Kit qua email để xem quyền lợi golf.", "rm_dn01", "2026-12-09 08:45:00"),
                ("FB-20261209-006", "200024", "Trần Văn Việt", "DN01", "Phan Thảo Vy", "VAB_VISA_PLATINUM", "Thẻ tín dụng VietABank Visa Platinum", "REJECTED", "Sai thời điểm tư vấn", "", "KH đang bận quyết toán cuối năm, đề nghị liên hệ lại tháng 01.", "rm_dn01", "2026-12-09 09:20:00"),
            ]
            for row in seed_fb:
                conn.execute(
                    """
                    INSERT INTO recommendation_feedback
                    (feedback_id, cif, full_name, branch_id, rm_name, product_code, product_name,
                     action_type, reject_reason, followup_date, note, created_by, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (feedback_id) DO NOTHING
                    """,
                    row,
                )

        # Seed initial real-time RM alerts if empty
        alr_cnt = int(conn.execute("SELECT COUNT(*) AS cnt FROM rm_alerts").fetchone()["cnt"])
        if alr_cnt == 0:
            seed_alerts = [
                ("ALR-20261209-001", "200001", "Nguyễn Minh Quân", "HN01", "Nguyễn Thu Hà", "COMPLAINT", "HIGH", "Sự cố nuốt thẻ ATM đang mở (Điều 11)", "KH phát sinh tra soát TS-20261209-773. Hệ thống đã tự động khóa chào bán chéo.", "Gọi xin lỗi & cập nhật tiến độ hoàn trả thẻ trong 2 giờ", "UNREAD", None, None, "2026-12-09 08:15:00"),
                ("ALR-20261209-002", "200021", "Hoàng Bích Chi", "HN01", "Nguyễn Thu Hà", "LOGIN_FAIL", "HIGH", "Đăng nhập Mobile Banking thất bại 5 lần", "Phát hiện 5 lần nhập sai mật khẩu SmartBanking liên tiếp lúc 09:42.", "Liên hệ xác minh & hỗ trợ mở khóa dịch vụ kênh số", "UNREAD", None, None, "2026-12-09 09:42:00"),
                ("ALR-20261209-003", "200034", "Dương Diệu Chi", "HCM01", "Trần Quốc Bảo", "LARGE_INFLOW", "MEDIUM", "Dòng tiền ghi có lớn (+650 triệu VND)", "Tài khoản thanh toán vừa nhận chuyển khoản lớn, số dư CASA tăng đột biến.", "Chủ động tư vấn gói Tiết kiệm Online hoặc Chứng chỉ tiền gửi", "UNREAD", None, None, "2026-12-09 10:05:00"),
                ("ALR-20261209-004", "200020", "Vũ Quang Dũng", "DN01", "Phan Thảo Vy", "CARD_LOCKED", "HIGH", "Giao dịch thẻ quốc tế bị từ chối tại nước ngoài", "Thẻ Visa vừa bị từ chối thanh toán khách sạn do giới hạn thanh toán quốc tế.", "Gọi hỗ trợ mở hạn mức chi tiêu nước ngoài ngay lập tức", "UNREAD", None, None, "2026-12-09 10:18:00"),
                ("ALR-20261208-005", "200005", "Võ Đức Khoa", "HN01", "Nguyễn Thu Hà", "CASA_DROP", "MEDIUM", "Số dư CASA giảm mạnh (-42% trong 7 ngày)", "Dòng tiền thanh toán rút ra ngoài hệ thống liên tục 3 phiên gần nhất.", "Gọi thăm hỏi nhu cầu dòng tiền & giữ chân khách hàng", "HANDLED", "rm_hn01", "2026-12-08 15:30:00", "2026-12-08 14:10:00"),
            ]
            for row in seed_alerts:
                conn.execute(
                    """
                    INSERT INTO rm_alerts
                    (alert_id, cif, full_name, branch_id, rm_name, event_type, severity,
                     title, description, suggested_nba, status, handled_by, handled_at, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (alert_id) DO NOTHING
                    """,
                    row,
                )
        ensure_rule_schema(conn)
        ensure_history_schema(conn)
        ensure_offer_catalog_schema(conn)
        ensure_contact_policy_schema(conn)
        ensure_event_reeval_schema(conn)
        # PostgreSQL 16. Use the caller's RLS scope. One label per decision, without CIF, notes or contact details.
        conn.execute("""
            CREATE OR REPLACE VIEW c360_training_feedback WITH (security_invoker = true) AS
            SELECT product_code, snapshot #>> '{input_facts,segment}' AS segment,
                snapshot #>> '{input_facts,credit_rating}' AS credit_rating,
                COALESCE((snapshot #>> '{training_facts,age}')::float8, 35) AS age,
                COALESCE((snapshot #>> '{input_facts,total_assets}')::float8, 0) AS total_assets,
                COALESCE((snapshot #>> '{training_facts,casa_balance}')::float8, 0) AS casa_balance,
                COALESCE((snapshot #>> '{input_facts,deposit_count}')::float8, 0) AS deposit_count,
                COALESCE((snapshot #>> '{training_facts,card_count}')::float8, 0) AS card_count,
                CASE WHEN action_type = 'ACCEPTED' THEN 1 ELSE 0 END AS label
            FROM (
                SELECT DISTINCT ON (d.decision_id) f.product_code, f.action_type, d.snapshot
                FROM recommendation_feedback f
                JOIN c360_decisions d USING (decision_id, cif, branch_id)
                WHERE f.actor_type = 'CUSTOMER' AND f.feedback_scope IN ('PRODUCT', 'RECOMMENDATION')
                  AND f.action_type IN ('ACCEPTED', 'REJECTED')
                  AND d.snapshot ? 'training_facts' AND d.snapshot->>'offer_code' = f.product_code
                ORDER BY d.decision_id, f.created_at DESC, f.feedback_id DESC
            ) latest
        """)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS card_retention_incidents (
                incident_id TEXT PRIMARY KEY,
                cif TEXT NOT NULL,
                branch_id TEXT NOT NULL,
                card_id TEXT NOT NULL,
                ticket_id TEXT NOT NULL,
                resolution TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'COOLING',
                card_resolved_at TEXT NOT NULL,
                cooling_off_until TEXT,
                followup_confirmed_at TEXT,
                resolution_note TEXT DEFAULT '',
                resolved_by TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_card_retention_incidents_cif ON card_retention_incidents (cif, card_id)"
        )
        conn.execute("ALTER TABLE card_retention_incidents ENABLE ROW LEVEL SECURITY")
        scope = "(current_setting('app.branch_id', true) IN ('ALL', branch_id))"
        for verb, clause in (("SELECT", "USING"), ("INSERT", "WITH CHECK"), ("UPDATE", "USING")):
            policy = f"card_retention_incidents_{verb.lower()}"
            conn.execute(f"DROP POLICY IF EXISTS {policy} ON card_retention_incidents")
            if verb == "UPDATE":
                conn.execute(f"CREATE POLICY {policy} ON card_retention_incidents FOR UPDATE USING {scope} WITH CHECK {scope}")
            else:
                conn.execute(f"CREATE POLICY {policy} ON card_retention_incidents FOR {verb} {clause} {scope}")
        conn.commit()
