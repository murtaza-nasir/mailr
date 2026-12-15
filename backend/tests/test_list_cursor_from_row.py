"""A list cursor built from a row of the answer (api/mail_read.py _encode_cursor).

15 Dec 2026: the web builds the next page's cursor from the last row on screen, which can be a
spare row that took a deleted row's place (frontend/src/features/mail/listRows.ts cursorAfter):
[row's last_date, row's id] and the rest of the server's own cursor. These tests hold the
server to that contract: a row's `last_date` and `id` in the list answer are the values its
cursor has, and a cursor made from them starts right after that row, for any date (with
microseconds, tied with another row's, or none) and with public ids on or off."""

import base64
import json
from datetime import UTC, datetime

import pytest
from helpers.core_flow import _ingest
from helpers.public_ids import pub  # noqa: F401
from sqlalchemy import text

from mailr.db import sessionmaker


async def _page(client, cursor=None, limit=3):
    params = {"view": "inbox", "limit": limit, **({"cursor": cursor} if cursor else {})}
    r = await client.get("/api/v1/conversations", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def _parts(cursor):
    return json.loads(base64.urlsafe_b64decode(cursor))


def _cursor(parts):
    # As the web writes it (JSON without spaces), not as the server does.
    return base64.urlsafe_b64encode(json.dumps(parts, separators=(",", ":")).encode()).decode()


async def _all(client):
    rows, cursor = [], None
    while True:
        page = await _page(client, cursor)
        rows += page["items"]
        cursor = page["next_cursor"]
        if not cursor:
            return rows


@pytest.mark.parametrize("public", [False, True])
async def test_a_cursor_from_any_row_starts_right_after_it(client, user, raw, request, public):
    if public:
        request.getfixturevalue("pub")
    ids = [(await _ingest(user, raw(f"Note {i}"), roles=["inbox"]))[1] for i in range(8)]
    # Dates the order has to get right: microseconds, three rows on one date (the id decides), and
    # one without a date (last).
    dates = [datetime(2026, 12, 15, 10, 0, 0, 5, tzinfo=UTC), datetime(2026, 12, 15, 10, 0, 0, 4, tzinfo=UTC),
             datetime(2026, 12, 15, 9, tzinfo=UTC), datetime(2026, 12, 15, 9, tzinfo=UTC),
             datetime(2026, 12, 15, 9, tzinfo=UTC), datetime(2026, 12, 14, 9, 30, 0, 120000, tzinfo=UTC),
             datetime(2026, 12, 1, tzinfo=UTC), None]
    async with sessionmaker()() as db:
        for cid, d in zip(ids, dates, strict=True):
            await db.execute(text("UPDATE conversations SET last_date=:d WHERE id=:i"), {"d": d, "i": cid})
        await db.commit()

    full = await _all(client)
    assert len(full) == 8 and full[-1]["last_date"] is None
    first = await _page(client)
    # The server's cursor is the last row's date and id, then the total, capped and seen.
    tail = _parts(first["next_cursor"])[2:]
    assert _parts(first["next_cursor"])[:2] == [first["items"][-1]["last_date"], first["items"][-1]["id"]]
    for k, row in enumerate(full):
        cur = _cursor([row["last_date"], row["id"], *tail])
        rest = await _page(client, cur, limit=20)
        assert [c["id"] for c in rest["items"]] == [c["id"] for c in full[k + 1:]], k
        assert rest["total"] == 8
    # Without the total the page counts it.
    assert (await _page(client, _cursor([full[2]["last_date"], full[2]["id"]])))["total"] == 8
