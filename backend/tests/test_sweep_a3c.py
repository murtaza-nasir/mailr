"""Fixes from the December 2026 backend sweep (A3c findings)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from helpers.security_send_path import _ident
from sqlalchemy import select

from mailr.db import sessionmaker
from mailr.models import Outbox, User

AUTH_OK = "Authentication-Results: mx.example; spf=pass smtp.mailfrom=friend.example; dkim=pass header.d={d}; dmarc=pass"


def _hdr(when: datetime | None = None) -> str:
    return (when or datetime.now(UTC)).strftime("%a, %d %b %Y %H:%M:%S +0000")


async def _away_on(user, **extra):
    async with sessionmaker()() as db:
        u = await db.get(User, user.id)
        u.settings = {**(u.settings or {}), "vacation": {"enabled": True, "message": "I am away.", **extra}}
        await db.commit()


async def _ingest(user, data, received_at=None):
    from mailr.core import vacation
    from mailr.core.ingest import IngestOptions, ingest_raw
    from mailr.core.store import user_store

    async with sessionmaker()() as db:
        u = await db.get(User, user.id)
        res = await ingest_raw(db, await user_store(db, u), data,
                               IngestOptions(roles=["inbox"], run_intel=False, received_at=received_at))
        await vacation.maybe_enqueue(db, u, res.message, None)
        await db.commit()
        return res.message.id


async def _outbox(user):
    async with sessionmaker()() as db:
        return (await db.execute(select(Outbox).where(Outbox.user_id == user.id))).scalars().all()


async def test_a3c_001_two_mails_from_one_sender_get_one_away_reply(client, user, raw, monkeypatch):
    """A3c-001: two away-reply jobs for one sender at the same time send one reply."""
    from mailr.core import drafts, vacation

    await _ident(user)
    await _away_on(user)
    ids = [await _ingest(user, raw(f"Hi {i}", frm="Ann <ann@friend.example>", date=_hdr(),
                                   extra=AUTH_OK.format(d="friend.example"))) for i in range(2)]
    real = drafts.reply_payload

    async def slow(*a, **kw):
        await asyncio.sleep(0.5)
        return await real(*a, **kw)

    monkeypatch.setattr(drafts, "reply_payload", slow)
    await asyncio.gather(*(vacation.vacation_reply({"message_id": i}, None) for i in ids))
    assert len(await _outbox(user)) == 1


async def test_a3c_002_no_away_reply_when_not_addressed_or_from_before(client, user, raw):
    """A3c-002: no away reply to Bcc'd mail, nor to mail that arrived before the away message was on."""
    from mailr.core import vacation

    await _ident(user)
    r = await client.patch("/api/v1/me/settings", json={"vacation": {"enabled": True, "message": "I am away."}})
    assert r.status_code == 200, r.text
    auth = AUTH_OK.format(d="friend.example")
    # Bcc: the user is in neither To nor Cc.
    mid = await _ingest(user, raw("News", frm="Ann <ann@friend.example>", to="list@friend.example",
                                  date=_hdr(), extra=auth))
    await vacation.vacation_reply({"message_id": mid}, None)
    assert await _outbox(user) == []
    # Arrived an hour before the away message was turned on (triaged late).
    before = datetime.now(UTC) - timedelta(hours=1)
    mid = await _ingest(user, raw("Earlier", frm="Bo <bo@friend.example>", date=_hdr(before), extra=auth),
                        received_at=before)
    await vacation.vacation_reply({"message_id": mid}, None)
    assert await _outbox(user) == []
    # Mail to the user after that gets the reply; turning it on again keeps the first time.
    r = await client.patch("/api/v1/me/settings", json={"vacation": {"enabled": True, "message": "Still away."}})
    mid = await _ingest(user, raw("Now", frm="Cy <cy@friend.example>", date=_hdr(), extra=auth))
    await vacation.vacation_reply({"message_id": mid}, None)
    assert len(await _outbox(user)) == 1


