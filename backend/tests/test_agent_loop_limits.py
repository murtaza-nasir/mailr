"""The assistant's loop at its edges (sweep A5, Dec 2026): a cut-off or empty model answer, Stop
during a tool step, a tool that keeps failing, web searches without end, a tool that stalls, and
the clock line that comes after the tool definitions (so endpoints with prefix caching reuse them)."""

from __future__ import annotations

import asyncio

from helpers.agent import _drop_endpoint, _endpoint, _events, _text_turn, _tool_turn
from sqlalchemy import select

from mailr.agent import loop, tools, web_tools
from mailr.agent.tools import ToolResult
from mailr.db import sessionmaker
from mailr.models import ChatMessage


def _cut_turn(text=None, reasoning=None):
    deltas = []
    if reasoning:
        deltas.append({"choices": [{"delta": {"reasoning_content": reasoning}}]})
    if text:
        deltas.append({"choices": [{"delta": {"content": text}}]})
    deltas.append({"choices": [{"delta": {}, "finish_reason": "length"}]})
    return deltas


async def _user_status(sid):
    async with sessionmaker()() as db:
        return (await db.execute(select(ChatMessage.status).where(
            ChatMessage.session_id == sid, ChatMessage.role == "user").order_by(ChatMessage.id.desc()))).scalars().first()


async def _ask(client, text="What are the three items?"):
    r = await client.post("/api/v1/agent/chat", json={"message": text})
    assert r.status_code == 200
    evs = _events(r.text)
    return evs, next(e for e in evs if e["type"] == "session")["session_id"]


async def test_a5_001_a_cut_off_answer_says_so(client, user, fake_llm):
    ep = await _endpoint(user.id, "local")
    try:
        fake_llm.script = [_cut_turn("The three items are: 1. the bud")]
        evs, _sid = await _ask(client)
        final = next(e for e in evs if e["type"] == "final")
        assert final["content"].startswith("The three items are: 1. the bud")
        assert final["stop_reason"] == "length"
        done = evs[-1]
        assert done["type"] == "done" and done["stop_reason"] == "length"
    finally:
        await _drop_endpoint(ep)


async def test_a5_001_an_empty_answer_is_asked_again_without_tools(client, user, fake_llm):
    ep = await _endpoint(user.id, "local")
    try:
        fake_llm.script = [_cut_turn(reasoning="Let me think about this for a long time ..."),
                           _text_turn("The three items are bread, milk and eggs.")]
        evs, _sid = await _ask(client)
        final = next(e for e in evs if e["type"] == "final")
        assert final["content"] == "The three items are bread, milk and eggs."
        assert len(fake_llm.requests) == 2
        assert fake_llm.requests[0]["body"].get("tools") and not fake_llm.requests[1]["body"].get("tools")
    finally:
        await _drop_endpoint(ep)


async def test_a5_001_an_answer_empty_twice_is_never_an_empty_bubble(client, user, fake_llm):
    ep = await _endpoint(user.id, "local")
    try:
        fake_llm.script = [_cut_turn(reasoning="thinking"), _cut_turn(reasoning="more thinking")]
        evs, _sid = await _ask(client)
        final = next(e for e in evs if e["type"] == "final")
        assert final["content"].strip()
        assert final["stop_reason"] == "length"
    finally:
        await _drop_endpoint(ep)


async def test_a5_002_stop_during_a_tool_step_makes_no_further_model_call(client, user, fake_llm, monkeypatch):
    t = tools.TOOLS["search_conversations"]

    async def stops(ctx, args):
        loop.request_stop(ctx.chat_session_id)
        return ToolResult({"items": []})

    monkeypatch.setattr(t, "fn", stops)
    ep = await _endpoint(user.id, "local")
    try:
        fake_llm.script = [_tool_turn("search_conversations", {"q": "budget"}), _text_turn("never asked")]
        evs, sid = await _ask(client, "Find the budget mail")
        assert evs[-1]["type"] == "done" and evs[-1].get("stopped") is True
        assert len(fake_llm.requests) == 1
        assert await _user_status(sid) == "stopped"
    finally:
        await _drop_endpoint(ep)


async def test_a5_003_a_tool_that_keeps_failing_ends_the_turn_as_an_error(client, user, fake_llm, monkeypatch):
    t = tools.TOOLS["search_conversations"]

    async def broken(ctx, args):
        raise TimeoutError("no answer")

    monkeypatch.setattr(t, "fn", broken)
    ep = await _endpoint(user.id, "local")
    try:
        fake_llm.script = [_tool_turn("search_conversations", {"q": f"budget {i}"}, f"c{i}") for i in range(5)]
        evs, sid = await _ask(client, "Find the budget mail")
        err = next(e for e in evs if e["type"] == "error")
        assert err["message"] == "A tool kept failing: search_conversations. Try again later."
        assert await _user_status(sid) == "error"
        async with sessionmaker()() as db:
            rows = (await db.execute(select(ChatMessage).where(ChatMessage.session_id == sid,
                                                               ChatMessage.role == "tool"))).scalars().all()
        assert len(rows) == 4  # the failing round is stored too
    finally:
        await _drop_endpoint(ep)


