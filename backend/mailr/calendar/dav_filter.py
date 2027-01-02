"""The DAV filter: phones and desktop apps read other people's private events as busy blocks.

Admin page site/docs/admin/calendars.md ("Private events on phones"); the owner's choice of
1 Jan 2027 ("Gateway rewrites them").

The DAV gateway (deploy/dav-gateway, nginx) sends every request under /dav/cal/ here, and this
filter passes it on to Stalwart with the phone's own sign-in. Stalwart serves a CLASS:PRIVATE event
in full to everyone who may read the calendar; mailr's rule (calendar/private_events.py) is that
only the calendar's owner sees it. The filter applies that rule to what a phone reads:

- **Whose calendar.** Stalwart names a calendar by its owner's account: /dav/cal/<account>/<name>/.
  The reader's account is Stalwart's own answer to current-user-principal for the same sign-in
  (kept for a minute per sign-in), and the name they signed in with is theirs too (an alias of
  the account). Every other account in a path is someone else's: a calendar shared with the
  reader, or a group calendar, where nobody is the owner. That is the web's rule
  (private_events.foreign). The owner's own requests pass unchanged, as a stream.
- **Reads.** In a 207 answer (calendar-query, calendar-multiget, sync-collection, PROPFIND) each
  calendar-data of someone else's resource, and the body of a GET of one, goes through
  private_events.redact: every private VEVENT becomes a block with its UID, RECURRENCE-ID, times,
  recurrence, status and busy state, labelled "Private event" in the reader's language, with the
  marker X-MAILR-PRIVATE. An override without CLASS of a private series is private too.
- **What a phone may ask for.** A request for part of the data (calendar-data with comp and prop
  children) is sent as a request for all of it: Stalwart's partial answer can leave out CLASS, and
  then nobody could tell a private event. A calendar-query filter on anything a block does not
  keep (SUMMARY, LOCATION, DESCRIPTION, alarms, …) would tell which private events match; the
  filter drops private events from such an answer. An expanded answer (calendar-data with
  `expand`) lacks the master, so the resource is read once more unexpanded, and when it has a
  private part, every instance of the copy becomes a block.
- **Writes.** PUT, DELETE, MOVE, COPY, PROPPATCH and LOCK of someone else's resource that holds a
  private part answer 403, like the web (`calendar.private_read_only`): the reader's copy is the
  block, and a write would put it over the owner's event. MOVE and COPY check the destination too,
  and DELETE and MOVE of someone else's whole calendar answer 403 (sharing and group calendars
  are managed in mailr).
- **ETags.** A block keeps the ETag of the owner's resource. Listings carry ETags without bodies
  (PROPFIND getetag, sync-collection), and the filter cannot tell there which resources are
  private without reading each one; another ETag on the block would disagree with the listing, and
  an app would fetch it again at every sync or keep an old copy. The block is a function of the
  owner's text and the reader's language, so the owner's ETag changes whenever the block does,
  except for a change of the reader's language (the label follows at the event's next change).
  A rewritten answer is marked `Cache-Control: private`.
- **Fails closed.** When the reader cannot be known (Stalwart gives an error other than 401 or
  403), or an answer about someone else's calendar cannot be read, the phone gets 502, never the
  unfiltered answer.

Free-busy-query (RFC 4791 7.10) is refused by Stalwart to app passwords (no davCalFreeBusyQuery,
calendar/phones.py) and would hold busy times only.
"""

from __future__ import annotations

import base64
import binascii
import contextlib
import hashlib
import logging
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any
from urllib.parse import unquote, urlsplit

import httpx
from icalendar import Calendar
from starlette.applications import Starlette
from starlette.background import BackgroundTask
from starlette.requests import Request
from starlette.responses import Response, StreamingResponse
from starlette.routing import Route

from mailr.calendar import dav as _dav  # noqa: F401  registers the d: and c: prefixes for ET
from mailr.calendar import private_events as pe

log = logging.getLogger("mailr.calendar.dav_filter")

