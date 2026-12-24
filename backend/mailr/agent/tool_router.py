"""Which tool families a chat turn is offered.

Every tool definition goes with every model round, so a question about mail does not need the
definitions of tables, recordings or standing orders. Mail, drafts, memory, people, labels, the
web and the brief are always offered. The other families are offered when the question, the
earlier questions of the chat, the screen or the chat's earlier tool calls touch them.

The rule is to include when in doubt: a turn in another language than English, a turn that
follows a skill, an errand, a command or a continuation gets every family. A call to a tool of a
family that was left out still runs (agent/loop.py), and the family is offered from then on.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

# Module of the tool's function -> family. A module not listed is always offered.
FAMILY_OF_MODULE = {
    "mailr.agent.calendar_tools": "calendar",
    "mailr.agent.prep_tools": "calendar",
    "mailr.agent.task_tools": "tasks",
    "mailr.agent.note_tools": "notes",
    "mailr.agent.table_tools": "tables",
    "mailr.agent.speakr_tools": "recordings",
    "mailr.agent.config_tools": "config",
    "mailr.agent.cleanup_tools": "cleanup",
    "mailr.agent.screener_tools": "screener",
}
# Tools whose module holds several families.
FAMILY_OF_TOOL = {
    "manage_calendars": "calendar",
    "manage_lists": "tasks",
    "list_reminders": "tasks",
    "manage_order": "orders",
}

_DAYS = r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun"
_MONTHS = r"january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr" \
          r"|jun|jul|aug|sep|sept|oct|nov|dec"
# Word stems per family (English). Broad on purpose: a word that might mean the family offers it.
KEYWORDS: dict[str, str] = {
    "calendar": rf"calendar|event|meet|schedul|appointment|invit|rsvp|agenda|busy|free\b|availab|today|tonight"
                rf"|tomorrow|yesterday|week|month|day|morning|afternoon|evening|noon|midnight|o'?clock|\d\s*(am|pm)\b"
                rf"|\d:\d\d|call|conference|zoom|teams|lunch|dinner|breakfast|coffee|book|reschedul|cancel|prep"
                rf"|when|time|date|slot|holiday|vacation|trip|travel|flight|birthday|deadline|(?:{_DAYS}|{_MONTHS})\b",
    "tasks": r"task|to-?do|remind|due|deadline|follow.?up|list|errand|chore|done|complete|finish|tick|check.?off"
             r"|overdue|priorit|backlog",
    "notes": r"note|list|checklist|shopping|grocer|jot|write.?down|memo|idea|recipe|item|pantry",
    "tables": r"table|spreadsheet|sheet|row|column|csv|excel|track|log\b|inventory|database|record",
    "recordings": r"record|transcri|speakr|audio|voice|minutes|action.?items|call|meeting|podcast|interview"
                  r"|lecture|dictat",
    "config": r"setting|filter|rule|label|layout|signature|profile|prefer|configur|theme|language|notif|tab\b"
              r"|categor|sort|automatic|always|never|whenever|every\b|auto|import|move\b|folder|picture|name",
    "orders": r"order|standing|routine|errand|every\b|daily|weekly|monthly|each\b|whenever|automatic|digest"
              r"|schedul|brief|summar|newsletter|morning|recurring|repeat",
    "cleanup": r"unsubscrib|subscri|newsletter|clean|clutter|bulk|promotion|mailing.?list|spam|junk|too many"
               r"|delete|trash|archive|old\b|inbox",
    "screener": r"screen|sender|block|allow|approve|unknown|stranger|new.?people|first.?time",
}
# Each stem starts a word ("recall" is no "call", "invoice" no "voice").
_RX = {f: re.compile(rf"\b(?:{rx})", re.I) for f, rx in KEYWORDS.items()}

# The screen's parts (agent/screen.py sanitize) and the families they bring.
SCREEN = {"calendar": "calendar", "tasks": "tasks", "notes": "notes", "table": "tables",
          "focused_recording": "recordings"}
# Views (the web app's `view`) that bring a family, by prefix.
VIEWS = {"calendar": "calendar", "tasks": "tasks", "notes": "notes", "tables": "tables", "table": "tables",
         "recordings": "recordings", "speakr": "recordings", "settings": "config", "orders": "orders",
         "routines": "orders", "screener": "screener", "cleanup": "cleanup", "subscriptions": "cleanup"}

ALL = frozenset(FAMILY_OF_MODULE.values()) | frozenset(FAMILY_OF_TOOL.values())


def family(tool: Any) -> str | None:
    """The family of a tool (agent/tools.py Tool), or None for a tool that is always offered."""
    return FAMILY_OF_TOOL.get(tool.name) or FAMILY_OF_MODULE.get(getattr(tool.fn, "__module__", ""))


_ENGLISH = frozenset("""a an the and or but if of to in on at for from with by about is are was were be been
do does did have has had i me my mine you your we our us it its this that these those what who whom which when
where why how can could would should will shall may might must please not no yes all any some every each
there here them they he she his her just also so then than up out""".split())


def _english(text: str) -> bool:
    """Whether the text reads as English: no letters outside ASCII, and a text of three words or
    more has a common English word. Another language gets every family, since the keywords are
    English."""
    if any(ch.isalpha() and ord(ch) > 127 for ch in text):
        return False
    words = re.findall(r"[a-z']+", text.lower())
    return len(words) < 3 or any(w in _ENGLISH for w in words)


def families_for(texts: Iterable[str], ui: dict[str, Any] | None, used_tools: Iterable[str], *,
                 everything: bool = False, language: str | None = None) -> frozenset[str]:
    """The families to offer. `texts` are the question and the chat's earlier questions;
    `used_tools` the tools the chat called before; `everything` asks for all."""
    from mailr.agent.tools import TOOLS

    texts = [t for t in texts if t]
    if everything or (language and not language.lower().startswith("en")) or not all(map(_english, texts)):
        return ALL
    out: set[str] = set()
    joined = "\n".join(texts)
    for f, rx in _RX.items():
        if rx.search(joined):
            out.add(f)
    ui = ui or {}
    for key, f in SCREEN.items():
        if ui.get(key):
            out.add(f)
    view = str(ui.get("view") or "").lower()
    for prefix, f in VIEWS.items():
        if view.startswith(prefix):
            out.add(f)
    for name in used_tools:
        if (t := TOOLS.get(name)) is not None and (f := family(t)) is not None:
            out.add(f)
    return frozenset(out)


def left_out(families: frozenset[str]) -> set[str]:
    """The tool names of the families not offered."""
    from mailr.agent.tools import TOOLS

    return {t.name for t in TOOLS.values() if (f := family(t)) is not None and f not in families}