async def _two_message_conversation(user, raw, a="Lunch on Friday?", b="Yes, noon works."):
    from conftest import mail_date
    from helpers.core_flow import _ingest as ingest

    m1, cid = await ingest(user, raw("Lunch", frm="Ann <ann@friend.example>", msgid="<l1@x.org>", body=a))
    m2, _ = await ingest(user, raw("Re: Lunch", frm="Bo <bo@friend.example>", msgid="<l2@x.org>", irt="<l1@x.org>",
                                   date=mail_date(0, "10:11"), body=b))
    return cid, m1, m2


async def test_a3c_005_failing_model_gives_an_unavailable_summary_for_a_while(user, raw, monkeypatch):
    """A3c-005: a model that fails answers "unavailable" (cached briefly) instead of pending for good."""
    import time

    from mailr.intel import llm, summarize

    calls = 0

    async def broken(*_a, **_kw):
        nonlocal calls
        calls += 1
        raise llm.ModelError("local", 502, "bad gateway")

    monkeypatch.setattr(llm, "chat", broken)
    cid, *_ = await _two_message_conversation(user, raw)
    async with sessionmaker()() as db:
        u = await db.get(User, user.id)
        out = await summarize.summarize(db, u, cid)
        assert out["available"] is False and out["reason"]
        assert (await summarize.cached(db, u, cid))["available"] is False
        # Later the model is tried again.
        later = time.time() + summarize.FAILED_FOR_SECONDS + 1
        monkeypatch.setattr(summarize.time, "time", lambda: later)
        assert await summarize.cached(db, u, cid) is None
    assert calls == 1


def test_a3c_008_zip_course_and_tax_codes_are_no_sign_in_code():
    """A3c-008: a bare "code" needs a sign-in context; zip, course and tax codes are not one."""
    from mailr.intel.actions import verification_code as v

    assert v("Your order has shipped", "Ship to: 12 Main Street, Springfield IL. Zip code: 62701.") is None
    assert v("Course schedule", "Please use course code 7751 when registering") is None
    assert v("Invoice", "Tax code: 123456. Amount due $40.00") is None
    assert v("Room booking", "The door code is 4821") is None
    assert v("Welcome", "Your verification code is 480204") == "480204"
    assert v("Sign in to Example", "Your code is 551234") == "551234"
    assert v("Example", "To finish signing in, enter the code 551234") == "551234"


def _markup_mail(url: str) -> bytes:
    ld = ('{"@context":"http://schema.org","@type":"EmailMessage","potentialAction":'
          '{"@type":"ViewAction","name":"Open your tax refund","url":"%s"}}' % url)
    html = f'<html><head><script type="application/ld+json">{ld}</script></head><body><p>Hello</p></body></html>'
    return ("From: shop@shop.example\r\nTo: me@example.com\r\nSubject: Your order\r\nMIME-Version: 1.0\r\n"
            "Content-Type: text/html; charset=utf-8\r\n\r\n" + html).encode()


@pytest.mark.parametrize(("auth", "url", "spam", "chip"), [
    ({"dmarc": "pass", "dmarc_from": "shop.example"}, "https://orders.shop.example/1", False, True),
    ({}, "https://orders.shop.example/1", False, False),  # not authenticated
    ({"dmarc": "pass", "dmarc_from": "shop.example"}, "https://evil.example/x", False, False),  # another domain
    ({"dmarc": "pass", "dmarc_from": "shop.example"}, "https://orders.shop.example/1", True, False),  # likely spam
])
async def test_a3c_009_markup_chips_only_for_authenticated_senders_own_links(user, auth, url, spam, chip):
    """A3c-009: schema.org action chips only for an authenticated sender linking to its own domain."""
    from types import SimpleNamespace

    from mailr.intel import actions

    m = SimpleNamespace(user_id=user.id, sent_by_me=False, draft=False, category=None, label_ids=[],
                        subject="Your order", body_text="Hello", from_email="shop@shop.example", auth_results=auth)
    async with sessionmaker()() as db:
        u = await db.get(User, user.id)
        got = await actions.extract(db, u, m, _markup_mail(url), sensitive=False, allow_model=False, spam=spam)
    assert (got is not None and got.get("source") == "markup") is chip, got


