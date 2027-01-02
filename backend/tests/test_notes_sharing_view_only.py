# ACT-SURFACES: api
"""Sharing notes, lists and tables: what a sharee at each level may read and write.

A view-only sharee changes nothing, and their history starts at the share (notes/acl.history_since);
only people who can share see the addresses of the others on an item; share management by id answers
a stranger with the same 404 everywhere.
"""

from __future__ import annotations

import uuid

import pytest
from helpers.notes_sharing import (  # noqa: F401
    API,
    EMAILS,
    new_note,
    new_table,
    people,
    policy,
    share,
)

from mailr.db import sessionmaker
from mailr.models import User

pytestmark = pytest.mark.db_user


def g() -> str:
    return f"grp-{uuid.uuid4().hex[:6]}"


async def _groups(admin, uid: int, groups: list[str]) -> None:
    r = await admin.put(f"{API}/admin/users/{uid}/groups", json={"groups": groups})
    assert r.status_code == 200, r.text


async def _cast(people):
    """Ada (admin), Olive (staff+family), Sam (staff), Fay (family), Nia (no group)."""
    staff, family = g(), g()
    ada = await people("Ada", admin=True)
    olive = await people("Olive", (staff, family))
    sam = await people("Sam", (staff,))
    fay = await people("Fay", (family,))
    nia = await people("Nia")
    return staff, family, ada, olive, sam, fay, nia


async def test_view_only_sharee_every_note_write_route_refused(people, policy):
    """A view-only sharee changes nothing shared: every write route answers 403 (or 404)."""
    await policy("anyone")
    owner, viewer = await people("Olive"), await people("Vic")
    n = await new_note(owner, title="Camp")
    full = (await owner.get(f"{API}/notes/{n['id']}")).json()
    item = full["items"][0]["id"]
    r = await owner.post(f"{API}/notes/{n['id']}/sections", json={"name": "Food"})
    assert r.status_code == 200, r.text
    sec = next(s["id"] for s in (await owner.get(f"{API}/notes/{n['id']}")).json()["sections"])
    await share(owner, "note", n["id"], str(viewer.uid), "view")
    pid = n["id"]
    calls = [
        ("patch", f"/notes/{pid}", {"title": "hacked"}),
        ("post", f"/notes/{pid}/items", {"lines": "x"}),
        ("patch", f"/notes/{pid}/items/{item}", {"checked": True}),
        ("patch", f"/notes/{pid}/items/{item}", {"text": "hacked"}),
        ("delete", f"/notes/{pid}/items/{item}", None),
        ("post", f"/notes/{pid}/items/{item}/move", {"direction": "down"}),
        ("post", f"/notes/{pid}/items/{item}/to-task", {}),
        ("post", f"/notes/{pid}/items/clear-checked", None),
        ("post", f"/notes/{pid}/items/uncheck-all", None),
        ("post", f"/notes/{pid}/sections", {"name": "X"}),
        ("patch", f"/notes/{pid}/sections/{sec}", {"name": "X"}),
        ("delete", f"/notes/{pid}/sections/{sec}", None),
        ("post", f"/notes/{pid}/convert", {"to": "text"}),
        ("post", f"/notes/{pid}/revert", {"ops": [{"op": "delete_items", "ids": [item]}]}),
        ("post", f"/notes/{pid}/revisions/1/restore", None),
        ("post", f"/notes/{pid}/links", {"target_kind": "task", "target_ref": {"uid": "x"}}),
        ("delete", f"/notes/{pid}", None),
        ("post", f"/notes/{pid}/restore", None),
        ("post", f"/notes/{pid}/move-to-group", {"group": "x"}),
    ]
    bad = []
    for m, path, body in calls:
        kw = {"json": body} if body is not None else {}
        r = await getattr(viewer, m)(f"{API}{path}", **kw)
        if r.status_code not in (403, 404):
            bad.append((m, path, r.status_code))
    assert bad == []
    after = (await owner.get(f"{API}/notes/{pid}")).json()
    assert after["title"] == "Camp" and [i["text"] for i in after["items"]] == [i["text"] for i in full["items"]]


async def test_view_only_sharee_checkpoint_is_not_a_write(people, policy):
    """POST …/revisions/checkpoint ends the owner's editing session. A view-only sharee has no
    editing session, so the route should refuse them like every other write."""
    await policy("anyone")
    owner, viewer = await people("Olive"), await people("Vic")
    n = await new_note(owner, kind="text", title="Draft", body="one")
    await share(owner, "note", n["id"], str(viewer.uid), "view")
    r = await viewer.post(f"{API}/notes/{n['id']}/revisions/checkpoint")
    assert r.status_code == 403, r.status_code


