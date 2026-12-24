"""Routes nobody called are gone: the cid: image route (the reader inlines
cid: parts as data: URLs, core/render.py), /identities/default, /i18n/languages, the smart-view
lists (/smart, /smart/{name}) and /auth/signup. Connector pause and resync stay as REST API."""
from mailr.main import app as _app

GONE = {("GET", "/api/v1/messages/{mid}/cid/{cid}"), ("GET", "/api/v1/identities/default"),
        ("GET", "/api/v1/i18n/languages"), ("GET", "/api/v1/smart"), ("GET", "/api/v1/smart/{name}"),
        ("POST", "/api/v1/auth/signup")}
KEPT = {("POST", "/api/v1/connectors/{cid}/pause"), ("POST", "/api/v1/connectors/{cid}/resync"),
        ("GET", "/api/v1/i18n/messages")}


def _routes() -> set[tuple[str, str]]:
    spec = _app.openapi()
    return {(m.upper(), path) for path, ops in spec["paths"].items() for m in ops}


def test_dead_routes_are_gone_and_the_kept_ones_stay():
    have = _routes()
    assert not (GONE & have), GONE & have
    assert KEPT <= have
