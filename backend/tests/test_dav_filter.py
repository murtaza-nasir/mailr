"""The DAV filter's rules without a calendar server (calendar/dav_filter.py). The Stalwart tests are
in test_dav_filter_stalwart.py."""

from __future__ import annotations

import pytest

from mailr.calendar import dav_filter as f

NS = 'xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"'
BOB = f.Reader(frozenset({"bob-1@mailr.internal", "bob@example.com"}), "en")


def _query(inner: str, prop: str = "<d:getetag/>") -> bytes:
    return (f'<?xml version="1.0"?><c:calendar-query {NS}><d:prop>{prop}</d:prop><c:filter>'
            f'<c:comp-filter name="VCALENDAR"><c:comp-filter name="VEVENT">{inner}</c:comp-filter></c:comp-filter>'
            '</c:filter></c:calendar-query>').encode()


def test_whose_calendar():
    assert f.segment("/dav/cal/alice%40mailr.internal/work/x.ics") == "alice@mailr.internal"
    assert f.segment("https://dav.example.com/dav/cal/Alice%40mailr.internal/") == "alice@mailr.internal"
    assert f.segment("/dav/cal/") is None and f.segment("/dav/pal/x/") is None
    assert f.foreign("/dav/cal/alice%40mailr.internal/work/", BOB)
    assert not f.foreign("/dav/cal/bob-1%40mailr.internal/default/", BOB)
    assert not f.foreign("/dav/cal/bob%40example.com/default/", BOB)  # the alias Bob signed in with
    assert not f.foreign("/dav/card/alice%40mailr.internal/", BOB)


def test_part_of_the_data_is_asked_for_in_full_and_expand_is_kept():
    body, plan = f.rewrite_request((
        f'<?xml version="1.0"?><c:calendar-multiget {NS}><d:prop><c:calendar-data><c:comp name="VCALENDAR">'
        '<c:prop name="SUMMARY"/></c:comp><c:expand start="20270101T000000Z" end="20270201T000000Z"/>'
        '</c:calendar-data></d:prop><d:href>/dav/cal/a/w/x.ics</d:href></c:calendar-multiget>').encode())
    assert b"comp" not in body and b"expand" in body and b"/dav/cal/a/w/x.ics" in body
    assert plan.expand and not plan.detail


@pytest.mark.parametrize(("inner", "detail"), [
    ('<c:prop-filter name="SUMMARY"><c:text-match>x</c:text-match></c:prop-filter>', True),
    ('<c:prop-filter name="LOCATION"><c:is-not-defined/></c:prop-filter>', True),
    ('<c:prop-filter name="CLASS"><c:text-match>PRIVATE</c:text-match></c:prop-filter>', True),
    ('<c:comp-filter name="VALARM"/>', True),
    ('<c:prop-filter name="UID"><c:text-match>x</c:text-match></c:prop-filter>', False),
    ('<c:time-range start="20270101T000000Z" end="20270201T000000Z"/>', False),
    ("", False),
])
def test_a_filter_on_details_a_block_lacks(inner, detail):
    body, plan = f.rewrite_request(_query(inner))
    assert plan.detail is detail
    assert plan.added_data is detail and (b"calendar-data" in body) is detail


def test_a_body_that_is_not_xml_is_refused():
    with pytest.raises(f.Refused) as e:
        f.rewrite_request(b"<nope")
    assert e.value.status == 400


PRIVATE = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//t//EN\r\nBEGIN:VEVENT\r\nUID:p1\r\n"
           "DTSTAMP:20270101T000000Z\r\nDTSTART:20270111T150000Z\r\nDTEND:20270111T160000Z\r\n"
           "SUMMARY:Oncology appointment\r\nLOCATION:Clinic 4\r\nCLASS:PRIVATE\r\nATTENDEE:mailto:d@example.org\r\n"
           "BEGIN:VALARM\r\nACTION:DISPLAY\r\nDESCRIPTION:Oncology appointment\r\nTRIGGER:-PT30M\r\nEND:VALARM\r\n"
           "END:VEVENT\r\nEND:VCALENDAR\r\n")
PUBLIC = PRIVATE.replace("UID:p1", "UID:p2").replace("CLASS:PRIVATE\r\n", "").replace("Oncology appointment",
                                                                                      "Team lunch")


def _multistatus(*items: tuple[str, str]) -> bytes:
    out = "".join(f'<D:response><D:href>{h}</D:href><D:propstat><D:prop><D:getetag>"1"</D:getetag>'
                  f"<A:calendar-data><![CDATA[{t}]]></A:calendar-data></D:prop>"
                  "<D:status>HTTP/1.1 200 OK</D:status></D:propstat></D:response>" for h, t in items)
    return (f'<?xml version="1.0" encoding="UTF-8"?><D:multistatus xmlns:D="DAV:" '
            f'xmlns:A="urn:ietf:params:xml:ns:caldav">{out}</D:multistatus>').encode()


async def test_someone_elses_private_event_becomes_a_block():
    theirs = "/dav/cal/alice%40mailr.internal/work/"
    body = _multistatus((theirs + "p1.ics", PRIVATE), (theirs + "p2.ics", PUBLIC),
                        ("/dav/cal/bob-1%40mailr.internal/default/p3.ics", PRIVATE))
    out = (await f.rewrite_multistatus(body, BOB, f.Plan(), None, {})).decode()  # type: ignore[arg-type]
    first, second, own = out.split("</d:response>")[:3]
    assert "Oncology" not in first and "Clinic" not in first and "ATTENDEE" not in first and "VALARM" not in first
    assert "SUMMARY:Private event" in first and "UID:p1" in first and "DTSTART:20270111T150000Z" in first
    assert "X-MAILR-PRIVATE:TRUE" in first and '"1"' in first  # the owner's ETag
    assert "Team lunch" in second
    assert "Oncology appointment" in own  # Bob's own calendar: unchanged


async def test_a_detail_filter_drops_private_events_and_the_data_it_added():
    theirs = "/dav/cal/alice%40mailr.internal/work/"
    body = _multistatus((theirs + "p1.ics", PRIVATE), (theirs + "p2.ics", PUBLIC))
    plan = f.Plan(detail=True, added_data=True)
    out = (await f.rewrite_multistatus(body, BOB, plan, None, {})).decode()  # type: ignore[arg-type]
    assert "p1.ics" not in out and "p2.ics" in out and "calendar-data" not in out and "getetag" in out


async def test_an_answer_that_cannot_be_read_is_not_passed_on():
    with pytest.raises(f.Refused) as e:
        await f.rewrite_multistatus(b"<D:multistatus", BOB, f.Plan(), None, {})  # type: ignore[arg-type]
    assert e.value.status == 502
