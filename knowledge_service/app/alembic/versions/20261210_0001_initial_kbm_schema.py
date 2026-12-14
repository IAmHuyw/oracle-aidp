"""Initial KBM schema: pgvector extension, 4 core tables, GIN/HNSW indexes.

Revision ID: 20261210_0001
Revises: None
Create Date: 2026-12-10
"""

from typing import Sequence, Union

from alembic import op

from app.settings import get_settings

revision: str = "20261210_0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    dim = get_settings().kbm_embedding_dim
    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_documents (
            doc_id SERIAL PRIMARY KEY,
            doc_code TEXT NOT NULL,
            title TEXT NOT NULL,
            doc_type TEXT DEFAULT '',
            language TEXT DEFAULT 'vi',
            department TEXT NOT NULL DEFAULT 'TOAN_HANG',
            category TEXT NOT NULL DEFAULT 'Quy định & Pháp lý',
            tags TEXT[] NOT NULL DEFAULT '{}',
            security_level TEXT NOT NULL DEFAULT 'PUBLIC',
            version INTEGER NOT NULL DEFAULT 1,
            parent_doc_id INTEGER REFERENCES kb_documents(doc_id) ON DELETE SET NULL,
            status TEXT NOT NULL DEFAULT 'PROCESSING',
            needs_metadata_review BOOLEAN NOT NULL DEFAULT FALSE,
            issued_date TEXT DEFAULT '',
            effective_date TEXT DEFAULT '',
            chunk_mode TEXT NOT NULL DEFAULT 'HYBRID',
            file_name TEXT NOT NULL,
            file_size INTEGER NOT NULL DEFAULT 0,
            mime_type TEXT NOT NULL DEFAULT 'application/pdf',
            minio_object_key TEXT NOT NULL,
            page_count INTEGER NOT NULL DEFAULT 0,
            chunk_count INTEGER NOT NULL DEFAULT 0,
            created_by TEXT NOT NULL DEFAULT 'system',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    op.execute(
        f"""
        CREATE TABLE IF NOT EXISTS kb_chunks (
            chunk_id SERIAL PRIMARY KEY,
            doc_id INTEGER NOT NULL REFERENCES kb_documents(doc_id) ON DELETE CASCADE,
            chunk_index INTEGER NOT NULL,
            section_title TEXT NOT NULL DEFAULT '',
            page_number INTEGER NOT NULL DEFAULT 1,
            content TEXT NOT NULL,
            token_count INTEGER NOT NULL DEFAULT 0,
            tsv TSVECTOR GENERATED ALWAYS AS (
                to_tsvector('simple', coalesce(section_title, '') || ' ' || coalesce(content, ''))
            ) STORED,
            embedding VECTOR({dim})
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_ingestion_jobs (
            job_id SERIAL PRIMARY KEY,
            doc_id INTEGER NOT NULL REFERENCES kb_documents(doc_id) ON DELETE CASCADE,
            job_type TEXT NOT NULL DEFAULT 'INGEST',
            status TEXT NOT NULL DEFAULT 'PENDING',
            progress INTEGER NOT NULL DEFAULT 0,
            error_message TEXT DEFAULT '',
            started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            finished_at TIMESTAMPTZ
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS kb_audit_feedback (
            id SERIAL PRIMARY KEY,
            username TEXT NOT NULL DEFAULT 'anonymous',
            agent_id TEXT DEFAULT '',
            action_type TEXT NOT NULL,
            doc_id INTEGER,
            query_text TEXT DEFAULT '',
            returned_chunk_ids INTEGER[] DEFAULT '{}',
            detail_json JSONB DEFAULT '{}'::jsonb,
            rating TEXT DEFAULT '',
            comment TEXT DEFAULT '',
            latency_ms INTEGER DEFAULT 0,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_docs_status_dept ON kb_documents(status, department, security_level);")
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_chunks_doc_idx ON kb_chunks(doc_id, chunk_index);")
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_chunks_tsv ON kb_chunks USING GIN(tsv);")
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_kb_chunks_embedding_hnsw
        ON kb_chunks USING hnsw (embedding vector_cosine_ops);
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS idx_kb_audit_created ON kb_audit_feedback(created_at DESC);")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS kb_audit_feedback CASCADE;")
    op.execute("DROP TABLE IF EXISTS kb_ingestion_jobs CASCADE;")
    op.execute("DROP TABLE IF EXISTS kb_chunks CASCADE;")
    op.execute("DROP TABLE IF EXISTS kb_documents CASCADE;")
