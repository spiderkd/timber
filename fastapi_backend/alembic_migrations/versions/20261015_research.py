"""Independent research topics and source-bound generated reports."""
from alembic import op
import sqlalchemy as sa

revision = "20261015_research"
down_revision = "20261014_insights"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE research_briefs ADD COLUMN IF NOT EXISTS mode VARCHAR(16) NOT NULL DEFAULT 'quick'")
    op.execute("ALTER TABLE research_briefs ADD COLUMN IF NOT EXISTS report JSON")
    op.execute("ALTER TABLE research_briefs ADD COLUMN IF NOT EXISTS search_queries JSON NOT NULL DEFAULT '[]'::json")


def downgrade():
    for column in ["search_queries", "report", "mode"]:
        op.drop_column("research_briefs", column)