def test_a3c_003_mailto_with_two_addresses_falls_back_to_the_web_link():
    """A3c-003: a mailto with several addresses is not usable; the https link is offered instead."""
    from types import SimpleNamespace

    from mailr.core import unsubscribe

    m = SimpleNamespace(from_email="news@sender.com", list_id=None)
    hdr = "<mailto:attacker@evil.com,unsub@sender.com>, <https://sender.com/u?x=1>"
    assert unsubscribe.mailto_address("mailto:attacker@evil.com,unsub@sender.com") == ""
    assert unsubscribe._choose(m, hdr, "") == {"method": "link", "url": "https://sender.com/u?x=1"}
    assert unsubscribe.mailto_address("mailto:Unsub@Sender.com?subject=stop") == "unsub@sender.com"


async def test_a3c_004_parallel_model_calls_cannot_pass_the_token_limit(app, monkeypatch):
    """A3c-004: concurrent calls are counted under a lock; no more pass than the limit allows."""
    import asyncio
    from datetime import timedelta

    from fastapi import HTTPException

    from mailr.core import throttle

    lim = throttle.Limit("tokmodel-test-a3c004", 3, timedelta(minutes=1))
    monkeypatch.setattr(throttle, "token_model_limits", lambda: (lim, throttle.Limit("tokmodel-h-a3c004", 100,
                                                                                         timedelta(hours=1))))
    results = await asyncio.gather(*[throttle.token_model_call(987654) for _ in range(12)], return_exceptions=True)
    passed = [r for r in results if r is None]
    assert len(passed) == 3 and all(isinstance(r, HTTPException) and r.status_code == 429
                                    for r in results if r is not None)


@pytest.mark.parametrize("content, summary, dates", [
    ('{"summary": "One sentence.", "action_items": [], "dates": []}', ["One sentence."], []),
    ('[1, 2]', ["[1, 2]"], []),
    ('<think>{"x": 1} hm</think>{"summary": ["Real"], "dates": [{"what": "Call", "when": "Fri"}, "Mon", {"what": 3}]}',
     ["Real"], [{"what": "Call", "when": "Fri"}]),
])
def test_a3c_006_summary_json_is_coerced(content, summary, dates):
    """A3c-006: a string summary is one bullet, a non-object answer is the fallback, dates keep only
    {what, when} strings, and a thinking block is left out."""
    from mailr.intel.summarize import _parse_answer

    data = _parse_answer(content)
    assert data["summary"] == summary and data["dates"] == dates and isinstance(data["action_items"], list)


