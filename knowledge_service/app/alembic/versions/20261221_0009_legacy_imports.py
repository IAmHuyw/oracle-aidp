"""Preserve previously implicit retrieval for imported organizational rules only."""

from alembic import op

revision = "20261221_0009"
down_revision = "20261221_0008"


def upgrade():
    op.execute("""INSERT INTO kb_document_access_rules(doc_id,subject_type,subject_value,action,effect,created_by)
        SELECT doc_id,subject_type,subject_value,'RETRIEVE','ALLOW','drive_0009'
        FROM kb_document_access_rules JOIN kb_documents USING(doc_id)
        WHERE source_type='DRIVE_IMPORT' AND subject_type='ORG_UNIT' AND action='VIEW' AND effect='ALLOW'
        ON CONFLICT DO NOTHING""")


def downgrade():
    op.execute("DELETE FROM kb_document_access_rules WHERE created_by='drive_0009'")
