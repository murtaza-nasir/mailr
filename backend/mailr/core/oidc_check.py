"""The provider check: whether the single sign-on provider still lets each joined account in
(site/docs/admin/sign-in.md#when-access-ends).

A sign-in through the provider applies its groups and rules (core/users.user_for_oidc_claims),
and a session it opened ends after MAILR_OIDC_MAX_SESSION_HOURS (core/auth.sso_expired). Between
sign-ins, an account turned off or removed at the provider keeps its API tokens and app passwords.
This check closes that gap: every MAILR_OIDC_CHECK_MINUTES (core/tasks.py) the refresh token kept
from the account's last web sign-in is used at the provider's token endpoint.

- The refresh token is kept only for offline access (`offline_access` in MAILR_OIDC_SCOPES, and in
  the scope the provider granted): an ordinary refresh token ends with the provider's session, so
  its refusal would say nothing about the person. It is encrypted with the user's key
  (`users.oidc_refresh_enc`), replaced by each new one the provider gives, and never logged.
- The provider refuses it (`invalid_grant`: the person is disabled, removed, or the offline
  session ended): the account is turned off (core/account_state.set_disabled) and marked
  `directory_disabled`, like an account the directory check turned off, and its refresh token goes.
- The provider answers: the new ID token (its signature checked with the provider's keys), or the
  userinfo endpoint, gives the groups. MAILR_OIDC_ALLOWED_GROUPS turns off an account outside
  them, the admin groups give or take the admin role (the last-admin guard holds), and the groups
  are recorded (core/access.record_idp_groups). An account turned off by this check that the
  provider lets in again is turned on. Without a groups claim in the answer, nothing about groups
  changes.
- Nothing changes when the provider cannot be asked (its discovery document, the network, an
  answer other than `invalid_grant`), and nothing is turned off when every checked account that is
  on would be turned off (a client setting changed at the provider, not everyone leaving). New
  refresh tokens are kept all the same, since the provider may have retired the old ones.
- Accounts without a refresh token (signed in from a phone, or before offline access) are skipped
  and counted in the log; back-channel logout and the browser session age apply to them.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from mailr.config import get_settings

log = logging.getLogger("mailr.oidc_check")

SKIP_UNAVAILABLE = "provider unavailable"
SKIP_ALL_OFF = "every account would be turned off"


def _context(user_id: int) -> str:
    return f"oidc_refresh:{user_id}"


def offline_wanted() -> bool:
    return "offline_access" in (get_settings().oidc_scopes or "").split()


def store_refresh(user: Any, tokens: dict[str, Any]) -> bool:
    """Keep the refresh token of a web sign-in for the check, with offline access only. The
    caller commits. True when one was kept."""
    from mailr.core.crypto import encrypt_for_user

    rt = tokens.get("refresh_token") if isinstance(tokens, dict) else None
    if (not offline_wanted() or not isinstance(rt, str) or not rt or user is None or user.id is None
            or not user.data_key_wrapped):
        return False
    granted = tokens.get("scope")
    if isinstance(granted, str) and "offline_access" not in granted.split():
        return False  # an online token ends with the provider's session
    user.oidc_refresh_enc = encrypt_for_user(user.id, user.data_key_wrapped, rt, context=_context(user.id))
    return True


class Unavailable(Exception):
    """The provider could not be asked, or answered with something other than `invalid_grant`."""


async def _refresh(discovery: dict[str, Any], refresh_token: str) -> dict[str, Any] | None:
    """The token endpoint's answer to the refresh token; None for `invalid_grant`."""
    import httpx

    s = get_settings()
    kw: dict[str, Any] = {"data": {"grant_type": "refresh_token", "refresh_token": refresh_token,
                                   "client_id": s.oidc_client_id}}
    if s.oidc_client_secret:
        kw["auth"] = (s.oidc_client_id, s.oidc_client_secret)
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.post(discovery["token_endpoint"], **kw)
    except Exception as e:  # noqa: BLE001  the network: no change
        raise Unavailable(type(e).__name__) from None
    try:
        body = r.json()
    except ValueError:
        body = {}
    if r.status_code in (400, 401) and isinstance(body, dict) and body.get("error") == "invalid_grant":
        return None
    if r.status_code >= 400 or not isinstance(body, dict):
        raise Unavailable(f"status {r.status_code} {str((body or {}).get('error') or '')[:60]}")
    return body


