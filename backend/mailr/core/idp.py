"""Rules shared by every sign-in through an identity provider (OIDC) or a directory (LDAP).

One set of rules, so that Mailr and Speakr behave as one suite on the same provider (Speakr:
src/auth/sso_groups.py, src/auth/ldap_signin.py). site/docs/admin/sign-in.md describes them for
admins; this is the code's summary.

Group claim (OIDC). MAILR_OIDC_GROUPS_CLAIM names it (default `groups`). It is looked up by its
exact name first (a namespaced claim such as `https://example.com/groups`), then as a dotted path
(`realm_access.roles`, `resource_access.<client>.roles`); at each level the longest matching key
wins, so a key with a dot in it is found too. A list counts as its string items, a single string
as ONE group (never split: names have spaces and commas). Anything else, or no claim, is
"missing" (`MISSING`).

Missing groups. When the account's groups come from the provider (core/access.group_source is
"idp"), or a group rule is set (allowed or admin groups, the auto-create group), a missing claim
counts as membership in no group: the stored groups become [] and a WARNING names the claim.
Microsoft Entra ID leaves `groups` out for a user in too many groups and names it in
`_claim_names` / `_claim_sources` (or sends `hasgroups`): that "overage" refuses the sign-in
(`auth.groups_overage`), since the real groups are unknown and "no groups" would be wrong.

Group names compare without regard to letter case everywhere in Mailr: the access policies (they
always did), the allowed and admin groups, and the group calendars. A directory treats group names
that way, and one rule means a group that works for a policy also works for the admin setting.
(Speakr compares OIDC group names exactly and LDAP names without case; spelling the groups the
same way in both apps makes the difference moot.)

Allowed groups (MAILR_OIDC_ALLOWED_GROUPS, comma list; LDAP: MAILR_LDAP_ALLOWED_GROUPS). With a
list, every sign-in of the kind is refused for a person in none of the groups, whether the account
exists or not (web, phone apps, household invites, connecting Speakr): `auth.group_not_allowed`,
with an entry in the account's audit log when the account exists.

Admin groups (MAILR_OIDC_ADMIN_GROUPS, or the older MAILR_OIDC_ADMIN_GROUP; both take a comma
list and count together; LDAP: MAILR_LDAP_ADMIN_GROUPS). With a list, each sign-in gives or takes
the admin role. Never taken from the last enabled admin (a WARNING says so), nor from
MAILR_BOOTSTRAP_ADMIN_EMAIL. Each change is written to the audit log with its source.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from mailr.config import get_settings
from mailr.models import AuditLog, User

log = logging.getLogger("mailr.idp")

MISSING = None


def names(value: Any, sep: str = ",") -> tuple[str, ...]:
    """A list setting as a tuple of trimmed, non-empty names."""
    return tuple(p.strip() for p in str(value or "").split(sep) if p.strip())


def fold(groups: Any) -> set[str]:
    """Group names for comparison: lower case."""
    return {str(g).strip().lower() for g in (groups or ()) if str(g).strip()}


def any_in(groups: Any, wanted: Any) -> bool:
    return bool(fold(groups) & fold(wanted))


# ---------------------------------------------------------------- OIDC settings


def claim_name() -> str:
    return (get_settings().oidc_groups_claim or "").strip() or "groups"


def allowed_groups() -> tuple[str, ...]:
    return names(get_settings().oidc_allowed_groups)


def admin_groups() -> tuple[str, ...]:
    s = get_settings()
    out = names(s.oidc_admin_groups) + names(s.oidc_admin_group)
    return tuple(dict.fromkeys(out))


def allowed_domains() -> tuple[str, ...]:
    return tuple(d.lower().lstrip("@") for d in names(get_settings().oidc_allowed_domains))


def rules_active() -> bool:
    """A setting that needs the groups of every sign-in: allowed, admin or auto-create group."""
    s = get_settings()
    return bool(allowed_groups() or admin_groups() or (s.oidc_auto_create and s.oidc_auto_create_group))


def domain_allowed(email: str) -> bool:
    doms = allowed_domains()
    if not doms:
        return True
    return email.rpartition("@")[2].lower() in doms


# ---------------------------------------------------------------- the claim


def _lookup(claims: Any, name: str) -> Any:
    """The claim's value: the exact key, else the dotted path (longest key first at each level)."""
    if not isinstance(claims, dict) or not name:
        return MISSING
    if name in claims:
        return claims[name]
    parts = name.split(".")
    for cut in range(len(parts) - 1, 0, -1):
        head = ".".join(parts[:cut])
        if isinstance(claims.get(head), dict):
            value = _lookup(claims[head], ".".join(parts[cut:]))
            if value is not MISSING:
                return value
    return MISSING


