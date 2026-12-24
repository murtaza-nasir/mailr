"""PATCH /me/settings checks every value against one table (core/settingrules.py), the table the
assistant's update_settings uses too. A wrong type, an unknown choice or a number out of
range is refused with 400 and a code under errors.settings, and nothing of the change is stored.
The values the web app sends are taken. PATCH /me refuses an empty name."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from mailr.api.auth_routes import CLIENT_SETTINGS
from mailr.core import settingrules
from mailr.db import sessionmaker
from mailr.models import User

pytestmark = pytest.mark.db_user

EN = json.loads((Path(__file__).resolve().parent.parent / "mailr/i18n/en.json").read_text())["errors"]

# Values the web app sends (frontend/src/features/settings, themes/useUITheme.ts, SpamTab.tsx).
GOOD = [
    ("theme", "dark"), ("ui_theme", "cards"), ("ui_theme", "classic"), ("density", "comfortable"),
    ("reading_pane", "below"), ("reading_pane_by_theme", {"classic": "right", "office": "none"}),
    ("reading_pane_by_theme", {}), ("card_bundles", "flat"), ("card_bundles", "never"), ("side_panel", "tasks"),
    ("inbox_type", "priority"), ("inbox_type", "layout:my-tabs_2"), ("inbox_count", "first_tab"),
    ("priority_sections", ["important_unread", "starred", "everything"]),
    ("categories", ["primary", "purchases"]), ("categories", []),
    ("multiple_inboxes", [{"name": "Invoices", "q": "subject:invoice"}, {"name": "", "q": ""}]),
    ("multiple_inboxes", []), ("conversation_view", False), ("page_size", 100), ("auto_advance", "newer"),
    ("images", "never"), ("sender_pictures", True), ("importance_markers", False), ("keyboard_shortcuts", True),
    ("default_reply", "reply"), ("undo_send_seconds", 5), ("undo_send_seconds", 30), ("send_and_archive", True),
    ("signature_placement", "below"), ("archive_removes_current_label", True), ("archive_also_removes", [3, 19]),
    ("account_folders", True), ("account_folders_hint_dismissed", True), ("account_folders_show_unread", True),
    ("spam_classifier", "off"), ("spam_junk_score", 25), ("spam_junk_score", 10.5),
    ("spam_upstream_unknown_threshold", 0), ("spam_upstream_unknown_threshold", 3.5), ("spam_suspect_score", 0),
    ("spam_suspect_score", 50), ("mail_notifications", "vip"), ("notify_approvals", True), ("notify_assistant", False),
    ("notify_accounts", True), ("calendar_add_new_invites", "off"), ("llm_triage", True), ("brief_position", "top"),
    ("reply_suggestions", True), ("assistant_images", False), ("meeting_prep_digest", False),
    ("sweep_rules", "Keep receipts."), ("auto_label", True), ("auto_label_precision", 0.5),
    ("auto_label_precision", 0.99), ("auto_label_min_examples", 3), ("auto_label_min_examples", 1000),
    ("advanced_settings", False),
]

# (key, value, code): a wrong type, an unknown choice, a number out of range.
BAD = [
    ("theme", "neon", "not_a_choice"), ("theme", 1, "not_a_choice"),
    ("ui_theme", "gmail", "not_a_choice"),
    ("density", "huge", "not_a_choice"), ("reading_pane", "left", "not_a_choice"),
    ("reading_pane_by_theme", "right", "not_pane_by_theme"),
    ("reading_pane_by_theme", {"classic": "left"}, "not_pane_by_theme"),
    ("reading_pane_by_theme", {"neon": "right"}, "not_pane_by_theme"),
    ("card_bundles", "sometimes", "not_a_choice"), ("side_panel", "notes", "not_a_choice"),
    ("inbox_type", "nope", "not_an_inbox_type"), ("inbox_type", "layout:", "not_an_inbox_type"),
    ("inbox_type", "layout:Bad Id", "not_an_inbox_type"), ("inbox_type", 3, "not_an_inbox_type"),
    ("inbox_count", "everything", "not_a_choice"),
    ("priority_sections", ["bogus"], "not_a_subset"), ("priority_sections", "unread", "not_a_subset"),
    ("categories", ["primary", "work"], "not_a_subset"), ("categories", "primary", "not_a_subset"),
    ("multiple_inboxes", {"name": "x"}, "not_multiple_inboxes"),
    ("multiple_inboxes", [{"name": 1, "q": ""}], "not_multiple_inboxes"),
    ("multiple_inboxes", [{"name": "x", "q": "", "extra": 1}], "not_multiple_inboxes"),
    ("multiple_inboxes", [{"name": "", "q": ""}] * 21, "not_multiple_inboxes"),
    ("conversation_view", "yes", "not_true_or_false"), ("conversation_view", 1, "not_true_or_false"),
    ("page_size", 100000, "not_a_whole_number"), ("page_size", "50", "not_a_whole_number"), ("page_size", True, "not_a_whole_number"),
    ("auto_advance", "next", "not_a_choice"), ("images", "sometimes", "not_a_choice"),
    ("sender_pictures", "true", "not_true_or_false"), ("importance_markers", 0, "not_true_or_false"),
    ("keyboard_shortcuts", [], "not_true_or_false"), ("default_reply", "forward", "not_a_choice"),
    ("undo_send_seconds", "abc", "not_a_choice"), ("undo_send_seconds", 7, "not_a_choice"),
    ("undo_send_seconds", 10.5, "not_a_choice"), ("send_and_archive", "no", "not_true_or_false"),
    ("signature_placement", "middle", "not_a_choice"),
    ("archive_removes_current_label", 1, "not_true_or_false"),
    ("archive_also_removes", [True], "not_label_ids"), ("archive_also_removes", ["19"], "not_label_ids"),
    ("archive_also_removes", 19, "not_label_ids"), ("archive_also_removes", [0], "not_label_ids"),
    ("account_folders", "on", "not_true_or_false"), ("account_folders_hint_dismissed", 1, "not_true_or_false"),
    ("account_folders_show_unread", "yes", "not_true_or_false"),
    ("spam_classifier", "strict", "not_a_choice"),
    ("spam_junk_score", "x", "not_a_number"), ("spam_junk_score", -1, "not_a_number"),
    ("spam_junk_score", 101, "not_a_number"), ("spam_junk_score", True, "not_a_number"),
    ("spam_upstream_unknown_threshold", "4", "not_a_number"), ("spam_upstream_unknown_threshold", 1e9, "not_a_number"),
    ("spam_suspect_score", -0.5, "not_a_number"), ("spam_suspect_score", [5], "not_a_number"),
    ("mail_notifications", "some", "not_a_choice"), ("notify_approvals", "true", "not_true_or_false"),
    ("notify_assistant", 1, "not_true_or_false"), ("notify_accounts", "off", "not_true_or_false"),
    ("calendar_add_new_invites", "always", "not_a_choice"), ("llm_triage", "on", "not_true_or_false"),
    ("brief_position", "bottom", "not_a_choice"), ("reply_suggestions", 1, "not_true_or_false"),
    ("assistant_images", "no", "not_true_or_false"), ("meeting_prep_digest", 0, "not_true_or_false"),
    ("sweep_rules", 5, "not_text"), ("sweep_rules", "x" * 2001, "text_too_long"),
    ("auto_label", "yes", "not_true_or_false"), ("auto_label_precision", 0.3, "not_a_number"),
    ("auto_label_precision", 1, "not_a_number"), ("auto_label_precision", "0.9", "not_a_number"),
    ("auto_label_min_examples", 2, "not_a_whole_number"), ("auto_label_min_examples", 30.5, "not_a_whole_number"),
    ("auto_label_min_examples", 1001, "not_a_whole_number"), ("advanced_settings", "true", "not_true_or_false"),
]


def test_every_client_setting_is_checked_once():
    """Each key PATCH /me/settings takes is in the shared table or has a cleaner of its own."""
    rules, elsewhere = set(settingrules.RULES), set(settingrules.ELSEWHERE)
    assert not rules & elsewhere, sorted(rules & elsewhere)
    assert rules | elsewhere == set(CLIENT_SETTINGS), sorted((rules | elsewhere) ^ set(CLIENT_SETTINGS))


def test_the_cases_cover_every_key_of_the_table():
    assert {k for k, _ in GOOD} == set(settingrules.RULES)
    assert {k for k, _, _ in BAD} == set(settingrules.RULES)


def test_every_refusal_has_english_text():
    for _, _, code in BAD:
        assert code in EN["settings"], code


@pytest.mark.parametrize("key, value", GOOD, ids=[f"{k}={json.dumps(v)[:30]}" for k, v in GOOD])
async def test_a_good_value_is_stored(client, key, value):
    r = await client.patch("/api/v1/me/settings", json={key: value})
    assert r.status_code == 200, r.text
    assert r.json()[key] == value


@pytest.mark.parametrize("key, value, code", BAD, ids=[f"{k}={json.dumps(v)[:30]}" for k, v, _ in BAD])
async def test_a_bad_value_is_refused_with_a_code(client, user, key, value, code):
    async with sessionmaker()() as db:
        before = dict((await db.get(User, user.id)).settings or {})
    # With a good key beside it: one bad value refuses the whole change.
    r = await client.patch("/api/v1/me/settings", json={"density": "compact", key: value})
    assert r.status_code == 400, r.text
    body = r.json()
    assert body["code"] == f"settings.{code}" and body["params"]["key"] == key, body
    assert key in body["detail"]
    async with sessionmaker()() as db:
        assert ((await db.get(User, user.id)).settings or {}) == before


async def test_a_bad_undo_send_value_no_longer_breaks_sending(client, user):
    """The finding: a stored "abc" made int() in the send gate raise on every send."""
    assert (await client.patch("/api/v1/me/settings", json={"undo_send_seconds": "abc"})).status_code == 400
    async with sessionmaker()() as db:
        assert "undo_send_seconds" not in ((await db.get(User, user.id)).settings or {})


async def test_null_clears_a_setting(client, user):
    """The web's Undo of a first change sends null for a key that was never set: a key without a
    server default (DEFAULT_SETTINGS) is then removed."""
    assert (await client.patch("/api/v1/me/settings", json={"spam_suspect_score": 7, "card_bundles": "never"})).status_code == 200
    r = await client.patch("/api/v1/me/settings", json={"spam_suspect_score": None, "card_bundles": None})
    assert r.status_code == 200, r.text
    async with sessionmaker()() as db:
        stored = (await db.get(User, user.id)).settings or {}
    assert "spam_suspect_score" not in stored and "card_bundles" not in stored
    # A key with a server default takes only its values.
    r = await client.patch("/api/v1/me/settings", json={"density": None})
    assert r.status_code == 400 and r.json()["code"] == "settings.not_a_choice", r.text


def test_the_assistant_uses_the_same_table():
    import importlib

    importlib.import_module("mailr.agent.tools")  # loads every tool module (config_tools alone is circular)
    config_tools = importlib.import_module("mailr.agent.config_tools")

    for k, rule in config_tools.SETTINGS.items():
        assert rule is settingrules.RULES[k], k
    with pytest.raises(ValueError, match="density"):
        config_tools.validate_settings({"density": "huge"}, set())
    # A model's loose forms: a number as text, one category as a string.
    assert config_tools.validate_settings({"undo_send_seconds": "20", "categories": "social"}, set()) == {
        "undo_send_seconds": 20, "categories": ["social"]}
    with pytest.raises(ValueError):
        config_tools.validate_settings({"categories": []}, set())
    with pytest.raises(ValueError):
        config_tools.validate_settings({"inbox_type": "layout:gone"}, set())
    assert config_tools.validate_settings({"inbox_type": "layout:mine"}, {"mine"}) == {"inbox_type": "layout:mine"}


@pytest.mark.parametrize("name", ["", "   ", "\t\n"])
async def test_an_empty_name_is_refused(client, user, name):
    before = (await client.get("/api/v1/me")).json()["user"]["name"]
    r = await client.patch("/api/v1/me", json={"name": name})
    assert r.status_code == 400 and r.json()["code"] == "auth.name_required", r.text
    assert (await client.get("/api/v1/me")).json()["user"]["name"] == before


async def test_a_name_is_saved_trimmed(client):
    r = await client.patch("/api/v1/me", json={"name": "  Ada Lovelace  "})
    assert r.status_code == 200, r.text
    assert (await client.get("/api/v1/me")).json()["user"]["name"] == "Ada Lovelace"
