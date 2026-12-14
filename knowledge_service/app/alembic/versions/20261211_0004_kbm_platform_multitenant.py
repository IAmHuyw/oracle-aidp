"""KBM Platform Multi-Tenant Migration: kb_tenants table + tenant_id across all KBM tables
with per-tenant unique constraints so INDA, VietABank, and future tenants are strictly isolated.

Revision ID: 20261211_0004
Revises: 20261211_0003
Create Date: 2026-12-11
"""

from typing import Sequence, Union

from alembic import op

revision: str = "20261211_0004"
down_revision: Union[str, Sequence[str], None] = "20261211_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TAXONOMY_TABLES = (
    "kb_business_domains",
    "kb_business_topics",
    "kb_knowledge_types",
    "kb_document_types",
    "kb_organization_units",
    "kb_applicability_scopes",
    "kb_security_classifications",
)

CORE_TABLES = (
    "kb_documents",
    "kb_document_versions",
    "kb_chunks",
    "kb_ingestion_jobs",
    "kb_audit_feedback",
    "kb_document_access_rules",
    "kb_metadata_change_logs",
    "kb_legacy_mappings",
)


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_tenants (
            tenant_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            deployment_mode TEXT NOT NULL DEFAULT 'MULTI_TENANT',
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        INSERT INTO kb_tenants (tenant_id, name, deployment_mode, status)
        VALUES
            ('vietabank', 'Ngân hàng TMCP Việt Á (VietABank)', 'ON_PREM_READY', 'ACTIVE'),
            ('inda', 'INDA Enterprise', 'SAAS_MULTI_TENANT', 'ACTIVE')
        ON CONFLICT (tenant_id) DO NOTHING;
        """
    )

    for tbl in TAXONOMY_TABLES:
        op.execute(
            f"ALTER TABLE {tbl} ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'vietabank' REFERENCES kb_tenants(tenant_id) ON DELETE RESTRICT;"
        )
        op.execute(f"ALTER TABLE {tbl} DROP CONSTRAINT IF EXISTS {tbl}_code_key;")
        op.execute(
            f"""
            DO $$ BEGIN
                ALTER TABLE {tbl} ADD CONSTRAINT uq_{tbl}_tenant_code UNIQUE (tenant_id, code);
            EXCEPTION WHEN duplicate_table OR duplicate_object THEN NULL;
            END $$;
            """
        )
        op.execute(f"CREATE INDEX IF NOT EXISTS idx_{tbl}_tenant ON {tbl}(tenant_id, status);")

    for tbl in CORE_TABLES:
        op.execute(
            f"ALTER TABLE {tbl} ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'vietabank' REFERENCES kb_tenants(tenant_id) ON DELETE RESTRICT;"
        )
        op.execute(f"CREATE INDEX IF NOT EXISTS idx_{tbl}_tenant ON {tbl}(tenant_id);")

    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_docs_tenant_status ON kb_documents(tenant_id, status, security_classification_id);")
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_chunks_tenant_ver ON kb_chunks(tenant_id, version_id, chunk_index);")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_kb_chunks_tenant_ver;")
    op.execute("DROP INDEX IF EXISTS idx_kb_docs_tenant_status;")
    for tbl in CORE_TABLES:
        op.execute(f"DROP INDEX IF EXISTS idx_{tbl}_tenant;")
        op.execute(f"ALTER TABLE {tbl} DROP COLUMN IF EXISTS tenant_id;")
    for tbl in TAXONOMY_TABLES:
        op.execute(f"DROP INDEX IF EXISTS idx_{tbl}_tenant;")
        op.execute(f"ALTER TABLE {tbl} DROP CONSTRAINT IF EXISTS uq_{tbl}_tenant_code;")
        op.execute(f"ALTER TABLE {tbl} DROP COLUMN IF EXISTS tenant_id;")
        op.execute(f"ALTER TABLE {tbl} ADD CONSTRAINT {tbl}_code_key UNIQUE (code);")
    op.execute("DROP TABLE IF EXISTS kb_tenants CASCADE;")