def read_groups(claims: Any, name: str | None = None) -> list[str] | None:
    """The groups of a claim set as a sorted list, or MISSING (absent, null, not a list or string)."""
    value = _lookup(claims, name or claim_name())
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)):
        return MISSING
    return sorted({x.strip()[:200] for x in value if isinstance(x, str) and x.strip()})


def is_overage(claims: Any, name: str | None = None) -> bool:
    """Microsoft Entra ID's shape for a user in too many groups: the claim is named in
    `_claim_names` (with `_claim_sources`), or `hasgroups` is set."""
    if not isinstance(claims, dict):
        return False
    srcs = claims.get("_claim_names")
    if isinstance(srcs, dict) and (name or claim_name()) in srcs:
        return True
    return claims.get("hasgroups") in (True, "true")


def has_claim(claims: Any) -> bool:
    return read_groups(claims) is not MISSING or is_overage(claims)


def missing_reason(claims: Any, name: str | None = None) -> str:
    name = name or claim_name()
    if is_overage(claims, name):
        return (f"the {name!r} claim was left out because the user is in too many groups (_claim_names or "
                "hasgroups is present, as Microsoft Entra ID sends); limit the claim to the groups assigned to "
                "the application, or use app roles with MAILR_OIDC_GROUPS_CLAIM=roles")
    return f"the {name!r} claim (MAILR_OIDC_GROUPS_CLAIM) is missing"


# ---------------------------------------------------------------- audit


async def audit_user(db: AsyncSession, user_id: int, action: str, inputs: dict[str, Any] | None = None, *,
                     ok: bool = True, actor: str = "sign-in") -> None:
    """A sign-in event in the account's audit log (part of the caller's transaction)."""
    db.add(AuditLog(user_id=user_id, token_id=None, actor=actor[:50], action=action[:100], target=str(user_id),
                    inputs=inputs or {}, result={}, ok=ok))


async def audit_refusal(user_id: int, action: str, inputs: dict[str, Any]) -> None:
    """A refused sign-in of an existing account, in its own transaction: the caller fails and
    rolls back."""
    from mailr.db import session_scope

    try:
        async with session_scope() as adb:
            await audit_user(adb, user_id, action, inputs, ok=False)
            await adb.commit()
    except Exception:
        log.warning("could not audit a refused sign-in of user %s", user_id, exc_info=True)


# ---------------------------------------------------------------- admin role


async def other_enabled_admins(db: AsyncSession, user: User) -> int:
    return (await db.execute(select(func.count()).select_from(User).where(
        User.role == "admin", User.disabled.is_(False), User.id != user.id))).scalar_one()


def is_bootstrap_admin(user: User) -> bool:
    s = get_settings()
    return bool(s.bootstrap_admin_email) and user.email.lower() == s.bootstrap_admin_email.lower()


async def set_admin_from_membership(db: AsyncSession, user: User, wanted: bool, *, source: str, setting: str) -> bool:
    """Give or take the admin role from group membership. Never taken from the bootstrap admin or
    the last enabled admin. `source` ("oidc_groups", "ldap_groups") goes into the audit entry.
    Returns True when the role changed. The caller commits."""
    current = user.role == "admin"
    if wanted == current:
        return False
    if current and not wanted:
        if is_bootstrap_admin(user):
            return False
        if user.id is not None and await other_enabled_admins(db, user) == 0:
            log.warning("%s: user %s is outside %s but is the last enabled administrator; the admin role was kept",
                        source, user.id, setting)
            return False
    user.role = "admin" if wanted else "user"
    if user.id is not None:
        await audit_user(db, user.id, "admin.user.role_changed",
                         {"old": "admin" if current else "user", "new": user.role, "source": source})
        from mailr import i18n

        await directory_notice(db, user.id, "role", i18n.msg("activity.idp.role_added") if wanted
                               else i18n.msg("activity.idp.role_removed"), {"role": user.role, "source": source})
    log.info("%s: admin role %s user %s", source, "given to" if wanted else "taken from", user.id)
    return True


async def directory_notice(db: AsyncSession, user_id: int, kind: str, description: Any,
                           details: dict[str, Any] | None = None) -> None:
    """A change the provider or the directory made to a person's account, in their own activity
    (the same shape as an admin's change, core/audit.notice), by the provider's name."""
    from mailr import i18n
    from mailr.core.audit import NOTICE_PREFIX

    extra: dict[str, Any] = {}
    if i18n.is_msg(description):
        extra["msg"] = description
        description = i18n.render(description)
    by = (get_settings().oidc_name or "").strip() or "single sign-on"
    if details and str(details.get("source", "")).startswith("ldap"):
        by = "the directory"
    db.add(AuditLog(user_id=user_id, token_id=None, actor="admin", action=f"{NOTICE_PREFIX}{kind}"[:100],
                    target=str(user_id), inputs={"description": description, "by": by, **(details or {}), **extra},
                    result={}, ok=True))


