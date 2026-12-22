"""GET /conversation-lists: several lists' pages in one answer (api/mail_read.py).

The web asks for the inbox's other tabs this way at start-up instead of one GET /conversations
each. Each result must be exactly the page GET /conversations gives for the same address, in the
order asked, and one list's error must leave the others alone."""

from urllib.parse import urlencode

from helpers.core_flow import _ingest

from mailr.api.mail_read import MAX_LISTS


def _addr(**params) -> str:
    return "/api/v1/conversations?" + urlencode(params)


async def _layout(client) -> dict:
    lb = (await client.post("/api/v1/labels", json={"name": "Projects"})).json()
    lay = {"name": "Mine", "tabs": [
        {"name": "Inbox", "icon": "inbox", "badge": "unread", "sections": [
            {"title": "Unread", "base": "inbox", "q": "is:unread", "limit": 3},
            {"title": "Everything else", "base": "inbox", "exclude_above": True}]},
        {"name": "Projects", "icon": "tag", "badge": "unread", "claims": True,
         "sections": [{"title": "All", "base": f"label:{lb['id']}"}]}]}
    r = await client.put("/api/v1/layouts", json={"layouts": [lay], "active": "mine"})
    assert r.status_code == 200, r.text
    return {"label": lb["id"], "layout": next(x for x in r.json()["layouts"] if x["name"] == "Mine")}


async def test_each_result_is_the_page_of_its_address(client, user, raw):
    ids = [(await _ingest(user, raw(f"Note {i}", frm="Ann <ann@example.org>"), roles=["inbox"]))[1]
           for i in range(4)]
    made = await _layout(client)
    r = await client.post("/api/v1/conversations/actions", json={"ids": ids[:2], "action": "add_labels",
                                                                 "label_ids": [made["label"]]})
    assert r.status_code == 200, r.text
    lay = made["layout"]
    addresses = [_addr(view="inbox", layout=lay["id"], tab=t["id"], sec=s["id"], limit=2)
                 for t in lay["tabs"] for s in t["sections"]]
    first = (await client.get("/api/v1/conversations", params={"view": "inbox", "limit": 2})).json()
    addresses += [_addr(view="inbox", q="Note", limit=50), "/conversations?view=starred",
                  _addr(view="inbox", limit=2, cursor=first["next_cursor"])]

    got = await client.get("/api/v1/conversation-lists", params={"u": addresses})
    assert got.status_code == 200, got.text
    results = got.json()["results"]
    assert len(results) == len(addresses)
    for address, result in zip(addresses, results, strict=True):
        single = await client.get(address if address.startswith("/api") else "/api/v1" + address)
        assert single.status_code == 200, single.text
        assert result == {"page": single.json()}, address
    # Not empty: the tabs, the search and the second page each have rows.
    assert all(results[i]["page"]["items"] for i in (0, 2, 3, 5))


async def test_one_list_error_leaves_the_others(client, user, raw):
    await _ingest(user, raw("Hello", frm="Ann <ann@example.org>"), roles=["inbox"])
    addresses = [
        _addr(view="inbox", layout="nope", tab="x", sec="y"),
        _addr(view="inbox"),
        "/api/v1/messages?view=inbox",
        "https://example.com/api/v1/conversations?view=inbox",
        _addr(view="inbox", limit=0),
        _addr(view="inbox", colour="red"),
        "/api/v1/conversations?view=inbox&view=sent",
        _addr(view="inbox", cursor="garbage"),
    ]
    r = await client.get("/api/v1/conversation-lists", params={"u": addresses})
    assert r.status_code == 200, r.text
    res = r.json()["results"]
    assert res[0]["status"] == 404 and res[0]["code"] == "mail.no_layout_section" and "page" not in res[0]
    assert [c["subject"] for c in res[1]["page"]["items"]] == ["Hello"]
    assert res[2]["status"] == 404 and res[3]["status"] == 404 and res[6]["status"] == 404
    assert res[4]["status"] == 422 and res[5]["status"] == 422
    assert res[7]["status"] == 400 and res[7]["code"] == "common.invalid_cursor"


async def test_asks_for_at_least_one_and_at_most_the_limit(client, user):
    assert (await client.get("/api/v1/conversation-lists")).status_code == 422
    many = [_addr(view="inbox")] * (MAX_LISTS + 1)
    assert (await client.get("/api/v1/conversation-lists", params={"u": many})).status_code == 422
    r = await client.get("/api/v1/conversation-lists", params={"u": many[:MAX_LISTS]})
    assert r.status_code == 200 and len(r.json()["results"]) == MAX_LISTS
