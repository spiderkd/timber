"""Durable insights metadata and connection suggestions."""
from alembic import op
from app.models import ConnectionSuggestion

revision = "20261014_insights"
down_revision = "20261014_worldbuilding"
branch_labels = None
depends_on = None

def upgrade():
    op.execute("ALTER TABLE embedding_chunks ADD COLUMN IF NOT EXISTS provider VARCHAR(32) NOT NULL DEFAULT 'gemini'")
    op.execute("ALTER TABLE embedding_chunks ADD COLUMN IF NOT EXISTS source_start INTEGER NOT NULL DEFAULT 0")
    op.execute("ALTER TABLE embedding_chunks ADD COLUMN IF NOT EXISTS source_end INTEGER NOT NULL DEFAULT 0")
    op.execute("ALTER TABLE embedding_chunks ALTER COLUMN source_end SET DEFAULT 0")
    op.execute("UPDATE embedding_chunks SET is_stale = true WHERE source_end = 0")
    op.execute("ALTER TABLE workflow_runs ADD COLUMN IF NOT EXISTS lease_token UUID")
    ConnectionSuggestion.__table__.create(op.get_bind(), checkfirst=True)

def downgrade():
    op.drop_table("connection_suggestions")
    op.drop_column("workflow_runs", "lease_token")
    for column in ["source_end", "source_start", "provider"]:
        op.drop_column("embedding_chunks", column)