# ---------------------------------------------------------------- the userinfo endpoint

USERINFO_FAILED = "_mailr_userinfo_failed"


def _group_keys(userinfo: dict[str, Any]) -> dict[str, Any]:
    """The parts of a userinfo answer that hold the groups: the claim (its top-level key for a
    dotted path) and Entra's overage markers. Nothing else is taken: the ID token, whose
    signature was checked, stays the source of email, email_verified and the rest."""
    name = claim_name()
    out: dict[str, Any] = {}
    if name in userinfo:
        out[name] = userinfo[name]
    else:
        head = name.split(".")[0]
        for key in userinfo:
            if key == head or (name.startswith(key + ".") and isinstance(userinfo[key], dict)):
                out[key] = userinfo[key]
    for key in ("_claim_names", "_claim_sources", "hasgroups"):
        if key in userinfo:
            out[key] = userinfo[key]
    return out


async def with_userinfo_groups(discovery: dict[str, Any], claims: dict[str, Any],
                               access_token: str | None) -> dict[str, Any]:
    """The claims of a sign-in, with the groups from the provider's userinfo endpoint when the ID
    token has none (Authelia's default; Keycloak with the claim off for ID tokens). Called with
    the access token of this sign-in, which is used for this request only. Its `sub` must be the
    ID token's (OIDC Core 5.3.2). A failure marks the claims (USERINFO_FAILED): the sign-in is then
    refused where groups matter, instead of reading "no groups"."""
    if has_claim(claims):
        return claims
    if not access_token or not discovery.get("userinfo_endpoint"):
        return claims
    try:
        info = await _get_userinfo(discovery, access_token)
    except Exception as e:  # noqa: BLE001  any failure: the caller decides whether groups matter
        log.warning("single sign-on: the userinfo endpoint could not be read for the groups claim: %s",
                    e if isinstance(e, ValueError) else type(e).__name__)
        return {**claims, USERINFO_FAILED: True}
    if str(info.get("sub") or "") != str(claims.get("sub") or ""):
        log.warning("single sign-on: the userinfo 'sub' does not match the ID token's; its claims were ignored")
        return {**claims, USERINFO_FAILED: True}
    got = _group_keys(info)
    return {**claims, **got} if got else claims


async def _get_userinfo(discovery: dict[str, Any], access_token: str) -> dict[str, Any]:
    """GET the userinfo endpoint with the access token: its claims (JSON, or a signed JWT checked
    with the provider's keys). Raises on any failure; the token is never logged."""
    import httpx

    async with httpx.AsyncClient(timeout=10) as c:
        r = await c.get(discovery["userinfo_endpoint"], headers={
            "Authorization": f"Bearer {access_token}", "Accept": "application/json, application/jwt"})
        if r.status_code >= 400:
            raise ValueError(f"status {r.status_code}")
        if r.headers.get("content-type", "").split(";")[0].strip().lower() == "application/jwt":
            from authlib.jose import JsonWebKey, jwt

            keys = (await c.get(discovery["jwks_uri"])).json()
            info: Any = dict(jwt.decode(r.text, JsonWebKey.import_key_set(keys)))
        else:
            info = r.json()
    if not isinstance(info, dict):
        raise ValueError("the answer is not an object")
    return info


# ---------------------------------------------------------------- back-channel logout

BACKCHANNEL_EVENT = "http://schemas.openid.net/event/backchannel-logout"
# Only asymmetric signatures: the provider's keys are public, a shared secret is not in use here.
LOGOUT_ALGS = {"RS256", "RS384", "RS512", "PS256", "PS384", "PS512", "ES256", "ES384", "ES512", "EdDSA"}
LOGOUT_MAX_AGE = 600  # seconds: a logout token is sent at once
LOGOUT_SKEW = 120


class LogoutRejected(Exception):
    """A logout token that is not valid (the reason is for the log, never the token)."""


