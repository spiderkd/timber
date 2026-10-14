"""create worldbuilding notebook tables

Revision ID: 20261014_worldbuilding
Revises: b389592974f8
Create Date: 2026-10-14
"""

from alembic import op
from app.models import Base

revision = "20261014_worldbuilding"
down_revision = "b389592974f8"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("ALTER TABLE \"user\" ADD COLUMN IF NOT EXISTS preferences JSON NOT NULL DEFAULT '{}'::json")
    Base.metadata.create_all(op.get_bind())


def downgrade():
    for table in [
        "workflow_runs", "embedding_chunks", "research_briefs", "activity",
        "attachments", "events", "relationships", "entry_links", "revisions",
        "entries", "worlds",
    ]:
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
