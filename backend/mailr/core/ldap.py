"""Sign-in against an LDAP directory or Active Directory (site/docs/admin/ldap.md).

Off unless MAILR_LDAP_ENABLED=true. The settings and the rules follow Speakr's LDAP sign-in
(src/auth/ldap_signin.py there), so that one directory serves both apps the same way. `ldap3` is
synchronous: every directory call runs in a worker thread (`asyncio.to_thread`).

One sign-in (`sign_in`, called by POST /auth/login after the local password was not accepted,
and after the sign-in limits of core/throttle.py counted the attempt, so guesses are stopped
before they reach the directory's own lockout):

1. An empty password is refused before any network traffic: many servers accept a bind with a DN
   and an empty password (an unauthenticated bind, RFC 4513 section 5.1.2).
2. The service account (MAILR_LDAP_BIND_DN) binds and searches MAILR_LDAP_USER_FILTER with the
   escaped login. Exactly one entry must match.
3. A second connection binds as the entry's DN with the typed password.
4. MAILR_LDAP_ALLOWED_GROUPS, then the account: found by the entry's stable id; else by the
   entry's email, when MAILR_LDAP_LINK_BY_EMAIL allows and the account is not joined to single
   sign-on or to another entry (joining ends all access from before); else created, with
   MAILR_LDAP_AUTO_REGISTER.
5. The groups are recorded (core/access.record_idp_groups, source "ldap") and
   MAILR_LDAP_ADMIN_GROUPS sets the admin role (core/idp.set_admin_from_membership).

The password goes to the bind and nowhere else; it is never stored or logged. The typed login is
never logged either (a password typed into the login field would reach the log)."""

from __future__ import annotations

import asyncio
import logging
import os
import re
import ssl
import uuid
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from mailr.config import get_settings

log = logging.getLogger("mailr.ldap")

LOGIN_PLACEHOLDER = "{login}"
MAX_LOGIN_LENGTH = 256
# Active Directory's matching rule for membership through nested groups (LDAP_MATCHING_RULE_IN_CHAIN).
MATCHING_RULE_IN_CHAIN = "1.2.840.113556.1.4.1941"
_ATTRIBUTE_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9.;-]*$")
_ATTRIBUTES = ("id_attribute", "email_attribute", "name_attribute", "username_attribute", "group_attribute")


class Unavailable(Exception):
    """The directory could not be asked: settings, network, TLS or the service bind. The text
    never holds a password or the typed login."""


class Ambiguous(Exception):
    """The user filter matched more than one entry."""


# ---------------------------------------------------------------- settings


def group_names(value: Any) -> tuple[str, ...]:
    """A group setting as names: semicolons and line breaks separate them, since a DN has commas."""
    return tuple(p.strip() for p in re.split(r"[;\n]", str(value or "")) if p.strip())


def config() -> dict[str, Any]:
    s = get_settings()
    timeout = s.ldap_timeout if 1 <= int(s.ldap_timeout or 0) <= 120 else 10
    return {
        "enabled": s.ldap_enabled, "url": s.ldap_url.strip(), "start_tls": s.ldap_start_tls,
        "tls_verify": s.ldap_tls_verify, "ca_cert_file": s.ldap_ca_cert_path.strip() or None,
        "allow_plaintext": s.ldap_allow_plaintext, "bind_dn": s.ldap_bind_dn.strip(),
        "bind_password": s.ldap_bind_password, "user_base": s.ldap_user_base.strip(),
        "user_filter": s.ldap_user_filter.strip() or "(|(uid={login})(mail={login}))",
        "id_attribute": s.ldap_id_attribute.strip() or "entryUUID",
        "email_attribute": s.ldap_email_attribute.strip() or "mail",
        "name_attribute": s.ldap_name_attribute.strip() or "cn",
        "username_attribute": s.ldap_username_attribute.strip() or "uid",
        "group_attribute": s.ldap_group_attribute.strip() or "memberOf",
        "group_base": s.ldap_group_base.strip(),
        "allowed_groups": group_names(s.ldap_allowed_groups), "admin_groups": group_names(s.ldap_admin_groups),
        "nested_groups": s.ldap_nested_groups, "auto_register": s.ldap_auto_register,
        "link_by_email": s.ldap_link_by_email, "timeout": int(timeout),
    }


def _endpoint(cfg: dict[str, Any]) -> tuple[str, int, bool] | None:
    """(host, port, use_ssl) of MAILR_LDAP_URL, or None when it cannot be read."""
    try:
        parts = urlsplit(cfg["url"])
        scheme, host, port = (parts.scheme or "").lower(), parts.hostname, parts.port
    except ValueError:
        return None
    if scheme not in ("ldap", "ldaps") or not host:
        return None
    if parts.path not in ("", "/") or parts.query or parts.username or parts.password:
        return None
    return host, port or (636 if scheme == "ldaps" else 389), scheme == "ldaps"


def transport(cfg: dict[str, Any]) -> str | None:
    """"ldaps", "starttls" or "plaintext"; None when MAILR_LDAP_URL cannot be read."""
    ep = _endpoint(cfg)
    if ep is None:
        return None
    return "ldaps" if ep[2] else "starttls" if cfg["start_tls"] else "plaintext"