async def test_a5_019_web_searches_stop_after_a_few_in_one_turn(client, user, fake_llm, monkeypatch):
    async def none(db, p):
        return set()

    async def search(ctx, args):
        return ToolResult({"results": [{"title": "A page", "url": "https://example.com/" + args["query"]}]})

    monkeypatch.setattr(web_tools, "hidden_tools", none)
    monkeypatch.setattr(tools.TOOLS["web_search"], "fn", search)
    ep = await _endpoint(user.id, "local")
    try:
        fake_llm.script = [_tool_turn("web_search", {"query": f"q{i}"}, f"c{i}") for i in range(loop.WEB_SEARCH_LIMIT)]
        fake_llm.script.append(_text_turn("Here is what I found."))
        evs, _sid = await _ask(client, "Look this up")
        assert next(e for e in evs if e["type"] == "final")["content"] == "Here is what I found."
        last = fake_llm.requests[-1]["body"]
        names = {x["function"]["name"] for x in last.get("tools") or []}
        assert "web_search" not in names and "read_page" not in names
        assert "search_conversations" in names
        msgs = [m for m in last["messages"] if m["role"] == "tool"]
        assert "web searches in this turn" in msgs[-2]["content"]
    finally:
        await _drop_endpoint(ep)


async def test_a5_020_a_tool_that_stalls_is_cut_off(client, user, fake_llm, monkeypatch):
    t = tools.TOOLS["search_conversations"]

    async def slow(ctx, args):
        await asyncio.sleep(30)
        return ToolResult({"items": []})

    monkeypatch.setattr(t, "fn", slow)
    monkeypatch.setattr(loop, "MAX_SECONDS", 1.0)
    monkeypatch.setattr(loop, "TOOL_MIN_SECONDS", 0.5)
    ep = await _endpoint(user.id, "local")
    try:
        fake_llm.script = [_tool_turn("search_conversations", {"q": "budget"}), _text_turn("It took too long.")]
        t0 = asyncio.get_running_loop().time()
        evs, _sid = await _ask(client, "Find the budget mail")
        assert asyncio.get_running_loop().time() - t0 < 15
        step = next(e for e in evs if e["type"] == "tool")
        assert step["ok"] is False and "took too long" in step["error"]
    finally:
        await _drop_endpoint(ep)


async def test_a5_020_stop_ends_a_running_tool(client, user, fake_llm, monkeypatch):
    t = tools.TOOLS["search_conversations"]

    async def slow(ctx, args):
        asyncio.get_running_loop().call_later(0.3, loop.request_stop, ctx.chat_session_id)
        await asyncio.sleep(30)
        return ToolResult({"items": []})

    monkeypatch.setattr(t, "fn", slow)
    ep = await _endpoint(user.id, "local")
    try:
        fake_llm.script = [_tool_turn("search_conversations", {"q": "budget"}), _text_turn("never asked")]
        t0 = asyncio.get_running_loop().time()
        evs, _sid = await _ask(client, "Find the budget mail")
        assert asyncio.get_running_loop().time() - t0 < 15
        assert evs[-1]["type"] == "done" and evs[-1].get("stopped") is True
        assert len(fake_llm.requests) == 1
    finally:
        await _drop_endpoint(ep)


async def test_a5_004_the_clock_comes_after_the_tools(client, user, fake_llm):
    """The system prompt (which chat templates put before the tool definitions) has no clock; the
    clock goes with the question, so two questions a minute apart share the prefix."""
    ep = await _endpoint(user.id, "local")
    try:
        fake_llm.script = [_text_turn("ok")]
        await _ask(client, "Hello")
        msgs = fake_llm.requests[0]["body"]["messages"]
        assert msgs[0]["role"] == "system"
        assert "Tomorrow is" not in msgs[0]["content"]  # the clock line's text (agent/when.py now_line)
        assert msgs[-1]["role"] == "user" and msgs[-1]["content"].startswith("[mailr: Now: ")
        assert msgs[-1]["content"].endswith("Hello")
    finally:
        await _drop_endpoint(ep)


async def test_a5_012_one_turn_reads_the_model_endpoints_once(client, user, fake_llm):
    """Model resolution reads the endpoints once per turn, not once per question asked of it (a
    plain turn read model_endpoints 7 times; what is left: the title's own call, the memory gate and
    the image check, which read them their own way)."""
    from sqlalchemy import event

    from mailr import db as dbmod

    seen: list[str] = []

    def count(conn, cursor, statement, *a):
        seen.append(statement)

    engine = dbmod._engine.sync_engine
    ep = await _endpoint(user.id, "local")
    try:
        fake_llm.script = [_text_turn("ok")]
        event.listen(engine, "before_cursor_execute", count)
        try:
            await _ask(client, "Hello")
        finally:
            event.remove(engine, "before_cursor_execute", count)
        eps = [s for s in seen if "FROM model_endpoints" in s]
        assert len(eps) <= 4, len(eps)
    finally:
        await _drop_endpoint(ep)
