"""Tests for Round 3 backend query-batching and hot-path optimizations."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import event, select

from mailr.calendar import mirror, planner
from mailr.core.auth import Principal
from mailr.db import engine, sessionmaker
from mailr.integrations.speakr import service as speakr_service
from mailr.models import (
    CalCollection,
    CalObject,
    Connector,
    Conversation,
    RecordingLink,
    ReminderSchedule,
    User,
)
from mailr.tables import core as tables_core
from mailr.tables import views as tables_views
from mailr.tables.models import DataTable, TableColumn, TableRow, TableView
from mailr.tables.types import Col


def _count_sql():
    stmts: list[str] = []

    def _before(_conn, _cursor, stmt, _params, _ctx, _execmany):
        stmts.append(stmt)

    return stmts, _before


@pytest.mark.db_user
async def test_table_cards_batches_preview_row_queries(user):
    async with sessionmaker()() as db:
        u = await db.get(User, user.id)
        assert u is not None
        created: list[DataTable] = []
        # 4 plain tables (no default sort/filter) + 2 sorted tables
        for idx in range(6):
            tb = DataTable(
                pid=tables_core.new_pid(),
                owner_user_id=user.id,
                created_by=user.id,
                name=f"Table {idx}",
                primary_column="c1",
            )
            db.add(tb)
            await db.flush()
            db.add(TableColumn(table_id=tb.id, col_id="c1", name="Name", type="text", config={}, order="a"))
            if idx >= 4:
                db.add(TableView(
                    table_id=tb.id, view_id="v1", name="Sorted", is_default=True, order="a",
                    spec={"sort": [{"col": "c1", "dir": "desc"}], "filters": []},
                ))
            for r in range(6):
                db.add(TableRow(
                    id=tables_core.uuid7(),
                    table_id=tb.id,
                    cells={"c1": f"Row {idx}-{r}"},
                    order=f"a{r}",
                    created_by=user.id,
                ))
            created.append(tb)
        await db.commit()

    stmts, listener = _count_sql()
    async with sessionmaker()() as db:
        u = await db.get(User, user.id)
        assert u is not None
        tbs = list((await db.execute(select(DataTable).where(DataTable.id.in_([t.id for t in created]))
                                     .order_by(DataTable.id))).scalars())
        event.listen(engine().sync_engine, "before_cursor_execute", listener)
        try:
            cards = await tables_core.table_cards(db, u, tbs)
        finally:
            event.remove(engine().sync_engine, "before_cursor_execute", listener)

    row_selects = [s for s in stmts if "FROM table_rows" in s and "row_number()" in s.lower()]
    # At most 2 batched preview queries (1 for plain tables, 1 for sorted/filtered tables), not 6.
    assert len(row_selects) == 2
    assert len(cards) == 6
    # Plain table preserves manual order (first 4 of 6 -> more == 2)
    assert [r[0] for r in cards[0]["preview"]["rows"]] == ["Row 0-0", "Row 0-1", "Row 0-2", "Row 0-3"]
    assert cards[0]["preview"]["more"] == 2
    # Sorted table applies descending sort from its default view
    assert [r[0] for r in cards[4]["preview"]["rows"]] == ["Row 4-5", "Row 4-4", "Row 4-3", "Row 4-2"]
    assert cards[4]["preview"]["more"] == 2


def test_tables_sort_rows_precomputed_specs():
    cols = {
        "name": Col(col_id="name", name="Name", type="text", config={}),
        "status": Col(col_id="status", name="Status", type="select", config={
            "options": [{"id": "s1", "name": "Todo"}, {"id": "s2", "name": "Doing"}, {"id": "s3", "name": "Done"}]
        }),
    }
    rows = [
        SimpleNamespace(id="1", order="c", cells={"name": "Beta", "status": "s3"}),
        SimpleNamespace(id="2", order="a", cells={"name": "Alpha", "status": "s1"}),
        SimpleNamespace(id="3", order="b", cells={"name": None, "status": "s2"}),
        SimpleNamespace(id="4", order="d", cells={"name": "Gamma", "status": None}),
    ]
    # No sort keys -> manual order
    assert [r.id for r in tables_views.sort_rows(rows, [], cols, {})] == ["2", "3", "1", "4"]
    # Select sort ascending (empty last)
    assert [r.id for r in tables_views.sort_rows(rows, [{"col": "status", "dir": "asc"}], cols, {})] == ["2", "3", "1", "4"]
    # Select sort descending (empty still last)
    assert [r.id for r in tables_views.sort_rows(rows, [{"col": "status", "dir": "desc"}], cols, {})] == ["1", "3", "2", "4"]


@pytest.mark.db_user
async def test_speakr_link_details_batches_lookups(user):
    now = datetime.now(UTC)
    async with sessionmaker()() as db:
        u = await db.get(User, user.id)
        assert u is not None
        cal_conn = Connector(user_id=user.id, kind="caldav", name="Cal", mode="mirror",
                             data_class="normal", config={}, state={})
        sp_conn = Connector(user_id=user.id, kind="speakr", name="Speakr", mode="mirror",
                            data_class="normal", config={}, state={})
        db.add_all([cal_conn, sp_conn])
        await db.flush()
        coll = CalCollection(user_id=user.id, connector_id=cal_conn.id, href="/cal/", displayname="Main")
        db.add(coll)
        await db.flush()
        links: list[RecordingLink] = []
        for i in range(4):
            uid = f"ev-batch-{i}"
            db.add(CalObject(
                user_id=user.id, connector_id=cal_conn.id, collection_id=coll.id,
                href=f"/cal/{uid}.ics", kind="event", uid=uid, summary=f"Event {i}",
                start_at=now + timedelta(hours=i), ics="BEGIN:VCALENDAR\r\nEND:VCALENDAR",
            ))
            links.append(RecordingLink(
                user_id=user.id, connector_id=sp_conn.id, recording_id=100 + i,
                kind="event", target=uid, state="confirmed",
            ))
        for i in range(3):
            conv = Conversation(user_id=user.id, subject=f"Thread {i}", norm_subject=f"thread {i}")
            db.add(conv)
            await db.flush()
            links.append(RecordingLink(
                user_id=user.id, connector_id=sp_conn.id, recording_id=200 + i,
                kind="conversation", target=str(conv.id), state="confirmed",
            ))
        links.append(RecordingLink(
            user_id=user.id, connector_id=sp_conn.id, recording_id=299,
            kind="conversation", target="not-a-number", state="confirmed",
        ))
        db.add_all(links)
        await db.commit()
        p = Principal(user=u, token=None)

    stmts, listener = _count_sql()
    async with sessionmaker()() as db:
        u = await db.get(User, user.id)
        assert u is not None
        p = Principal(user=u, token=None)
        loaded = list((await db.execute(select(RecordingLink).where(
            RecordingLink.user_id == user.id).order_by(RecordingLink.recording_id))).scalars())
        event.listen(engine().sync_engine, "before_cursor_execute", listener)
        try:
            out = await speakr_service.link_details(db, p, loaded)
        finally:
            event.remove(engine().sync_engine, "before_cursor_execute", listener)

    cal_q = [s for s in stmts if "FROM cal_objects" in s]
    conv_q = [s for s in stmts if "FROM conversations" in s]
    assert len(cal_q) == 1
    assert len(conv_q) == 1
    assert [d["title"] for d in out[:4]] == ["Event 0", "Event 1", "Event 2", "Event 3"]
    assert [d["title"] for d in out[4:7]] == ["Thread 0", "Thread 1", "Thread 2"]
    assert out[7]["title"] is None


@pytest.mark.db_user
async def test_plan_object_batches_reminder_inserts(user):
    start = (datetime.now(UTC) + timedelta(hours=3)).replace(minute=0, second=0, microsecond=0)
    end = start + timedelta(hours=1)
    fmt = lambda dt: dt.strftime("%Y%m%dT%H%M%SZ")
    ics = (
        "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//test//EN\r\n"
        "BEGIN:VEVENT\r\nUID:multi-alarm-1\r\nSUMMARY:Board Sync\r\n"
        f"DTSTART:{fmt(start)}\r\nDTEND:{fmt(end)}\r\n"
        "BEGIN:VALARM\r\nACTION:DISPLAY\r\nTRIGGER:-PT10M\r\nEND:VALARM\r\n"
        "BEGIN:VALARM\r\nACTION:DISPLAY\r\nTRIGGER:-PT30M\r\nEND:VALARM\r\n"
        "BEGIN:VALARM\r\nACTION:DISPLAY\r\nTRIGGER:-PT60M\r\nEND:VALARM\r\n"
        "END:VEVENT\r\nEND:VCALENDAR\r\n"
    )
    async with sessionmaker()() as db:
        conn = Connector(user_id=user.id, kind="caldav", name="Cal", mode="mirror",
                         data_class="normal", config={}, state={})
        db.add(conn)
        await db.flush()
        coll = CalCollection(user_id=user.id, connector_id=conn.id, href="/cal/", displayname="Main", notify=True)
        db.add(coll)
        await db.flush()
        obj = await mirror.upsert_object(db, coll, "/cal/multi-alarm-1.ics", '"e1"', ics, user_tz=UTC, me=set())
        assert obj is not None
        obj_id = obj.id
        # Clear reminders so plan_object inserts all 3 fresh.
        await db.execute(ReminderSchedule.__table__.delete().where(ReminderSchedule.object_id == obj_id))
        await db.commit()

    stmts, listener = _count_sql()
    async with sessionmaker()() as db:
        obj = await db.get(CalObject, obj_id)
        assert obj is not None
        event.listen(engine().sync_engine, "before_cursor_execute", listener)
        try:
            planned = await planner.plan_object(db, obj)
        finally:
            event.remove(engine().sync_engine, "before_cursor_execute", listener)
        await db.commit()
        saved = list((await db.execute(select(ReminderSchedule).where(
            ReminderSchedule.object_id == obj_id))).scalars())

    inserts = [s for s in stmts if "INSERT INTO reminder_schedule" in s]
    assert len(planned) == 3
    assert len(saved) == 3
    # All 3 reminders inserted in a single multi-row ON CONFLICT statement.
    assert len(inserts) == 1
