# LDAP sign-in

With LDAP sign-in, people sign in to Mailr with the username or email address and the password of their entry in an LDAP directory or Active Directory. The password is checked by the directory at each sign-in, on the web, in the Mailr app and in the Notes app. No copy of it is kept in Mailr.

The settings and the rules are the same as for Speakr's LDAP sign-in, with `MAILR_` in front of each name, so both apps can use one directory in the same way.

## Before you choose LDAP

Single sign-on through an identity provider ([Sign-in and OIDC](sign-in.md)) is the better choice when one is available, such as Keycloak, Authentik or Microsoft Entra ID in front of the directory:

- With single sign-on, the password is typed only at the provider. With LDAP, the password is typed into Mailr and sent from Mailr to the directory.
- Two-factor sign-in, passkeys and the provider's lockout rules apply to single sign-on. LDAP checks only the password.
- The phone apps sign in once through the provider's page and keep their session; with LDAP, the password is typed into the app.

LDAP sign-in suits a directory without an identity provider, such as Samba or OpenLDAP in a small office, or lldap at home.

## Set up

In `.env`:

```ini
MAILR_LDAP_ENABLED=true
MAILR_LDAP_URL=ldaps://dc1.example.com
MAILR_LDAP_BIND_DN=cn=mailr-reader,ou=service,dc=example,dc=com
MAILR_LDAP_BIND_PASSWORD=...
MAILR_LDAP_USER_BASE=ou=people,dc=example,dc=com
# MAILR_LDAP_ALLOWED_GROUPS=staff;family
# MAILR_LDAP_ADMIN_GROUPS=mailr-admins
# MAILR_LDAP_AUTO_REGISTER=true
```

Then restart with `docker compose up -d` and check the settings against the directory:

```sh
docker compose exec app mailr ldap-check            # the service bind
docker compose exec app mailr ldap-check ada        # the entry of one login, its groups and its account
```

No password is asked for or printed. At start, one line in the log states the server, the user base and which rules are on; a setting that stops LDAP sign-in is reported there and by `mailr check-config`.

For Active Directory:

```ini
MAILR_LDAP_USER_FILTER=(&(objectClass=user)(|(sAMAccountName={login})(userPrincipalName={login})(mail={login})))
MAILR_LDAP_ID_ATTRIBUTE=objectGUID
MAILR_LDAP_USERNAME_ATTRIBUTE=sAMAccountName
MAILR_LDAP_NAME_ATTRIBUTE=displayName
MAILR_LDAP_NESTED_GROUPS=true
```

The service account needs read access to the people and to their group attribute, nothing more.

## Settings