async def test_view_only_table_every_write_route_refused(people, policy):
    await policy("anyone")
    owner, viewer = await people("Olive"), await people("Vic")
    t = await new_table(owner, name="Budget")
    col = t["columns"][0]["id"]
    row = (await owner.post(f"{API}/tables/{t['id']}/rows", json={"cells": {col: "rent"}})).json()["rows"][0]["id"]
    await share(owner, "table", t["id"], str(viewer.uid), "view")
    pid = t["id"]
    calls = [
        ("patch", f"/tables/{pid}", {"name": "x"}),
        ("post", f"/tables/{pid}/rows", {"cells": {col: "x"}}),
        ("patch", f"/tables/{pid}/rows/{row}", {"cells": {col: "x"}}),
        ("delete", f"/tables/{pid}/rows/{row}", None),
        ("post", f"/tables/{pid}/rows/{row}/duplicate", None),
        ("post", f"/tables/{pid}/columns", {"name": "C", "type": "text"}),
        ("patch", f"/tables/{pid}/columns/{col}", {"name": "x"}),
        ("delete", f"/tables/{pid}/columns/{col}", None),
        ("post", f"/tables/{pid}/views", {"name": "V", "spec": {}}),
        ("post", f"/tables/{pid}/restore-point", {"seq": 1}),
        ("post", f"/tables/{pid}/links", {"target_kind": "task", "target_ref": {"uid": "x"}}),
        ("delete", f"/tables/{pid}", None),
    ]
    bad = []
    for m, path, body in calls:
        kw = {"json": body} if body is not None else {}
        r = await getattr(viewer, m)(f"{API}{path}", **kw)
        if r.status_code not in (403, 404, 422):
            bad.append((m, path, r.status_code))
    assert bad == []


async def test_table_history_of_a_view_only_sharee_starts_at_the_share(people, policy):
    """As a note's versions (notes/acl.history_since): a view-only sharee's table History, Deleted
    rows, Deleted columns and a row's history start at the share, in the app and for Ambrose, so a
    value the owner removed before sharing stays private. An editor sees everything."""
    await policy("anyone")
    owner, viewer, editor = await people("Olive"), await people("Vic"), await people("Eda")
    t = await new_table(owner, name="Salaries")
    col = t["columns"][0]["id"]
    row = (await owner.post(f"{API}/tables/{t['id']}/rows", json={"cells": {col: "SECRET-BONUS"}})).json()["rows"][0]
    gone = (await owner.post(f"{API}/tables/{t['id']}/rows", json={"cells": {col: "FIRED-PERSON"}})).json()["rows"][0]
    assert (await owner.patch(f"{API}/tables/{t['id']}/rows/{row['id']}", json={"cells": {col: "public"}})).status_code == 200
    assert (await owner.delete(f"{API}/tables/{t['id']}/rows/{gone['id']}")).status_code == 200
    r = await owner.post(f"{API}/tables/{t['id']}/columns", json={"name": "HIDDEN-RAISES", "type": "text"})
    assert r.status_code == 200, r.text
    hidden = next(c["id"] for c in (await owner.get(f"{API}/tables/{t['id']}")).json()["columns"]
                  if c["name"] == "HIDDEN-RAISES")
    assert (await owner.delete(f"{API}/tables/{t['id']}/columns/{hidden}")).status_code == 200
    await share(owner, "table", t["id"], str(viewer.uid), "view")
    await share(owner, "table", t["id"], str(editor.uid), "edit")
    secrets = ("SECRET-BONUS", "FIRED-PERSON", "HIDDEN-RAISES")
    paths = (f"/tables/{t['id']}/changes", f"/tables/{t['id']}/deleted-rows", f"/tables/{t['id']}/deleted-columns",
             f"/tables/{t['id']}/rows/{row['id']}/changes")
    leaks = []
    for path in paths:
        r = await viewer.get(f"{API}{path}")
        assert r.status_code == 200, r.text
        leaks += [(path, s) for s in secrets if s in r.text]
    assert leaks == []
    # A row deleted before the share has no history for the view-only sharee.
    assert (await viewer.get(f"{API}/tables/{t['id']}/rows/{gone['id']}/changes")).status_code == 404
    # The editor sees what was there.
    seen = " ".join([(await editor.get(f"{API}{p}")).text for p in paths])
    assert all(s in seen for s in secrets)
    # Ambrose, for the view-only sharee, keeps to the same history.
    from mailr.agent.tools import ToolCtx, run_tool
    from mailr.core.auth import ALL_SCOPES, Principal

    async with sessionmaker()() as db:
        u = await db.get(User, viewer.uid)
        ctx = ToolCtx(db=db, p=Principal(user=u, scopes=set(ALL_SCOPES) - {"admin"}), assistant=True,
                      chat_session_id="s-hist", ui={}, untrusted=False, chat_context=None)
        ctx.local_model = False
        for args in ({"table": t["id"]}, {"table": t["id"], "action": "deleted_rows"},
                     {"table": t["id"], "action": "row", "row_id": row["id"]}):
            res = await run_tool(ctx, "table_history", args)
            assert not any(s in str(res.data) for s in secrets), (args, res.data)


