"""Triage of a new email writes its messages row once. The steps of intel.message's triage
(category, importance score, the importance flag, labels, primary action, the state) used to
go out as separate UPDATEs of the same row; now they are flushed together."""

import re

from embedfake import embedding_endpoint
from helpers.core_flow import _ingest
from sqlalchemy import event, select

from mailr.core.store import user_store
from mailr.db import engine, sessionmaker
from mailr.intel import actions, classify
from mailr.intel import tasks as intel_tasks
from mailr.models import LabelDecision, Message, User

_UPDATE = re.compile(r"^\s*UPDATE\s+messages\b", re.I)


async def _triage_updates(mid: int) -> list[str]:
    """The UPDATE statements on messages that intel.message sends for one email."""
    seen: list[str] = []

    def on_exec(conn, cursor, statement, parameters, context, executemany):
        if _UPDATE.match(statement):
            seen.append(statement)

    eng = engine().sync_engine
    event.listen(eng, "before_cursor_execute", on_exec)
    try:
        await intel_tasks.intel_message({"message_id": mid}, None)
    finally:
        event.remove(eng, "before_cursor_execute", on_exec)
    return seen


async def test_new_email_is_written_once(user, raw, monkeypatch):
    """A VIP sender (the importance flag changes), an automatic label and a main action: every
    result is saved, in one UPDATE of the row."""
    async with sessionmaker()() as db:
        u = await db.get(User, user.id)
        u.settings = {**(u.settings or {}), "vip": ["lena@example.org"]}
        store = await user_store(db, u)
        receipts = (await store.create_label(db, "Receipts")).id
        await db.commit()

    async def predict(db, u, m, s, *, allow_auto):
        return [{"label_id": receipts, "auto": True, "prob": 0.95}]

    async def extract(db, u, m, raw_, *, sensitive, allow_model, **_kw):
        return {"kind": "reply", "label": "Reply", "url": None, "fact": None, "source": "test"}

    monkeypatch.setattr(classify, "predict_labels", predict)
    monkeypatch.setattr(actions, "extract", extract)
    async with embedding_endpoint(monkeypatch):
        mid, _ = await _ingest(user, raw("Quarterly numbers", frm="Lena <lena@example.org>",
                                         body="The numbers for the quarter are attached. " * 20),
                               roles=["inbox"], source="connector")
        got = await _triage_updates(mid)
    assert len(got) == 1, got

    async with sessionmaker()() as db:
        m = await db.get(Message, mid)
        kinds = set((await db.execute(select(LabelDecision.kind).where(LabelDecision.message_id == mid))).scalars())
    assert m.intel_state == "done"
    assert m.important is True and m.importance_score == 1.0
    assert receipts in m.label_ids
    assert m.primary_action == {"kind": "reply", "label": "Reply", "url": None, "fact": None, "source": "test"}
    assert {"category", "importance", "label"} <= kinds
