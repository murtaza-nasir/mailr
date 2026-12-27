"""Coverage tests for tables/csvio.py and core/idempotency.py edge cases."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import text

from mailr.db import sessionmaker
from mailr.tables import csvio
from mailr.tables.types import Ctx

pytestmark = pytest.mark.db_user


def test_csvio_formula_injection_and_plain_numbers():
    # OWASP formula triggers are prefixed with an apostrophe
    for bad in ("=SUM(A1:A2)", "+cmd|' /C calc'!A0", "-2+3+cmd", "@SUM(1,2)", "\t=1+1", "\r=1+1"):
        assert csvio.safe_cell(bad) == "'" + bad
    # Signed plain numbers stay unescaped
    for num in ("-12.5", "+42", "-1,234.56", "1e-5", "-0.5"):
        assert csvio.safe_cell(num) == num
    # Non-strings and ordinary text stay untouched
    assert csvio.safe_cell(42) == 42
    assert csvio.safe_cell("Hello world") == "Hello world"


def test_csvio_decode_sniff_parse_and_preview():
    # UTF-8 BOM + semicolon delimiter + duplicate column names + Latin-1 fallback
    bom_csv = "\ufeffName;Name;Price\nCoffee;Roast;$4.50\nTea;Green;$3.00\n".encode()
    txt, enc = csvio.decode(bom_csv)
    assert enc == "utf-8-sig"
    assert csvio.sniff(txt) == ";"
    prev = csvio.preview(bom_csv, delimiter=None, header=None, ctx=Ctx())
    assert prev["header"] is True
    assert [c["name"] for c in prev["columns"]] == ["Name", "Name 2", "Price"]
    assert prev["total"] == 2

    # Latin-1 fallback when UTF-8 fails
    latin_txt, latin_enc = csvio.decode("caf\xe9,1\n".encode("latin-1"))
    assert latin_enc == "latin-1" and "café" in latin_txt

    # Size limit enforced
    with pytest.raises(HTTPException) as exc:
        csvio.decode(b"a" * (5 * 1024 * 1024 + 1))
    assert exc.value.status_code == 413


def test_csvio_export_escapes_headers_and_cells():
    cols = [
        SimpleNamespace(col_id="c1", name="=Header", type="text", config={}),
        SimpleNamespace(col_id="c2", name="Amount", type="currency", config={"currency": "USD"}),
    ]
    rows = [
        SimpleNamespace(cells={"c1": "=1+1", "c2": -12.5}, raw={}),
        SimpleNamespace(cells={"c1": "ok", "c2": None}, raw={"c2": "@BAD"}),
    ]
    out = csvio.export(cols, rows, {}, bom=True)
    assert out.startswith("\ufeff")
    lines = out.lstrip("\ufeff").splitlines()
    assert lines[0] == "'=Header,Amount (USD)"
    assert lines[1] == "'=1+1,-12.5"
    assert lines[2] == "ok,'@BAD"


async def test_idempotency_replay_expiry_and_secret_path_bypass(client, user):
    key = f"idem-{uuid.uuid4().hex}"
    # First POST creates a note and stores the encrypted response
    r1 = await client.post("/api/v1/notes", json={"title": "Idem test", "body": "once"},
                           headers={"Idempotency-Key": key})
    assert r1.status_code == 200, r1.text
    assert r1.headers.get("Idempotent-Replayed") is None

    # Replay with the same Idempotency-Key returns the same response without creating a duplicate
    r2 = await client.post("/api/v1/notes", json={"title": "Idem test", "body": "once"},
                           headers={"Idempotency-Key": key})
    assert r2.status_code == 200, r2.text
    assert r2.headers.get("Idempotent-Replayed") == "true"
    assert r2.json() == r1.json()

    # Expired key (>24h old) is refused with 409 instead of replaying stale state
    async with sessionmaker()() as db:
        await db.execute(text(
            "UPDATE idempotency_keys SET created_at = now() - interval '25 hours' WHERE user_id = :u"),
            {"u": user.id})
        await db.commit()
    r3 = await client.post("/api/v1/notes", json={"title": "Idem test", "body": "once"},
                           headers={"Idempotency-Key": key})
    assert r3.status_code == 409

    # Secret-bearing endpoints (/api/v1/tokens) are never cached in idempotency_keys
    sec_key = f"sec-{uuid.uuid4().hex}"
    t1 = await client.post("/api/v1/tokens", json={"name": "k1", "scopes": ["read"]},
                           headers={"Idempotency-Key": sec_key})
    assert t1.status_code == 200, t1.text
    t2 = await client.post("/api/v1/tokens", json={"name": "k2", "scopes": ["read"]},
                           headers={"Idempotency-Key": sec_key})
    assert t2.status_code == 200, t2.text
    assert t2.headers.get("Idempotent-Replayed") is None
    assert t2.json()["token"] != t1.json()["token"]
