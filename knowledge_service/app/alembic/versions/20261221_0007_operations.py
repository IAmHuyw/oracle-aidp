"""Knowledge governance and durable ingestion queue."""

from alembic import op

revision = "20261221_0007"
down_revision = "20261215_0006"


def upgrade():
    op.execute("""
        CREATE TABLE kb_group_members(group_name text, member text, PRIMARY KEY(group_name,member));
        CREATE TABLE kb_pipeline(source text PRIMARY KEY, enabled boolean DEFAULT false,
            minutes int DEFAULT 60, mode text DEFAULT 'HYBRID', last_run timestamptz);
        INSERT INTO kb_pipeline(source) VALUES ('File Server');
        CREATE TABLE kb_sync_runs(id bigserial PRIMARY KEY, created_at timestamptz DEFAULT now(), actor text);
        CREATE TABLE kb_sync_jobs(id bigserial PRIMARY KEY, run_id bigint REFERENCES kb_sync_runs,
            filename text, status text DEFAULT 'QUEUED', doc_id bigint REFERENCES kb_documents ON DELETE SET NULL,
            error text, updated_at timestamptz DEFAULT now(), UNIQUE(run_id,filename));
    """)


def downgrade():
    op.execute("DROP TABLE kb_sync_jobs,kb_sync_runs,kb_pipeline,kb_group_members")
