"""Let another system (the Knowledge Hub) store its documents in the search index."""
from alembic import op

revision = "20261224_0011"
down_revision = "20261222_0010"


def upgrade():
    op.execute("ALTER TABLE kb_documents ADD COLUMN external_ref text")
    op.execute("CREATE UNIQUE INDEX uq_kb_documents_external_ref ON kb_documents (external_ref) WHERE external_ref IS NOT NULL")


def downgrade():
    op.execute("DELETE FROM kb_documents WHERE external_ref IS NOT NULL")
    op.execute("DROP INDEX uq_kb_documents_external_ref")
    op.execute("ALTER TABLE kb_documents DROP COLUMN external_ref")
