"""A later page's total after a change (api/mail_read.py, `seen` in the cursor).

28 Nov 2026: page 2 of a tab held 9 of 59 conversations; all 9 were deleted, and the page said
"0 of 59" because page 2 reused the total its cursor brought from page 1. The carried total now
holds only while nothing changed since it was counted."""

import base64
import json

from helpers.core_flow import _ingest


async def _page(client, cursor=None):
    params = {"view": "inbox", "limit": 2, **({"cursor": cursor} if cursor else {})}
    r = await client.get("/api/v1/conversations", params=params)
    assert r.status_code == 200, r.text
    return r.json()


async def test_later_page_counts_again_after_a_change(client, user, raw):
    for i in range(5):
        await _ingest(user, raw(f"Note {i}", frm="Ann <ann@example.org>"), roles=["inbox"])
    first = await _page(client)
    assert first["total"] == 5
    # The cursor holds the total and a tag, and no other number.
    *_, total, capped, seen = json.loads(base64.urlsafe_b64decode(first["next_cursor"]))
    assert (total, capped) == (5, False) and isinstance(seen, str) and not seen.isdigit()

    second = await _page(client, first["next_cursor"])
    assert second["total"] == 5
    gone = [c["id"] for c in second["items"]]
    r = await client.post("/api/v1/conversations/actions", json={"ids": gone, "action": "trash"})
    assert r.status_code == 200, r.text

    # The same cursor (the page on screen refetching) now gives the list's real total.
    again = await _page(client, first["next_cursor"])
    assert again["total"] == 3
    assert [c["id"] for c in again["items"]] and not set(gone) & {c["id"] for c in again["items"]}
