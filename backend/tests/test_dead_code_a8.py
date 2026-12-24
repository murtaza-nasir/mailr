"""Backend names nothing used are gone. The other dead functions and ALWAYS_ASK_REASON go
elsewhere; PREP_WINDOW named a digest window that the digest never had (it lists
only today's meetings)."""
import importlib

import pytest

import mailr.main  # noqa: F401  the calendar route modules import each other; load them in app order

GONE = [
    ("mailr.calendar.routes_collections", "_prefs"), ("mailr.calendar.sync_errors", "text_problem"),
    ("mailr.dev.store_accounts", "release_noted"), ("mailr.calendar.meeting_prep", "PREP_WINDOW"),
    ("mailr.core.access", "EVERYONE_DESCRIPTION"), ("mailr.core.jmap", "SUBMISSION"), ("mailr.core.jmap", "SIEVE"),
    ("mailr.core.managed", "PRESET_FIELDS"), ("mailr.core.outbound", "LOCALITIES"),
    ("mailr.core.outbound", "MODEL_KINDS"), ("mailr.core.permissions", "EFFECTS"), ("mailr.core.push", "OPT_IN"),
    ("mailr.core.spamtrash", "HIDDEN_ROLES"), ("mailr.notes.core", "ITEM_LIVE"), ("mailr.notes.ops", "ADD_FIELDS"),
    ("mailr.tables.executors", "DELETE_OPS"), ("mailr.api.error_routes", "tunnel_key_ok"),
    ("mailr.i18n", "render_params"),
]


@pytest.mark.parametrize(("mod", "name"), GONE)
def test_unused_name_is_gone(mod, name):
    assert not hasattr(importlib.import_module(mod), name)
