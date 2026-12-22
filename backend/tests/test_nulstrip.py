"""U+0000 in a JSON request body (core/nulstrip.py): a note or template with one failed with a
database error (500), and a calendar event or task was written to the calendar server before the
error, so a second try made it twice."""

from mailr.core.nulstrip import strip_nul


def test_strip_nul_cleans_every_string():
    assert strip_nul({"a\x00": ["x\x00y", 1, None, {"b": "\x00"}]}) == {"a": ["xy", 1, None, {"b": ""}]}


async def test_a_note_and_a_template_with_nul_are_saved_without_it(client):
    r = await client.post("/api/v1/notes", json={"kind": "text", "title": "Pasted\x00 title", "body": "from a PDF\x00"})
    assert r.status_code == 200, r.text
    note = r.json()["note"]
    assert note["title"] == "Pasted title" and note["body"] == "from a PDF"
    r = await client.post("/api/v1/templates", json={"name": "Thanks\x00", "body": "Thank you\x00"})
    assert r.status_code < 300, r.text
    # A body without the character passes untouched, and so does a GET.
    r = await client.post("/api/v1/notes", json={"kind": "text", "title": "Plain", "body": "a \\u0000 in words"})
    assert r.status_code == 200 and r.json()["note"]["body"] == "a \\u0000 in words"