D = "{DAV:}"
C = "{urn:ietf:params:xml:ns:caldav}"
CAL = "/dav/cal/"
PORT = 8030
WRITES = {"PUT", "DELETE", "MOVE", "COPY", "PROPPATCH", "LOCK"}
# A filter on these gives the same answer for the block as for the owner's event: the block keeps
# them as they are. CLASS is not among them (an override without CLASS gets CLASS:PRIVATE).
SAFE_PROPS = frozenset(pe.KEEP - {"CLASS"})
SAFE_COMPS = frozenset({"VCALENDAR", "VEVENT", "VTODO", "VJOURNAL", "VFREEBUSY"})
KEEP_IN_DATA = {C + "expand", C + "limit-recurrence-set", C + "limit-freebusy-set"}
# Headers that belong to one connection, and those the filter sets itself on a rewritten answer.
HOP = frozenset({"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer",
                 "transfer-encoding", "upgrade"})
REWRITTEN = HOP | {"content-length", "content-encoding", "cache-control"}
READER_TTL = 60.0
MAX_READERS = 4096
PRINCIPAL = (b'<?xml version="1.0" encoding="utf-8"?><d:propfind xmlns:d="DAV:"><d:prop>'
             b'<d:current-user-principal/></d:prop></d:propfind>')


class Refused(Exception):
    def __init__(self, status: int, text: str = ""):
        super().__init__(text)
        self.status = status
        self.text = text


@dataclass(frozen=True)
class Reader:
    names: frozenset[str]  # the account segments of the reader's own calendar home
    lang: str

    @property
    def label(self) -> str:
        from mailr import i18n

        return i18n.t("calendar_private.title", self.lang)


def segment(href: str) -> str | None:
    """The account of a calendar path (/dav/cal/<account>/…), lower case; None above the homes."""
    path = unquote(urlsplit(href).path or href)
    if not path.startswith(CAL):
        return None
    seg = path[len(CAL):].split("/", 1)[0].strip().lower()
    return seg or None


def foreign(href: str, reader: Reader) -> bool:
    seg = segment(href)
    return seg is not None and seg not in reader.names


def _login(auth: str) -> str:
    kind, _, value = auth.partition(" ")
    if kind.lower() != "basic":
        return ""
    try:
        return base64.b64decode(value.strip(), validate=True).decode("utf-8").split(":", 1)[0].strip().lower()
    except (binascii.Error, UnicodeDecodeError):
        return ""


async def _language(login: str, accept: str | None) -> str:
    """The reader's language: their setting in mailr, else the app's Accept-Language, else English."""
    from sqlalchemy import func, or_, select
    from sqlalchemy.exc import SQLAlchemyError

    from mailr import i18n
    from mailr.db import sessionmaker
    from mailr.models import User

    chosen = None
    if login:
        try:
            async with sessionmaker()() as db:
                user = (await db.execute(select(User).where(or_(
                    func.lower(User.email) == login, func.lower(User.stalwart_login) == login)).limit(1))
                ).scalar_one_or_none()
            if user is not None:
                chosen = i18n.match((user.settings or {}).get("language"))
        except (SQLAlchemyError, OSError) as e:
            log.warning("dav filter: no language for a reader: %s", type(e).__name__)
    return chosen or i18n.accept_language(accept) or i18n.DEFAULT


class Readers:
    """Who signed in, as Stalwart sees it (current-user-principal), for a minute per sign-in."""

    def __init__(self) -> None:
        self._seen: dict[str, tuple[float, Reader]] = {}

    def clear(self) -> None:
        self._seen.clear()

    async def get(self, client: httpx.AsyncClient, auth: str, headers: dict[str, str]) -> Reader:
        key = hashlib.sha256(auth.encode("utf-8", "surrogateescape")).hexdigest()
        now = time.monotonic()
        hit = self._seen.get(key)
        if hit is not None and hit[0] > now:
            return hit[1]
        h = {k: v for k, v in headers.items() if k in ("authorization", "x-forwarded-for", "x-real-ip",
                                                          "x-forwarded-proto", "host", "user-agent")}
        r = await client.request("PROPFIND", CAL, headers={**h, "depth": "0", "content-type": "application/xml"},
                                 content=PRINCIPAL)
        if r.status_code in (401, 403):
            raise Refused(r.status_code)
        if r.status_code != 207:
            raise Refused(502, "The calendar server did not say who signed in.")
        try:
            href = ET.fromstring(r.content).findtext(f".//{D}current-user-principal/{D}href") or ""
        except ET.ParseError:
            href = ""
        parts = [p for p in unquote(urlsplit(href).path).split("/") if p]
        if len(parts) < 3 or parts[:2] != ["dav", "pal"]:
            raise Refused(502, "The calendar server did not say who signed in.")
        login = _login(auth)
        reader = Reader(frozenset(n for n in (parts[2].lower(), login) if n),
                        await _language(login, headers.get("accept-language")))
        if len(self._seen) >= MAX_READERS:
            self._seen = {k: v for k, v in self._seen.items() if v[0] > now}
            if len(self._seen) >= MAX_READERS:
                self._seen.clear()
        self._seen[key] = (now + READER_TTL, reader)
        return reader


