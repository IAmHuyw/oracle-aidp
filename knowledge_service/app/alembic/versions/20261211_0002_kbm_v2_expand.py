"""KBM V2 Expand Migration: Taxonomy tables, Organization Units, Applicability Scopes,
Security Classifications, Document Versions, N-N mappings, Access Rules & Governance logs.

Revision ID: 20261211_0002
Revises: 20261210_0001
Create Date: 2026-12-11
"""

from typing import Sequence, Union

from alembic import op

revision: str = "20261211_0002"
down_revision: Union[str, Sequence[str], None] = "20261210_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Taxonomy & Reference Tables (DB-driven, no hardcoded business enums)
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_business_domains (
            id SERIAL PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            parent_id INTEGER REFERENCES kb_business_domains(id) ON DELETE RESTRICT,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            sort_order INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_business_topics (
            id SERIAL PRIMARY KEY,
            domain_id INTEGER NOT NULL REFERENCES kb_business_domains(id) ON DELETE RESTRICT,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            parent_id INTEGER REFERENCES kb_business_topics(id) ON DELETE RESTRICT,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            sort_order INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_knowledge_types (
            id SERIAL PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            sort_order INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_document_types (
            id SERIAL PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            doc_group TEXT NOT NULL DEFAULT 'Văn bản nội bộ',
            description TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            sort_order INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_organization_units (
            id SERIAL PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            unit_type TEXT NOT NULL DEFAULT 'KHOI',
            parent_id INTEGER REFERENCES kb_organization_units(id) ON DELETE RESTRICT,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            valid_from DATE,
            valid_to DATE,
            sort_order INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_applicability_scopes (
            id SERIAL PRIMARY KEY,
            scope_type TEXT NOT NULL DEFAULT 'ORGANIZATION',
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            parent_id INTEGER REFERENCES kb_applicability_scopes(id) ON DELETE RESTRICT,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            sort_order INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_security_classifications (
            id SERIAL PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            rank INTEGER NOT NULL DEFAULT 10,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    # 2. Document Versions (separates logical Document from binary/effective-dated Version)
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_document_versions (
            version_id SERIAL PRIMARY KEY,
            doc_id INTEGER NOT NULL REFERENCES kb_documents(doc_id) ON DELETE CASCADE,
            version_no INTEGER NOT NULL DEFAULT 1,
            file_name TEXT NOT NULL,
            file_format TEXT NOT NULL DEFAULT 'PDF',
            mime_type TEXT NOT NULL DEFAULT 'application/pdf',
            file_size INTEGER NOT NULL DEFAULT 0,
            minio_object_key TEXT NOT NULL,
            checksum_sha256 TEXT NOT NULL DEFAULT '',
            chunk_mode TEXT NOT NULL DEFAULT 'HYBRID',
            page_count INTEGER NOT NULL DEFAULT 0,
            chunk_count INTEGER NOT NULL DEFAULT 0,
            issued_at DATE,
            effective_from DATE,
            effective_to DATE,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            supersedes_version_id INTEGER REFERENCES kb_document_versions(version_id) ON DELETE SET NULL,
            created_by TEXT NOT NULL DEFAULT 'system',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (doc_id, version_no)
        );
        """
    )

    # 3. Expand kb_documents, kb_chunks, kb_ingestion_jobs (non-destructive)
    op.execute(
        """
        ALTER TABLE kb_documents
            ADD COLUMN IF NOT EXISTS document_type_id INTEGER REFERENCES kb_document_types(id) ON DELETE RESTRICT,
            ADD COLUMN IF NOT EXISTS primary_knowledge_type_id INTEGER REFERENCES kb_knowledge_types(id) ON DELETE RESTRICT,
            ADD COLUMN IF NOT EXISTS security_classification_id INTEGER REFERENCES kb_security_classifications(id) ON DELETE RESTRICT,
            ADD COLUMN IF NOT EXISTS source_type TEXT NOT NULL DEFAULT 'UPLOAD',
            ADD COLUMN IF NOT EXISTS current_version_id INTEGER REFERENCES kb_document_versions(version_id) ON DELETE SET NULL,
            ADD COLUMN IF NOT EXISTS reviewed_by TEXT NOT NULL DEFAULT '',
            ADD COLUMN IF NOT EXISTS approved_by TEXT NOT NULL DEFAULT '',
            ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ;
        """
    )

    op.execute(
        """
        ALTER TABLE kb_chunks
            ADD COLUMN IF NOT EXISTS version_id INTEGER REFERENCES kb_document_versions(version_id) ON DELETE CASCADE;
        """
    )

    op.execute(
        """
        ALTER TABLE kb_ingestion_jobs
            ADD COLUMN IF NOT EXISTS version_id INTEGER REFERENCES kb_document_versions(version_id) ON DELETE CASCADE;
        """
    )

    # 4. Multi-dimensional N-N Mappings
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_document_domains (
            doc_id INTEGER NOT NULL REFERENCES kb_documents(doc_id) ON DELETE CASCADE,
            domain_id INTEGER NOT NULL REFERENCES kb_business_domains(id) ON DELETE RESTRICT,
            PRIMARY KEY (doc_id, domain_id)
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_document_topics (
            doc_id INTEGER NOT NULL REFERENCES kb_documents(doc_id) ON DELETE CASCADE,
            topic_id INTEGER NOT NULL REFERENCES kb_business_topics(id) ON DELETE RESTRICT,
            PRIMARY KEY (doc_id, topic_id)
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_document_units (
            doc_id INTEGER NOT NULL REFERENCES kb_documents(doc_id) ON DELETE CASCADE,
            unit_id INTEGER NOT NULL REFERENCES kb_organization_units(id) ON DELETE RESTRICT,
            relationship_type TEXT NOT NULL DEFAULT 'OWNER_UNIT',
            PRIMARY KEY (doc_id, unit_id, relationship_type)
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_document_applicability (
            doc_id INTEGER NOT NULL REFERENCES kb_documents(doc_id) ON DELETE CASCADE,
            scope_id INTEGER NOT NULL REFERENCES kb_applicability_scopes(id) ON DELETE RESTRICT,
            PRIMARY KEY (doc_id, scope_id)
        );
        """
    )

    # 5. Resource Access Control Rules (explicit DENY > ALLOW)
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_document_access_rules (
            rule_id SERIAL PRIMARY KEY,
            doc_id INTEGER NOT NULL REFERENCES kb_documents(doc_id) ON DELETE CASCADE,
            subject_type TEXT NOT NULL,
            subject_value TEXT NOT NULL,
            action TEXT NOT NULL DEFAULT 'VIEW',
            effect TEXT NOT NULL DEFAULT 'ALLOW',
            created_by TEXT NOT NULL DEFAULT 'system',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (doc_id, subject_type, subject_value, action)
        );
        """
    )

    # 6. Governance: Metadata Change Logs & Legacy V1->V2 Reconciliation Mappings
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_metadata_change_logs (
            id SERIAL PRIMARY KEY,
            doc_id INTEGER NOT NULL REFERENCES kb_documents(doc_id) ON DELETE CASCADE,
            changed_by TEXT NOT NULL DEFAULT 'system',
            before_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            after_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_legacy_mappings (
            id SERIAL PRIMARY KEY,
            entity_type TEXT NOT NULL,
            legacy_id TEXT NOT NULL,
            target_id TEXT NOT NULL,
            mapping_status TEXT NOT NULL DEFAULT 'MAPPED',
            mapping_rule TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            migrated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (entity_type, legacy_id)
        );
        """
    )

    # 7. Indexes for V2 queries & filters
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_doc_versions_doc ON kb_document_versions(doc_id, status, version_no DESC);")
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_doc_versions_checksum ON kb_document_versions(checksum_sha256);")
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_doc_versions_effective ON kb_document_versions(effective_from, effective_to);")
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_chunks_version_id ON kb_chunks(version_id, chunk_index);")
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_doc_domains_domain ON kb_document_domains(domain_id, doc_id);")
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_doc_topics_topic ON kb_document_topics(topic_id, doc_id);")
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_doc_units_unit ON kb_document_units(unit_id, relationship_type, doc_id);")
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_doc_app_scope ON kb_document_applicability(scope_id, doc_id);")
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_access_rules_doc ON kb_document_access_rules(doc_id, effect, subject_type, subject_value);")
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_meta_logs_doc ON kb_metadata_change_logs(doc_id, created_at DESC);")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS kb_legacy_mappings CASCADE;")
    op.execute("DROP TABLE IF EXISTS kb_metadata_change_logs CASCADE;")
    op.execute("DROP TABLE IF EXISTS kb_document_access_rules CASCADE;")
    op.execute("DROP TABLE IF EXISTS kb_document_applicability CASCADE;")
    op.execute("DROP TABLE IF EXISTS kb_document_units CASCADE;")
    op.execute("DROP TABLE IF EXISTS kb_document_topics CASCADE;")
    op.execute("DROP TABLE IF EXISTS kb_document_domains CASCADE;")
    op.execute("ALTER TABLE kb_ingestion_jobs DROP COLUMN IF EXISTS version_id;")
    op.execute("ALTER TABLE kb_chunks DROP COLUMN IF EXISTS version_id;")
    op.execute(
        """
        ALTER TABLE kb_documents
            DROP COLUMN IF EXISTS reviewed_at,
            DROP COLUMN IF EXISTS approved_by,
            DROP COLUMN IF EXISTS reviewed_by,
            DROP COLUMN IF EXISTS current_version_id,
            DROP COLUMN IF EXISTS source_type,
            DROP COLUMN IF EXISTS security_classification_id,
            DROP COLUMN IF EXISTS primary_knowledge_type_id,
            DROP COLUMN IF EXISTS document_type_id;
        """
    )
    op.execute("DROP TABLE IF EXISTS kb_document_versions CASCADE;")
    op.execute("DROP TABLE IF EXISTS kb_security_classifications CASCADE;")
    op.execute("DROP TABLE IF EXISTS kb_applicability_scopes CASCADE;")
    op.execute("DROP TABLE IF EXISTS kb_organization_units CASCADE;")
    op.execute("DROP TABLE IF EXISTS kb_document_types CASCADE;")
    op.execute("DROP TABLE IF EXISTS kb_knowledge_types CASCADE;")
    op.execute("DROP TABLE IF EXISTS kb_business_topics CASCADE;")
    op.execute("DROP TABLE IF EXISTS kb_business_domains CASCADE;")
