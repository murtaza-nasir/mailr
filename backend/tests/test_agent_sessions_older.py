"""GET /agent/sessions?before=…: the chats older than the last one shown, for "Show older"."""

from datetime import UTC, datetime, timedelta

from mailr.db import sessionmaker
from mailr.models import ChatSession


async def _chats(user, n):
    base = datetime(2026, 12, 1, tzinfo=UTC)
    async with sessionmaker()() as db:
        for i in range(n):
            # Two chats share each time, so the page boundary has to break the tie by id.
            db.add(ChatSession(id=f"old-{user.id}-{i:03d}", user_id=user.id, title=f"Chat {i}", sensitive=False,
                               context={}, updated_at=base + timedelta(minutes=i // 2)))
        await db.commit()


async def test_older_pages_reach_every_chat_once(client, user):
    await _chats(user, 25)
    seen: list[str] = []
    params: dict = {"limit": 10}
    for _ in range(5):
        page = (await client.get("/api/v1/agent/sessions", params=params)).json()
        if not page:
            break
        seen += [c["id"] for c in page]
        last = page[-1]
        params = {"limit": 10, "before": last["updated_at"], "before_id": last["id"]}
    assert len(seen) == 25 and len(set(seen)) == 25
    assert seen[0] == f"old-{user.id}-024"
