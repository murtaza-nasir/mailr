"""Each message vector records its embedding model, and vector queries compare only
vectors of the current model. `mailr maintenance embed-model-backfill` records the current model on vectors
stored before the column existed."""

from embedfake import embedding_endpoint, vector
from helpers.core_flow import _ingest
from helpers.passages import LONG, _process, set_message_vector
from sqlalchemy import select

from mailr.agent import context
from mailr.core.auth import ALL_SCOPES, Principal
from mailr.db import sessionmaker
from mailr.intel import embed
from mailr.models import Message, MessageEmbedding, MessagePassage, User

KEY = "fake-embed:512"


async def test_embedding_records_its_model(monkeypatch, user, raw):
    async with embedding_endpoint(monkeypatch):
        mid, _ = await _ingest(user, raw("Budget review", body=LONG, msgid="<em1@x.org>"))
        await _process(mid)
    async with sessionmaker()() as db:
        e = await db.get(MessageEmbedding, mid)
        assert e is not None and e.embedding is not None and e.embed_model == KEY and e.user_id == user.id


async def test_neighbours_come_only_from_the_current_model(monkeypatch, user, raw):
    """Two messages with the same vector: the one recorded under another model is never compared."""
    _, same = await _ingest(user, raw("Quarterly forecast", body="numbers", msgid="<em2@x.org>"), roles=["inbox"])
    _, other = await _ingest(user, raw("Old model mail", body="numbers", msgid="<em3@x.org>"), roles=["inbox"])
    v = vector("quarterly forecast numbers")

    async def query(db, q, *, sensitive=False):
        return v, KEY

    monkeypatch.setattr(embed, "embed_query", query)
    async with sessionmaker()() as db:
        ids = dict((await db.execute(select(Message.conversation_id, Message.id).where(
            Message.conversation_id.in_([same, other])))).all())
        await set_message_vector(db, [ids[same]], v, KEY)
        await set_message_vector(db, [ids[other]], v, "old-model:512")
        await db.flush()
        p = Principal(user=await db.get(User, user.id), scopes=set(ALL_SCOPES) - {"admin"})
        got = [r["conversation_id"] for r in await context._related(db, p, [], None, "zzzz")]
        await db.rollback()
    assert got == [same]


async def test_backfill_records_the_current_model(monkeypatch, user, raw):
    """Vectors without a model get the current one; a message whose passages are of another model
    (a re-embedding in progress) is left to the re-embedding; a message without a vector stays
    without a model. A second run changes nothing."""
    v = vector("anything at all here")
    ids = []
    for i in range(3):
        mid, _ = await _ingest(user, raw(f"Old vector {i}", body="text", msgid=f"<bf{i}@x.org>"))
        ids.append(mid)
    plain, _ = await _ingest(user, raw("No vector", body="text", msgid="<bf9@x.org>"))
    async with sessionmaker()() as db:
        await set_message_vector(db, ids, v, None)
        db.add(MessagePassage(user_id=user.id, message_id=ids[2], idx=0, start=0, end=4, text="text",
                              content_hash="h-bf2", embedding=v[:], embed_model="old-model:512"))
        await db.commit()
    async with embedding_endpoint(monkeypatch):
        st = await embed.backfill_message_models(user.id, batch=2)
        again = await embed.backfill_message_models(user.id, batch=2)
    assert (st["stamped"], st["skipped"], st["model"]) == (2, 1, KEY)
    assert (again["stamped"], again["skipped"]) == (0, 1)
    async with sessionmaker()() as db:
        got = dict((await db.execute(select(MessageEmbedding.message_id, MessageEmbedding.embed_model)
                                     .where(MessageEmbedding.message_id.in_([*ids, plain])))).all())
    assert got == {ids[0]: KEY, ids[1]: KEY, ids[2]: None}  # `plain` has no vector, so no row


async def test_backfill_needs_an_embedding_model(user):
    import pytest

    with pytest.raises(LookupError):
        await embed.backfill_message_models(user.id)


