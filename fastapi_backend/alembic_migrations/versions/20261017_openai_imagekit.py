"""Remove obsolete Gemini vectors and their durable analysis state.

This data migration intentionally cannot recreate deleted provider output.
Journals, revisions, accepted relationships, images, auth and research are retained.
"""
from alembic import op
import sqlalchemy as sa

revision = "20261017_openai_imagekit"
down_revision = "20261015_dayone"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    old_ids = connection.execute(sa.text("SELECT id::text FROM workflow_runs WHERE kind = 'analysis' AND input_data->>'provider' = 'gemini'")).scalars().all()
    # Both current and stale vectors from the retired provider must disappear.
    connection.execute(sa.text("DELETE FROM embedding_chunks WHERE provider = 'gemini' OR model LIKE 'gemini-%'"))
    connection.execute(sa.text("UPDATE connection_suggestions SET is_stale = true WHERE status = 'suggested'"))
    for run_id in old_ids:
        connection.execute(sa.text("UPDATE workflow_runs SET status = 'cancelled', lease_token = NULL, error = 'Gemini embeddings retired. Analyze the current entry with OpenAI.', result_data = '{}'::json WHERE id = CAST(:id AS uuid)"), {"id": run_id})
        # LangGraph creates these outside Alembic. Only remove the old analysis threads.
        for table in ("checkpoint_writes", "checkpoint_blobs", "checkpoints"):
            if connection.execute(sa.text("SELECT to_regclass(:name)"), {"name": f"public.{table}"}).scalar():
                connection.execute(sa.text(f'DELETE FROM "{table}" WHERE thread_id = :id'), {"id": run_id})


def downgrade():
    # Restoring the former vectors requires the private pre-migration backup.
    pass
