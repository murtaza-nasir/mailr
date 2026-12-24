"""The outcome of an incoming invitation, reply or cancel is kept with its text key, so the
invitation card shows it in the reader's language; older outcomes stay English."""

from mailr.calendar import inbound


def test_outcome_detail_follows_the_readers_language():
    out = inbound._result(True, inbound._t("reply_accepted", name="Dana"), "REPLY", "u1")
    assert out["detail"] == "Dana accepted — calendar updated"
    de = inbound.localized(out, "de")
    assert de["detail"] == "Dana hat zugesagt — Kalender aktualisiert" and "detail_msg" not in de
    assert inbound.localized(out, "en")["detail"] == out["detail"]
    old = {"applied": False, "detail": "Not in your calendar", "method": "REPLY"}
    assert inbound.localized(old, "fr") == old


def test_a_rule_problem_inside_an_outcome_is_translated():
    why = inbound.i18n.text("calendar_inbound.rule_too_often")
    out = inbound._result(False, inbound._t("not_added_why", why=inbound.i18n.msg_of(why)), "REQUEST")
    assert out["detail"] == "Not added: the repeat rule repeats too often to show"
    assert inbound.localized(out, "fr")["detail"].startswith("Non ajouté : la règle de répétition")
