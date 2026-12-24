"""Helpers that only tests used, moved out of the app (A3 #12)."""

from mailr.core import netguard


def check_url_sync(url: str, public_only: bool = False, private_ok: bool | None = None) -> None:
    """netguard.check_url without the event loop."""
    host, port = netguard._split_url(url)
    netguard.check_host_sync(host, port, public_only, private_ok)


def find_markers(text: str) -> list[tuple[str, int, str | None]]:
    """The message, passage and conversation citation markers in `text`: (kind, id, quote)."""
    from mailr.intel import citegrammar as cg

    return [(m.kind, int(m.id), m.quote) for m in cg.scan(text) if m.kind in ("m", "p", "c")]


def tally_invalidate(db, user_id: int) -> None:
    """Mark the user's tally for a rebuild from scratch."""
    from mailr.core import tally

    tally._marks(db.info)["stale"].add(int(user_id))


def seed_target(user_id: int) -> int:
    from mailr.core import backup

    return int(backup.move_to_target(user_id)["copied"])

