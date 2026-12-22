"""Shared helpers, from test_passages.py."""

from mailr.db import sessionmaker
from mailr.models import Message, User


async def _process(mid):
    from mailr.core import outbound
    from mailr.intel.tasks import process_message

    with outbound.scope():  # as in a job (core/jobs.run_one)
        async with sessionmaker()() as db:
            m = await db.get(Message, mid)
            u = await db.get(User, m.user_id)
            await process_message(db, m, u, allow_llm=False)
            await db.commit()


LONG = ("The committee met on Tuesday to review the budget. " * 8 + "\n\n"
        "Nominations for the OEA and DSA awards close on September 30, while paper submissions are due "
        "October 4. " + "Please share this with your department. " * 6 + "\n\n"
        + ("Travel grants are available for doctoral students presenting at the meeting. " * 12))


async def set_message_vector(db, message_ids, vector, model):
    """Give these messages a vector of `model` (a row in message_embeddings each), replacing any."""
    from sqlalchemy import text

    await db.execute(text(
        "INSERT INTO message_embeddings (message_id, user_id, embedding, embed_model) "
        "SELECT id, user_id, CAST(:v AS vector), :k FROM messages WHERE id = ANY(:ids) "
        "ON CONFLICT (message_id) DO UPDATE SET embedding = excluded.embedding, embed_model = excluded.embed_model"),
        {"v": str(list(vector)), "k": model, "ids": list(message_ids)})
