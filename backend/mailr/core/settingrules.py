"""The values each user setting accepts: one table for PATCH /me/settings and the assistant's
update_settings (agent/config_tools.py).

`RULES` holds every setting a client may write whose value is a choice, a switch, a number in a
range or a short list. The settings with a cleaner of their own (the away message, favourites,
pinned folders, colours, the calendar and date keys and a few more) are named in `ELSEWHERE`, so a
test can check that every key of `CLIENT_SETTINGS` is checked by one or the other.

A refused value raises `SettingError`, a `ValueError` with a code under `errors.settings.` in the
catalogue (i18n/en.json) and its params. The route turns it into a 400 with that code; the
assistant reads its English text.

Before 23 Dec 2026 the route stored most of these keys unchecked: a stored
`undo_send_seconds: "abc"` failed every send of that user.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection
from typing import Any

# The inbox category tabs (intel/categories), in the order the inbox shows them.
CATEGORIES = ("primary", "promotions", "social", "updates", "forums", "purchases")
# The sections of the "Custom sections" inbox (core/layouts.py priority preset).
PRIORITY_SECTIONS = ("important", "important_unread", "unread", "starred", "everything")
# The web styles (frontend/src/themes/types.ts ThemeId; core/onboarding.py THEMES).
UI_THEMES = ("classic", "office", "focus", "desk", "cards")
PANES = ("none", "right", "below")
# A custom inbox layout id (core/layouts.py _ID).
_LAYOUT_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")
MAX_MULTIPLE_INBOXES = 20
MAX_LABEL_IDS = 500


class SettingError(ValueError):
    """A refused setting value: `code` is a key under `errors.settings.`, `params` fill its text."""

    def __init__(self, code: str, **params: Any) -> None:
        self.code = f"settings.{code}"
        self.params = params
        from mailr import i18n

        super().__init__(i18n.t(f"errors.{self.code}", i18n.DEFAULT, **params))


Rule = Callable[[str, Any], Any]


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v  # not NaN


def switch(key: str, v: Any) -> bool:
    if not isinstance(v, bool):
        raise SettingError("not_true_or_false", key=key)
    return v


def choice(*values: str | int) -> Rule:
    def rule(key: str, v: Any) -> Any:
        # True == 1 in Python: a switch is never a number choice.
        if isinstance(v, bool) or not isinstance(v, (str, int)) or v not in values:
            raise SettingError("not_a_choice", key=key, choices=", ".join(map(str, values)))
        return v

    rule.choices = values  # type: ignore[attr-defined]
    return rule


def number(lo: float, hi: float, *, whole: bool = False) -> Rule:
    def rule(key: str, v: Any) -> Any:
        if whole:
            if not _is_int(v) or not lo <= v <= hi:
                raise SettingError("not_a_whole_number", key=key, min=lo, max=hi)
            return v
        if not _is_number(v) or not lo <= v <= hi:
            raise SettingError("not_a_number", key=key, min=lo, max=hi)
        return v

    return rule


def subset(*values: str) -> Rule:
    """A list of some of `values`, in the order given; repeats are dropped."""

    def rule(key: str, v: Any) -> list[str]:
        if not isinstance(v, list) or not all(isinstance(x, str) and x in values for x in v):
            raise SettingError("not_a_subset", key=key, choices=", ".join(values))
        return list(dict.fromkeys(v))

    rule.choices = values  # type: ignore[attr-defined]
    return rule


def label_ids(key: str, v: Any) -> list[int]:
    # Only the user's own non-system labels are ever removed (core/actions.py filters).
    if not isinstance(v, list) or len(v) > MAX_LABEL_IDS or not all(_is_int(x) and x > 0 for x in v):
        raise SettingError("not_label_ids", key=key)
    return sorted(set(v))


def inbox_type(key: str, v: Any) -> str:
    from mailr.core.layouts import PRESET_IDS

    if isinstance(v, str) and (v in PRESET_IDS or (v.startswith("layout:") and _LAYOUT_ID.fullmatch(v[7:]))):
        return v
    raise SettingError("not_an_inbox_type", key=key, choices=", ".join(PRESET_IDS))


def pane_by_theme(key: str, v: Any) -> dict[str, str]:
    """{theme id: pane} for the styles that offer a choice (frontend themes/types.ts readingPane)."""
    if not isinstance(v, dict) or not all(t in UI_THEMES and p in PANES for t, p in v.items()):
        raise SettingError("not_pane_by_theme", key=key, themes=", ".join(UI_THEMES), choices=", ".join(PANES))
    return dict(v)


def multiple_inboxes(key: str, v: Any) -> list[dict[str, str]]:
    """The extra sections of the "Multiple inboxes" layout: [{name, q}] (the web saves a new row with
    both empty)."""
    ok = isinstance(v, list) and len(v) <= MAX_MULTIPLE_INBOXES and all(
        isinstance(x, dict) and set(x) <= {"name", "q"} and isinstance(x.get("name", ""), str)
        and isinstance(x.get("q", ""), str) and len(x.get("name", "")) <= 200 and len(x.get("q", "")) <= 2000
        for x in v)
    if not ok:
        raise SettingError("not_multiple_inboxes", key=key, max=MAX_MULTIPLE_INBOXES)
    return [{"name": x.get("name", ""), "q": x.get("q", "")} for x in v]


def sweep_rules(key: str, v: Any) -> str:
    """Plain text of at most 2000 characters (agent/review.py RULES_MAX)."""
    from mailr.agent.review import RULES_MAX

    if v is None:
        return ""
    if not isinstance(v, str):
        raise SettingError("not_text", key=key)
    v = v.replace("\r\n", "\n").strip()
    if len(v) > RULES_MAX:
        raise SettingError("text_too_long", key=key, max=RULES_MAX)
    return v


_MAIL_LEVELS = ("off", "vip", "important", "primary", "all")  # core/notifyprefs.py MAIL_LEVELS

RULES: dict[str, Rule] = {
    # Look
    "theme": choice("system", "light", "dark"),
    "ui_theme": choice(*UI_THEMES),
    "density": choice("default", "comfortable", "compact"),
    "reading_pane": choice(*PANES),
    "reading_pane_by_theme": pane_by_theme,
    "card_bundles": choice("flat", "always", "never"),
    "side_panel": choice("none", "calendar", "tasks", "agent"),
    # Mail
    "inbox_type": inbox_type,
    "inbox_count": choice("first_tab", "all"),
    "priority_sections": subset(*PRIORITY_SECTIONS),
    "categories": subset(*CATEGORIES),
    "multiple_inboxes": multiple_inboxes,
    "conversation_view": switch,
    "page_size": number(5, 200, whole=True),
    "auto_advance": choice("list", "newer", "older"),
    "images": choice("always", "ask", "never"),
    "sender_pictures": switch,
    "importance_markers": switch,
    "keyboard_shortcuts": switch,
    "default_reply": choice("reply", "reply_all"),
    "undo_send_seconds": choice(5, 10, 20, 30),
    "send_and_archive": switch,
    "signature_placement": choice("below", "above"),
    "archive_removes_current_label": switch,
    "archive_also_removes": label_ids,
    "account_folders": switch,
    "account_folders_hint_dismissed": switch,
    "account_folders_show_unread": switch,
    # Spam (Settings → Mail → Spam & Screener; intel/spam.py)
    "spam_classifier": choice("off", "score", "junk"),
    "spam_junk_score": number(0, 100),
    "spam_upstream_unknown_threshold": number(0, 100),
    "spam_suspect_score": number(0, 100),
    # Notifications (core/notifyprefs.py)
    "mail_notifications": choice(*_MAIL_LEVELS),
    "notify_approvals": switch,
    "notify_assistant": switch,
    "notify_accounts": switch,
    # Calendar
    "calendar_add_new_invites": choice("off", "needs_action"),
    # Ambrose and learning
    "llm_triage": switch,
    "brief_position": choice("top", "side"),
    "reply_suggestions": switch,
    "assistant_images": switch,
    "meeting_prep_digest": switch,
    "sweep_rules": sweep_rules,
    "auto_label": switch,
    "auto_label_precision": number(0.5, 0.99),
    "auto_label_min_examples": number(3, 1000, whole=True),
    "advanced_settings": switch,
}

# Client settings with a cleaner of their own (api/auth_routes.py patch_settings calls each).
ELSEWHERE = frozenset({
    "vacation",                                      # core/vacation.py clean
    "nav_favorites",                                 # api/auth_routes.py clean_nav_favorites
    "account_folder_pins", "account_folders_more_open",  # core/accountpins.py clean
    "handled_elsewhere",                             # core/trusted.py clean_elsewhere
    "ui_accent",                                     # api/auth_routes.py clean_ui_accent
    "label_recency",                                 # intel/classify.py clean_recency
    "tasks", "vip", "images_from",                   # api/auth_routes.py patch_settings
    # api/auth_routes.py clean_calendar_settings
    "calendar_default_duration", "calendar_snap", "calendar_working_hours", "calendar_dim_past",
    "calendar_week_numbers", "calendar_conflicts", "calendar_share_free_busy", "calendar_video_template",
    "morning_hour", "timezone", "week_start", "time_format", "calendar_view", "date_order", "currency", "language",
})


def clean_one(key: str, value: Any) -> Any:
    """The value to store for `key` (a key of RULES); SettingError when it is not allowed."""
    return RULES[key](key, value)


def clean(body: dict[str, Any], defaults: Collection[str] = ()) -> tuple[dict[str, Any], set[str]]:
    """Check the RULES keys of a settings change. Returns the change with those values cleaned and
    without the keys sent as null, and those keys. Null clears a key that has no server default (in
    `defaults` it is refused): the web's Undo of a first change sends null for a key never set."""
    out = dict(body)
    cleared: set[str] = set()
    for k, v in body.items():
        if k not in RULES:
            continue
        if v is None and k not in defaults:
            cleared.add(k)
            del out[k]
        else:
            out[k] = clean_one(k, v)
    return out, cleared
