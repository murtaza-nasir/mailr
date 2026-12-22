"""U+0000 is taken out of the strings of a JSON request body (Dec 2026).

Postgres text cannot hold the NUL character. A title, note, label or event text with one (pasted
from a PDF, sent by an agent) made the request fail with a database error (500), and a calendar
event or task was written to the calendar server first, so the user was told it failed although it
was made: a second try made it twice. The character is never meaningful in mail, notes or calendar
text, so it is dropped before any route reads the body.

Only JSON bodies of /api/ and /mcp requests, and only when the body holds the escape `\\u0000` (a
raw NUL byte is not valid JSON): other bodies pass as they are, unread. Webhook receivers under
/api/v1/integrations/ get the exact bytes, which their senders sign.
"""

from __future__ import annotations

import json
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

ESCAPE = b"\\u0000"


def strip_nul(value: Any) -> Any:
    """`value` with U+0000 removed from every string in it, keys included."""
    if isinstance(value, str):
        return value.replace("\x00", "")
    if isinstance(value, list):
        return [strip_nul(v) for v in value]
    if isinstance(value, dict):
        return {strip_nul(k): strip_nul(v) for k, v in value.items()}
    return value


def _is_json(headers: dict[bytes, bytes]) -> bool:
    media = headers.get(b"content-type", b"").split(b";", 1)[0].strip().lower()
    main, _, sub = media.partition(b"/")
    return main == b"application" and (sub == b"json" or sub.endswith(b"+json"))


class NulStrip:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "") if scope["type"] == "http" else ""
        headers = dict(scope.get("headers") or []) if path else {}
        if not (path.startswith("/api/") or path.startswith("/mcp")) or path.startswith("/api/v1/integrations/") \
                or scope.get("method") in ("GET", "HEAD", "OPTIONS", "DELETE") or not _is_json(headers):
            await self.app(scope, receive, send)
            return
        # The size is capped further out (main.BodySizeLimit), so the body can be read whole here.
        chunks: list[bytes] = []
        pending: list[Message] = []
        while True:
            msg = await receive()
            if msg["type"] != "http.request":
                pending.append(msg)
                break
            chunks.append(msg.get("body", b""))
            if not msg.get("more_body", False):
                break
        raw = b"".join(chunks)
        if ESCAPE in raw:
            try:
                raw = json.dumps(strip_nul(json.loads(raw))).encode()
                # In place, not a copy: the outer middleware reads the route from this scope.
                scope["headers"] = [(k, v) for k, v in scope["headers"] if k != b"content-length"] + [
                    (b"content-length", str(len(raw)).encode())]
            except ValueError:
                pass  # not JSON after all: the route answers 422
        sent = False

        async def replay() -> Message:
            # The body once, then whatever comes next from the server (a disconnect for a stream).
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": raw, "more_body": False}
            if pending:
                return pending.pop(0)
            return await receive()

        await self.app(scope, replay, send)
