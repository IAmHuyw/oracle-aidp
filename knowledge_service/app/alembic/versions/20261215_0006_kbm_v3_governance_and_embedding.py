"""KBM V3 Governance, Knowledge Tier, Embedding Tracking, Revision & Trace ID Migration.

Revision ID: 20261215_0006
Revises: 20261211_0005
Create Date: 2026-12-14
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "20261215_0006"
down_revision: Union[str, Sequence[str], None] = "20261211_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Governance & multi-version lineage columns on kb_documents (additive, backward-compatible)
    op.execute(
        """
        ALTER TABLE kb_documents
            ADD COLUMN IF NOT EXISTS knowledge_tier TEXT NOT NULL DEFAULT 'OFFICIAL',
            ADD COLUMN IF NOT EXISTS source_org TEXT NOT NULL DEFAULT 'VIETABANK',
            ADD COLUMN IF NOT EXISTS supersedes_doc_id INTEGER REFERENCES kb_documents(doc_id) ON DELETE SET NULL;
        """
    )
    # Isolate starter SEED demo documents from production OFFICIAL retrieval without deleting data
    op.execute(
        """
        UPDATE kb_documents
        SET knowledge_tier = 'DEMO'
        WHERE source_type = 'SEED' AND knowledge_tier = 'OFFICIAL';
        """
    )

    # 2. Embedding model & status tracking on kb_document_versions and kb_chunks
    op.execute(
        """
        ALTER TABLE kb_document_versions
            ADD COLUMN IF NOT EXISTS embedding_model TEXT NOT NULL DEFAULT '',
            ADD COLUMN IF NOT EXISTS embedding_dim INTEGER NOT NULL DEFAULT 768,
            ADD COLUMN IF NOT EXISTS embedding_status TEXT NOT NULL DEFAULT 'READY';
        """
    )
    op.execute(
        """
        ALTER TABLE kb_chunks
            ADD COLUMN IF NOT EXISTS embedding_model TEXT NOT NULL DEFAULT '';
        """
    )

    # 3. End-to-end trace_id on kb_audit_feedback
    op.execute(
        """
        ALTER TABLE kb_audit_feedback
            ADD COLUMN IF NOT EXISTS trace_id TEXT NOT NULL DEFAULT '';
        """
    )

    # 4. System revision counter for cache invalidation across Core AI & consumer apps
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_system_state (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            kb_revision BIGINT NOT NULL DEFAULT 1,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )
    op.execute(
        """
        INSERT INTO kb_system_state (id, kb_revision)
        VALUES (1, 1)
        ON CONFLICT (id) DO NOTHING;
        """
    )

    # 5. Indexes
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_docs_tier_status ON kb_documents(knowledge_tier, status);")
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_docs_source_org ON kb_documents(source_org);")
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_chunks_embed_model ON kb_chunks(embedding_model, version_id);")
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_audit_trace_id ON kb_audit_feedback(trace_id);")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_kb_audit_trace_id;")
    op.execute("DROP INDEX IF EXISTS idx_kb_chunks_embed_model;")
    op.execute("DROP INDEX IF EXISTS idx_kb_docs_source_org;")
    op.execute("DROP INDEX IF EXISTS idx_kb_docs_tier_status;")
    op.execute("DROP TABLE IF EXISTS kb_system_state;")
    op.execute("ALTER TABLE kb_audit_feedback DROP COLUMN IF EXISTS trace_id;")
    op.execute("ALTER TABLE kb_chunks DROP COLUMN IF EXISTS embedding_model;")
    op.execute(
        """
        ALTER TABLE kb_document_versions
            DROP COLUMN IF EXISTS embedding_status,
            DROP COLUMN IF EXISTS embedding_dim,
            DROP COLUMN IF EXISTS embedding_model;
        """
    )
    op.execute(
        """
        ALTER TABLE kb_documents
            DROP COLUMN IF EXISTS supersedes_doc_id,
            DROP COLUMN IF EXISTS source_org,
            DROP COLUMN IF EXISTS knowledge_tier;
        """
    )
