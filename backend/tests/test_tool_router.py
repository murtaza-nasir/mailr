"""Tool families by need (agent/tool_router.py): a mail question goes without the calendar,
notes, tables and other families; a question, the screen or an earlier call that touches one
brings it; a call to a tool left out still runs and brings its family."""

from helpers.agent import _drop_endpoint, _endpoint, _text_turn, _tool_turn
from helpers.assistant_knowledge import _all_events, fake  # noqa: F401

from mailr.agent import tool_router as R


def _names(req):
    return {t["function"]["name"] for t in req["body"].get("tools") or []}


def test_families_follow_the_words_the_screen_and_earlier_calls():
    assert R.families_for(["Who is Priya Shah?"], {}, []) == frozenset()
    assert "calendar" in R.families_for(["Move my 3pm meeting to Friday"], {}, [])
    assert {"notes", "tasks"} <= R.families_for(["Add milk to the shopping list"], {}, [])
    assert R.families_for(["recall the invoice"], {}, []) == frozenset()  # stems start a word
    assert R.families_for(["thanks"], {"table": {"id": "t1"}}, []) == {"tables"}
    assert R.families_for(["thanks"], {"view": "calendar/week"}, []) == {"calendar"}
    assert R.families_for(["yes please"], {}, ["create_event"]) == {"calendar"}


def test_when_in_doubt_every_family():
    assert R.families_for(["Dienstag um 15 Uhr mit Anna"], {}, []) == R.ALL
    assert R.families_for(["Réunion demain"], {}, []) == R.ALL
    assert R.families_for(["Who is Sam?"], {}, [], language="de") == R.ALL
    assert R.families_for(["Who is Sam?"], {}, [], everything=True) == R.ALL


async def test_a_mail_question_sends_fewer_tools_and_a_left_out_tool_still_runs(client, user, fake):
    ep = await _endpoint(user.id, "local")
    try:
        fake.script = [_tool_turn("list_tasks", {}, "a"), _text_turn("Nothing is due.")]
        evs = _all_events((await client.post("/api/v1/agent/chat", json={"message": "Who wrote to me?"})).text)
        first, second = _names(fake.requests[0]), _names(fake.requests[1])
        assert "search_conversations" in first and "list_tasks" not in first and "create_event" not in first
        step = next(e for e in evs if e["type"] == "tool" and e["name"] == "list_tasks")
        assert step["ok"]
        assert "list_tasks" in second and "create_task" in second and "create_event" not in second
    finally:
        await _drop_endpoint(ep)
