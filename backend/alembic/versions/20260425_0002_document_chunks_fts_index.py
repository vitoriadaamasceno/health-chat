"""add document_chunks full text search index

Revision ID: 20260425_0002
Revises: 20260419_0001
Create Date: 2026-04-25 00:00:00

"""
from alembic import op


# revision identifiers, used by Alembic.
revision = "20260425_0002"
down_revision = "20260419_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_document_chunks_text_fts
        ON document_chunks
        USING GIN (to_tsvector('portuguese', text));
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_document_chunks_text_fts;")