"""Export VietABank Customer 360 SQLite database to a clean, portable PostgreSQL .sql file.

Generates:
  vietabank_poc/data/vietabank_c360_postgres.sql

Includes:
  - All 16 business & telemetry tables from vietabank_c360.db
  - 2 Conversation Memory tables (agent_sessions, agent_messages)
  - Proper PostgreSQL types (SERIAL, BIGINT, NUMERIC(24,6), DOUBLE PRECISION, DATE, TIMESTAMP, TEXT)
  - Performance indexes on cif, branch_id, created_at, and agent_messages(session_id, username, id)
  - Full data INSERT statements with proper SQL escaping
  - Sequence resets (setval) for SERIAL primary keys
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from typing import Any, List

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
POC_DIR = os.path.dirname(SCRIPT_DIR)
SQLITE_PATH = os.path.join(POC_DIR, "data", "vietabank_c360.db")
OUTPUT_SQL_PATH = os.path.join(POC_DIR, "data", "vietabank_c360_postgres.sql")


PG_SCHEMA_SQL = """-- ============================================================================
-- VietABank Customer 360 & AI Agent Platform — PostgreSQL Schema & Seed Data
-- Generated at: {generated_at}
-- Compatible with: PostgreSQL 14, 15, 16, 17
-- Import command:
--   psql -h 127.0.0.1 -U vietabank -d vietabank_c360 -f vietabank_c360_postgres.sql
-- ============================================================================

BEGIN;

SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;

-- Drop existing tables cleanly (idempotent re-import)
DROP TABLE IF EXISTS agent_messages CASCADE;
DROP TABLE IF EXISTS agent_sessions CASCADE;
DROP TABLE IF EXISTS ai_telemetry CASCADE;
DROP TABLE IF EXISTS audit_log CASCADE;
DROP TABLE IF EXISTS smart_notes CASCADE;
DROP TABLE IF EXISTS rm_work_queue_status CASCADE;
DROP TABLE IF EXISTS leads CASCADE;
DROP TABLE IF EXISTS offer_history CASCADE;
DROP TABLE IF EXISTS interaction_history CASCADE;
DROP TABLE IF EXISTS product_holding CASCADE;
DROP TABLE IF EXISTS product_catalog CASCADE;
DROP TABLE IF EXISTS loan_account CASCADE;
DROP TABLE IF EXISTS card_account CASCADE;
DROP TABLE IF EXISTS deposit_account CASCADE;
DROP TABLE IF EXISTS crm_customer CASCADE;
DROP TABLE IF EXISTS core_customer CASCADE;
DROP TABLE IF EXISTS customer_master CASCADE;
DROP TABLE IF EXISTS data_grant CASCADE;

-- ============================================================================
-- 1. SECURITY & GOVERNANCE TABLES
-- ============================================================================