async def _claims(discovery: dict[str, Any], answer: dict[str, Any]) -> dict[str, Any]:
    """The claims of the answer: its ID token (signature checked), else the userinfo endpoint's
    with the new access token. Raises Unavailable when neither can be read."""
    from authlib.jose import JsonWebKey, jwt

    from mailr.api.native_auth import _jwks
    from mailr.core import idp

    idt = answer.get("id_token")
    if isinstance(idt, str) and idt:
        claims: dict[str, Any] | None = None
        for refresh in (False, True):
            try:
                claims = dict(jwt.decode(idt, JsonWebKey.import_key_set(await _jwks(discovery["jwks_uri"],
                                                                                   refresh=refresh))))
                break
            except Exception as e:  # noqa: BLE001
                if refresh:
                    raise Unavailable(f"the ID token cannot be verified ({type(e).__name__})") from None
        assert claims is not None
        if claims.get("iss") != discovery.get("issuer"):
            raise Unavailable("the ID token is another issuer's")
        aud = claims.get("aud")
        if get_settings().oidc_client_id not in (aud if isinstance(aud, list) else [aud]):
            raise Unavailable("the ID token is for another client")
        got = await idp.with_userinfo_groups(discovery, claims, answer.get("access_token"))
        if got.get(idp.USERINFO_FAILED):
            raise Unavailable("the groups could not be read from userinfo")
        return got
    token = answer.get("access_token")
    if not isinstance(token, str) or not discovery.get("userinfo_endpoint"):
        raise Unavailable("no ID token and no userinfo")
    try:
        return await idp._get_userinfo(discovery, token)
    except Exception as e:  # noqa: BLE001
        raise Unavailable(f"userinfo: {type(e).__name__}") from None


def _verdict(claims: dict[str, Any] | None) -> bool:
    """May the person have access, by this answer: None (refused) never; without a groups claim,
    yes (nothing about groups is read); else MAILR_OIDC_ALLOWED_GROUPS."""
    from mailr.core import idp

    if claims is None:
        return False
    groups = idp.read_groups(claims)
    allowed = idp.allowed_groups()
    return groups is idp.MISSING or not allowed or idp.any_in(groups, allowed)


async def _turn_off(db: AsyncSession, u: Any, why: str) -> bool:
    from mailr import i18n
    from mailr.core import account_state, idp

    if u.role == "admin" and (idp.is_bootstrap_admin(u) or await idp.other_enabled_admins(db, u) == 0):
        log.warning("provider check: user %s is %s but is the last enabled or the bootstrap administrator; "
                    "the account stays on", u.id, why)
        return False
    await account_state.set_disabled(db, u, True)
    u.directory_disabled = True
    key = "activity.idp.provider_gone" if why == "gone" else "activity.idp.provider_not_allowed"
    await idp.directory_notice(db, u.id, "disabled", i18n.msg(key),
                               {"disabled": True, "source": "oidc", "reason": why})
    await idp.audit_user(db, u.id, "auth.oidc.disabled", {"reason": why}, actor="provider")
    log.info("provider check: user %s was turned off (%s)", u.id, why)
    return True


async def turn_on_again(db: AsyncSession, u: Any) -> None:
    """An account this check (or the directory check) turned off, let in by the provider again."""
    from mailr import i18n
    from mailr.core import account_state, idp

    if not (u.disabled and u.directory_disabled):
        return
    await account_state.set_disabled(db, u, False)
    u.directory_disabled = False
    await idp.directory_notice(db, u.id, "disabled", i18n.msg("activity.idp.provider_on"),
                               {"disabled": False, "source": "oidc"})
    log.info("provider check: user %s was turned on again", u.id)


async def _apply_groups(db: AsyncSession, u: Any, claims: dict[str, Any]) -> None:
    from mailr.core import access, idp

    groups = idp.read_groups(claims)
    if groups is idp.MISSING:
        return  # nothing read about groups: nothing changes
    admins = idp.admin_groups()
    if admins:
        await idp.set_admin_from_membership(db, u, idp.any_in(groups, admins) or idp.is_bootstrap_admin(u),
                                            source="oidc_groups", setting="MAILR_OIDC_ADMIN_GROUPS")
    await access.record_idp_groups(db, u, groups, source="oidc")


