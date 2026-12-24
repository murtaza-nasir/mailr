"""Where a filter may forward mail.

By default only to a forwarding address the user verified (a code mailed to it, entered under
Settings → Filters → Forwarding addresses), as in Gmail. The admin setting
`forwarding.verify_addresses` (Admin → Data policies; on by default) turns that requirement off:
then a filter may forward to any address. Either way a forward goes through the send gate as the
user, local-only mail is never forwarded, and neither is Spam, Trash or mail from a blocked sender
(core/tasks.py rules_forward)."""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from mailr.models import ForwardAddress, InstanceSetting

SETTING = "forwarding.verify_addresses"
ADDRESS = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


async def verification_required(db: AsyncSession) -> bool:
    row = await db.get(InstanceSetting, SETTING)
    return row is None or row.value is not False


async def set_verification_required(db: AsyncSession, on: bool) -> None:
    row = await db.get(InstanceSetting, SETTING)
    if row is None:
        db.add(InstanceSetting(key=SETTING, value=bool(on)))
    else:
        row.value = bool(on)


async def verified(db: AsyncSession, user_id: int, addr: str) -> bool:
    return (await db.execute(select(ForwardAddress.id).where(
        ForwardAddress.user_id == user_id, ForwardAddress.email == addr.strip().lower(),
        ForwardAddress.verified_at.is_not(None)))).first() is not None


async def may_forward_to(db: AsyncSession, user_id: int, addr: str) -> bool:
    """May this user's filters forward to `addr` now?"""
    addr = (addr or "").strip().lower()
    if not ADDRESS.fullmatch(addr):
        return False
    return not await verification_required(db) or await verified(db, user_id, addr)
