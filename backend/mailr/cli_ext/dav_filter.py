"""`mailr dav-filter`: the DAV filter between the DAV gateway and the calendar server
(calendar/dav_filter.py; the compose service dav-filter)."""

from __future__ import annotations

import os
from typing import Any


def register(sub: Any) -> dict:
    p = sub.add_parser("dav-filter", help="run the DAV filter: phones read other people's private events as busy "
                                          "blocks (the compose service dav-filter; calendar/dav_filter.py)")
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=int(os.environ.get("MAILR_DAV_FILTER_PORT", "8030")))
    return {"dav-filter": _run}


def _run(a: Any) -> None:
    from mailr.calendar.dav_filter import run

    run(a.host, a.port)