# ---------------- requests ----------------


@dataclass
class Plan:
    expand: bool = False  # an expanded answer: classes are judged on the stored text
    detail: bool = False  # a filter on details a block lacks: private events leave the answer
    added_data: bool = False  # calendar-data asked for by the filter, removed again from the answer


def _detailed(el: ET.Element) -> bool:
    for child in el:
        if child.tag == C + "comp-filter":
            if (child.get("name") or "").upper() not in SAFE_COMPS or _detailed(child):
                return True
        elif child.tag == C + "prop-filter":
            if (child.get("name") or "").upper() not in SAFE_PROPS:
                return True
    return False


def rewrite_request(body: bytes) -> tuple[bytes, Plan]:
    """A REPORT or PROPFIND body as it is sent on for someone else's calendar (the module's
    docstring, "What a phone may ask for")."""
    plan = Plan()
    if not body.strip():
        return body, plan
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        raise Refused(400, "The request body is not valid XML.") from None
    changed = False
    for data in root.iter(C + "calendar-data"):
        for child in list(data):
            if child.tag == C + "expand":
                plan.expand = True
            if child.tag not in KEEP_IN_DATA:
                data.remove(child)
                changed = True
    if root.tag == C + "calendar-query":
        flt = root.find(C + "filter")
        if flt is not None and _detailed(flt):
            plan.detail = True
            prop = root.find(D + "prop")
            if prop is None:
                for other in (D + "allprop", D + "propname"):
                    for el in root.findall(other):
                        root.remove(el)
                prop = ET.Element(D + "prop")
                ET.SubElement(prop, D + "getetag")
                root.insert(0, prop)
            if prop.find(C + "calendar-data") is None:
                ET.SubElement(prop, C + "calendar-data")
                plan.added_data = True
            changed = True
    if not changed:
        return body, plan
    return ET.tostring(root, encoding="utf-8", xml_declaration=True), plan


def _hrefs(body: bytes) -> list[str]:
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return []
    return [(h.text or "").strip() for h in root.iter(D + "href")]


# ---------------- answers ----------------


def _redacted(ics: str, label: str, everything: bool) -> tuple[str, bool]:
    """(text, private): the text with its private events as blocks."""
    cal = Calendar.from_ical(ics)
    private = pe.has_private(cal)
    if everything or private:
        pe.redact_calendar(cal, label, everything)
        from mailr.calendar import ical

        return ical.serialize(cal), True
    return ics, False


async def _stored_private(client: httpx.AsyncClient, headers: dict[str, str], hrefs: list[str]) -> set[str]:
    """Of `hrefs` (someone else's resources), those whose stored, unexpanded text has a private part.
    One calendar-multiget per calendar; a resource that cannot be read counts as private."""
    by_coll: dict[str, list[str]] = defaultdict(list)
    for href in hrefs:
        path = urlsplit(href).path or href
        by_coll[path.rsplit("/", 1)[0] + "/"].append(href)
    private = set(hrefs)
    for coll, items in by_coll.items():
        root = ET.Element(C + "calendar-multiget")
        prop = ET.SubElement(root, D + "prop")
        ET.SubElement(prop, C + "calendar-data")
        for href in items:
            ET.SubElement(root, D + "href").text = href
        r = await client.request("REPORT", coll, headers={**headers, "depth": "1", "content-type": "application/xml",
                                                          "accept-encoding": "identity"},
                                 content=ET.tostring(root, encoding="utf-8", xml_declaration=True))
        if r.status_code != 207:
            continue
        try:
            got = ET.fromstring(r.content)
        except ET.ParseError:
            continue
        for resp in got.findall(D + "response"):
            href = (resp.findtext(D + "href") or "").strip()
            text = resp.findtext(f".//{C}calendar-data") or ""
            if href in private and text.strip():
                try:
                    if not pe.has_private(Calendar.from_ical(text)):
                        private.discard(href)
                except ValueError:
                    pass
    return private