| Variable | Default | Description |
|---|---|---|
| `MAILR_LDAP_ENABLED` | `false` | Check passwords against the directory. |
| `MAILR_LDAP_URL` | empty | `ldaps://host[:port]`, or `ldap://host[:port]` with StartTLS. |
| `MAILR_LDAP_START_TLS` | `false` | Secure an `ldap://` connection with StartTLS before anything is sent. |
| `MAILR_LDAP_TLS_VERIFY` | `true` | Check the server's certificate against its host name. Off only for a test directory. |
| `MAILR_LDAP_CA_CERT_PATH` | empty | A CA certificate file, for a directory with a certificate from an internal CA. |
| `MAILR_LDAP_ALLOW_PLAINTEXT` | `false` | Accept `ldap://` without StartTLS. Passwords then cross the network unencrypted. |
| `MAILR_LDAP_BIND_DN` | empty | The service account that searches the directory. |
| `MAILR_LDAP_BIND_PASSWORD` | empty | Its password. |
| `MAILR_LDAP_USER_BASE` | empty | The subtree with the people. |
| `MAILR_LDAP_USER_FILTER` | `(\|(uid={login})(mail={login}))` | The search for a login. `{login}` is the typed login, escaped. It must match one entry. |
| `MAILR_LDAP_ID_ATTRIBUTE` | `entryUUID` | The entry's stable id. `objectGUID` for Active Directory. |
| `MAILR_LDAP_EMAIL_ATTRIBUTE` | `mail` | The email address. |
| `MAILR_LDAP_NAME_ATTRIBUTE` | `cn` | The display name. |
| `MAILR_LDAP_USERNAME_ATTRIBUTE` | `uid` | The username. |
| `MAILR_LDAP_GROUP_ATTRIBUTE` | `memberOf` | The entry's groups. |
| `MAILR_LDAP_GROUP_BASE` | empty | The subtree of the groups. When set, only groups under it count, also in `memberOf`; empty means the user base for nested groups, and every group. |
| `MAILR_LDAP_ALLOWED_GROUPS` | empty | Groups whose members may sign in. Empty means every entry the filter finds. |
| `MAILR_LDAP_ADMIN_GROUPS` | empty | Groups whose members are administrators. |
| `MAILR_LDAP_NESTED_GROUPS` | `false` | Count membership through nested groups (Active Directory). |
| `MAILR_LDAP_AUTO_REGISTER` | `false` | Create a Mailr account at a person's first directory sign-in. |
| `MAILR_LDAP_LINK_BY_EMAIL` | `false` | Join an existing Mailr account with the entry's email address to the entry. An administrator's account is never joined this way. |
| `MAILR_LDAP_TIMEOUT` | `10` | Seconds to wait for the directory. |
| `MAILR_LDAP_SYNC_MINUTES` | `60` | Minutes between [directory checks](#the-directory-check); `0` means never. |

Groups in `MAILR_LDAP_ALLOWED_GROUPS` and `MAILR_LDAP_ADMIN_GROUPS` are separated by semicolons, since a DN has commas. Each is a full DN (`cn=staff,ou=groups,dc=example,dc=com`) or the group's name (`staff`). Letter case is ignored.

A name without a DN matches any group of that name, in any part of the directory, including a group that someone with write access to another subtree creates. Give the administrator groups as full DNs, or set `MAILR_LDAP_GROUP_BASE` to the subtree of the groups: a warning is shown at start for an administrator group given as a name only.

## How a sign-in is checked

1. The local password of a Mailr account with that email address is tried first, so an administrator with a local password can always sign in. A password that is empty is refused at once.
2. The attempt is counted in Mailr's sign-in limits before the directory is asked, so guesses are stopped before they reach the directory's own lockout.
3. The user base is searched with the filter, as the service account. Exactly one entry must match.
4. The attempt is counted once more against the entry itself, so every form of the login (the username, the email address, a user principal name) shares one limit.
5. An Active Directory entry that is turned off or expired (below) is refused as "Wrong username or password".
6. The typed password is checked by a bind as that entry, on a connection of its own.
7. The groups are read: the entry's `memberOf` values, and with nested groups every group the entry is in through other groups.
8. With `MAILR_LDAP_ALLOWED_GROUPS`, an entry outside the groups is refused with "not in a group that may use Mailr".
9. The account is found, joined or created (below). Its groups are recorded, and with `MAILR_LDAP_ADMIN_GROUPS` its role follows the groups.

Before the directory has accepted the password, every refusal is "Wrong username or password", the same for an entry that does not exist. When the directory cannot be reached, the sign-in is refused with "The directory could not check the password".

## Accounts

- **Found by id.** After the first sign-in, the account is joined to the entry's stable id. A renamed entry, or one with a new email address, signs in to the same account. The name follows the directory; the email address stays, since it is the account's mail address.
- **Joined by email.** With `MAILR_LDAP_LINK_BY_EMAIL=true` (off by default), an existing account with the entry's email address is joined at its first directory sign-in. Turn it on only when nobody can set their own email address in the directory: such a person could otherwise take over the Mailr account that has that address. An administrator's account (and the account of `MAILR_BOOTSTRAP_ADMIN_EMAIL`) is never joined by email: the sign-in is refused with "This email address is an administrator's account, which is never joined by email", and the reason is logged. Everything from before the join ends: the local password is removed, every session is signed out, and API tokens, push notifications, the IMAP password and the calendar apps' app passwords stop working. The holder of the account before the join may not be the person in the directory. The join is shown in the account's activity.
- **Not joined.** With `MAILR_LDAP_LINK_BY_EMAIL=false`, an administrator adds the directory account under **Settings → Admin → Users** only for a person without one; an existing account is not joined. An account joined to single sign-on, an account joined to another entry, and an account made through self-service sign-up with an unverified address are never joined by email. The sign-in is refused with "This Mailr account is linked to a different sign-in", and the reason is logged.
- **Created.** With `MAILR_LDAP_AUTO_REGISTER=true`, a person without an account gets one at the first sign-in. The entry needs an email address for this. Without auto-register, such a person sees "No Mailr account for this user", and an administrator adds the account under **Settings → Admin → Users**; it is joined at the next sign-in.

While LDAP sign-in is on, a directory account has no local password: **Change password** is replaced by a note in the person's settings, **Reset password** is not offered to administrators, and `mailr set-password` refuses the account. The password is changed in the directory.

Groups and roles follow the same rules as for single sign-on ([Groups from the provider](sign-in.md#groups-from-the-provider)): the groups are recorded as their names (`cn=Staff,ou=groups,...` is the group `Staff`), matched to [access policies](access.md) without regard to case, used for group calendars, and not changed by hand. The administrator role is never taken from the last enabled administrator.

## The directory check

Every `MAILR_LDAP_SYNC_MINUTES` minutes (60 by default; `0` turns the check off), the entry of each directory account is read again. The entry is searched by its id together with `MAILR_LDAP_USER_FILTER`, with `{login}` replaced by `*`, so an entry that no longer matches the filter (a filter on an object class, or on an attribute that marks people who may sign in) counts as gone. In Active Directory (`MAILR_LDAP_ID_ATTRIBUTE=objectGUID`), an entry with the "account disabled" flag in `userAccountControl`, or with an `accountExpires` date in the past, counts as gone too.

- The groups and the administrator role follow the directory, with the same rules as at a sign-in. The last enabled administrator keeps the role.
- An account whose entry is gone, or whose entry is outside `MAILR_LDAP_ALLOWED_GROUPS`, is turned off, in the same way as an administrator turns it off under **Settings → Admin → Users**. The reason is shown in the person's activity.
- An account that the check turned off is turned on again when its entry may sign in again, at the next check or at the person's next sign-in. An account that an administrator turned off is never turned on by the check.
- Accounts that are not joined to the directory are never touched. The last enabled administrator and the account of `MAILR_BOOTSTRAP_ADMIN_EMAIL` are never turned off.
- Nothing is changed, and the reason is logged as an error and shown under **Settings → Admin → Diagnostics** (the **Directory check (LDAP)** row), when:
    - the directory cannot be reached;
    - none of the entries is found, with two or more accounts (a wrong user base, for example);
    - every account that is on would be turned off, also when there is only one (a misspelt group in `MAILR_LDAP_ALLOWED_GROUPS`, for example);
    - no entry has any group while `MAILR_LDAP_ALLOWED_GROUPS` or `MAILR_LDAP_ADMIN_GROUPS` is set (a service account that may not read the group attribute, for example).
- Without a group rule, when no entry has any group, the groups recorded before are kept and the check goes on.
- An account turned off by the check is marked **Turned off by the directory or the sign-in provider** under **Settings → Admin → Users**. What is kept and what ends while an account is off: [Turning an account off](users.md#turning-an-account-off).

## LDAP and single sign-on together

Both can be on. Each account uses one of them:

- An account joined to single sign-on signs in only through the provider: it is never joined to a directory entry.
- A directory account signs in only with the directory password: single sign-on with the same email address is refused with "This Mailr account is linked to a different sign-in".
- When the identity provider reads the same directory (Keycloak's user federation, Authentik's LDAP source), use single sign-on for everyone and leave LDAP sign-in off. LDAP sign-in is then only useful for a device or an app that cannot open the provider's page.

With `MAILR_LOCAL_LOGIN=false` and LDAP sign-in on, the password form stays on the sign-in page for directory passwords, and local passwords are no longer accepted.

## Mailr and Speakr on one directory

Speakr's LDAP settings have the same names without `MAILR_`. With the same values in both apps (the URL, the filter, the id attribute, the allowed and administrator groups), a person signs in to both with the same username and password, is in the same groups, and is an administrator of both or of neither. Speakr's `LDAP_AUTO_REGISTER` is on by default and Mailr's is off; set them the same way.