async def test_a_model_change_reembeds_down_the_message_ids(monkeypatch, user, raw):
    """After a model change the passages of the old model are re-embedded a batch at a time, down
    the message ids: each batch starts where the last one stopped (`before`), so it never walks the
    passages already done again, and the last batch finds nothing left."""
    v = vector("an old model vector")
    ids = []
    for i in range(5):
        mid, _ = await _ingest(user, raw(f"Old passage {i}", body="text", msgid=f"<re{i}@x.org>"))
        ids.append(mid)
    async with sessionmaker()() as db:
        for mid in ids:
            db.add(MessagePassage(user_id=user.id, message_id=mid, idx=0, start=0, end=4, text=f"text {mid}",
                                  content_hash=f"h-re-{mid}", embedding=v[:], embed_model="old-model:512"))
        await db.commit()
    seen, before = [], None
    async with embedding_endpoint(monkeypatch):
        for _ in range(5):
            async with sessionmaker()() as db:
                res = await embed.embed_pending_passages(db, user.id, limit=2, before=before)
                await db.commit()
            if not res["pending"]:
                break
            seen.append(res["before"])
            before = res["before"]
    assert seen == [ids[3], ids[1], ids[0]]
    async with sessionmaker()() as db:
        models = set((await db.execute(select(MessagePassage.embed_model)
                                       .where(MessagePassage.message_id.in_(ids)))).scalars())
    assert models == {KEY}


async def test_missing_message_vectors_come_back_from_their_passages(monkeypatch, user, raw):
    """A restore from a dump without message_embeddings' rows: the hourly check queues the
    rebuild, and the job gives every message its vector back, the same as before, from the
    passages' vectors and without an embedding call."""
    from embedfake import CALLS
    from sqlalchemy import delete

    from mailr.core import tasks as core_tasks
    from mailr.core.jobs import Retry
    from mailr.intel import tasks as intel_tasks
    from mailr.models import Job

    async with embedding_endpoint(monkeypatch):
        ids = []
        for i in range(3):
            mid, _ = await _ingest(user, raw(f"Budget review {i}", body=LONG, msgid=f"<mv{i}@x.org>"))
            await _process(mid)
            ids.append(mid)
        async with sessionmaker()() as db:
            before = dict((await db.execute(select(MessageEmbedding.message_id, MessageEmbedding.embedding)
                                            .where(MessageEmbedding.message_id.in_(ids)))).all())
            assert set(before) == set(ids)
            # Nothing missing: no job.
            await core_tasks._message_vectors_due()
            assert not (await db.execute(select(Job.id).where(Job.kind == "intel.message_vectors"))).first()
            await db.execute(delete(MessageEmbedding).where(MessageEmbedding.message_id.in_(ids)))
            await db.commit()

        await core_tasks._message_vectors_due()
        async with sessionmaker()() as db:
            job = (await db.execute(select(Job).where(Job.kind == "intel.message_vectors"))).scalar_one()
        calls = len(CALLS)
        # Batches of two: the first batch asks for the next one, which ends it.
        monkeypatch.setattr(embed, "rebuild_message_vectors",
                            lambda db, *, after=0, limit=1000, f=embed.rebuild_message_vectors: f(db, after=after, limit=2))
        payload = job.payload

        class Ctx:
            job_id = job.id

        for _ in range(3):
            try:
                await intel_tasks.intel_message_vectors(payload, Ctx())
                break
            except Retry:
                async with sessionmaker()() as db:
                    payload = (await db.get(Job, job.id)).payload
        assert len(CALLS) == calls  # no embedding call
    async with sessionmaker()() as db:
        after = dict((await db.execute(select(MessageEmbedding.message_id, MessageEmbedding.embedding)
                                       .where(MessageEmbedding.message_id.in_(ids)))).all())
        rows = (await db.execute(select(MessageEmbedding).where(MessageEmbedding.message_id.in_(ids)))).scalars().all()
    assert set(after) == set(ids)
    assert all(list(after[i]) == list(before[i]) for i in ids)
    assert all(r.embed_model == KEY and r.user_id == user.id for r in rows)
