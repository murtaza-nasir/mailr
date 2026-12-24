"""A column whose type changes under a saved view: a filter "gt 80" and a footer "sum" on a number
column that becomes text. The retype takes those parts out of the view (its undo puts them back), a
view saved before that still opens with the parts left out (and says which), and neither the Notes
grid nor the nightly notes backup fails on such a view."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from mailr.config import get_settings
from mailr.db import session_scope
from mailr.notes import backup
from mailr.tables.models import TableView

pytestmark = pytest.mark.db_user

API = "/api/v1"


@pytest.fixture
def dirs(tmp_path, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "data_dir", str(tmp_path / "data"))
    monkeypatch.setattr(s, "backup_target", "")
    return tmp_path


async def _weights(client):
    r = await client.post(f"{API}/tables", json={"name": "Weights", "columns": [
        {"name": "Item", "type": "text"}, {"name": "Weight", "type": "number"}]})
    assert r.status_code == 200, r.text
    t = r.json()["table"]
    cols = {c["name"]: c["id"] for c in t["columns"]}
    for item, w in (("Squat", "85"), ("Bench", "70")):
        r = await client.post(f"{API}/tables/{t['id']}/rows", json={"cells": {cols["Item"]: item, cols["Weight"]: w}})
        assert r.status_code == 200, r.text
    view = t["views"][0]["id"]
    w = cols["Weight"]
    r = await client.patch(f"{API}/tables/{t['id']}/views/{view}", json={"spec": {
        "filters": [{"col": w, "op": "gt", "value": 80}], "footers": {w: "sum"}, "sort": [{"col": w, "dir": "desc"}]}})
    assert r.status_code == 200, r.text
    rows = (await client.get(f"{API}/tables/{t['id']}/rows")).json()
    assert [x["cells"][cols["Item"]] for x in rows["rows"]] == ["Squat"]
    return t, cols, view


async def _notes_home(client) -> list[str]:
    r = await client.get(f"{API}/notes")
    assert r.status_code == 200, r.text
    return [c.get("name") or c.get("title") for c in r.json()["tables"]]


async def test_a_retype_takes_the_parts_that_no_longer_fit_out_of_the_view(client):
    t, cols, view = await _weights(client)
    w = cols["Weight"]
    r = await client.patch(f"{API}/tables/{t['id']}/columns/{w}", json={"type": "text"})
    assert r.status_code == 200, r.text
    changed = r.json()["views_changed"]
    assert [v["view"] for v in changed] == [view] and len(changed[0]["dropped"]) == 2
    rows = await client.get(f"{API}/tables/{t['id']}/rows")
    assert rows.status_code == 200, rows.text
    assert len(rows.json()["rows"]) == 2 and rows.json()["dropped"] == []
    spec = next(v for v in (await client.get(f"{API}/tables/{t['id']}")).json()["views"] if v["id"] == view)["spec"]
    assert spec["filters"] == [] and spec["footers"] == {} and spec["sort"] == [{"col": w, "dir": "desc"}]
    assert "Weights" in await _notes_home(client)

    # Undo puts the number type and the view's filter and footer back.
    undo = r.json()["undo"]
    u = await client.request(undo["method"], API + undo["path"], json=undo["body"])
    assert u.status_code == 200, u.text
    rows = (await client.get(f"{API}/tables/{t['id']}/rows")).json()
    assert [x["cells"][cols["Item"]] for x in rows["rows"]] == ["Squat"] and rows["footers"][w]["value"] == "85"


async def test_a_view_that_no_longer_fits_still_opens_and_breaks_neither_notes_nor_backup(app, user, client, dirs):
    t, cols, view = await _weights(client)
    w = cols["Weight"]
    r = await client.patch(f"{API}/tables/{t['id']}/columns/{w}", json={"type": "text"})
    assert r.status_code == 200, r.text
    # A view saved before retypes cleaned views (or written by an older version) keeps the parts.
    async with session_scope() as db:
        v = (await db.execute(select(TableView).where(TableView.view_id == view))).scalar_one()
        v.spec = {"filters": [{"col": w, "op": "gt", "value": 80}], "footers": {w: "sum"}, "group_by": None,
                  "sort": [], "hidden": []}
    rows = await client.get(f"{API}/tables/{t['id']}/rows")
    assert rows.status_code == 200, rows.text
    assert len(rows.json()["rows"]) == 2 and len(rows.json()["dropped"]) == 2
    assert "Weights" in await _notes_home(client)
    out = await backup.export_user(user.id)
    assert out["snapshot"] and out["counts"]["tables"] == 1
    # A viewer's own filter that does not fit is still refused.
    bad = await client.get(f"{API}/tables/{t['id']}/rows", params={"spec": '{"filters": [{"col": "%s", "op": "gt", "value": 1}]}' % w})
    assert bad.status_code == 422
