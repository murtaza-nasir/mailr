"""One-off backfills after an upgrade: each runs once, on its own, in the worker.

A release that stores something new for mail already in the database (a column filled from the
stored message, a repaired value) registers its backfill in ONCE. The scheduler (core/tasks.py)
queues a `maintenance.backfill` job for every name not yet listed in the instance setting
`backfills_done`; the job runs it for every enabled user and then records it. A fresh install has
nothing to fill, so each finds no work. Every backfill is safe to run again, and each can be run
by hand with `mailr maintenance <name>` (for one user, a dry run, other limits).

The backfills that existed before this module (0.40.68) were steps of the upgrade notes; the
migration that made `backfills_done` records them as done.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from sqlalchemy import select, text

from mailr.core.jobs import enqueue, handler
from mailr.db import session_scope

log = logging.getLogger("mailr.backfills")

KEY = "backfills_done"


async def _langid(uid: int) -> None:
    from mailr.core import reparse

    await reparse.langid_backfill(uid)


async def _share_origin(uid: int) -> None:
    from mailr.core import reparse

    await reparse.share_origin_backfill(uid)


async def _address_clean(uid: int) -> None:
    from mailr.core import address_backfill

    async with session_scope() as db:
        await address_backfill.clean_user(db, uid)


async def _auth_results(uid: int) -> None:
    from mailr.core import reparse

    await reparse.auth_results_backfill(uid)


async def _unplaced_images(uid: int) -> None:
    from mailr.core import reparse

    await reparse.unplaced_images_backfill(uid)


async def _delivered_to(uid: int) -> None:
    from mailr.core import reparse

    await reparse.delivered_to_backfill(uid)


async def _embed_model(uid: int) -> None:
    from mailr.intel import embed

    try:
        await embed.backfill_message_models(uid)
    except LookupError:
        pass  # no embedding model: nothing to record


async def _reattribute_orders(uid: int) -> None:
    from mailr.assistant import reattribute

    await reattribute.reattribute(uid, dry_run=False)


# name (as in `mailr maintenance`) -> the backfill for one user, in release order.
ONCE: dict[str, Callable[[int], Awaitable[None]]] = {
    "langid-backfill": _langid,
    "share-origin-backfill": _share_origin,
    "address-clean-backfill": _address_clean,
    "auth-results-backfill": _auth_results,
    "unplaced-images-backfill": _unplaced_images,
    "delivered-to-backfill": _delivered_to,
    "embed-model-backfill": _embed_model,
    "reattribute-orders": _reattribute_orders,
}


async def done(db) -> dict[str, str]:
    from mailr.models import InstanceSetting

    row = await db.get(InstanceSetting, KEY)
    return dict(row.value or {}) if row is not None and isinstance(row.value, dict) else {}


async def queue_due() -> list[str]:
    """Queue the backfills not run yet on this instance. Returns their names."""
    async with session_scope() as db:
        finished = await done(db)
        due = [n for n in ONCE if n not in finished]
        for n in due:
            await enqueue(db, "maintenance.backfill", {"name": n}, dedupe_key=f"maintenance.backfill:{n}",
                          max_attempts=3)
    return due


@handler("maintenance.backfill")
async def run_backfill(payload: dict, ctx) -> None:
    from mailr.models import User

    name = str(payload.get("name") or "")
    fn = ONCE.get(name)
    if fn is None:
        return
    async with session_scope() as db:
        if name in await done(db):
            return
        users = list((await db.execute(select(User.id).where(User.disabled.is_(False)).order_by(User.id))).scalars())
    failed = 0
    for uid in users:
        try:
            await fn(uid)
        except Exception:
            failed += 1
            log.exception("backfill %s failed for user %s", name, uid)
    async with session_scope() as db:
        await db.execute(text(
            "INSERT INTO instance_settings (key, value) VALUES (:k, jsonb_build_object(CAST(:n AS text), CAST(:at AS text))) "
            "ON CONFLICT (key) DO UPDATE SET value = coalesce(instance_settings.value, '{}'::jsonb) "
            "|| jsonb_build_object(CAST(:n AS text), CAST(:at AS text)), updated_at = now()"),
            {"k": KEY, "n": name, "at": datetime.now(UTC).isoformat()})
    log.info("backfill %s done for %s users (%s failed; `mailr maintenance %s` runs it again)",
             name, len(users), failed, name)