@pytest.mark.parametrize("kind", ["note", "table"])
async def test_only_people_who_can_share_see_the_addresses(people, policy, kind):
    """GET …/shares answers anyone who sees the item. Someone who cannot share (view, edit) sees
    the owner and the other people by name, without addresses; someone at "edit and share" sees
    the addresses, as the owner does."""
    await policy("anyone")
    owner, viewer, other, sharer = await people("Olive"), await people("Vic"), await people("Priv"), await people("Shay")
    item = await (new_note(owner) if kind == "note" else new_table(owner))
    await share(owner, kind, item["id"], str(viewer.uid), "view")
    await share(owner, kind, item["id"], str(other.uid), "edit")
    await share(owner, kind, item["id"], str(sharer.uid), "share")
    for c in (viewer, other):
        d = (await c.get(f"{API}/{kind}s/{item['id']}/shares")).json()
        assert d["can_share"] is False
        assert "@" not in str(d), d
        assert {p["name"] for p in d["people"]} >= {"Vic", "Priv", "Shay"} and d["owner"]["name"] == "Olive"
    d = (await sharer.get(f"{API}/{kind}s/{item['id']}/shares")).json()
    assert d["can_share"] is True and other.email in str(d) and owner.email in str(d)


async def test_sharer_cannot_remove_or_demote_the_owner_or_raise_themselves(people, policy):
    await policy("anyone")
    owner, sharer, third = await people("Olive"), await people("Sam"), await people("Tia")
    n = await new_note(owner)
    await share(owner, "note", n["id"], str(sharer.uid), "share")
    r = await sharer.delete(f"{API}/notes/{n['id']}/shares/{owner.uid}")
    assert r.status_code in (400, 403, 404)
    r = await sharer.put(f"{API}/notes/{n['id']}/shares/{sharer.uid}", json={"level": "share"})
    assert r.status_code == 400
    # A share-level sharee adds Tia at share, then Tia removes Sam (the one who added her).
    await share(sharer, "note", n["id"], str(third.uid), "share")
    r = await third.delete(f"{API}/notes/{n['id']}/shares/{sharer.uid}")
    # Documented: "manages the other people as you do": allowed. Recorded, not a failure.
    assert r.status_code in (200, 403)


async def test_idor_share_management(people, policy):
    """Someone who cannot see an item gets the same 404 from every share route; an edit sharee
    cannot manage people; a sharee cannot move the item to a group or out of it."""
    await policy("anyone")
    staff, family, ada, olive, sam, fay, nia = await _cast(people)
    n = await new_note(olive)
    t = await new_table(olive)
    await share(olive, "note", n["id"], str(sam.uid), "edit")
    for kind, pid in (("note", n["id"]), ("table", t["id"])):
        for m, path, body in (("get", f"/{kind}s/{pid}/shares", None),
                              ("put", f"/{kind}s/{pid}/shares/{nia.uid}", {"level": "edit"}),
                              ("delete", f"/{kind}s/{pid}/shares/{sam.uid}", None),
                              ("delete", f"/{kind}s/{pid}/shares/me", None),
                              ("post", f"/{kind}s/{pid}/shares/me", None),
                              ("post", f"/{kind}s/{pid}/move-to-group", {"group": family})):
            kw = {"json": body} if body is not None else {}
            r = await getattr(nia, m)(f"{API}{path}", **kw)
            assert r.status_code == 404, (m, path, r.status_code, r.text)
    # Sam (edit) cannot add, remove or change anyone, or move it.
    assert (await sam.put(f"{API}/notes/{n['id']}/shares/{fay.uid}", json={"level": "view"})).status_code == 403
    assert (await sam.delete(f"{API}/notes/{n['id']}/shares/{olive.uid}")).status_code in (400, 403)
    assert (await sam.post(f"{API}/notes/{n['id']}/move-to-group", json={"group": staff})).status_code == 403