CREATE TABLE data_grant (
    username     TEXT PRIMARY KEY,
    role_name    TEXT NOT NULL,
    branch_id    TEXT NOT NULL,
    can_view_pii INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE audit_log (
    id         SERIAL PRIMARY KEY,
    username   TEXT NOT NULL,
    role_name  TEXT,
    action     TEXT NOT NULL,
    target_cif TEXT,
    details    TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE ai_telemetry (
    id           SERIAL PRIMARY KEY,
    event_type   TEXT NOT NULL,
    cif          TEXT,
    username     TEXT,
    latency_ms   INTEGER DEFAULT 0,
    ai_mode      TEXT,
    product_code TEXT,
    accepted     INTEGER DEFAULT 0,
    created_at   TEXT,
    feedback     INTEGER DEFAULT 0
);

-- ============================================================================
-- 2. CUSTOMER 360 & CORE BANKING TABLES
-- ============================================================================

CREATE TABLE customer_master (
    data_date       DATE,
    region          TEXT,
    department_id   TEXT,
    branch_name     TEXT,
    branch_id       TEXT NOT NULL,
    portfolio_id    TEXT,
    rm_name         TEXT,
    cif             TEXT PRIMARY KEY,
    id_card         TEXT,
    full_name       TEXT NOT NULL,
    dob             DATE,
    age             BIGINT,
    phone           TEXT,
    gender          TEXT,
    segment         TEXT,
    tier_name       TEXT,
    tier_start_date DATE,
    tier_end_date   DATE,
    total_assets    NUMERIC(24,6),
    address         TEXT
);

CREATE TABLE core_customer (
    cif           TEXT PRIMARY KEY,
    full_name     TEXT,
    id_card       TEXT,
    created_date  DATE,
    credit_rating TEXT,
    branch_id     TEXT,
    department_id TEXT,
    portfolio_id  TEXT,
    total_balance NUMERIC(24,6),
    source_system TEXT
);

CREATE TABLE crm_customer (
    cif           TEXT PRIMARY KEY,
    full_name     TEXT,
    id_card       TEXT,
    dob           DATE,
    phone         TEXT,
    email         TEXT,
    address       TEXT,
    segment       TEXT,
    branch_id     TEXT,
    department_id TEXT,
    portfolio_id  TEXT,
    crm_balance   NUMERIC(24,6),
    source_system TEXT
);

CREATE TABLE deposit_account (
    account_id    TEXT PRIMARY KEY,
    cif           TEXT NOT NULL,
    product_name  TEXT,
    balance       NUMERIC(24,6),
    currency      TEXT,
    open_date     DATE,
    maturity_date DATE,
    interest_rate NUMERIC(24,6),
    status        TEXT,
    branch_id     TEXT,
    department_id TEXT,
    portfolio_id  TEXT,
    source_system TEXT
);

CREATE TABLE card_account (
    card_id            TEXT PRIMARY KEY,
    cif                TEXT NOT NULL,
    card_type          TEXT,
    card_number_masked TEXT,
    credit_limit       NUMERIC(24,6),
    current_balance    NUMERIC(24,6),
    status             TEXT,
    issue_date         DATE,
    branch_id          TEXT,
    department_id      TEXT,
    portfolio_id       TEXT,
    source_system      TEXT
);

CREATE TABLE loan_account (
    loan_id           TEXT PRIMARY KEY,
    cif               TEXT NOT NULL,
    loan_type         TEXT,
    principal_amount  NUMERIC(24,6),
    remaining_balance NUMERIC(24,6),
    start_date        DATE,
    end_date          DATE,
    interest_rate     NUMERIC(24,6),
    status            TEXT,
    branch_id         TEXT,
    department_id     TEXT,
    portfolio_id      TEXT,
    source_system     TEXT
);

CREATE TABLE product_catalog (
    product_code     TEXT PRIMARY KEY,
    product_name     TEXT,
    product_category TEXT,
    target_segment   TEXT,
    priority         INTEGER,
    rule_description TEXT,
    rule_sql         TEXT
);

CREATE TABLE product_holding (
    holding_id       BIGINT PRIMARY KEY,
    cif              TEXT NOT NULL,
    product_category TEXT,
    product_code     TEXT,
    product_name     TEXT,
    status           TEXT,
    opened_date      DATE,
    branch_id        TEXT,
    department_id    TEXT,
    portfolio_id     TEXT,
    source_system    TEXT
);

CREATE TABLE interaction_history (
    interaction_id   BIGINT PRIMARY KEY,
    cif              TEXT NOT NULL,
    interaction_date DATE,
    channel          TEXT,
    purpose          TEXT,
    notes            TEXT,
    branch_id        TEXT,
    department_id    TEXT,
    portfolio_id     TEXT,
    source_system    TEXT
);

CREATE TABLE offer_history (
    offer_id        BIGINT PRIMARY KEY,
    cif             TEXT NOT NULL,
    product_code    TEXT,
    product_name    TEXT,
    offer_date      DATE,
    channel         TEXT,
    response_status TEXT,
    response_date   DATE,
    notes           TEXT
);

-- ============================================================================
-- 3. RM WORKSPACE, LEADS, SMART NOTES & AI CONVERSATION MEMORY
-- ============================================================================

CREATE TABLE leads (
    lead_id      TEXT PRIMARY KEY,
    cif          TEXT NOT NULL,
    full_name    TEXT,
    branch_id    TEXT,
    rm_name      TEXT,
    product_code TEXT,
    product_name TEXT,
    action_type  TEXT,
    status       TEXT,
    notes        TEXT,
    created_by   TEXT,
    created_at   TIMESTAMP
);

CREATE TABLE rm_work_queue_status (
    item_key   TEXT PRIMARY KEY,
    cif        TEXT NOT NULL,
    status     TEXT NOT NULL,
    updated_by TEXT,
    updated_at TEXT
);

CREATE TABLE smart_notes (
    note_id                   TEXT PRIMARY KEY,
    cif                       TEXT NOT NULL,
    full_name                 TEXT,
    branch_id                 TEXT,
    rm_name                   TEXT,
    interaction_date          TEXT,
    interaction_time          TEXT,
    interaction_type          TEXT,
    channel                   TEXT,
    location                  TEXT,
    raw_content               TEXT,
    ai_summary                TEXT,
    customer_need             TEXT,
    interested_products_json  TEXT,
    expected_value            DOUBLE PRECISION DEFAULT 0,
    actions_json              TEXT,
    recommended_products_json TEXT,
    sentiment                 TEXT,
    trigger_suppression       INTEGER DEFAULT 0,
    status                    TEXT DEFAULT 'COMPLETED',
    created_by                TEXT,
    created_at                TEXT
);

CREATE TABLE agent_sessions (
    session_id TEXT NOT NULL,
    username   TEXT NOT NULL,
    agent_id   TEXT NOT NULL DEFAULT 'general_rm',
    summary    TEXT NOT NULL DEFAULT '',
    state_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (session_id, username)
);

CREATE TABLE agent_messages (
    id         SERIAL PRIMARY KEY,
    session_id TEXT NOT NULL,
    username   TEXT NOT NULL,
    role       TEXT NOT NULL,
    content    TEXT NOT NULL,
    meta_json  TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

-- ============================================================================
-- 4. INDEXES
-- ============================================================================

CREATE INDEX idx_customer_master_branch ON customer_master (branch_id);
CREATE INDEX idx_deposit_account_cif ON deposit_account (cif);
CREATE INDEX idx_card_account_cif ON card_account (cif);
CREATE INDEX idx_loan_account_cif ON loan_account (cif);
CREATE INDEX idx_product_holding_cif ON product_holding (cif);
CREATE INDEX idx_interaction_history_cif_date ON interaction_history (cif, interaction_date DESC);
CREATE INDEX idx_offer_history_cif ON offer_history (cif);
CREATE INDEX idx_leads_branch ON leads (branch_id);
CREATE UNIQUE INDEX uq_leads_open_cif_product
    ON leads (cif, product_code)
    WHERE status NOT IN ('CLOSED', 'CANCELLED', 'REJECTED', 'CONVERTED');
CREATE INDEX idx_smart_notes_cif_branch ON smart_notes (cif, branch_id);
CREATE INDEX idx_audit_log_created_at ON audit_log (id DESC);
CREATE INDEX idx_ai_telemetry_created_at ON ai_telemetry (id DESC);
CREATE INDEX idx_agent_messages_session ON agent_messages (session_id, username, id);

"""

EXPORT_TABLES: List[str] = [
    "data_grant",
    "customer_master",
    "core_customer",
    "crm_customer",
    "deposit_account",
    "card_account",
    "loan_account",
    "product_catalog",
    "product_holding",
    "interaction_history",
    "offer_history",
    "leads",
    "rm_work_queue_status",
    "smart_notes",
    "audit_log",
    "ai_telemetry",
    "agent_sessions",
    "agent_messages",
]


def sql_literal(val: Any) -> str:
    if val is None:
        return "NULL"
    if isinstance(val, bool):
        return "TRUE" if val else "FALSE"
    if isinstance(val, (int, float)):
        return str(val)
    s = str(val)
    if s == "":
        return "''"
    escaped = s.replace("'", "''")
    return f"'{escaped}'"


def main() -> None:
    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    existing_tables = {
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    }

    chunks: List[str] = [
        PG_SCHEMA_SQL.replace("{generated_at}", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    ]
    chunks.append("-- ============================================================================\n")
    chunks.append("-- 5. SEED DATA\n")
    chunks.append("-- ============================================================================\n\n")

    total_rows = 0
    for tbl in EXPORT_TABLES:
        if tbl not in existing_tables:
            continue
        rows = conn.execute(f'SELECT * FROM "{tbl}"').fetchall()
        if not rows:
            chunks.append(f"-- Table {tbl}: 0 rows\n\n")
            continue
        cols = list(rows[0].keys())
        col_list = ", ".join(cols)
        chunks.append(f"-- Table {tbl}: {len(rows)} rows\n")
        for r in rows:
            vals = []
            for c in cols:
                v = r[c]
                # Empty string in DATE/TIMESTAMP columns -> NULL for PostgreSQL strictness
                if v == "" and (c.endswith("_date") or c in ("dob", "created_at") and tbl == "leads"):
                    v = None
                vals.append(sql_literal(v))
            chunks.append(f"INSERT INTO {tbl} ({col_list}) VALUES ({', '.join(vals)});\n")
        chunks.append("\n")
        total_rows += len(rows)

    chunks.append(
        """-- ============================================================================
-- 6. SYNC SERIAL SEQUENCES
-- ============================================================================

SELECT setval(pg_get_serial_sequence('audit_log', 'id'), COALESCE((SELECT MAX(id) FROM audit_log), 1), true);
SELECT setval(pg_get_serial_sequence('ai_telemetry', 'id'), COALESCE((SELECT MAX(id) FROM ai_telemetry), 1), true);
SELECT setval(pg_get_serial_sequence('agent_messages', 'id'), COALESCE((SELECT MAX(id) FROM agent_messages), 1), true);

COMMIT;
"""
    )

    with open(OUTPUT_SQL_PATH, "w", encoding="utf-8") as f:
        f.write("".join(chunks))

    size_kb = os.path.getsize(OUTPUT_SQL_PATH) / 1024.0
    print(f"Exported {total_rows} rows across {len(existing_tables)} tables -> {OUTPUT_SQL_PATH} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
