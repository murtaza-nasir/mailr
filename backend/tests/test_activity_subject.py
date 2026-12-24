"""Settings → Activity names a conversation as the list does: its own subject, not the latest
message's "Re: …"."""
from types import SimpleNamespace

from mailr.core import activity


def test_mail_entry_uses_the_conversation_subject():
    msgs = [SimpleNamespace(conversation_id=7, subject="Re: Long thread: spring offsite budget")]
    e = activity.mail("archive", msgs, [7], "conversation", None, subject="Long thread: spring offsite budget")
    assert "Re:" not in e["text"] and "Long thread: spring offsite budget" in e["text"]
    assert e["target"]["title"] == "Long thread: spring offsite budget"


def test_mail_entry_falls_back_to_the_message_subject():
    msgs = [SimpleNamespace(conversation_id=7, subject="Lunch on Friday")]
    e = activity.mail("archive", msgs, [7], "conversation", None)
    assert "Lunch on Friday" in e["text"]