async def verify_logout_token(token: str) -> dict[str, Any]:
    """The claims of an OIDC Back-Channel Logout 1.0 logout token, checked (section 2.6): the
    provider's signature (its JWKS, an asymmetric algorithm), iss, aud (Mailr's web client or a
    native client), iat (recent), exp when present, the back-channel logout event, no nonce, and
    a sid or a sub."""
    import base64
    import json
    from datetime import UTC, datetime

    from authlib.jose import JsonWebKey, jwt

    from mailr.api.native_auth import _discovery, _jwks, native_client_ids

    s = get_settings()
    if not s.oidc_issuer:
        raise LogoutRejected("single sign-on is not set up")
    if not isinstance(token, str) or not token or len(token) > 16000 or token.count(".") != 2:
        raise LogoutRejected("not a signed JWT")
    try:
        header = json.loads(base64.urlsafe_b64decode(token.split(".", 1)[0] + "=="))
    except ValueError:
        raise LogoutRejected("the header cannot be read") from None
    if not isinstance(header, dict) or header.get("alg") not in LOGOUT_ALGS:
        raise LogoutRejected(f"the algorithm {str(header.get('alg') if isinstance(header, dict) else '')[:20]!r} "
                             "is not accepted")
    d = await _discovery()
    claims: Any = None
    for refresh in (False, True):  # a rotated signing key: refetch the JWKS once
        try:
            claims = jwt.decode(token, JsonWebKey.import_key_set(await _jwks(d["jwks_uri"], refresh=refresh)))
            break
        except Exception as e:  # noqa: BLE001  JoseError, ValueError, KeyError, httpx errors
            if refresh:
                raise LogoutRejected(f"the signature cannot be verified ({type(e).__name__})") from None
    if claims.get("iss") != d.get("issuer"):
        raise LogoutRejected("another issuer")
    aud = claims.get("aud")
    auds = aud if isinstance(aud, list) else [aud]
    ours = {c for c in [s.oidc_client_id, *native_client_ids()] if c}
    if not any(a in ours for a in auds):
        raise LogoutRejected("another audience")
    now = datetime.now(UTC).timestamp()
    iat = claims.get("iat")
    if not isinstance(iat, (int, float)) or iat > now + LOGOUT_SKEW or now - iat > LOGOUT_MAX_AGE:
        raise LogoutRejected("iat is missing or not recent")
    exp = claims.get("exp")
    if exp is not None and (not isinstance(exp, (int, float)) or exp < now - LOGOUT_SKEW):
        raise LogoutRejected("expired")
    events = claims.get("events")
    if not isinstance(events, dict) or not isinstance(events.get(BACKCHANNEL_EVENT), dict):
        raise LogoutRejected("no back-channel logout event")
    if "nonce" in claims:
        raise LogoutRejected("a nonce is present (an ID token, not a logout token)")
    sid, sub = claims.get("sid"), claims.get("sub")
    if not (isinstance(sid, str) and sid) and not (isinstance(sub, str) and sub):
        raise LogoutRejected("neither sid nor sub")
    jti = claims.get("jti")
    if not isinstance(jti, str) or not jti or len(jti) > 500:
        raise LogoutRejected("no jti")
    return dict(claims)


async def burn_logout_token(db: AsyncSession, claims: dict[str, Any]) -> bool:
    """Each logout token counts once (its `jti`, section 2.6): a replay is refused. Kept in
    idempotency_keys, whose 24-hour cleanup outlives LOGOUT_MAX_AGE. False for a repeat. Part of
    the caller's transaction."""
    import hashlib

    from sqlalchemy import text

    key = "bclogout:" + hashlib.sha256(f"{claims.get('iss')}|{claims['jti']}".encode()).hexdigest()[:80]
    r = await db.execute(text(
        "INSERT INTO idempotency_keys (key, user_id, status, status_code) VALUES (:k, 0, 'used', 200) "
        "ON CONFLICT (key) DO NOTHING"), {"k": key})
    return bool(getattr(r, "rowcount", 0))


async def backchannel_logout(db: AsyncSession, claims: dict[str, Any]) -> int:
    """End the sessions a checked logout token names: those opened by the single sign-on `sid`
    (of the account with `sub` when both are given), or with `sub` alone every session of that
    account. Their push targets go; API tokens and app passwords stay (the account itself is not
    turned off). Returns the sessions ended. The caller commits."""
    from sqlalchemy import delete

    from mailr.api.auth_routes import drop_push_targets
    from mailr.models import Session

    sid, sub = claims.get("sid"), claims.get("sub")
    user = None
    if isinstance(sub, str) and sub:
        user = (await db.execute(select(User).where(User.oidc_sub == sub))).scalar_one_or_none()
        if user is None:
            return 0
    q = delete(Session)
    if isinstance(sid, str) and sid:
        q = q.where(Session.oidc_sid == sid)
        if user is not None:
            q = q.where(Session.user_id == user.id)
    else:
        assert user is not None
        q = q.where(Session.user_id == user.id)
    ended = (await db.execute(q.returning(Session.id, Session.user_id))).all()
    for uid in sorted({r[1] for r in ended}):
        if not (isinstance(sid, str) and sid):
            await drop_push_targets(db, uid)
        await audit_user(db, uid, "auth.oidc.backchannel_logout",
                         {"sessions_ended": sum(1 for r in ended if r[1] == uid), "by_sid": bool(sid)})
    log.info("back-channel logout: %d session(s) ended", len(ended))
    return len(ended)
