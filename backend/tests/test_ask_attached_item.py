# ACT-SURFACES: assistant
"""An event attached to the chat with "Ask Ambrose" is what "this" means, also when the inbox is on
screen. 1 Dec 2026: from a reminder's Ask button, "Remind me about this at 10pm tonight" became a
task about the first row of the inbox. The prompt names the attached event first and says what
"this" means, and read_screen returns it too.

Covers agent.read_screen."""

from datetime import UTC, datetime, timedelta

import pytest
from dev_services import radicale_up as _radicale_up
from helpers.calendar import _connect
from helpers.core_flow import _ingest

from mailr.db import sessionmaker
from mailr.models import ChatSession, User

pytestmark = pytest.mark.skipif(not _radicale_up(), reason="Radicale dev server not running on :15232")


async def test_an_attached_event_comes_before_the_inbox(client, user, raw):
    from mailr.agent import loop, screen
    from mailr.agent.tools import ToolCtx, run_tool
    from mailr.core.auth import ALL_SCOPES, Principal

    await _connect(client)
    start = (datetime.now(UTC) + timedelta(days=1)).replace(hour=15, minute=0, second=0, microsecond=0)
    ev = (await client.post("/api/v1/calendar/events", json={
        "summary": "Quarterly planning", "start": start.isoformat(), "end": (start + timedelta(hours=1)).isoformat()})).json()
    _, a = await _ingest(user, raw("Your credit card payment is due", frm="Bank <bank@example.org>"))
    focus = {"uid": ev["uid"], "occurrence": ev["occurrence"]}
    ui = screen.with_focus(screen.sanitize({"view": "inbox", "list_conversation_ids": [a]}), focus, None)
    async with sessionmaker()() as db:
        p = Principal(user=await db.get(User, user.id), scopes=set(ALL_SCOPES) - {"admin"})
        s = ChatSession(id=f"ask-{user.id}", user_id=user.id, title="t", sensitive=False,
                        context={"focused_event": focus})
        db.add(s)
        await db.flush()
        system, _ = await loop.build_system(db, p, s, "Remind me about this at 10pm tonight.", ui, [])
        said = system.index("The user asked about one event, attached to this chat")
        assert "'Quarterly planning'" in system[said:said + 600] and '"this"' in system[said:said + 300]
        assert said < system.index(f"ids {a}")

        ctx = ToolCtx(db=db, p=p, assistant=True, chat_session_id=s.id, ui=ui)
        out = (await run_tool(ctx, "read_screen", {})).data
        assert "Quarterly planning" in str(out["asked_about"]) and "asked_about" in out["note"]
        assert [r["conversation_id"] for r in out["list"]] == [a]
