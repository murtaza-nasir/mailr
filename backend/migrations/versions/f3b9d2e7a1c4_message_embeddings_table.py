"""Message vectors move from messages.embedding to a table of their own, message_embeddings

Every new version of a messages row (mark read, archive, a label, triage results) also went into
the HNSW index on messages.embedding (about 224 MB on production): marking one message read took
53 ms, archiving 500 several seconds. The vectors and their index now live in message_embeddings
(one row per message with a vector), so an update of a message no longer touches them.

The copy is one INSERT ... SELECT; the HNSW index is built after it, which is faster than
filling an index row by row. Then the old index and columns go. Dropping a column only marks it
dropped: the old vectors' space is reused as rows are rewritten (VACUUM FULL gives it back at once).

A message whose passages have vectors but which has no message vector gets one back from them
(intel.message_vectors, checked hourly): ix_passage_embedded keeps that check cheap.

Revision ID: f3b9d2e7a1c4
Revises: b7e3d9a1c5f2
Create Date: 2026-12-22 18:00:00

"""
from collections.abc import Sequence

from alembic import op

revision: str = 'f3b9d2e7a1c4'
down_revision: str | Sequence[str] | None = 'b7e3d9a1c5f2'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# For the HNSW build, in this transaction only. With the whole graph in memory the build is about
# four times faster (50k vectors in the dev database: 25 s with 512 MB, 102 s with the default
# 64 MB). No parallel workers: a parallel build keeps the graph in shared memory, and Docker's
# 64 MB /dev/shm made it fail ("could not resize shared memory segment").
_BUILD = ("SET LOCAL maintenance_work_mem = '512MB'", "SET LOCAL max_parallel_maintenance_workers = 0")


def upgrade() -> None:
    op.execute("""
        CREATE TABLE message_embeddings (
            message_id BIGINT PRIMARY KEY REFERENCES messages (id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL,
            embedding vector(512) NOT NULL,
            embed_model VARCHAR(200)
        )""")
    op.execute("""
        INSERT INTO message_embeddings (message_id, user_id, embedding, embed_model)
        SELECT id, user_id, embedding, embed_model FROM messages WHERE embedding IS NOT NULL
        ORDER BY id""")
    for setting in _BUILD:
        op.execute(setting)
    op.execute("CREATE INDEX ix_msg_emb_hnsw ON message_embeddings USING hnsw (embedding vector_cosine_ops)")
    op.execute("CREATE INDEX ix_msg_emb_user ON message_embeddings (user_id)")
    # The hourly check for messages with passage vectors but no message vector (a restore from a
    # dump without message_embeddings' rows; intel/embed.missing_message_vectors).
    op.execute("CREATE INDEX ix_passage_embedded ON message_passages (message_id, embed_model) "
               "WHERE embedding IS NOT NULL")
    op.execute("DROP INDEX IF EXISTS ix_msg_embedding")
    op.execute("ALTER TABLE messages DROP COLUMN embedding, DROP COLUMN embed_model")
    op.execute("ANALYZE message_embeddings")


def downgrade() -> None:
    op.execute("ALTER TABLE messages ADD COLUMN embedding vector(512), ADD COLUMN embed_model VARCHAR(200)")
    op.execute("""
        UPDATE messages m SET embedding = e.embedding, embed_model = e.embed_model
        FROM message_embeddings e WHERE e.message_id = m.id""")
    for setting in _BUILD:
        op.execute(setting)
    op.execute("CREATE INDEX ix_msg_embedding ON messages USING hnsw (embedding vector_cosine_ops)")
    op.execute("DROP INDEX IF EXISTS ix_passage_embedded")
    op.execute("DROP TABLE message_embeddings")