async def check(db: AsyncSession, user_ids: list[int] | None = None) -> dict[str, int | str]:
    """One run of the provider check (see the module docstring). Commits."""
    from mailr.api.native_auth import _discovery
    from mailr.core import account_state
    from mailr.core.crypto import decrypt_for_user, encrypt_for_user
    from mailr.models import User

    s = get_settings()
    if not s.oidc_issuer or int(s.oidc_check_minutes or 0) <= 0:
        return {"skipped": "off"}
    q = select(User).where(User.oidc_sub.is_not(None)).order_by(User.id)
    if user_ids is not None:  # tests: only these accounts
        q = q.where(User.id.in_(user_ids))
    linked = list((await db.execute(q)).scalars())
    users = [u for u in linked if u.oidc_refresh_enc and u.data_key_wrapped]
    if len(linked) > len(users):
        log.info("provider check: %d accounts joined to single sign-on have no refresh token (signed in on a "
                 "phone, or without offline_access); only back-channel logout and the browser session age "
                 "apply to them", len(linked) - len(users))
    if not users:
        return {"accounts": 0, "without_token": len(linked)}
    try:
        d = await _discovery()
    except Exception as e:  # noqa: BLE001
        log.error("provider check: the provider could not be asked, nothing was changed: %s", type(e).__name__)
        return {"skipped": SKIP_UNAVAILABLE}
    answers: dict[int, dict[str, Any] | None] = {}
    fresh: dict[int, str] = {}
    unavailable = 0
    for u in users:
        try:
            rt = decrypt_for_user(u.id, u.data_key_wrapped or b"", u.oidc_refresh_enc, context=_context(u.id))
            got = await _refresh(d, str(rt))
            if got is None:
                answers[u.id] = None
                continue
            if isinstance(got.get("refresh_token"), str) and got["refresh_token"]:
                fresh[u.id] = got["refresh_token"]
            claims = await _claims(d, got)
            if str(claims.get("sub") or "") != u.oidc_sub:
                raise Unavailable("the answer names another person")
            answers[u.id] = claims
        except Unavailable as e:
            unavailable += 1
            log.warning("provider check: no answer for user %s: %s", u.id, e)
        except Exception as e:  # noqa: BLE001  an unreadable token, a bug: no change for this account
            unavailable += 1
            log.warning("provider check: user %s not checked: %s", u.id, type(e).__name__)
    now = datetime.now(UTC)
    for u in users:
        if u.id in fresh:
            u.oidc_refresh_enc = encrypt_for_user(u.id, u.data_key_wrapped or b"", fresh[u.id], context=_context(u.id))
        if u.id in answers:
            u.oidc_checked_at = now
    if not answers:
        await db.commit()
        log.error("provider check: no account could be checked (%d without an answer); nothing was changed",
                  unavailable)
        return {"skipped": SKIP_UNAVAILABLE}
    on = [u for u in users if u.id in answers and not u.disabled]
    if on and not any(_verdict(answers[u.id]) for u in on):
        await db.commit()  # the new refresh tokens
        log.error("provider check: all %d checked accounts that are on would be turned off; nothing was changed "
                  "(check the client at the provider: offline access, scopes, MAILR_OIDC_ALLOWED_GROUPS)", len(on))
        return {"skipped": SKIP_ALL_OFF}
    off = on_again = 0
    changed = []
    for u in users:
        if u.id not in answers:
            continue
        claims = answers[u.id]
        if claims is None:
            u.oidc_refresh_enc = None  # refused: it never works again
            if not u.disabled and await _turn_off(db, u, "gone"):
                off += 1
                changed.append(u)
            continue
        await _apply_groups(db, u, claims)
        if not _verdict(claims):
            if not u.disabled and await _turn_off(db, u, "not_allowed"):
                off += 1
                changed.append(u)
        elif u.disabled and u.directory_disabled:
            await turn_on_again(db, u)
            on_again += 1
            changed.append(u)
    await db.commit()
    for u in changed:
        try:
            await account_state.after_commit(u)
        except Exception as e:  # noqa: BLE001  the phone reconcile repeats it
            log.warning("provider check: phone access of user %s not updated: %s", u.id, type(e).__name__)
    stats: dict[str, int | str] = {"accounts": len(users), "disabled": off, "enabled": on_again,
                                   "unanswered": unavailable, "without_token": len(linked) - len(users)}
    log.info("provider check: %(accounts)s accounts, %(disabled)s turned off, %(enabled)s turned on, "
             "%(unanswered)s without an answer", stats)
    return stats