async def test_concurrent_edits_by_owner_and_sharee(people, policy):
    """Both change the same text note from the same base version: the second gets 409 (not a
    silent overwrite)."""
    await policy("anyone")
    owner, dana = await people("Olive"), await people("Dana")
    n = await new_note(owner, kind="text", title="Minutes", body="start")
    await share(owner, "note", n["id"], str(dana.uid), "edit")
    v = (await owner.get(f"{API}/notes/{n['id']}")).json()["version"]
    r1 = await owner.patch(f"{API}/notes/{n['id']}", json={"base_version": v, "body": "owner text"})
    r2 = await dana.patch(f"{API}/notes/{n['id']}", json={"base_version": v, "body": "dana text"})
    assert r1.status_code == 200, r1.text
    assert r2.status_code == 409, r2.text
    # Checklists merge: both add items from the same version.
    lst = await new_note(owner, title="Shop")
    await share(owner, "note", lst["id"], str(dana.uid), "edit")
    import asyncio

    a, b = await asyncio.gather(owner.post(f"{API}/notes/{lst['id']}/items", json={"lines": "apples"}),
                                dana.post(f"{API}/notes/{lst['id']}/items", json={"lines": "pears"}))
    assert a.status_code == b.status_code == 200
    texts = [i["text"] for i in (await owner.get(f"{API}/notes/{lst['id']}")).json()["items"]]
    assert "apples" in texts and "pears" in texts


async def test_sharee_token_sees_shared_notes_and_cannot_write_view_only(people, policy):
    await policy("anyone")
    owner, viewer = await people("Olive"), await people("Vic")
    n = await new_note(owner, title="Shared list")
    await share(owner, "note", n["id"], str(viewer.uid), "view")
    from conftest import grant_model_access

    await grant_model_access(viewer.uid)
    r = await viewer.post(f"{API}/tokens", json={"name": "agent", "scopes": ["notes"]})
    tok = r.json()["token"]
    from httpx import AsyncClient

    c = AsyncClient(transport=viewer._transport, base_url="http://test")
    c.headers["Authorization"] = f"Bearer {tok}"
    try:
        assert (await c.get(f"{API}/notes/{n['id']}")).status_code == 200
        for m, path, body in (("post", f"/notes/{n['id']}/items", {"lines": "x"}),
                              ("patch", f"/notes/{n['id']}", {"title": "x"}),
                              ("post", f"/notes/{n['id']}/items/clear-checked", None)):
            kw = {"json": body} if body is not None else {}
            r = await getattr(c, m)(f"{API}{path}", **kw)
            assert r.status_code == 403, (path, r.status_code, r.text)
        # A pending approval made while Vic could edit runs as Vic at approval time.
        await share(owner, "note", n["id"], str(viewer.uid), "edit")
        r = await c.post(f"{API}/notes/{n['id']}/items", json={"lines": "late item"})
        assert r.status_code in (200, 202), r.text
        if r.status_code == 202:
            aid = r.json()["approval_id"]
            await share(owner, "note", n["id"], str(viewer.uid), "view")
            from mailr.core import permissions

            async with sessionmaker()() as db:
                u = await db.get(User, viewer.uid)
                await permissions.decide(db, u, aid, "approve")
                await db.commit()
            await permissions.execute_job({"pending_id": aid}, None)
            texts = [i["text"] for i in (await owner.get(f"{API}/notes/{n['id']}")).json()["items"]]
            assert "late item" not in texts
    finally:
        await c.aclose()


async def test_assistant_table_link_on_a_view_only_table(people, policy):
    """table_state action=link asks only for view (agent/table_tools.py table_state), while the
    REST route and the executor need edit: the tool should refuse at once, like color."""
    await policy("anyone")
    owner, viewer = await people("Olive"), await people("Vic")
    t = await new_table(owner, name="Trips")
    await share(owner, "table", t["id"], str(viewer.uid), "view")
    from mailr.agent.tools import ToolCtx, ToolError, run_tool
    from mailr.core.auth import ALL_SCOPES, Principal

    async with sessionmaker()() as db:
        u = await db.get(User, viewer.uid)
        p = Principal(user=u, scopes=set(ALL_SCOPES) - {"admin"})
        ctx = ToolCtx(db=db, p=p, assistant=True, chat_session_id="s-aud", ui={}, untrusted=False,
                      chat_context=None)
        ctx.local_model = False
        try:
            res = await run_tool(ctx, "table_state", {"table": t["id"], "action": "link", "target_kind": "task",
                                                      "target_ref": {"uid": "nope"}})
            outcome = ("result", res.data)
        except ToolError as e:
            outcome = ("error", str(e))
        except Exception as e:  # noqa: BLE001
            outcome = ("exception", repr(e))
    print("table_state link as view-only:", outcome)
    assert outcome[0] == "error" and "view" in outcome[1].lower(), outcome
