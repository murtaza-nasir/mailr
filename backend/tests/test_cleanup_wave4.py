"""Unit and integration tests for Wave 4 backend cleanup:
- consolidated raster image magic-byte sniffer (core/images.py)
- bulk passage embedding update (intel/embed.py)
- batched checklist/table embedding (notes/embed.py, tables/embed.py)
"""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np
import pytest
from sqlalchemy import select

from mailr.api import avatar_routes
from mailr.core import account_picture, compose, imageproxy
from mailr.core.images import sniff_raster
from mailr.db import session_scope
from mailr.intel import embed as intel_embed
from mailr.intel import llm
from mailr.models import EMBED_DIM, Conversation, Message, MessageEmbedding, MessagePassage, User
from mailr.notes import embed as notes_embed
from mailr.notes.models import Note, NoteItem

pytestmark = pytest.mark.db_user

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 12
GIF87 = b"GIF87a" + b"\x00" * 10
GIF89 = b"GIF89a" + b"\x00" * 10
WEBP = b"RIFF\x10\x00\x00\x00WEBP" + b"\x00" * 8
AVIF = b"\x00\x00\x00\x1cftypavif" + b"\x00" * 16
SVG_SAFE = b'<svg xmlns="http://www.w3.org/2000/svg"><circle r="5"/></svg>'
SVG_XSS = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'


def test_sniff_raster_and_callers():
    assert sniff_raster(PNG) == "image/png"
    assert sniff_raster(JPEG) == "image/jpeg"
    assert sniff_raster(GIF87) == "image/gif"
    assert sniff_raster(GIF89) == "image/gif"
    assert sniff_raster(WEBP) == "image/webp"
    assert sniff_raster(AVIF) is None
    assert sniff_raster(AVIF, allow_avif=True) == "image/avif"
    assert sniff_raster(SVG_SAFE) is None
    assert sniff_raster(b"<html></html>") is None
    assert sniff_raster(b"") is None

    for data, expected in ((PNG, "image/png"), (JPEG, "image/jpeg"), (GIF89, "image/gif"), (WEBP, "image/webp")):
        assert compose.sniff_image(data) == expected
        assert account_picture.sniff(data) == expected
        assert imageproxy.sniff(data) == expected
        assert avatar_routes._sniff(data, expected) == expected

    assert compose.sniff_image(AVIF) is None
    assert account_picture.sniff(AVIF) is None
    assert imageproxy.sniff(AVIF) == "image/avif"
    assert avatar_routes._sniff(SVG_SAFE, "image/svg+xml") == "image/svg+xml"
    assert avatar_routes._sniff(SVG_XSS, "image/svg+xml") is None


@pytest.mark.asyncio
async def test_embed_pending_passages_bulk_update_and_message_vector(user, monkeypatch):
    v_alpha = [1.0] + [0.0] * (EMBED_DIM - 1)
    v_beta = [0.0, 1.0] + [0.0] * (EMBED_DIM - 2)
    fake_resolved = llm.Resolved(endpoint="http://127.0.0.1:11434/v1", model="fake-embed", api_key="")

    async def fake_current(_db, *, sensitive, user_id=None, count=False):
        return fake_resolved, "fake-model-key"

    async def fake_embed_texts(_r, texts):
        return [v_alpha if "Alpha" in t else v_beta for t in texts]

    monkeypatch.setattr(intel_embed, "current", fake_current)
    monkeypatch.setattr(intel_embed, "embed_texts", fake_embed_texts)

    async with session_scope() as db:
        u = await db.get(User, user.id)
        assert u is not None
        conv = Conversation(user_id=u.id, subject="Batch test")
        db.add(conv)
        await db.flush()
        m1 = Message(user_id=u.id, conversation_id=conv.id, subject="Batch test",
                     from_email="a@example.test", snippet="First message", date=datetime.now(UTC))
        m2 = Message(user_id=u.id, conversation_id=conv.id, subject="Batch test 2",
                     from_email="b@example.test", snippet="Second message", date=datetime.now(UTC))
        db.add_all([m1, m2])
        await db.flush()
        p1 = MessagePassage(user_id=u.id, message_id=m1.id, idx=0, text="Alpha passage", content_hash="h-alpha")
        p2 = MessagePassage(user_id=u.id, message_id=m1.id, idx=1, text="Beta passage", content_hash="h-beta")
        p3 = MessagePassage(user_id=u.id, message_id=m2.id, idx=0, text="Alpha passage", content_hash="h-alpha")
        db.add_all([p1, p2, p3])
        await db.flush()

        m1_id, m2_id = m1.id, m2.id
        res = await intel_embed.embed_pending_passages(db, u.id, message_ids=[m1_id, m2_id])
        assert res["embedded"] == 2
        assert res["reused"] == 1
        assert res["pending"] == 3

        # Refresh ORM cache to verify the bulk SQL UPDATE persisted in Postgres.
        db.expire_all()
        p_rows = (await db.execute(
            select(MessagePassage).where(MessagePassage.message_id.in_([m1_id, m2_id]))
        )).scalars().all()
        assert len(p_rows) == 3
        assert all(r.embed_model == "fake-model-key" and r.embedding is not None for r in p_rows)

        e1 = await db.get(MessageEmbedding, m1_id)
        e2 = await db.get(MessageEmbedding, m2_id)
        assert e1 is not None and e2 is not None
        expected_m1 = np.array([1.0, 1.0] + [0.0] * (EMBED_DIM - 2), dtype=np.float32)
        expected_m1 = expected_m1 / np.linalg.norm(expected_m1)
        assert np.allclose(np.asarray(e1.embedding, dtype=np.float32)[:2], expected_m1[:2], atol=1e-5)
        assert np.allclose(np.asarray(e2.embedding, dtype=np.float32)[:2], [1.0, 0.0], atol=1e-5)


@pytest.mark.asyncio
async def test_notes_embed_batches_checklist_items(user, monkeypatch):
    fake_resolved = llm.Resolved(endpoint="http://127.0.0.1:11434/v1", model="fake-embed", api_key="")
    seen_texts: list[str] = []

    async def fake_current(_db, *, sensitive, user_id=None, count=False):
        return fake_resolved, "fake-note-model"

    async def fake_embed_texts(_r, texts):
        seen_texts.extend(texts)
        return [[0.5] + [0.0] * (EMBED_DIM - 1) for _ in texts]

    monkeypatch.setattr(intel_embed, "current", fake_current)
    monkeypatch.setattr(intel_embed, "embed_texts", fake_embed_texts)

    async with session_scope() as db:
        u = await db.get(User, user.id)
        assert u is not None
        long_line = "x" * 180
        n1 = Note(pid="wave4-note-1", owner_user_id=u.id, kind="checklist", title="Groceries", body="")
        n2 = Note(pid="wave4-note-2", owner_user_id=u.id, kind="text", title="Short", body="too short")
        db.add_all([n1, n2])
        await db.flush()
        db.add_all([
            NoteItem(id="01900000-0000-7000-8000-000000000001", note_id=n1.id, text=long_line + " apples", key="apples", order="a"),
            NoteItem(id="01900000-0000-7000-8000-000000000002", note_id=n1.id, text=long_line + " bread", key="bread", order="b"),
        ])
        await db.flush()

        count = await notes_embed.embed_pending(db, u.id)
        assert count == 1
        assert len(seen_texts) == 1
        assert "apples" in seen_texts[0] and "bread" in seen_texts[0]
        assert n1.embed_model == "fake-note-model" and n1.embedding is not None
        assert n2.embed_model == "fake-note-model" and n2.embedding is None