async def rewrite_multistatus(body: bytes, reader: Reader, plan: Plan, client: httpx.AsyncClient,
                              headers: dict[str, str]) -> bytes:
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        raise Refused(502, "The calendar server's answer could not be read.") from None
    if root.tag != D + "multistatus":
        return body
    theirs = [r for r in root.findall(D + "response") if foreign((r.findtext(D + "href") or "").strip(), reader)]
    if not theirs:
        return body
    stored: set[str] = set()
    if plan.expand:
        with_data = [(r.findtext(D + "href") or "").strip() for r in theirs
                     if any((cd.text or "").strip() for cd in r.iter(C + "calendar-data"))]
        stored = await _stored_private(client, headers, with_data) if with_data else set()
    label = reader.label
    for resp in theirs:
        href = (resp.findtext(D + "href") or "").strip()
        private = False
        for propstat in resp.findall(D + "propstat"):
            prop = propstat.find(D + "prop")
            if prop is None:
                continue
            for data in prop.findall(C + "calendar-data"):
                text = data.text or ""
                if text.strip():
                    try:
                        data.text, was = _redacted(text, label, plan.expand and href in stored)
                    except ValueError:
                        data.text, was = "", True
                    private = private or was
                if plan.added_data:
                    prop.remove(data)
            if plan.added_data and len(prop) == 0:
                resp.remove(propstat)
        if plan.detail and private:
            root.remove(resp)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


# ---------------- the proxy ----------------


def _forward_headers(request: Request, rewritten: bool) -> dict[str, str]:
    out = {k: v for k, v in request.headers.items() if k not in HOP and k != "content-length"}
    if rewritten:
        out["accept-encoding"] = "identity"
    return out


def _answer_headers(resp: httpx.Response, rewritten: bool) -> dict[str, str]:
    drop = REWRITTEN if rewritten else HOP
    out = {k: v for k, v in resp.headers.items() if k.lower() not in drop}
    if rewritten:
        out["cache-control"] = "private"
    return out


async def _private_at(client: httpx.AsyncClient, headers: dict[str, str], href: str) -> bool:
    h = {k: v for k, v in headers.items() if k not in ("content-type", "if-match", "if-none-match", "destination",
                                                      "overwrite", "depth")}
    r = await client.get(href, headers={**h, "accept-encoding": "identity"})
    if r.status_code != 200:
        return False
    try:
        return pe.has_private(Calendar.from_ical(r.text))
    except ValueError:
        return True


def _refusal(reader: Reader) -> Refused:
    from mailr import i18n

    return Refused(403, i18n.t("errors.calendar.private_read_only", reader.lang))


async def check_write(client: httpx.AsyncClient, headers: dict[str, str], method: str, path: str,
                      reader: Reader) -> None:
    targets = [path]
    if method in ("MOVE", "COPY"):
        dest = headers.get("destination") or ""
        if dest:
            targets.append(urlsplit(dest).path or dest)
    for i, target in enumerate(targets):
        if not foreign(target, reader):
            continue
        parts = [p for p in urlsplit(target).path.split("/") if p]
        if target.endswith("/") or len(parts) <= 4:
            # someone else's calendar (or home) as a whole
            if i == 0 and method in ("DELETE", "MOVE") and len(parts) >= 3:
                raise _refusal(reader)
            continue
        if await _private_at(client, headers, target):
            raise _refusal(reader)


