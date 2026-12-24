"""A calendar link whose generator stamps DTSTAMP (and LAST-MODIFIED) on each download: a refresh
that changes nothing else writes nothing and tells no phone to download the feed again."""

from __future__ import annotations

from mailr.calendar import webcal


def _feed(stamp: str, title: str = "Holiday") -> bytes:
    ev = "".join(f"BEGIN:VEVENT\r\nUID:h{i}\r\nDTSTAMP:{stamp}\r\nLAST-MODIFIED:{stamp}\r\n"
                 f"DTSTART;VALUE=DATE:2027010{i}\r\nSUMMARY:{title} {i}\r\nEND:VEVENT\r\n" for i in range(1, 4))
    return ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:x\r\n" + ev + "END:VCALENDAR\r\n").encode()


async def test_a_new_download_stamp_alone_changes_nothing(client, user, monkeypatch):
    body = {"v": _feed("20261201T000000Z")}

    async def fake_fetch(url, **kw):
        return 200, body["v"], {}

    monkeypatch.setattr(webcal, "fetch", fake_fetch)
    sub = (await client.post("/api/v1/calendar/subscriptions", json={"url": "https://feeds.example.com/h.ics"})).json()
    cur = (await client.get("/api/v1/calendar/delta")).json()["cursor"]
    body["v"] = _feed("20261223T101010Z")
    out = (await client.post(f"/api/v1/calendar/subscriptions/{sub['connector_id']}/refresh")).json()
    assert out["changed"] == 0 and out["removed"] == 0, out
    assert (await client.get("/api/v1/calendar/delta", params={"cursor": cur})).json()["objects"] == []
    body["v"] = _feed("20261224T000000Z", title="Closed")
    out = (await client.post(f"/api/v1/calendar/subscriptions/{sub['connector_id']}/refresh")).json()
    assert out["changed"] == 3, out


def test_folded_stamp_lines_are_left_out_of_the_etag():
    a = "BEGIN:VEVENT\r\nDTSTAMP:20261201T000000Z\r\nSUMMARY:x\r\nEND:VEVENT\r\n"
    b = "BEGIN:VEVENT\r\nDTSTAMP;X-A=1:20261202\r\n T000000Z\r\nSUMMARY:x\r\nEND:VEVENT\r\n"
    assert webcal.content_etag(a) == webcal.content_etag(b)
    assert webcal.content_etag(a) != webcal.content_etag(a.replace("SUMMARY:x", "SUMMARY:y"))


async def test_a_link_removed_during_its_refresh_stays_removed(client, user, monkeypatch):
    body = {"v": _feed("20261201T000000Z")}

    async def fake_fetch(url, **kw):
        return 200, body["v"], {}

    monkeypatch.setattr(webcal, "fetch", fake_fetch)
    sub = (await client.post("/api/v1/calendar/subscriptions", json={"url": "https://feeds.example.com/r.ics"})).json()

    async def removed_meanwhile(url, **kw):
        # "Remove" commits while the file is on its way.
        assert (await client.delete(f"/api/v1/calendar/subscriptions/{sub['connector_id']}")).status_code == 200
        return 200, _feed("20261202T000000Z", title="Back"), {}

    monkeypatch.setattr(webcal, "fetch", removed_meanwhile)
    out = await webcal.refresh(sub["connector_id"])
    assert out.get("skipped"), out
    d = (await client.get("/api/v1/calendar/delta")).json()
    assert not [o for o in d["objects"] if o["summary"].startswith("Back")]
