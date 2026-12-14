"""KBM V2 Contract Migration: Drop obsolete V1 columns from kb_documents after V2 reconciliation.

Revision ID: 20261211_0003
Revises: 20261211_0002
Create Date: 2026-12-11
"""

from typing import Sequence, Union

from alembic import op

revision: str = "20261211_0003"
down_revision: Union[str, Sequence[str], None] = "20261211_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_kb_docs_status_dept;")
    op.execute(
        """
        ALTER TABLE kb_documents
            DROP COLUMN IF EXISTS doc_type,
            DROP COLUMN IF EXISTS department,
            DROP COLUMN IF EXISTS category,
            DROP COLUMN IF EXISTS security_level,
            DROP COLUMN IF EXISTS version,
            DROP COLUMN IF EXISTS parent_doc_id,
            DROP COLUMN IF EXISTS issued_date,
            DROP COLUMN IF EXISTS effective_date,
            DROP COLUMN IF EXISTS chunk_mode,
            DROP COLUMN IF EXISTS file_name,
            DROP COLUMN IF EXISTS file_size,
            DROP COLUMN IF EXISTS mime_type,
            DROP COLUMN IF EXISTS minio_object_key,
            DROP COLUMN IF EXISTS page_count,
            DROP COLUMN IF EXISTS chunk_count;
        """
    )
    op.execute("ALTER TABLE kb_chunks ALTER COLUMN version_id SET NOT NULL;")
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_docs_v2_status_sec ON kb_documents(status, security_classification_id);")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_kb_docs_v2_status_sec;")
    op.execute("ALTER TABLE kb_chunks ALTER COLUMN version_id DROP NOT NULL;")
    op.execute(
        """
        ALTER TABLE kb_documents
            ADD COLUMN IF NOT EXISTS doc_type TEXT DEFAULT '',
            ADD COLUMN IF NOT EXISTS department TEXT NOT NULL DEFAULT 'TOAN_HANG',
            ADD COLUMN IF NOT EXISTS category TEXT NOT NULL DEFAULT 'Quy định & Pháp lý',
            ADD COLUMN IF NOT EXISTS security_level TEXT NOT NULL DEFAULT 'PUBLIC',
            ADD COLUMN IF NOT EXISTS version INTEGER NOT NULL DEFAULT 1,
            ADD COLUMN IF NOT EXISTS parent_doc_id INTEGER REFERENCES kb_documents(doc_id) ON DELETE SET NULL,
            ADD COLUMN IF NOT EXISTS issued_date TEXT DEFAULT '',
            ADD COLUMN IF NOT EXISTS effective_date TEXT DEFAULT '',
            ADD COLUMN IF NOT EXISTS chunk_mode TEXT NOT NULL DEFAULT 'HYBRID',
            ADD COLUMN IF NOT EXISTS file_name TEXT NOT NULL DEFAULT '',
            ADD COLUMN IF NOT EXISTS file_size INTEGER NOT NULL DEFAULT 0,
            ADD COLUMN IF NOT EXISTS mime_type TEXT NOT NULL DEFAULT 'application/pdf',
            ADD COLUMN IF NOT EXISTS minio_object_key TEXT NOT NULL DEFAULT '',
            ADD COLUMN IF NOT EXISTS page_count INTEGER NOT NULL DEFAULT 0,
            ADD COLUMN IF NOT EXISTS chunk_count INTEGER NOT NULL DEFAULT 0;
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_docs_status_dept ON kb_documents(status, department, security_level);")
