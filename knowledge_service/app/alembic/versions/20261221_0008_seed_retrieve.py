"""Keep retrieval explicit for sample documents after splitting VIEW from DOWNLOAD."""

from alembic import op

revision = "20261221_0008"
down_revision = "20261221_0007"


def upgrade():
    op.execute("""INSERT INTO kb_document_access_rules(doc_id,subject_type,subject_value,action,effect,created_by)
        SELECT doc_id,subject_type,subject_value,'RETRIEVE','ALLOW','seed_0008'
        FROM kb_document_access_rules JOIN kb_documents USING(doc_id)
        WHERE source_type='SEED' AND action='VIEW' AND effect='ALLOW'
        ON CONFLICT DO NOTHING""")


def downgrade():
    op.execute("DELETE FROM kb_document_access_rules WHERE created_by='seed_0008'")
