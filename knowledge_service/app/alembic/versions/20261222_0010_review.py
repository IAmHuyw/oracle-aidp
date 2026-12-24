"""Persist document review assignment separately from approval."""
from alembic import op

revision = "20261222_0010"
down_revision = "20261221_0009"


def upgrade():
    op.execute("ALTER TABLE kb_documents ADD COLUMN assigned_reviewer text, ADD COLUMN return_reason text")


def downgrade():
    op.execute("ALTER TABLE kb_documents DROP COLUMN assigned_reviewer, DROP COLUMN return_reason")
