"""User-typed text inside SQL LIKE patterns."""

from __future__ import annotations


def like_text(value: str) -> str:
    """A user-typed value for inside a LIKE pattern: `%`, `_` and `\\` match only themselves
    (Postgres's default LIKE escape is the backslash)."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
