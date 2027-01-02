# ACT-SURFACES: api
"""Sharing notes, lists and tables with groups, and what happens when access goes.

Group membership changes (an admin, the provider at sign-in) take the items and their notices away
and tell open sessions; a group item's maker keeps the maker's rights only while they exist; an admin
outside a group cannot reach its items; guessing an address tells nothing about who is on the server.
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


async def test_group_share_notice_goes_when_the_group_share_stops(people, policy):
    await policy("anyone")
    staff, family, ada, olive, sam, fay, nia = await _cast(people)
    n = await new_note(olive, title="Rota")
    await share(olive, "note", n["id"], f"group:{staff}", "edit")
    assert any(x["id"] == n["id"] for x in (await sam.get(f"{API}/notes/share-notices")).json()["notices"])
    r = await olive.delete(f"{API}/notes/{n['id']}/shares/group:{staff}")
    assert r.status_code == 200
    assert (await sam.get(f"{API}/notes/{n['id']}")).status_code == 404
    assert not any(x["id"] == n["id"] for x in (await sam.get(f"{API}/notes/share-notices")).json()["notices"])


async def test_notice_goes_when_admin_removes_member_from_group(people, policy):
    await policy("anyone")
    staff, family, ada, olive, sam, fay, nia = await _cast(people)
    n = await new_note(olive, title="Rota")
    await share(olive, "note", n["id"], f"group:{staff}", "edit")
    await _groups(ada, sam.uid, [])
    assert (await sam.get(f"{API}/notes/{n['id']}")).status_code == 404
    assert not any(x["id"] == n["id"] for x in (await sam.get(f"{API}/notes/share-notices")).json()["notices"])


async def test_notice_goes_when_owner_trashes_the_note(people, policy):
    await policy("anyone")
    owner, dana = await people("Olive"), await people("Dana")
    n = await new_note(owner, title="Gift ideas")
    await share(owner, "note", n["id"], str(dana.uid), "view")
    assert (await owner.delete(f"{API}/notes/{n['id']}")).status_code == 200
    notices = (await dana.get(f"{API}/notes/share-notices")).json()["notices"]
    # Either gone, or the note still opens for Dana: a notice must not point at a 404.
    opened = (await dana.get(f"{API}/notes/{n['id']}")).status_code
    assert not any(x["id"] == n["id"] for x in notices) or opened == 200


async def test_membership_change_by_admin(people, policy):
    """Sam leaves staff (admin reassigns): the staff group list and the staff share go at once;
    Sam gets them back with the group. Olive, in both groups, keeps everything."""
    await policy("anyone")
    staff, family, ada, olive, sam, fay, nia = await _cast(people)
    shared = await new_note(olive, title="Shared to staff")
    await share(olive, "note", shared["id"], f"group:{staff}", "view")
    grp = await new_note(olive, title="Staff list", group=staff)
    tb = await new_table(olive, name="Staff table", group=staff)
    for pid, kind in ((shared["id"], "note"), (grp["id"], "note"), (tb["id"], "table")):
        assert (await sam.get(f"{API}/{kind}s/{pid}")).status_code == 200
        assert (await fay.get(f"{API}/{kind}s/{pid}")).status_code == 404
        assert (await nia.get(f"{API}/{kind}s/{pid}")).status_code == 404
    await _groups(ada, sam.uid, [family])
    for pid, kind in ((shared["id"], "note"), (grp["id"], "note"), (tb["id"], "table")):
        assert (await sam.get(f"{API}/{kind}s/{pid}")).status_code == 404
    # Sam's list views too.
    lst = (await sam.get(f"{API}/notes")).json()
    assert not {shared["id"], grp["id"]} & {c["id"] for c in lst["notes"]}
    await _groups(ada, sam.uid, [staff])
    assert (await sam.get(f"{API}/notes/{grp['id']}")).json()["level"] == "edit"


async def test_group_item_creator_leaves_group_and_is_deleted(people, policy):
    """A group list's creator who leaves the group loses it and can no longer delete it; when the
    creator is deleted the list stays with the group, and the member who takes over its history is
    an ordinary member: edit, no share level, no delete, no Move out (an admin in the group still
    can)."""
    await policy("anyone")
    staff, family, ada, olive, sam, fay, nia = await _cast(people)
    grp = await new_note(sam, title="Staff party", group=staff)
    await _groups(ada, sam.uid, [])
    assert (await sam.get(f"{API}/notes/{grp['id']}")).status_code == 404
    r = await sam.delete(f"{API}/notes/{grp['id']}")
    assert r.status_code == 404, r.text
    assert (await olive.get(f"{API}/notes/{grp['id']}")).json()["level"] == "edit"
    r = await ada.delete(f"{API}/admin/users/{sam.uid}", params={"confirm": sam.email})
    assert r.status_code == 200, r.text
    got = await olive.get(f"{API}/notes/{grp['id']}")
    assert got.status_code == 200
    assert got.json()["level"] == "edit" and got.json()["can_delete"] is False
    assert (await olive.delete(f"{API}/notes/{grp['id']}")).status_code == 403
    assert (await olive.post(f"{API}/notes/{grp['id']}/move-to-group", json={"group": None})).status_code == 403
    assert (await olive.put(f"{API}/notes/{grp['id']}/shares/{nia.uid}", json={"level": "view"})).status_code == 403
    d = (await olive.get(f"{API}/notes/{grp['id']}/shares")).json()
    assert d["created_by"] is None and d["can_move_out"] is False
    # The list still works for the group: Olive adds an item, and its history has a home.
    assert (await olive.post(f"{API}/notes/{grp['id']}/items", json={"lines": "cake"})).status_code == 200
    # An admin in the group deletes it; restoring it brings it back to the group.
    await _groups(ada, ada.uid, [staff])
    assert (await ada.delete(f"{API}/notes/{grp['id']}")).status_code == 200
    assert (await ada.post(f"{API}/notes/{grp['id']}/restore")).status_code == 200
    assert (await olive.get(f"{API}/notes/{grp['id']}")).json()["level"] == "edit"


@pytest.mark.parametrize("kind", ["note", "table"])
async def test_admin_outside_group_cannot_reach_a_group_item(people, policy, kind):
    """An admin who is not in the group cannot see its list or table, and cannot trash, restore or
    move it out by its id either: the same 404 as anyone else. In the group, an admin can."""
    await policy("anyone")
    staff, family, ada, olive, sam, fay, nia = await _cast(people)
    item = await (new_note(olive, title="Staff only", group=staff) if kind == "note"
                  else new_table(olive, name="Staff only", group=staff))
    pid = f"{API}/{kind}s/{item['id']}"
    nobody = await ada.get(f"{API}/{kind}s/{'n' if kind == 'note' else 't'}zzzzzzzzzzzzzz")
    assert nobody.status_code == 404
    for m, path, body in (("get", "", None), ("delete", "", None), ("post", "/restore", None),
                          ("post", "/move-to-group", {"group": None}), ("get", "/shares", None)):
        r = await getattr(ada, m)(f"{pid}{path}", **({"json": body} if body is not None else {}))
        assert r.status_code == 404, (m, path, r.status_code, r.text)
    # The assistant's delete keeps to the same rule.
    from mailr.agent.tools import ToolCtx, ToolError, run_tool
    from mailr.core.auth import ALL_SCOPES, Principal

    async with sessionmaker()() as db:
        u = await db.get(User, ada.uid)
        ctx = ToolCtx(db=db, p=Principal(user=u, scopes=set(ALL_SCOPES) - {"admin"}), assistant=True,
                      chat_session_id="s-adm", ui={}, untrusted=False, chat_context=None)
        ctx.local_model = False
        tool, args = (("delete_note", {"note": item["id"]}) if kind == "note"
                      else ("delete_table", {"table": item["id"]}))
        with pytest.raises(ToolError):
            await run_tool(ctx, tool, args)
    await _groups(ada, ada.uid, [staff])
    assert (await ada.delete(pid)).status_code == 200


async def test_leave_group_share_then_direct_share_again(people, policy):
    await policy("anyone")
    staff, family, ada, olive, sam, fay, nia = await _cast(people)
    n = await new_note(olive, title="Plan")
    await share(olive, "note", n["id"], f"group:{staff}", "edit")
    assert (await sam.delete(f"{API}/notes/{n['id']}/shares/me")).status_code == 200
    assert (await sam.get(f"{API}/notes/{n['id']}")).status_code == 404
    d = (await olive.get(f"{API}/notes/{n['id']}/shares")).json()
    assert [x["id"] for x in d["left"]] == [sam.uid]
    await share(olive, "note", n["id"], str(sam.uid), "view")
    assert (await sam.get(f"{API}/notes/{n['id']}")).json()["level"] == "view"
    # The docs: "Use Share again to give it back to them at View": the group's edit is now shadowed
    # by Sam's own view row; Sam at view while the rest of staff edits. Record it.
    d = (await olive.get(f"{API}/notes/{n['id']}/shares")).json()
    assert any(p["id"] == sam.uid and p["level"] == "view" for p in d["people"])


async def test_disabled_sharee_reenabled_gets_shares_back_and_tokens_work_again(people, policy):
    await policy("anyone")
    staff, family, ada, olive, sam, fay, nia = await _cast(people)
    n = await new_note(olive, title="Plan")
    await share(olive, "note", n["id"], str(nia.uid), "edit")
    from conftest import grant_model_access

    await grant_model_access(nia.uid)
    r = await nia.post(f"{API}/tokens", json={"name": "t", "scopes": ["notes"]})
    assert r.status_code == 200, r.text
    tok = r.json()["token"]
    assert (await ada.patch(f"{API}/admin/users/{nia.uid}", json={"disabled": True})).status_code == 200
    # The old session is gone; the token is refused while the account is off.
    assert (await nia.get(f"{API}/notes/{n['id']}")).status_code == 401
    from httpx import AsyncClient as _C

    async with _C(transport=nia._transport, base_url="http://test", headers={"Authorization": f"Bearer {tok}"}) as t:
        assert (await t.get(f"{API}/notes/{n['id']}")).status_code == 401
    d = (await olive.get(f"{API}/notes/{n['id']}/shares")).json()
    assert any(p["id"] == nia.uid and p["disabled"] for p in d["people"])
    # Olive can not raise or change a disabled person's level; can she stop it? (yes)
    r = await olive.put(f"{API}/notes/{n['id']}/shares/{nia.uid}", json={"level": "view", "email": nia.email})
    assert r.status_code == 403
    assert (await ada.patch(f"{API}/admin/users/{nia.uid}", json={"disabled": False})).status_code == 200
    from httpx import ASGITransport, AsyncClient

    c = AsyncClient(transport=nia._transport, base_url="http://test")
    c.headers["Authorization"] = f"Bearer {tok}"
    # The token was refused while the account was off, and works again now (it was not revoked).
    assert (await c.get(f"{API}/notes/{n['id']}")).status_code == 200
    await c.aclose()
    r = await nia.post(f"{API}/auth/login", json={"email": nia.email, "password": "share-password-123"})
    assert r.status_code == 200
    nia.headers["X-CSRF-Token"] = r.json()["csrf"]
    assert (await nia.get(f"{API}/notes/{n['id']}")).json()["level"] == "edit"
    _ = (ASGITransport, User, sessionmaker)


async def test_share_with_group_actor_is_not_in(people, policy):
    await policy("anyone")
    staff, family, ada, olive, sam, fay, nia = await _cast(people)
    n = await new_note(sam)
    r = await sam.put(f"{API}/notes/{n['id']}/shares/group:{family}", json={"level": "edit"})
    assert r.status_code == 403


async def test_policy_tightening_keeps_existing_shares_and_marks_them(people, policy):
    """A narrower policy keeps existing shares (documented) and flags them outside_policy."""
    await policy("anyone")
    staff, family, ada, olive, sam, fay, nia = await _cast(people)
    n = await new_note(sam)
    await share(sam, "note", n["id"], str(nia.uid), "edit")
    await policy("groups")
    assert (await nia.get(f"{API}/notes/{n['id']}")).json()["level"] == "edit"
    d = (await sam.get(f"{API}/notes/{n['id']}/shares")).json()
    assert any(p["id"] == nia.uid and p["outside_policy"] for p in d["people"])
    # A level change is refused under the new policy; stopping works.
    r = await sam.put(f"{API}/notes/{n['id']}/shares/{nia.uid}", json={"level": "view", "email": nia.email})
    assert r.status_code == 403
    await policy("nobody")
    assert (await nia.get(f"{API}/notes/{n['id']}")).json()["level"] == "edit"
    # Under "nobody", group lists still work for members (existing), and a new group list is refused.
    r = await olive.post(f"{API}/notes", json={"kind": "checklist", "title": "x", "group": staff})
    assert r.status_code == 403


async def test_a_guessed_address_tells_nothing(people, policy, monkeypatch):
    """Under "groups", PUT …/shares/<id> with the right address of someone outside the sharer's
    groups answers exactly as a wrong address or an unknown id (404, no name). Address lookups
    count as people searches (SEARCH_PER_WINDOW per SEARCH_WINDOW): past the limit even a right
    address of someone the policy allows reads as unknown."""
    from mailr.notes import sharing

    await policy("groups")
    staff, family, ada, olive, sam, fay, nia = await _cast(people)
    n = await new_note(sam)
    right = await sam.put(f"{API}/notes/{n['id']}/shares/{nia.uid}", json={"level": "view", "email": nia.email})
    wrong = await sam.put(f"{API}/notes/{n['id']}/shares/{nia.uid}", json={"level": "view", "email": "x@example.com"})
    unknown = await sam.put(f"{API}/notes/{n['id']}/shares/99999999", json={"level": "view", "email": nia.email})
    assert (right.status_code, right.json()) == (wrong.status_code, wrong.json()) == (unknown.status_code, unknown.json())
    assert right.status_code == 404 and "Nia" not in right.text
    assert right.json()["code"] == "sharing.no_such_person"
    # Under "anyone" the right address shares, until the lookups run out.
    await policy("anyone")
    monkeypatch.setattr(sharing, "SEARCH_PER_WINDOW", 2)
    sharing._searches.pop(sam.uid, None)
    try:
        r = await sam.put(f"{API}/notes/{n['id']}/shares/{nia.uid}", json={"level": "view", "email": nia.email})
        assert r.status_code == 200, r.text
        await sam.put(f"{API}/notes/{n['id']}/shares/{ada.uid}", json={"level": "view", "email": "x@example.com"})
        r = await sam.put(f"{API}/notes/{n['id']}/shares/{fay.uid}", json={"level": "view", "email": fay.email})
        assert r.status_code == 404 and "Fay" not in r.text
    finally:
        sharing._searches.pop(sam.uid, None)


@pytest.mark.parametrize("how", ["admin", "provider"])
async def test_group_change_reaches_open_sessions(people, policy, monkeypatch, how):
    """Someone who loses a group (an admin assigns others, or the provider reports others at
    sign-in) gets the live "unshared" event for every item they saw only through it, as when a
    share stops; their notices go; the item then answers with a coded "no longer shared" text.
    An item they still see through another group or their own share stays."""
    from mailr.core import access as core_access
    from mailr.core import events

    await policy("anyone")
    staff, family, ada, olive, sam, fay, nia = await _cast(people)
    lst = await new_note(olive, title="Staff rota", group=staff)
    tb = await new_table(olive, name="Staff budget", group=staff)
    via_share = await new_note(olive, title="Shared to staff")
    await share(olive, "note", via_share["id"], f"group:{staff}", "view")
    kept = await new_note(olive, title="Also Sam's own")
    await share(olive, "note", kept["id"], f"group:{staff}", "view")
    await share(olive, "note", kept["id"], str(sam.uid), "edit")
    assert any(x["id"] == via_share["id"] for x in (await sam.get(f"{API}/notes/share-notices")).json()["notices"])
    got: list[tuple[int, dict]] = []
    real = events.notify

    async def record(db, uid, ev):
        got.append((uid, ev))
        await real(db, uid, ev)

    monkeypatch.setattr(events, "notify", record)
    if how == "admin":
        await _groups(ada, sam.uid, [])
    else:
        async with sessionmaker()() as db:
            u = await db.get(User, sam.uid)
            await core_access.record_idp_groups(db, u, [staff], source="oidc")  # the provider takes over
            await db.commit()
        assert not [e for _, e in got if e.get("what") == "unshared"]
        async with sessionmaker()() as db:
            u = await db.get(User, sam.uid)
            await core_access.record_idp_groups(db, u, [], source="oidc")
            await db.commit()
    lost = {e["id"]: e for u, e in got if u == sam.uid and e.get("what") == "unshared"}
    assert set(lost) == {lst["id"], tb["id"], via_share["id"]}
    assert lost[lst["id"]]["group"] == staff and lost[lst["id"]]["name"] == "Staff rota"
    assert lost[tb["id"]]["item_kind"] == "table"
    assert [x["id"] for x in (await sam.get(f"{API}/notes/share-notices")).json()["notices"]] == [kept["id"]]
    r = await sam.get(f"{API}/notes/{lst['id']}")
    assert r.status_code == 404 and r.json()["code"] == "notes.not_shared_list"
    assert r.json()["detail"] == "This list is no longer shared with you."
    r = await sam.get(f"{API}/tables/{tb['id']}")
    assert r.status_code == 404 and r.json()["code"] == "tables.not_shared"
    assert (await sam.get(f"{API}/notes/{kept['id']}")).json()["level"] == "edit"
    # Someone else's group change tells Sam nothing.
    got.clear()
    await _groups(ada, fay.uid, [])
    assert not [u for u, e in got if u == sam.uid]


async def test_notices_go_when_the_person_is_disabled(people, policy):
    """A disabled account's shares are inert: its notices of new shares go, and enabling it again
    brings back the shares but not the old notices."""
    await policy("anyone")
    owner, dana = await people("Olive"), await people("Dana")
    admin = await people("Ada", admin=True)
    n = await new_note(owner, title="Gift ideas")
    await share(owner, "note", n["id"], str(dana.uid), "view")
    assert (await dana.get(f"{API}/notes/share-notices")).json()["notices"]
    assert (await admin.patch(f"{API}/admin/users/{dana.uid}", json={"disabled": True})).status_code == 200
    from mailr.notes import sharing

    async with sessionmaker()() as db:
        assert await sharing.notices(db, dana.uid) == []
    assert (await admin.patch(f"{API}/admin/users/{dana.uid}", json={"disabled": False})).status_code == 200
    async with sessionmaker()() as db:
        assert await sharing.notices(db, dana.uid) == []


async def test_a_notice_of_an_item_no_longer_seen_is_dropped(people, policy):
    """The notice list holds only items the person sees now: a notice whose share went by a way
    that left it behind is dropped when the list is read."""
    from mailr.core import share_notices
    from mailr.notes import sharing
    from mailr.notes.models import NoteShare

    await policy("anyone")
    owner, dana = await people("Olive"), await people("Dana")
    n = await new_note(owner, title="Gift ideas")
    await share(owner, "note", n["id"], str(dana.uid), "view")
    from sqlalchemy import delete

    async with sessionmaker()() as db:  # the share goes without the usual route
        await db.execute(delete(NoteShare).where(NoteShare.principal == str(dana.uid)))
        await db.commit()
    assert (await dana.get(f"{API}/notes/share-notices")).json()["notices"] == []
    async with sessionmaker()() as db:
        assert await share_notices.listed(db, sharing.NOTICES, dana.uid) == []