def problems(cfg: dict[str, Any] | None = None) -> list[str]:
    """What stops LDAP sign-in with these settings; empty when usable."""
    cfg = cfg or config()
    out = [f"{name} is not set" for key, name in (
        ("url", "MAILR_LDAP_URL"), ("bind_dn", "MAILR_LDAP_BIND_DN"),
        ("bind_password", "MAILR_LDAP_BIND_PASSWORD"), ("user_base", "MAILR_LDAP_USER_BASE")) if not cfg[key]]
    if cfg["url"]:
        kind = transport(cfg)
        if kind is None:
            out.append("MAILR_LDAP_URL must have the form ldaps://host[:port] or ldap://host[:port]")
        elif kind == "plaintext" and not cfg["allow_plaintext"]:
            out.append("MAILR_LDAP_URL is ldap:// without MAILR_LDAP_START_TLS=true, so passwords would be sent "
                       "unencrypted; use ldaps://, set MAILR_LDAP_START_TLS=true, or set "
                       "MAILR_LDAP_ALLOW_PLAINTEXT=true to accept this")
    if LOGIN_PLACEHOLDER not in cfg["user_filter"]:
        out.append("MAILR_LDAP_USER_FILTER has no {login} placeholder")
    for key in _ATTRIBUTES:
        if not _ATTRIBUTE_NAME.match(cfg[key]):
            out.append(f"MAILR_LDAP_{key.upper()} is not an attribute name")
    if cfg["ca_cert_file"] and not os.path.isfile(cfg["ca_cert_file"]):
        out.append("the file of MAILR_LDAP_CA_CERT_PATH does not exist")
    return out


def warnings(cfg: dict[str, Any] | None = None) -> list[str]:
    """Settings that work and weaken the protection of passwords."""
    cfg = cfg or config()
    kind = transport(cfg)
    out = []
    if kind == "plaintext" and cfg["allow_plaintext"]:
        out.append("MAILR_LDAP_ALLOW_PLAINTEXT=true: passwords are sent to the directory unencrypted")
    bare = [g for g in cfg.get("admin_groups") or () if "=" not in g]
    if bare:
        out.append("MAILR_LDAP_ADMIN_GROUPS=" + ";".join(bare) + ": a name without a DN matches a group of that "
                   "name anywhere in the directory" + ("" if cfg.get("group_base") else
                                                       " (MAILR_LDAP_GROUP_BASE is not set)")
                   + "; give the group's full DN")
    if kind in ("ldaps", "starttls") and not cfg["tls_verify"]:
        out.append("MAILR_LDAP_TLS_VERIFY=false: the directory server's certificate is not checked, so another "
                   "server on the network path can receive the passwords")
    return out


def flag_on() -> bool:
    """MAILR_LDAP_ENABLED=true, whether or not the other settings are usable."""
    return bool(get_settings().ldap_enabled)


def enabled() -> bool:
    """MAILR_LDAP_ENABLED=true and settings that can be used."""
    return flag_on() and not problems()


def is_managed(user: Any) -> bool:
    """True for an account whose password is the directory's: linked to an entry, with
    MAILR_LDAP_ENABLED on. Such an account has no local password: none is set, changed or
    accepted."""
    return bool(user is not None and getattr(user, "ldap_id", None) and flag_on())


def log_startup() -> None:
    """One line at start on the state of LDAP sign-in; never the bind password."""
    if not flag_on():
        return
    cfg = config()
    bad = problems(cfg)
    if bad:
        log.error("LDAP sign-in is off although MAILR_LDAP_ENABLED=true: %s", "; ".join(bad))
        return
    ep = _endpoint(cfg)
    assert ep is not None
    log.info("LDAP sign-in is on: server %s:%s (%s), user base %s, id attribute %s, auto-register %s, "
             "linking by email %s, nested groups %s, %d allowed and %d administrator groups",
             ep[0], ep[1], transport(cfg), cfg["user_base"], cfg["id_attribute"],
             "on" if cfg["auto_register"] else "off", "on" if cfg["link_by_email"] else
             "off (an account with the entry's address is not joined; MAILR_LDAP_LINK_BY_EMAIL=true joins it)",
             "on" if cfg["nested_groups"] else "off", len(cfg["allowed_groups"]), len(cfg["admin_groups"]))
    for w in warnings(cfg):
        log.warning("LDAP: %s", w)


# ---------------------------------------------------------------- the directory


@dataclass
class Entry:
    dn: str
    ldap_id: str | None = None
    email: str | None = None
    name: str | None = None
    username: str | None = None
    groups: frozenset[str] = field(default_factory=frozenset)  # DNs (memberOf) or names
    # Active Directory (MAILR_LDAP_ID_ATTRIBUTE=objectGUID): the account is disabled
    # (userAccountControl bit 2, ACCOUNTDISABLE) or its accountExpires is in the past.
    inactive: bool = False


def _server(cfg: dict[str, Any]) -> Any:
    from ldap3 import NONE, Server, Tls

    ep = _endpoint(cfg)
    assert ep is not None
    host, port, use_ssl = ep
    tls = None
    if use_ssl or cfg["start_tls"]:
        # With verification, ldap3 compares the certificate with the host name of the URL.
        tls = (Tls(validate=ssl.CERT_REQUIRED, ca_certs_file=cfg["ca_cert_file"]) if cfg["tls_verify"]
               else Tls(validate=ssl.CERT_NONE))
    return Server(host, port=port, use_ssl=use_ssl, tls=tls, get_info=NONE, connect_timeout=cfg["timeout"])


def _connection(cfg: dict[str, Any], server: Any, user: str, password: str) -> Any:
    """A connection, not yet open or bound; referrals are not followed."""
    from ldap3 import SIMPLE, Connection

    return Connection(server, user=user, password=password, authentication=SIMPLE, auto_bind=False,
                      raise_exceptions=False, read_only=True, auto_referrals=False,
                      receive_timeout=cfg["timeout"])