def create_app(upstream: str | None = None, transport: httpx.AsyncBaseTransport | None = None) -> Starlette:
    """The filter as an ASGI app. `upstream`: Stalwart's HTTP listener (the configured stalwart_url)."""
    from mailr.config import get_settings

    base = (upstream or get_settings().stalwart_url).rstrip("/")
    readers = Readers()
    state: dict[str, Any] = {}

    def client() -> httpx.AsyncClient:
        c = state.get("client")
        if c is None or c.is_closed:
            c = state["client"] = httpx.AsyncClient(base_url=base, transport=transport, follow_redirects=False,
                                                    timeout=httpx.Timeout(120.0, connect=10.0))
        return c

    async def handle(request: Request) -> Response:
        raw = request.scope.get("raw_path") or request.url.path.encode()
        path = raw.decode("latin-1").split("?", 1)[0]
        query = request.scope.get("query_string") or b""
        target = path + ("?" + query.decode("latin-1") if query else "")
        if not (path == CAL.rstrip("/") or path.startswith(CAL)):
            return Response(status_code=404)
        method = request.method.upper()
        body = await request.body()
        auth = request.headers.get("authorization") or ""
        try:
            if not auth:
                return await _pass(method, target, request, body)
            headers = _forward_headers(request, False)
            try:
                reader = await readers.get(client(), auth, headers)
            except Refused as e:
                if e.status != 401:
                    raise
                # A sign-in the server refuses: its own answer, with its challenge.
                return await _pass(method, target, request, body)
            if method in WRITES:
                await check_write(client(), headers, method, path, reader)
            scope = foreign(path, reader) or segment(path) is None
            if not scope and method == "REPORT" and body:
                scope = any(foreign(h, reader) for h in _hrefs(body))
            if not scope and b"calendar-data" in body:
                # Above a calendar (the reader's own home): an answer of any depth may reach into
                # calendars shared with them.
                scope = len([p for p in path.split("/") if p]) <= 3
            if not scope or method not in ("GET", "REPORT", "PROPFIND"):
                return await _pass(method, target, request, body)
            return await _filtered(method, target, path, request, body, reader)
        except Refused as e:
            return Response(e.text, status_code=e.status, media_type="text/plain; charset=utf-8")
        except httpx.HTTPError as e:
            log.warning("dav filter: calendar server unreachable: %s", type(e).__name__)
            return Response("The calendar server did not answer.", status_code=502, media_type="text/plain")

    async def _pass(method: str, target: str, request: Request, body: bytes) -> Response:
        req = client().build_request(method, target, headers=_forward_headers(request, False), content=body)
        resp = await client().send(req, stream=True)
        return StreamingResponse(resp.aiter_raw(), status_code=resp.status_code,
                                 headers=_answer_headers(resp, False), background=BackgroundTask(resp.aclose))

    async def _filtered(method: str, target: str, path: str, request: Request, body: bytes,
                        reader: Reader) -> Response:
        headers = _forward_headers(request, True)
        plan = Plan()
        if method in ("REPORT", "PROPFIND"):
            body, plan = rewrite_request(body)
        resp = await client().request(method, target, headers=headers, content=body)
        content = resp.content
        ctype = resp.headers.get("content-type", "")
        if resp.status_code == 207 and "xml" in ctype:
            content = await rewrite_multistatus(content, reader, plan, client(), headers)
        elif method == "GET" and resp.status_code == 200 and foreign(path, reader) and "calendar" in ctype:
            try:
                content = _redacted(resp.text, reader.label, False)[0].encode()
            except ValueError:
                raise Refused(502, "The calendar server's answer could not be read.") from None
        elif resp.status_code == 207:
            raise Refused(502, "The calendar server's answer could not be read.")
        return Response(content, status_code=resp.status_code, headers=_answer_headers(resp, True))

    @contextlib.asynccontextmanager
    async def lifespan(_app: Starlette) -> AsyncIterator[None]:
        yield
        c = state.pop("client", None)
        if c is not None:
            await c.aclose()

    app = Starlette(routes=[Route("/{rest:path}", handle, methods=[
        "GET", "HEAD", "OPTIONS", "PUT", "DELETE", "PROPFIND", "PROPPATCH", "REPORT", "MKCOL", "MKCALENDAR", "COPY",
        "MOVE", "LOCK", "UNLOCK"])], lifespan=lifespan)
    app.state.readers = readers
    return app


def run(host: str = "0.0.0.0", port: int = PORT) -> None:
    import uvicorn

    from mailr.core import logsetup

    logsetup.configure("dav-filter")
    uvicorn.run(create_app(), host=host, port=port, proxy_headers=False, access_log=False, log_config=None)
