"""Switch KBM from multi-tenant SaaS to single-enterprise Knowledge Data Platform with Connected Consumer Apps.

Revision ID: 20261211_0005
Revises: 20261211_0004
Create Date: 2026-12-11
"""

from __future__ import annotations

from alembic import op

revision = "20261211_0005"
down_revision = "20261211_0004"
branch_labels = None
depends_on = None


TAXONOMY_TABLES = [
    "kb_business_domains",
    "kb_business_topics",
    "kb_knowledge_types",
    "kb_document_types",
    "kb_organization_units",
    "kb_applicability_scopes",
    "kb_security_classifications",
]

CORE_TABLES = [
    "kb_documents",
    "kb_document_versions",
    "kb_chunks",
    "kb_ingestion_jobs",
    "kb_audit_feedback",
    "kb_document_access_rules",
    "kb_metadata_change_logs",
    "kb_legacy_mappings",
]


def upgrade() -> None:
    # 1. Remove non-enterprise demo tenant rows (keep primary enterprise data)
    for tbl in CORE_TABLES:
        op.execute(f"DELETE FROM {tbl} WHERE tenant_id <> 'vietabank';")
    for tbl in reversed(TAXONOMY_TABLES):
        op.execute(f"DELETE FROM {tbl} WHERE tenant_id <> 'vietabank';")

    # 2. Drop tenant_id from taxonomy tables and restore clean single-enterprise UNIQUE(code)
    for tbl in TAXONOMY_TABLES:
        op.execute(f"ALTER TABLE {tbl} DROP CONSTRAINT IF EXISTS uq_{tbl}_tenant_code;")
        op.execute(f"DROP INDEX IF EXISTS idx_{tbl}_tenant;")
        op.execute(f"ALTER TABLE {tbl} DROP COLUMN IF EXISTS tenant_id;")
        op.execute(f"ALTER TABLE {tbl} ADD CONSTRAINT {tbl}_code_key UNIQUE (code);")

    # 3. Drop tenant_id from core tables
    op.execute("DROP INDEX IF EXISTS idx_kb_documents_tenant_status;")
    op.execute("DROP INDEX IF EXISTS idx_kb_chunks_tenant_doc;")
    op.execute("DROP INDEX IF EXISTS idx_kb_audit_tenant_created;")
    for tbl in CORE_TABLES:
        op.execute(f"ALTER TABLE {tbl} DROP COLUMN IF EXISTS tenant_id;")

    # 4. Drop kb_tenants table
    op.execute("DROP TABLE IF EXISTS kb_tenants;")

    # 5. Create Enterprise Data Platform Connected Consumer Apps registry
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_consumer_apps (
            app_id            TEXT PRIMARY KEY,
            name              TEXT NOT NULL,
            description       TEXT NOT NULL DEFAULT '',
            allowed_domains   TEXT[] NOT NULL DEFAULT ARRAY['ALL'],
            allowed_units     TEXT[] NOT NULL DEFAULT ARRAY['ALL'],
            max_security_code TEXT NOT NULL DEFAULT 'CONFIDENTIAL',
            can_write         BOOLEAN NOT NULL DEFAULT FALSE,
            status            TEXT NOT NULL DEFAULT 'ACTIVE',
            created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        INSERT INTO kb_consumer_apps (app_id, name, description, allowed_domains, allowed_units, max_security_code, can_write, status)
        VALUES
            (
                'vietabank_c360',
                'VietABank Customer 360 & AI Sales Copilot',
                'Ứng dụng tư vấn khách hàng 360, AI Copilot và quản trị kho tri thức cho RM & Hội sở',
                ARRAY['ALL'],
                ARRAY['ALL'],
                'CONFIDENTIAL',
                TRUE,
                'ACTIVE'
            ),
            (
                'callcenter_ai',
                'AI Tổng đài CSKH & Chatbot',
                'Trợ lý tổng đài trả lời tự động — chỉ được tra cứu tài liệu Công khai thuộc mảng Bán lẻ & Sản phẩm',
                ARRAY['DOM_CREDIT', 'DOM_DEPOSIT', 'DOM_PAYMENT', 'DOM_CUSTOMER', 'DOM_DIGITAL_BANKING', 'DOM_FINANCE'],
                ARRAY['TOAN_HANG', 'NHBL'],
                'PUBLIC',
                FALSE,
                'ACTIVE'
            ),
            (
                'compliance_portal',
                'Cổng Pháp chế & Quản trị Rủi ro',
                'Ứng dụng tra cứu quy chế tuân thủ, rủi ro, vận hành và an toàn thông tin',
                ARRAY['DOM_RISK', 'DOM_LEGAL_COMPLIANCE', 'DOM_OPERATIONS', 'DOM_TECHNOLOGY'],
                ARRAY['ALL'],
                'CONFIDENTIAL',
                FALSE,
                'ACTIVE'
            )
        ON CONFLICT (app_id) DO NOTHING;
        """
    )

    # 6. Track which consumer app performed each search/action in audit log
    op.execute(
        """
        ALTER TABLE kb_audit_feedback
        ADD COLUMN IF NOT EXISTS consumer_app_id TEXT NOT NULL DEFAULT 'vietabank_c360';
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_audit_consumer_app ON kb_audit_feedback (consumer_app_id, created_at DESC);")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_kb_audit_consumer_app;")
    op.execute("ALTER TABLE kb_audit_feedback DROP COLUMN IF EXISTS consumer_app_id;")
    op.execute("DROP TABLE IF EXISTS kb_consumer_apps;")
