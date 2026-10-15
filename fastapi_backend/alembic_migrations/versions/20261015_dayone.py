"""Preserve source metadata for imported journal entries."""
from alembic import op
import sqlalchemy as sa

revision = "20261015_dayone"
down_revision = "20261015_research"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE entries ADD COLUMN IF NOT EXISTS import_metadata JSON NOT NULL DEFAULT '{}'::json")


def downgrade():
    op.drop_column("entries", "import_metadata")