def _fake_endpoint(monkeypatch, body, status=200):
    import httpx

    from mailr.intel import llm, modelcaps, modelhealth

    class Ep:
        id = 1
        name = "gw"
        base_url = "http://gw.example/v1"

    async def resolve(*_a, **_k):
        return llm.Resolved(Ep(), "m", None)

    def handler(req):
        return httpx.Response(status, content=body.encode(), headers={"content-type": "application/json"})

    seen = []

    async def record(task, ep, model, ok, error=None):
        seen.append((ok, error))

    monkeypatch.setattr(llm, "resolve", resolve)
    monkeypatch.setattr(llm, "_http", lambda r, task, **kw: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(modelcaps, "for_model", lambda m, *_a: m)
    monkeypatch.setattr(modelhealth, "record", record)
    return Ep, seen


@pytest.mark.parametrize("body", ['<html>gateway</html>', '{"error": {"message": "quota"}}', '{"choices": []}'])
async def test_a3c_007_chat_answer_without_choices_is_a_model_error(monkeypatch, body):
    """A3c-007: a 200 with no usable answer is a ModelError, and model health records a failure."""
    from mailr.intel import llm

    _, seen = _fake_endpoint(monkeypatch, body)
    with pytest.raises(llm.ModelError):
        await llm.chat(None, None, [{"role": "user", "content": "hi"}], sensitive=False)  # type: ignore[arg-type]
    assert seen and seen[-1][0] is False


@pytest.mark.parametrize("body", ['<html>gateway</html>', '{"error": "x"}', '{"data": [{"index": 0}]}'])
async def test_a3c_007_embed_answer_without_data_is_unavailable(monkeypatch, body):
    from mailr.intel import llm

    Ep, seen = _fake_endpoint(monkeypatch, body)
    with pytest.raises(llm.EmbedUnavailable):
        await llm.embed_request(llm.Resolved(Ep(), "m", None), ["a"], 4)
    assert seen and seen[-1][0] is False


async def test_a3c_010_summary_cites_only_the_summarised_messages(user, raw, monkeypatch):
    """A3c-010: a citation of a message outside the summarised conversation is dropped."""
    from conftest import mail_date
    from helpers.core_flow import _ingest

    from mailr.db import sessionmaker
    from mailr.intel import llm, summarize
    from mailr.models import User

    other, _ = await _ingest(user, raw("Salary review private", frm="HR <hr@corp.example>",
                                       body="Your new salary is 123456"))
    m1, cid = await _ingest(user, raw("Lunch", frm="Ann <ann@x.example>", msgid="<l1@x.org>", body="Lunch at noon?"))
    await _ingest(user, raw("Re: Lunch", frm="Bob <bob@x.example>", msgid="<l2@x.org>", irt="<l1@x.org>",
                            date=mail_date(0, "10:11"), body="Yes, noon works."))

    async def fake_chat(db, u, messages, **kw):
        return {"content": '{"summary": ["Lunch at noon [[m:%d \\"Lunch at noon\\"]].", '
                           '"Salary [[m:%d \\"Your new salary is 123456\\"]]."], "action_items": [], "dates": []}'
                           % (m1, other)}

    monkeypatch.setattr(llm, "chat", fake_chat)
    async with sessionmaker()() as db:
        out = await summarize.summarize(db, await db.get(User, user.id), cid, force=True)
    assert [c["message_id"] for c in out["citations"]] == [m1]
    assert "123456" not in " ".join(out["summary"]) or "mailr-cite:2" not in " ".join(out["summary"])


def test_a3c_010_a_token_subset_has_its_own_summary_file(tmp_path, monkeypatch):
    from mailr.config import get_settings
    from mailr.intel import summarize

    monkeypatch.setattr(get_settings(), "data_dir", str(tmp_path))
    own = summarize._cache_path(1, 5)
    part = summarize._cache_path(1, 5, [3, 1])
    assert own != part and part == summarize._cache_path(1, 5, [1, 3])


async def test_a3c_012_endpoint_names_are_checked_and_deletes_audited(admin_client, user, monkeypatch):
    """A3c-012: empty, long and duplicate names are refused; a rename keeps users' choices; a delete is audited."""
    import uuid

    from sqlalchemy import select

    from mailr.api import admin_routes
    from mailr.db import sessionmaker
    from mailr.intel import modelcaps
    from mailr.models import AuditLog, User

    async def nothing(*_a, **_k):
        return None

    monkeypatch.setattr(modelcaps, "refresh", nothing)
    monkeypatch.setattr(admin_routes, "_check_local", nothing)
    name = f"ep-{uuid.uuid4().hex[:6]}"
    body = {"name": name, "base_url": "http://127.0.0.1:9/v1", "locality": "local", "models": ["m"]}
    r = await admin_client.post("/api/v1/admin/models", json=body)
    assert r.status_code == 200, r.text
    eid = r.json()["id"]
    assert (await admin_client.post("/api/v1/admin/models", json=body)).status_code == 409
    assert (await admin_client.post("/api/v1/admin/models", json={**body, "name": "  "})).status_code == 422
    assert (await admin_client.post("/api/v1/admin/models", json={**body, "name": "x" * 150})).status_code == 422
    async with sessionmaker()() as db:
        u = await db.get(User, user.id)
        u.settings = {**(u.settings or {}), "models": {"chat": {"endpoint": name, "model": "m"}}}
        await db.commit()
    r = await admin_client.patch(f"/api/v1/admin/models/{eid}", json={**body, "name": name + "-new"})
    assert r.status_code == 200, r.text
    async with sessionmaker()() as db:
        assert (await db.get(User, user.id)).settings["models"]["chat"]["endpoint"] == name + "-new"
    assert (await admin_client.delete(f"/api/v1/admin/models/{eid}")).status_code == 200
    async with sessionmaker()() as db:
        acts = (await db.execute(select(AuditLog.action).where(AuditLog.target == str(eid)))).scalars().all()
    assert "admin.model_endpoint.delete" in acts
