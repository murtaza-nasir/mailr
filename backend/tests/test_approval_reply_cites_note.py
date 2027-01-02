"""The note after an approval gives the model the citation marker of the note or table it changed,
so the reply after the approval cites it as a numbered source (agent/loop.py, approval_cite)."""

from types import SimpleNamespace

from mailr.agent.loop import approval_cite
from mailr.intel import citegrammar as cg


def _pa(action, *, preview=None, payload=None, result=None):
    return SimpleNamespace(action=action, preview=preview or {}, payload=payload or {}, result=result)


def test_an_approved_list_change_cites_the_list():
    pa = _pa("notes.edit", preview={"kind": "note", "note": {"id": "n69pvegs3zy6", "kind": "checklist"}},
             result={"ok": True, "results": [{"ok": True, "op": "items.add", "items": 1}]})
    assert approval_cite(pa) == "[[note:n69pvegs3zy6]]"
    assert cg.scan(approval_cite(pa)) == [cg.Marker("note", "n69pvegs3zy6")]


def test_a_table_change_cites_the_table():
    assert approval_cite(_pa("tables.rows", payload={"table": "tab12cd34"}, result={"added": 2})) == "[[table:tab12cd34]]"
    assert approval_cite(_pa("tables.rows_delete", payload={"table": "tab12cd34"},
                             result={"ok": True, "table": "tab12cd34"})) == "[[table:tab12cd34]]"
    assert approval_cite(_pa("tables.schema", result={"ok": True, "table": "tnew12345", "op": "create"})) == "[[table:tnew12345]]"


def test_nothing_to_cite_after_a_deletion_or_for_other_actions():
    assert approval_cite(_pa("notes.delete", preview={"note": {"id": "n69pvegs3zy6"}})) is None
    assert approval_cite(_pa("notes.delete:table", payload={"table": "tab12cd34"})) is None
    assert approval_cite(_pa("notes.create", preview={"kind": "note"})) is None
    assert approval_cite(_pa("mail.send", preview={"title": "Send"})) is None


def test_a_single_bracket_note_marker_is_still_read():
    """The slip seen in a chat on 30 Dec: `[note:<id>]` instead of `[[note:<id>]]`."""
    assert cg.scan("Done: berries is on the list [note:n69pvegs3zy6].") == [cg.Marker("note", "n69pvegs3zy6")]