def _open(cfg: dict[str, Any], conn: Any) -> None:
    """Open the socket and, for StartTLS, secure it before anything is sent."""
    conn.open()
    ep = _endpoint(cfg)
    if cfg["start_tls"] and ep is not None and not ep[2] and not conn.start_tls():
        raise Unavailable("StartTLS was refused by the server")


def _close(conn: Any) -> None:
    try:
        conn.unbind()
    except Exception:  # noqa: BLE001, S110  closing a connection that is gone
        pass


def _result_text(conn: Any) -> str:
    """Result code and server message of the last operation, shortened; never the password."""
    result = conn.result if isinstance(conn.result, dict) else {}
    message = " ".join(str(result.get("message") or "").split())[:200]
    desc = str(result.get("description") or "unknown result")
    return f"{desc} ({message})" if message else desc


def _values(raw: dict[str, Any], name: str) -> list[Any]:
    wanted = name.lower()
    for key, values in (raw or {}).items():
        if str(key).lower() == wanted:
            return [v for v in (values or []) if v not in (None, b"", "")]
    return []


def _text(value: Any) -> str:
    return value.decode("utf-8", errors="replace").strip() if isinstance(value, bytes) else str(value).strip()


def _first_text(raw: dict[str, Any], name: str) -> str | None:
    values = _values(raw, name)
    return (_text(values[0]) or None) if values else None


def directory_id(attribute: str, values: list[Any]) -> str | None:
    """An entry's stable id as text: Active Directory's 16-byte objectGUID as its GUID string,
    printable UTF-8 as itself, anything else as hex."""
    if not values:
        return None
    value = values[0]
    if isinstance(value, str):
        value = value.encode("utf-8")
    if attribute.lower() == "objectguid" and len(value) == 16:
        return str(uuid.UUID(bytes_le=bytes(value)))
    try:
        t = bytes(value).decode("utf-8").strip()
    except UnicodeDecodeError:
        t = ""
    if not t or not t.isprintable():
        t = bytes(value).hex()
    return t if len(t) <= 255 else None


# Active Directory: userAccountControl's ACCOUNTDISABLE bit, and accountExpires (100-nanosecond
# intervals since 1601-01-01 UTC; 0 and 0x7FFFFFFFFFFFFFFF mean never).
AD_ACCOUNTDISABLE = 0x2
AD_NEVER = (0, 0x7FFFFFFFFFFFFFFF)
AD_ATTRIBUTES = ("userAccountControl", "accountExpires")
_FILETIME_EPOCH = 11644473600  # seconds from 1601-01-01 to 1970-01-01


def is_ad(cfg: dict[str, Any]) -> bool:
    return cfg["id_attribute"].lower() == "objectguid"


def ad_inactive(raw: dict[str, Any], now: float | None = None) -> bool:
    """An Active Directory entry that may not sign in: disabled, or expired."""
    import time

    def number(name: str) -> int | None:
        v = _first_text(raw, name)
        try:
            return int(v) if v is not None else None
        except ValueError:
            return None

    uac = number("userAccountControl")
    if uac is not None and uac & AD_ACCOUNTDISABLE:
        return True
    expires = number("accountExpires")
    if expires is not None and expires not in AD_NEVER:
        return expires / 10_000_000 - _FILETIME_EPOCH < (time.time() if now is None else now)
    return False


def under_base(dn: str, base: str) -> bool:
    """Whether the DN is inside the subtree of `base` (compared as DNs, without letter case)."""
    parts, bparts = _dn_parts(dn), _dn_parts(base)
    return bool(parts and bparts) and len(parts) > len(bparts) and parts[-len(bparts):] == bparts


def in_group_base(cfg: dict[str, Any], groups: frozenset[str]) -> frozenset[str]:
    """With MAILR_LDAP_GROUP_BASE, only the groups under it: a group DN elsewhere in the tree with
    the same CN counts for nothing. Values that are no DN (group names) stay."""
    base = cfg.get("group_base") or ""
    if not base:
        return groups
    return frozenset(g for g in groups if not _dn_parts(g) or under_base(g, base))


def _entry(cfg: dict[str, Any], item: dict[str, Any]) -> Entry:
    raw = item.get("raw_attributes") or {}
    email = _first_text(raw, cfg["email_attribute"])
    if email:
        email = email.lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(email) > 320:
            log.warning("LDAP entry %s: the value of %s is not an email address and was ignored",
                        item.get("dn"), cfg["email_attribute"])
            email = None
    name = _first_text(raw, cfg["name_attribute"])
    return Entry(dn=item["dn"], ldap_id=directory_id(cfg["id_attribute"], _values(raw, cfg["id_attribute"])),
                 email=email, name=name[:200] if name else None,
                 username=_first_text(raw, cfg["username_attribute"]),
                 groups=in_group_base(cfg, frozenset(_text(v) for v in _values(raw, cfg["group_attribute"]) if _text(v))),
                 inactive=is_ad(cfg) and ad_inactive(raw))


def _entries(conn: Any) -> list[dict[str, Any]]:
    return [i for i in (conn.response or []) if i.get("type") == "searchResEntry"]


def user_filter(cfg: dict[str, Any], login: str) -> str:
    """MAILR_LDAP_USER_FILTER with the login in place, escaped (RFC 4515)."""
    from ldap3.utils.conv import escape_filter_chars

    return cfg["user_filter"].replace(LOGIN_PLACEHOLDER, escape_filter_chars(login))


