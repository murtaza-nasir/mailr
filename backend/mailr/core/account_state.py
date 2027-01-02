"""Turning an account off and on: one path for an administrator (Settings → Admin → Users,
PATCH /admin/users/{uid}) and for the directory check (core/ldap.sync).

Off: the account's sessions end (and the push targets of those sessions with them, as at any
sign-out), its shares are inert (their notices go), its IMAP password stops working and its phone
app passwords pause. Group calendars follow. API tokens are kept and refused while the account is
off (core/auth: a token of a disabled user is no principal); push targets that belong to no
session are kept and get nothing (core/push). On: the tokens, the store sign-in and the app
passwords work again. Nothing here revokes for good: the security flows (a password change or
reset, Sign out everywhere, a join to the directory) do that.

Work for an account that is off (site/docs/admin/users.md#turning-an-account-off): what leaves
Mailr for it waits or is skipped. `wait_while_off` holds a job until the account is on again (a
scheduled send, a change for the provider, an approved action); `is_off` lets a job skip its run
(a filter forward, an away reply, a sync with an outside service). Its mail accounts pause
(connectors/runner.supervise). Mail delivered to the mail store keeps arriving.

The caller writes the notice for the person's activity and commits, then calls `after_commit`."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

log = logging.getLogger("mailr.accounts")

# How long a job held by `wait_while_off` waits before it looks again. Turning the account on
# again brings the held jobs forward (`set_disabled`).
OFF_WAIT_SECONDS = 600
# The jobs `wait_while_off` holds: brought forward when the account is turned on again.
WAITING_KINDS = ("outbox.send", "outbox.verify_sent", "approval.execute", "assistant.review",
                 "connector.write_back", "connector.folder_op", "connector.retention",
                 "connector.delete_forever", "sent.provider_copy", "sent.backfill")


async def set_disabled(db: AsyncSession, u: Any, disabled: bool) -> bool:
    """Turn the account off or on. Returns True when that changed it. The caller commits."""
    if bool(u.disabled) == bool(disabled):
        return False
    from mailr.calendar import groups as calendar_groups

    await calendar_groups.request_reconcile(db)  # group calendars follow (calendar/groups.py)
    u.disabled = bool(disabled)
    if disabled:
        from mailr.calendar import sharing as calendar_sharing
        from mailr.core import share_notices
        from mailr.notes import sharing as notes_sharing

        # Their shares are inert while disabled: the notices of new shares go.
        await notes_sharing.user_disabled(db, u)
        await share_notices.drop(db, calendar_sharing.NOTICES, u.id, None)
        # The sessions end; their push targets with them (PushTarget.session_id). API tokens and
        # the push targets of no session stay, refused or unused while the account is off.
        await db.execute(text("DELETE FROM sessions WHERE user_id=:u"), {"u": u.id})
    else:
        # The jobs held while it was off run now, not at their next look (OFF_WAIT_SECONDS).
        await db.execute(text(
            "UPDATE jobs SET run_at = now() WHERE user_id = :u AND status = 'queued' AND kind = ANY(:k) "
            "AND run_at > now()"), {"u": u.id, "k": list(WAITING_KINDS)})
    # A disabled user cannot sign in to the store either: the IMAP password stops working and the
    # phone app passwords pause (calendar/phones.py), so calendars shared with them are inert on
    # DAV too. Enabling undoes both.
    from mailr.calendar import phones
    from mailr.core.users import lock_store_signin, unlock_store_signin

    try:
        await (lock_store_signin(db, u) if u.disabled else unlock_store_signin(db, u))
    except Exception as e:  # noqa: BLE001  the next start repeats it (users.store_signin_follow)
        log.warning("could not change the store sign-in of user %s: %s", u.id, e)
    await phones.request_reconcile(db)
    return True


async def after_commit(u: Any) -> None:
    """After the commit of a change by `set_disabled`: the phone access of the account follows."""
    from mailr.calendar import phones

    await phones.user_changed(u)


async def is_off(db: AsyncSession | None = None, user_id: int | None = None, *,
                 connector_id: int | None = None) -> bool:
    """True when the account (or the owner of the connector) is turned off. Without `db`, in a
    session of its own."""
    from mailr.models import Connector, User

    if connector_id is not None:
        q = select(User.disabled).join(Connector, Connector.user_id == User.id).where(Connector.id == connector_id)
    elif user_id is not None:
        q = select(User.disabled).where(User.id == user_id)
    else:
        return False
    if db is not None:
        return bool((await db.execute(q)).scalar())
    from mailr.db import session_scope

    async with session_scope() as own:
        return bool((await own.execute(q)).scalar())


async def wait_while_off(db: AsyncSession | None = None, user_id: int | None = None, *,
                         connector_id: int | None = None) -> None:
    """In a job: hold it while the account is off (core/jobs.Retry, no attempt counted). It runs
    when the account is on again."""
    if await is_off(db, user_id, connector_id=connector_id):
        from mailr.core.jobs import Retry

        raise Retry(delay=OFF_WAIT_SECONDS)


async def end_prior_access(db: AsyncSession, user: Any, *, keep_password: bool = False) -> dict[str, Any]:
    """Everything from before a join to another sign-in ends (core/ldap.link, the single sign-on
    join by email and its relink, core/users.user_for_oidc_claims): the holder of the account may
    not be the person of the new identity. The local password goes (unless `keep_password`: an
    administrator's stays as a way in when the provider is down); sessions end; API tokens, push
    targets, the IMAP password and the calendar apps' app passwords stop working for good. The
    caller commits."""
    from mailr.api.auth_routes import drop_push_targets, revoke_signin_cookies, revoke_tokens
    from mailr.core.users import sign_out_mail_apps

    if not keep_password:
        user.password_hash = None
    revoke_signin_cookies(user)
    ended = (await db.execute(text("DELETE FROM sessions WHERE user_id=:u RETURNING id"), {"u": user.id})).all()
    revoked = await revoke_tokens(db, user.id)
    await drop_push_targets(db, user.id)
    try:
        apps = await sign_out_mail_apps(user)
    except Exception as e:  # noqa: BLE001  the join still happens; logged for the admin
        log.warning("could not sign out the mail apps of user %s: %s", user.id, type(e).__name__)
        apps = {}
    return {"sessions_ended": len(ended), "revoked_tokens": revoked, **apps}