def _wanted_attributes(cfg: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for name in [cfg[key] for key in _ATTRIBUTES] + (list(AD_ATTRIBUTES) if is_ad(cfg) else []):
        if name.lower() not in (a.lower() for a in out):
            out.append(name)
    return out


def active_filter(cfg: dict[str, Any]) -> str:
    """MAILR_LDAP_USER_FILTER without a login: each {login} becomes `*`, so `(uid={login})` is a
    presence test and the filter's other terms (object class, an "active only" term such as
    AD's `(!(userAccountControl:1.2.840.113556.1.4.803:=2))`) still hold. The directory check
    finds an entry only while it matches this, as a sign-in does."""
    flt = cfg["user_filter"].replace(LOGIN_PLACEHOLDER, "*").strip()
    return flt if flt.startswith("(") else f"({flt})"


class Directory:
    """One service connection (the search of a user, of nested groups, of an entry by id)."""

    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg
        self.conn: Any = None

    def __enter__(self) -> Directory:
        from ldap3.core.exceptions import LDAPException

        bad = problems(self.cfg)
        if bad:
            raise Unavailable("; ".join(bad))
        try:
            self.conn = _connection(self.cfg, _server(self.cfg), self.cfg["bind_dn"], self.cfg["bind_password"])
            _open(self.cfg, self.conn)
            bound = self.conn.bind()
        except Unavailable:
            self.__exit__()
            raise
        except (LDAPException, OSError) as e:
            self.__exit__()
            raise Unavailable(f"connection or service bind failed: {type(e).__name__}: {e}") from None
        except Exception as e:  # noqa: BLE001  nobody is let in on an error
            self.__exit__()
            raise Unavailable(f"connection or service bind failed: {type(e).__name__}") from None
        if not bound:
            why = _result_text(self.conn)
            self.__exit__()
            raise Unavailable(f"the service bind as MAILR_LDAP_BIND_DN was refused: {why}")
        return self

    def __exit__(self, *_exc: Any) -> None:
        if self.conn is not None:
            _close(self.conn)
            self.conn = None

    def find_user(self, login: str) -> Entry | None:
        """The entry of a login; None when none matches. Ambiguous for more than one."""
        from ldap3 import SUBTREE

        cfg = self.cfg
        try:
            self.conn.search(cfg["user_base"], user_filter(cfg, login), search_scope=SUBTREE,
                             attributes=_wanted_attributes(cfg), size_limit=2, time_limit=cfg["timeout"])
        except Exception as e:  # noqa: BLE001  the text can quote the filter: only its type
            raise Unavailable(f"the user search failed: {type(e).__name__}") from None
        found = _entries(self.conn)
        code = (self.conn.result or {}).get("result")
        if code not in (0, 4):  # 4: sizeLimitExceeded, the answer to size_limit=2 for more entries
            raise Unavailable(f"the user search under MAILR_LDAP_USER_BASE failed: {_result_text(self.conn)}")
        if len(found) > 1 or code == 4:
            raise Ambiguous()
        return _entry(cfg, found[0]) if found else None

    def find_id(self, ldap_id: str) -> Entry | None:
        """The entry with this stable id (the directory check), or None when it is gone."""
        from ldap3 import SUBTREE
        from ldap3.utils.conv import escape_filter_chars

        cfg = self.cfg
        attr = cfg["id_attribute"]
        if attr.lower() == "objectguid":
            try:
                value = "".join(f"\\{b:02x}" for b in uuid.UUID(ldap_id).bytes_le)
            except ValueError:
                return None
        else:
            value = escape_filter_chars(ldap_id)
        try:
            self.conn.search(cfg["user_base"], f"(&({attr}={value}){active_filter(cfg)})", search_scope=SUBTREE,
                             attributes=_wanted_attributes(cfg), size_limit=2, time_limit=cfg["timeout"])
        except Exception as e:  # noqa: BLE001
            raise Unavailable(f"the entry search failed: {type(e).__name__}") from None
        code = (self.conn.result or {}).get("result")
        if code not in (0, 4, 32):  # 32: noSuchObject
            raise Unavailable(f"the entry search failed: {_result_text(self.conn)}")
        found = [e for e in (_entry(cfg, i) for i in _entries(self.conn)) if e.ldap_id == ldap_id]
        return found[0] if len(found) == 1 else None

    def nested_groups(self, entry: Entry) -> frozenset[str]:
        """The DNs of every group the entry is in, directly or through other groups."""
        from ldap3 import NO_ATTRIBUTES, SUBTREE
        from ldap3.utils.conv import escape_filter_chars

        cfg = self.cfg
        flt = f"(member:{MATCHING_RULE_IN_CHAIN}:={escape_filter_chars(entry.dn)})"
        try:
            self.conn.search(cfg["group_base"] or cfg["user_base"], flt, search_scope=SUBTREE,
                             attributes=NO_ATTRIBUTES, time_limit=cfg["timeout"])
        except Exception as e:  # noqa: BLE001
            raise Unavailable(f"the nested group search failed: {type(e).__name__}") from None
        if (self.conn.result or {}).get("result") != 0:
            raise Unavailable(f"the nested group search failed: {_result_text(self.conn)}")
        return in_group_base(cfg, frozenset(i["dn"] for i in _entries(self.conn) if i.get("dn")))

    def with_groups(self, entry: Entry) -> Entry:
        if self.cfg["nested_groups"]:
            entry.groups = entry.groups | self.nested_groups(entry)
        return entry


def check_password(cfg: dict[str, Any], entry: Entry, password: str) -> bool:
    """Bind as the entry with the password, on a connection of its own. True only for a
    successful bind with a password that is not empty."""
    if not password or not entry.dn:
        return False
    conn = None
    try:
        conn = _connection(cfg, _server(cfg), entry.dn, password)
        _open(cfg, conn)
        accepted = conn.bind()
    except Unavailable:
        raise
    except Exception as e:  # noqa: BLE001  only the type: the text could hold the DN and more
        raise Unavailable(f"the user bind could not be sent: {type(e).__name__}") from None
    else:
        if not accepted:
            # Active Directory names the cause (data 52e wrong password, 775 locked, 533 disabled).
            log.info("LDAP bind refused for %s: %s", entry.dn, _result_text(conn))
        return bool(accepted)
    finally:
        if conn is not None:
            _close(conn)


# ---------------------------------------------------------------- groups


def _dn_parts(value: str) -> tuple[tuple[str, str], ...]:
    """A DN as comparable (type, value) pairs: lower case, escapes resolved, no optional spaces.
    Empty when the text is not a DN. `\\,` and `\\2C` are a comma inside a value."""
    parts: list[tuple[str, str]] = []
    current, equals, i = bytearray(), None, 0
    t = str(value or "").strip()

    def close() -> bool:
        if equals is None:
            return False
        kind = current[:equals].decode("utf-8", errors="replace").strip().lower()
        val = current[equals + 1:].decode("utf-8", errors="replace").strip().lower()
        parts.append((kind, val))
        return bool(kind)

    while i < len(t):
        ch = t[i]
        if ch == "\\" and i + 1 < len(t):
            pair = t[i + 1:i + 3]
            if len(pair) == 2 and all(c in "0123456789abcdefABCDEF" for c in pair):
                current += bytes.fromhex(pair)
                i += 3
            else:
                current += t[i + 1].encode("utf-8")
                i += 2
            continue
        if ch == ",":
            if not close():
                return ()
            current, equals = bytearray(), None
        else:
            if ch == "=" and equals is None:
                equals = len(current)
            current += ch.encode("utf-8")
        i += 1
    if not close():
        return ()
    return tuple(parts)


def _dn_key(value: str) -> Any:
    return _dn_parts(value) or str(value or "").strip().lower()


def _unescape(value: str) -> str:
    out, i = bytearray(), 0
    while i < len(value):
        if value[i] == "\\" and i + 1 < len(value):
            pair = value[i + 1:i + 3]
            if len(pair) == 2 and all(c in "0123456789abcdefABCDEF" for c in pair):
                out += bytes.fromhex(pair)
                i += 3
                continue
            out += value[i + 1].encode("utf-8")
            i += 2
            continue
        out += value[i].encode("utf-8")
        i += 1
    return out.decode("utf-8", errors="replace").strip()


def group_name(value: str) -> str:
    """The name Mailr records for a group: the value of the first part of its DN, as the directory
    spells it (cn=Staff,ou=groups,... gives Staff); a value that is no DN as it is."""
    t = str(value or "").strip()
    if not _dn_parts(t):
        return t
    first = re.split(r"(?<!\\),", t, maxsplit=1)[0]
    return _unescape(first.split("=", 1)[1])


def in_groups(member_of: Any, configured: Any) -> bool:
    """Whether a group DN in `member_of` is named in `configured`: a full DN (it has an `=`) or
    the group's CN. Letter case is ignored."""
    dns = {_dn_key(dn) for dn in member_of}
    names = {group_name(dn).lower() for dn in member_of}
    for wanted in configured:
        if "=" in wanted:
            if _dn_key(wanted) in dns:
                return True
        elif wanted.strip().lower() in names:
            return True
    return False


def is_allowed(cfg: dict[str, Any], entry: Entry) -> bool:
    """May the entry have an account: not disabled or expired in Active Directory, and in one of
    MAILR_LDAP_ALLOWED_GROUPS when they are set."""
    if entry.inactive:
        return False
    return not cfg["allowed_groups"] or in_groups(entry.groups, cfg["allowed_groups"])


def names_of(entry: Entry) -> list[str]:
    return sorted({n for n in (group_name(g) for g in entry.groups) if n})


# ---------------------------------------------------------------- the directory in a thread


def _find(cfg: dict[str, Any], login: str) -> Entry | None:
    with Directory(cfg) as d:
        e = d.find_user(login)
        return d.with_groups(e) if e is not None else None


async def find(cfg: dict[str, Any], login: str) -> Entry | None:
    """The entry of a login, with its groups (nested ones too with MAILR_LDAP_NESTED_GROUPS)."""
    return await asyncio.to_thread(_find, cfg, login)


async def bind(cfg: dict[str, Any], entry: Entry, password: str) -> bool:
    return await asyncio.to_thread(check_password, cfg, entry, password)


# ---------------------------------------------------------------- one sign-in


@dataclass
class Outcome:
    """A sign-in's result: the account, or the refusal (an i18n error code and status)."""
    user: Any = None
    code: str | None = None
    status: int = 401
    reason: str = ""
    # The counts of the entry's own sign-in budget (`entry_budget`), taken back on a success.
    taken: list[int] = field(default_factory=list)


WRONG = "auth.wrong_credentials"


def entry_key(entry: Entry) -> str:
    """The key of an entry's sign-in budget: its stable id, else its DN."""
    return "ldap:" + (entry.ldap_id or entry.dn.strip()).lower()


async def entry_budget(db: AsyncSession, entry: Entry, known: str | None = None) -> list[int]:
    """Count a password guess against the entry itself, before the bind (core/throttle.py): every
    login that finds the entry (uid, mail, sAMAccountName, UPN) shares one budget, so typing
    another form of the login gives no more guesses. A known client (its key) is checked against
    its own bucket, as for the typed login. Raises 429 when the budget is used up."""
    from mailr.core import throttle

    key = entry_key(entry)
    own = [(throttle.LOGIN_PER_KNOWN_CLIENT, (known, key))] if known else []
    every = [(throttle.LOGIN_PER_ACCOUNT, (key,))]
    return await throttle.attempt(db, own or every, own + every)


async def sign_in(db: AsyncSession, login: str, password: str, *, known: str | None = None) -> Outcome:
    """Check a login and password against the directory (see the module docstring). A refusal
    before the directory accepted the password is "wrong email or password"; the reasons after
    it (groups, account) are named. The caller has counted the attempt, and commits."""
    cfg = config()
    login = (login or "").strip()
    if not password:
        return Outcome(code=WRONG, reason="empty_password")
    if not login or len(login) > MAX_LOGIN_LENGTH:
        return Outcome(code=WRONG, reason="unknown_account")
    try:
        entry = await find(cfg, login)
        if entry is None:
            return Outcome(code=WRONG, reason="unknown_account")
        taken = await entry_budget(db, entry, known)
        if not await bind(cfg, entry, password):
            return Outcome(code=WRONG, reason="bad_password")
    except Ambiguous:
        log.warning("LDAP sign-in refused: MAILR_LDAP_USER_FILTER matched more than one entry for the typed "
                    "login; the filter must match one entry per login")
        return Outcome(code=WRONG, reason="ambiguous")
    except Unavailable as e:
        log.error("LDAP sign-in could not be checked: %s", e)
        return Outcome(code="auth.directory_unavailable", status=503, reason="unavailable")
    if not entry.ldap_id:
        log.error("LDAP sign-in refused for %s: the entry has no usable value of %s (MAILR_LDAP_ID_ATTRIBUTE)",
                  entry.dn, cfg["id_attribute"])
        return Outcome(code=WRONG, reason="no_id")
    # From here the directory has accepted the password.
    out = await account_for(db, cfg, entry)
    out.taken = taken
    return out


async def account_for(db: AsyncSession, cfg: dict[str, Any], entry: Entry) -> Outcome:
    """The account of an entry the directory let in: found, joined or made; groups and role."""
    from mailr.core import idp
    from mailr.models import User

    user = (await db.execute(select(User).where(User.ldap_id == entry.ldap_id))).scalar_one_or_none()
    how = "linked" if user is not None else "none"
    if user is None and entry.email:
        user = (await db.execute(select(User).where(func.lower(User.email) == entry.email))).scalar_one_or_none()
        how = "email" if user is not None else "none"

    if entry.inactive:
        log.warning("LDAP sign-in refused for %s: the account is disabled or expired in Active Directory", entry.dn)
        return Outcome(user=user, code=WRONG, reason="inactive")
    if not is_allowed(cfg, entry):
        log.warning("LDAP sign-in refused for %s: none of its %d groups is in MAILR_LDAP_ALLOWED_GROUPS",
                    entry.dn, len(entry.groups))
        if user is not None:
            await idp.audit_refusal(user.id, "auth.ldap.refused", {"reason": "group_not_allowed"})
        return Outcome(user=user, code="auth.group_not_allowed", status=403, reason="group_not_allowed")
    if user is not None and user.disabled:
        if not (user.directory_disabled and how == "linked"):
            return Outcome(user=user, code=WRONG, reason="disabled")
        # Turned off by the directory check, and let in by the directory again: back on.
        await enable_again(db, user)

    if how == "email":
        assert user is not None
        why = link_refusal(cfg, user)
        if why:
            log.warning("LDAP sign-in refused for %s: user %s has the entry's email and was not joined: %s",
                        entry.dn, user.id, why)
            await idp.audit_refusal(user.id, "auth.ldap.refused", {"reason": why})
            code = "auth.admin_not_joined" if why == "admin_account" else "auth.linked_to_other_signin"
            return Outcome(user=user, code=code, status=403, reason=why)
        await link(db, user, entry)
    elif how == "none":
        if not cfg["auto_register"]:
            log.info("LDAP sign-in refused for %s: no Mailr account and MAILR_LDAP_AUTO_REGISTER is false", entry.dn)
            return Outcome(code="auth.no_account", status=403, reason="registration_closed")
        if not entry.email:
            log.warning("LDAP sign-in refused for %s: the entry has no email address (%s), which a new Mailr "
                        "account needs", entry.dn, cfg["email_attribute"])
            return Outcome(code="auth.directory_no_email", status=403, reason="no_email")
        user = await create(db, entry)
    else:
        assert user is not None
        if entry.name and entry.name != user.name:
            user.name = entry.name
        if entry.email and entry.email != user.email.lower():
            # The address is the account's mail store login: it stays (the directory's is logged).
            log.info("LDAP: the entry %s of user %s has another email address; the account's was kept",
                     entry.dn, user.id)
    await apply_groups(db, cfg, user, entry)
    return Outcome(user=user)


def link_refusal(cfg: dict[str, Any], user: Any) -> str | None:
    """Why an account found by email is not joined to the entry; None when it can be."""
    from mailr.core import idp

    if not cfg["link_by_email"]:
        return "link_by_email_off"
    if user.role == "admin" or idp.is_bootstrap_admin(user):
        # An administrator's account is never taken over by whoever has its address in the directory.
        return "admin_account"
    if user.ldap_id:
        return "linked_to_other_entry"
    if user.oidc_sub:
        # A directory sign-in would be a second way in, around the identity provider.
        return "linked_to_sso"
    if not user.email_verified:
        return "signup_unverified"
    return None


async def end_access(db: AsyncSession, user: Any) -> dict[str, Any]:
    """Everything from before a join to the directory ends: the holder of the account may not be
    the person of the entry. The local password goes; sessions end; API tokens, push targets,
    the IMAP password and the calendar apps' app passwords stop working
    (core/account_state.end_prior_access)."""
    from mailr.core import account_state

    return await account_state.end_prior_access(db, user)


async def link(db: AsyncSession, user: Any, entry: Entry) -> None:
    from mailr import i18n
    from mailr.core import idp

    user.ldap_id = entry.ldap_id
    ended = await end_access(db, user)
    if entry.name:
        user.name = entry.name
    await idp.audit_user(db, user.id, "auth.ldap.linked", {k: v for k, v in ended.items() if isinstance(v, int)})
    await idp.directory_notice(db, user.id, "ldap_linked", i18n.msg("activity.idp.ldap_linked"), {"source": "ldap"})
    log.info("LDAP: user %s was joined to the directory entry %s; its local password, sessions and API tokens "
             "were removed", user.id, entry.dn)


async def create(db: AsyncSession, entry: Entry) -> Any:
    from mailr.core import idp, onboarding
    from mailr.core.users import create_user

    assert entry.email
    user = await create_user(db, entry.email, entry.name or entry.username or "", password=None, email_verified=True)
    user.ldap_id = entry.ldap_id
    onboarding.mark_new(user)
    await idp.audit_user(db, user.id, "auth.ldap.created", {})
    log.info("LDAP: user %s was created for the directory entry %s", user.id, entry.dn)
    return user


async def apply_groups(db: AsyncSession, cfg: dict[str, Any], user: Any, entry: Entry) -> None:
    from mailr.core import access, idp

    await access.record_idp_groups(db, user, names_of(entry), source="ldap")
    if cfg["admin_groups"]:
        await idp.set_admin_from_membership(db, user, in_groups(entry.groups, cfg["admin_groups"]),
                                            source="ldap_groups", setting="MAILR_LDAP_ADMIN_GROUPS")


# ---------------------------------------------------------------- the directory check


async def enable_again(db: AsyncSession, user: Any) -> None:
    """Turn on an account that the directory check turned off (never one an admin turned off)."""
    from mailr import i18n
    from mailr.core import account_state, idp

    if not (user.disabled and user.directory_disabled):
        return
    await account_state.set_disabled(db, user, False)
    user.directory_disabled = False
    await idp.directory_notice(db, user.id, "disabled", i18n.msg("activity.idp.directory_enabled"),
                               {"disabled": False, "source": "ldap"})
    log.info("LDAP: user %s was turned on again: its directory entry may sign in", user.id)


async def _disable(db: AsyncSession, user: Any, why: str) -> bool:
    """Turn off an account whose entry is gone or outside the allowed groups. Never the last
    enabled administrator or the bootstrap administrator. True when it was turned off."""
    from mailr import i18n
    from mailr.core import account_state, idp

    if user.role == "admin" and (idp.is_bootstrap_admin(user) or await idp.other_enabled_admins(db, user) == 0):
        log.warning("LDAP directory check: user %s is %s but is the last enabled or the bootstrap administrator; "
                    "the account stays on", user.id, why)
        return False
    await account_state.set_disabled(db, user, True)
    user.directory_disabled = True
    key = "activity.idp.directory_gone" if why == "gone" else "activity.idp.directory_not_allowed"
    await idp.directory_notice(db, user.id, "disabled", i18n.msg(key), {"disabled": True, "source": "ldap",
                                                                          "reason": why})
    await idp.audit_user(db, user.id, "auth.ldap.disabled", {"reason": why}, actor="directory")
    log.info("LDAP directory check: user %s was turned off (%s)", user.id, why)
    return True


def _look_up(cfg: dict[str, Any], ids: list[str]) -> dict[str, Entry | None]:
    with Directory(cfg) as d:
        out: dict[str, Entry | None] = {}
        for i in ids:
            e = d.find_id(i)
            out[i] = d.with_groups(e) if e is not None else None
        return out


# The skipped reasons of the directory check (`sync`), in its result and in STATUS_KEY.
SKIP_UNAVAILABLE = "directory unavailable"
SKIP_NONE_FOUND = "no entry found"
SKIP_ALL_OFF = "every account would be turned off"
SKIP_NO_GROUPS = "no groups read"
GUARD_SKIPS = (SKIP_NONE_FOUND, SKIP_ALL_OFF, SKIP_NO_GROUPS)
# The last directory check's outcome (instance_settings), for Admin → Diagnostics (core/health.py).
STATUS_KEY = "directory_check"


async def _record(db: AsyncSession, result: dict[str, int | str]) -> None:
    """Keep the outcome of this check for Admin → Diagnostics (core/health.check_directory). Part
    of the caller's transaction; never raises."""
    import json
    from datetime import UTC, datetime

    value = {"at": datetime.now(UTC).replace(microsecond=0).isoformat(), **result}
    try:
        async with db.begin_nested():
            await db.execute(text(
                "INSERT INTO instance_settings (key, value, updated_at) VALUES (:k, CAST(:v AS jsonb), now()) "
                "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now()"),
                {"k": STATUS_KEY, "v": json.dumps(value)})
    except Exception as e:  # noqa: BLE001  bookkeeping must not stop the check
        log.debug("could not record the directory check: %s", type(e).__name__)


async def _skip(db: AsyncSession, why: str, detail: str) -> dict[str, int | str]:
    log.error("LDAP directory check: %s; nothing was changed", detail)
    await db.rollback()
    out: dict[str, int | str] = {"skipped": why}
    await _record(db, out)
    await db.commit()
    return out


async def sync(db: AsyncSession, user_ids: list[int] | None = None) -> dict[str, int | str]:
    """The directory check: read the entry of every directory account again. Groups and the
    admin role follow (core/access.record_idp_groups, the last-admin guard); an account whose
    entry is gone or outside MAILR_LDAP_ALLOWED_GROUPS is turned off the way an administrator
    turns it off (core/account_state), and one the check turned off whose entry may sign in again
    is turned on. Accounts that are not joined to the directory are never touched.

    Nothing changes, and the reason goes to the log and to Admin → Diagnostics, when:
    - the directory cannot be asked;
    - two or more accounts are checked and none of the entries is found (a wrong base);
    - every account that is on would be turned off, one account alone included (a wrong base or
      id attribute, a misspelt MAILR_LDAP_ALLOWED_GROUPS);
    - a group rule (MAILR_LDAP_ALLOWED_GROUPS or MAILR_LDAP_ADMIN_GROUPS) is set and no entry
      found has any group (the bind account cannot read the group attribute).
    Without a group rule, entries that all come without groups leave the recorded groups as they
    are when some account has groups recorded: the rest of the check still runs. Commits."""
    from mailr.core import account_state
    from mailr.models import User

    if not enabled():
        return {"skipped": "LDAP sign-in is off"}
    cfg = config()
    q = select(User).where(User.ldap_id.is_not(None)).order_by(User.id)
    if user_ids is not None:  # tests: only these accounts
        q = q.where(User.id.in_(user_ids))
    users = list((await db.execute(q)).scalars())
    if not users:
        return {"accounts": 0}
    try:
        found = await asyncio.to_thread(_look_up, cfg, [str(u.ldap_id) for u in users])
    except Unavailable as e:
        return await _skip(db, SKIP_UNAVAILABLE, f"the directory could not be asked: {e}")
    if len(users) >= 2 and all(found.get(str(u.ldap_id)) is None for u in users):
        return await _skip(db, SKIP_NONE_FOUND, f"none of the {len(users)} directory accounts was found under "
                           "MAILR_LDAP_USER_BASE (check MAILR_LDAP_USER_BASE and MAILR_LDAP_ID_ATTRIBUTE)")
    entries = [e for e in found.values() if e is not None]
    no_groups = bool(entries) and not any(e.groups for e in entries)
    if no_groups and (cfg["allowed_groups"] or cfg["admin_groups"]):
        return await _skip(db, SKIP_NO_GROUPS, f"none of the {len(entries)} entries found has a group in "
                           f"{cfg['group_attribute']} (MAILR_LDAP_GROUP_ATTRIBUTE); the service account may not "
                           "be allowed to read it, so MAILR_LDAP_ALLOWED_GROUPS and MAILR_LDAP_ADMIN_GROUPS "
                           "cannot be applied")

    def allowed(u: Any) -> bool:
        entry = found.get(str(u.ldap_id))
        return entry is not None and is_allowed(cfg, entry)

    on = [u for u in users if not u.disabled]
    if on and not any(allowed(u) for u in on):
        return await _skip(db, SKIP_ALL_OFF, f"all {len(on)} directory accounts that are on would be turned off "
                           "(check MAILR_LDAP_USER_BASE, MAILR_LDAP_ID_ATTRIBUTE and MAILR_LDAP_ALLOWED_GROUPS); "
                           "an administrator can turn accounts off in Admin → Users")
    keep_groups = no_groups and any(u.idp_groups for u in users)
    if keep_groups:
        log.warning("LDAP directory check: none of the %d entries found has a group in %s; the recorded groups "
                    "were kept", len(entries), cfg["group_attribute"])
    stats: dict[str, int | str] = {"accounts": len(users), "disabled": 0, "enabled": 0}
    off = on_again = 0
    changed = []
    for u in users:
        entry = found.get(str(u.ldap_id))
        if entry is not None:
            if not keep_groups:
                await apply_groups(db, cfg, u, entry)
            if entry.name and entry.name != u.name:
                u.name = entry.name
        ok = allowed(u)
        if not ok and not u.disabled:
            if await _disable(db, u, "gone" if entry is None else "not_allowed"):
                off += 1
                changed.append(u)
        elif ok and u.disabled and u.directory_disabled:
            await enable_again(db, u)
            on_again += 1
            changed.append(u)
    stats.update(disabled=off, enabled=on_again)
    if keep_groups:
        stats["groups"] = "kept"
    await _record(db, stats)
    await db.commit()
    for u in changed:
        try:
            await account_state.after_commit(u)
        except Exception as e:  # noqa: BLE001  the phone reconcile repeats it
            log.warning("LDAP directory check: phone access of user %s not updated: %s", u.id, type(e).__name__)
    log.info("LDAP directory check: %(accounts)s accounts, %(disabled)s turned off, %(enabled)s turned on", stats)
    return stats
