# Sign-in and OIDC

Mailr has three ways to sign in: its own email and password, single sign-on with any OIDC provider, and the password of an LDAP directory ([LDAP sign-in](ldap.md)). They can be enabled together.

## Email and password

With `MAILR_LOCAL_LOGIN=true` (the default), people can sign in with email and password. Passwords must have at least 10 characters.

- People cannot create their own accounts. Add users yourself, or send an invite.
- Users change their own password under **Settings → You → Sign-in**. With a new password, every other session is signed out and every API token is revoked. Unless the user unticks **Also sign out mail and calendar apps**, the IMAP password is replaced with a new secret that is not shown to anyone, and the calendar apps' app passwords are deleted.
- Users who sign in with single sign-on use **Sign out everywhere** there: the same, without a password change.
- An account joined to single sign-on signs in through the provider. Only an administrator's account also signs in with its Mailr password, so an administrator can still get in while the provider is down. Anyone else is refused with "This account signs in with single sign-on, not with a password", on the web and in the phone apps; the refusal is shown only after a correct password. A Mailr password is removed when an account that is not an administrator's is joined to single sign-on.
- An administrator resets a password under **Settings → Admin → Users**, or with `mailr set-password`. After a reset, the user's sessions are signed out, their API tokens are revoked, their push notification targets are removed, and their mail and calendar apps are signed out too. The same applies to a password set with `PATCH /api/v1/admin/users/{uid}`.
- Failed sign-ins are counted per network address, per address and account, and per account, and after too many in 15 minutes, "too many attempts" is shown for a while. The counts are shared across every server worker. The response time is the same for a wrong email and a wrong password.
- Each attempt is counted before its password is checked, so the limit cannot be passed by many guesses sent at the same moment; after a successful sign-in, its count is taken back. An IPv6 client is counted by its /64 network, since a whole /64 is usually assigned to one host. Passwords are checked in a worker thread, a few at a time, so the rest of the server is not slowed down by sign-in attempts.
- A person is not locked out by the per-account count on a device they signed in from before: a browser with Mailr's sign-in cookie for the account, or a network address with an open session of the account, has a count of its own (10 failures in 15 minutes). Strangers who fill the per-account count therefore do not lock the owner out of known devices. On a new device and a new network, the owner must still wait or sign in with single sign-on. After a password change, an administrator's password reset or **Sign out everywhere**, this exception ends for every browser used to sign in before: each browser counts as a new device until the next sign-in from it.

## Single sign-on (OIDC)

Pocket ID, Authentik, Keycloak, Authelia and any other OIDC provider are supported.

1. At your provider, create a client for Mailr:
    - **Redirect URI**: `${MAILR_BASE_URL}/api/v1/auth/oidc/callback`, for example `https://mail.example.com/api/v1/auth/oidc/callback`.
    - **Scopes**: `openid email profile`, plus `groups` when groups are used ([below](#groups-from-the-provider)), and `offline_access` for the [provider check](#the-provider-check).
    - Allow PKCE.
2. Set in `.env`:

    ```ini
    MAILR_OIDC_ISSUER=https://id.example.com
    MAILR_OIDC_CLIENT_ID=mailr
    MAILR_OIDC_CLIENT_SECRET=...          # optional for public clients with PKCE
    # MAILR_OIDC_NAME=Pocket ID           # the name on the sign-in buttons
    # MAILR_OIDC_SCOPES=openid email profile groups
    # MAILR_OIDC_ALLOWED_GROUPS=staff,family
    # MAILR_OIDC_ADMIN_GROUPS=mailr-admins
    ```

3. Restart with `docker compose up -d`. A **Continue with single sign-on** button is then shown on the sign-in page. With `MAILR_OIDC_NAME` set, the button label has the provider's name instead (with `MAILR_OIDC_NAME=Pocket ID`, the label is **Continue with Pocket ID**), on the web and in the phone apps.

Account matching:

- A person who already has a Mailr account is matched by email on their first single sign-on.
- By default, only people added by an administrator can sign in. With `MAILR_OIDC_AUTO_CREATE=true`, a new person gets a Mailr account on their first sign-in. With `MAILR_OIDC_ALLOWED_DOMAINS` (comma separated, such as `example.com,example.org`), accounts are created only for addresses in those domains.
- An existing account is joined by email at single sign-on only when the address is verified at the identity provider. An account that someone created through self-service sign-up is never joined: nobody has proved ownership of the address. An administrator can mark the address as verified with `PATCH /api/v1/admin/users/{uid}` and `{"email_verified": true}`; the account is then joined at the next single sign-on.
- An account that is joined to one identity at the provider is never joined to another one by email. See [A person created again at the provider](#a-person-created-again-at-the-provider).
- An administrator's account (and the account of `MAILR_BOOTSTRAP_ADMIN_EMAIL`) is never joined by email, and never relinked. Such a sign-in is refused with "This email address is an administrator's account, which is never joined by email", and the refusal is logged and recorded in the account's audit log. Anyone who can set an address at the provider could otherwise take over the administrator's account.
- When an account is joined by email, or relinked, the access from before ends: its sessions, API tokens, push notification targets, the IMAP password and the calendar app passwords. The counts are recorded in the audit log entry of the join.

### Groups from the provider

Mailr reads the person's groups from the ID token at each single sign-on, on the web and in the phone apps. The groups decide the [access policies](access.md), the [group calendars](calendars.md#group-calendars), who may sign in and who is an administrator.

- `MAILR_OIDC_GROUPS_CLAIM` names the claim (default `groups`). The name is looked up as it is first, so a namespaced claim such as `https://example.com/groups` works, and then as a path with dots: `realm_access.roles` for Keycloak realm roles, `resource_access.<client id>.roles` for client roles.
- The claim is a list of names, or one name as a string. A string is never split at commas or spaces.
- When the ID token has no such claim, the claim is requested from the provider's userinfo endpoint with the access token of the same sign-in. Authelia sends groups only there by default. Only the groups are taken from that answer, and its subject must be the ID token's. The phone apps send the access token with the ID token for this request; Mailr does not keep it.
- A missing claim means membership in no group, once the account's groups come from the provider or a group setting below is in use. Keycloak leaves the claim out for a person in no group, so leaving the last group takes away what the groups gave. Each such sign-in is logged as a warning that names the claim.
- When the userinfo endpoint cannot be read, the sign-in is refused with "Your groups could not be read". It is never taken as "no groups".
- Microsoft Entra ID leaves the claim out for a person in too many groups and sends `_claim_names` in its place. Such a sign-in is refused, with the reason in the log. Limit the claim to the groups assigned to the application, or send app roles and set `MAILR_OIDC_GROUPS_CLAIM=roles`.

Group names match without regard to letter case wherever an administrator types them: policies, `MAILR_OIDC_ALLOWED_GROUPS`, `MAILR_OIDC_ADMIN_GROUPS` and the group of `MAILR_OIDC_AUTO_CREATE_GROUP`. A group `Staff` at the provider matches a policy named `staff`. The names are shown as the provider sends them.

### Who may sign in

With `MAILR_OIDC_ALLOWED_GROUPS` (comma separated), a single sign-on is accepted only for a person in at least one of the groups. The rule applies to every single sign-on: the web, the phone apps, a household invite, and connecting Speakr. It applies to existing accounts as well as new ones. A refused person sees "Your sign-in provider does not list you in a group that may use Mailr". Each refusal is recorded in the audit log of the account.

Keep one administrator who can sign in with a password, or make sure that the administrators are in an allowed group.

`MAILR_OIDC_AUTO_CREATE_GROUP` is the older, narrower setting: it limits which people get an account from auto-create, and an account made that way signs in only while the person stays in the group. `MAILR_OIDC_ALLOWED_GROUPS` covers both cases for every account; new installations use it instead.

### Administrators from groups

With `MAILR_OIDC_ADMIN_GROUPS` (comma separated), members of those groups are administrators, and everyone else who signs in with single sign-on is a regular user. The older `MAILR_OIDC_ADMIN_GROUP` works as before, also with several groups, and both lists count together.

- The groups are checked at every single sign-on, so a person who leaves the groups loses the administrator role at their next sign-in.
- The role is never taken from the last enabled administrator. A warning is logged instead. The account of `MAILR_BOOTSTRAP_ADMIN_EMAIL` always stays an administrator.
- Each change is recorded in the audit log (`admin.user.role_changed`, source `oidc_groups`) and shown in the person's activity.
- A password sign-in changes no role.

### A person created again at the provider

A directory account that is deleted and created again gets a new identity (subject) at the provider, with the same email address. Mailr keeps the account joined to the old identity and refuses the new one with "This Mailr account is linked to a different sign-in". There are two ways to let the person in again:

- **Unlink single sign-on** under **Settings → Admin → Users** (or `POST /api/v1/admin/users/{uid}/unlink-sso`). The person is signed out everywhere, and their API tokens, push notification targets, IMAP password and calendar app passwords end, as at a join. Mail, data, groups and a Mailr password stay. The next single sign-on with the same verified address joins the account again.
- For a move to another provider, where every account gets a new identity at once, set `MAILR_OIDC_RELINK_BY_EMAIL=true` for the time of the move. An account is then joined to the new identity when the provider has verified the address. A warning is shown at each start while the setting is on; turn it off again after the move.

When single sign-on is working, set `MAILR_LOCAL_LOGIN=false` to make it the only way in, before you expose Mailr to the internet.

### Profile pictures from the provider

When the ID token or the provider's userinfo endpoint has a `picture` claim, that picture is used as the person's account picture until they upload their own. An uploaded picture always has priority, and after **Remove** the provider's picture is not restored automatically. People choose **Use my sign-in picture** under **Settings → You → Profile → Picture** to switch back.

- The picture is fetched on the server at sign-in, from the web or the Android app. It is fetched again only when the address is different or the copy is a day old.
- The fetch is https only, at most 2 MB, and only image files. The picture is re-encoded as a 256-pixel PNG without its metadata.
- Pictures are fetched only from the issuer's own host and port. The issuer may be on the LAN, because it is configured by the administrator. A loopback address must still be listed in `MAILR_OUTBOUND_ALLOW`.
- A picture address on any other host is ignored. For a provider with pictures on a separate host, such as Google, add that host to `MAILR_OIDC_PICTURE_HOSTS`, for example `MAILR_OIDC_PICTURE_HOSTS=lh3.googleusercontent.com`. Hosts listed there must be on the public internet.
- When a sign-in is required for the picture address, the fetch is retried once with the access token of the sign-in that is running, and only on the issuer's host. The token is never stored. Android app versions before the one that sends the access token send only the ID token, so for them such a picture is shown after the next web sign-in. No sign-in is required for pictures from Pocket ID.

## When access ends

A person who leaves the organisation is removed or turned off at the identity provider or in the directory. What happens in Mailr:

| Where the access ends | What happens in Mailr |
|---|---|
| Sign-out at the provider, or an administrator ends the person's sessions there | With back-channel logout (below), the Mailr sessions opened through that single sign-on end at once. |
| The person is removed from every group in `MAILR_OIDC_ALLOWED_GROUPS` | The next single sign-on is refused. With the [provider check](#the-provider-check), the account is turned off at the next check. Without it, browser sessions end at the latest after `MAILR_OIDC_MAX_SESSION_HOURS`, and phone app sessions, API tokens and app passwords keep working until an administrator turns the account off. |
| The person is deleted or turned off at the provider | No new single sign-on is possible. With the provider check, the account is turned off at the next check. With back-channel logout, the Mailr sessions end at once. Without either, browser sessions end after `MAILR_OIDC_MAX_SESSION_HOURS`. |
| Any of the above, with neither back-channel logout nor the provider check | Browser sessions end after `MAILR_OIDC_MAX_SESSION_HOURS` (12 by default). Phone app sessions, API tokens, the IMAP password and app passwords keep working until an administrator turns the account off. |
| A directory entry is deleted, turned off in Active Directory, or leaves `MAILR_LDAP_ALLOWED_GROUPS` | The Mailr account is turned off at the next directory check ([LDAP sign-in](ldap.md#the-directory-check)). |

An account that is turned off, by an administrator, the directory check or the provider check, is signed out everywhere. While it is off:

- its API tokens and app tokens are refused, and work again when the account is turned on (they are not revoked);
- its IMAP password and all its app passwords at the mail store are paused, also the ones made outside Mailr (see [Users](users.md#turning-an-account-off));
- it gets no push notifications; its notification targets stay, except those of the ended sessions;
- its shares are inert, and no work goes out for it (see [Users](users.md#turning-an-account-off)).

Its mail and data stay, and mail sent to it is still delivered. Turning the account on again brings back the store sign-in. An account turned off by the directory check or the provider check is marked **Turned off by the directory or the sign-in provider** under **Settings → Admin → Users**; only such an account is turned on again by the checks, or by a sign-in that the directory or the provider lets in.

Security steps still revoke: a password change, an administrator's password reset and **Sign out everywhere** revoke API tokens and remove push notification targets, as described [above](#email-and-password).

### The session age

A browser session opened through single sign-on ends `MAILR_OIDC_MAX_SESSION_HOURS` hours after the sign-in at the provider (12 by default; `0` means no limit). The person is then sent to the sign-in page and signs in through the provider again, where a provider session that is still open makes it one click. The groups and the rules for who may sign in are applied again at that sign-in.

The limit applies to browser sessions only. A session of the Mailr or Notes app, opened through single sign-on in the app or handed over from the other app, keeps the length of `MAILR_SESSION_DAYS`; it ends through [back-channel logout](#back-channel-logout) and the [provider check](#the-provider-check).

### The provider check

With `MAILR_OIDC_CHECK_MINUTES` (60 by default; `0` turns it off) and `offline_access` in `MAILR_OIDC_SCOPES`, the provider is asked each hour whether every account joined to single sign-on may still sign in. This covers what the session age does not: API tokens, app passwords and phone app sessions.

- At each web single sign-on, the provider's refresh token for offline access is kept, encrypted with the account's key. A refresh token without offline access is not kept, since it ends with the provider's session.
- At each check, the refresh token of each account is used once at the provider's token endpoint. When the provider refuses it (`invalid_grant`: the person was deleted or turned off, or the offline session was ended), the account is turned off and marked, as by the directory check, and the refresh token is removed. When the provider answers, the groups of the answer are applied with the same rules as at a sign-in: `MAILR_OIDC_ALLOWED_GROUPS` turns off an account outside them, and `MAILR_OIDC_ADMIN_GROUPS` gives or takes the administrator role. An answer without a groups claim changes nothing about groups. A marked account that the provider lets in again is turned on.
- Nothing changes when the provider cannot be reached, or answers with another error. Nothing is turned off when every checked account that is on would be turned off: such an answer points at a changed client setting, not at everyone leaving. The log has an error line in both cases.
- Accounts without a refresh token (accounts that signed in only in a phone app, or before `offline_access` was requested) are skipped, and their number is logged. Until their next web sign-in, only back-channel logout and the browser session age apply to them, so a phone app session of such an account stays open.
- Each change is recorded in the audit log (`auth.oidc.disabled`) and shown in the person's activity. The last enabled administrator and the account of `MAILR_BOOTSTRAP_ADMIN_EMAIL` are never turned off by the check.
- Without `offline_access` in `MAILR_OIDC_SCOPES`, the check has nothing to check, and `mailr check-config` and the start log show a warning.

In Keycloak, `offline_access` is an optional client scope of every client, and the realm's default roles give people the `offline_access` role. Check both under the client's **Client scopes** tab and under **Realm settings → User registration → Default roles**. The offline sessions are listed under the client's **Sessions** tab. **Offline Session Idle** (30 days by default) is far longer than the check interval, so the hourly check keeps them open. In Authentik, add the `offline_access` scope mapping to the provider. In Pocket ID and Authelia, allow the `offline_access` scope for the client.

### Back-channel logout

With back-channel logout (OpenID Connect Back-Channel Logout 1.0), a sign-out at the provider, and an end of a person's sessions there by an administrator, is reported straight to Mailr. Register this address as the back-channel logout URL of Mailr's client at the provider:

```
${MAILR_BASE_URL}/api/v1/auth/oidc/backchannel-logout
```

In Keycloak it is **Backchannel logout URL** in the client's settings, with **Backchannel logout session required** on. In Authentik it is the provider's **Back-channel logout URL**. Mailr must be reachable from the provider at that address.

Each logout token is checked before anything ends: the provider's signature, the issuer, Mailr's client as the audience, a recent issue time, the logout event, and the session (`sid`) or the person (`sub`) it names. For a token with a session, the Mailr sessions opened through that single sign-on end; for a token with only the person, every session of the account ends. API tokens and app passwords stay, since the account itself stays on. A logout token must have an id (`jti`), and each one is accepted once: a replay is refused.

With several Mailr and Speakr clients at one provider, each client has its own back-channel logout URL, so after one sign-out at the provider the sessions in both apps end.

## The Android app

The server's sign-in options are read when you enter the server address in the app.

- With `MAILR_OIDC_NATIVE_CLIENT_ID` set, a single sign-on button is shown in the app. Sign-in through the button takes place at the provider in a browser tab, followed by a return to the app.
- Without the variable, sign-in is with email and password.

To set up this sign-in, create a second, **public** client at your provider (no secret, PKCE required). Add two redirect URIs to the client: `io.github.murtazanasir.mailr:/oauth2redirect` for the Mailr app and `io.github.murtazanasir.mailr.notes:/oauth2redirect` for the Notes app. These are the defaults of `MAILR_OIDC_NATIVE_REDIRECT` and `MAILR_OIDC_NATIVE_NOTES_REDIRECT`, and they match the published apps. Change them only when you build the apps with your own application id. Then set `MAILR_OIDC_NATIVE_CLIENT_ID` to the new client id. Several ids, comma separated, are allowed.

### Server-bound sign-in {#the-sign-in-is-bound-to-your-server}

The phone apps' sign-in is tied to the server address set in the app. A one-time value (the nonce), made from the server's address and a random value, is requested from the provider, and the random value is sent to Mailr with the provider's ID token. The same value is computed from Mailr's own address, `MAILR_BASE_URL`, and the sign-in is refused when the two differ. An ID token that was obtained while the app was connected to another server (a look-alike host from a planted link), or by another app with the same public client id, therefore cannot be used to sign in. Each ID token can still be used only once.

- **Other addresses of the server.** When Mailr is reached from phones through another address than `MAILR_BASE_URL`, for example a local network address, list it in `MAILR_OIDC_NATIVE_ORIGINS` (comma separated, such as `http://192.0.2.20:8025`). Otherwise sign-in through that address is refused with "this sign-in was started for another server".
- **Older app versions.** This value is not sent from app versions without the server-bound sign-in. People with those versions are asked to update the app ("this version of the app can no longer sign in"); people who are already signed in stay signed in. While phones are updated, you can set `MAILR_OIDC_NATIVE_UNBOUND=true` to allow sign-in from those versions as before. Turn the setting off again as soon as the phones are updated: while it is on, the protection above does not apply to those versions.

## Sessions

A sign-in is valid for `MAILR_SESSION_DAYS` days (30 by default), and a single sign-on in a browser for at most `MAILR_OIDC_MAX_SESSION_HOURS` hours ([above](#the-session-age)). Each user's browsers and phones are listed under **Settings → You → Devices & apps**, where any of them can be signed out. A session is valid until it expires or is signed out.

API tokens for agents are separate from sessions. See [Tokens and scopes](../agents/tokens.md).

## Speakr server

When one Speakr server with sign-in through the same identity provider is shared by the users, enter
its address in **Settings → Admin → Integrations → Speakr server**:

- The address is filled in when someone clicks **Add Speakr**.
- With **Connect Speakr when people sign in**, people who sign in to the web app with single
  sign-on are connected to that Speakr in the background and are shown a notice. The sign-in is never
  delayed by Speakr and is not blocked when Speakr cannot be reached. A person who removes the
  connection is not connected again.
- With **Keep recordings away from hosted models**, the data class of these connections is set. Each
  person can change it later.
- With **Check**, that Speakr is asked, without a token, whether single sign-on tokens are on and whether
  Mailr's client is allowed.

Existing Speakr accounts are never changed, and when the setting is turned off, only new
connections are stopped.

Speakr accounts are not created from Mailr: a person without a Speakr account signs in to Speakr
with single sign-on once, and is connected at their next Mailr sign-in (tried again after an hour).
The same applies to a Speakr account with the same email that is not yet linked to single sign-on.
A person outside Speakr's `SSO_ALLOWED_GROUPS` is shown the reason, and the connection at sign-in is then tried
again only after a week.

### The Speakr settings for a Mailr connection

Mailr connects to Speakr by exchanging the person's access token from the provider, once, for a
Speakr API token. In Speakr's `.env` (or its System Settings):

```ini
SSO_API_TOKENS_ENABLED=true
SSO_API_ALLOWED_CLIENTS=mailr          # the web client id, MAILR_OIDC_CLIENT_ID
SSO_API_EXCHANGE_CLIENTS=mailr
SSO_API_SCOPES=read,write,upload,share,webhooks
SSO_API_CLIENT_SCOPES=mailr=read write upload share webhooks
```

Mailr asks for `read write upload share webhooks`. With fewer scopes, Mailr takes what Speakr
allows, as long as `read` is among them; the Speakr settings in Mailr then name the features that
are missing. The provider must put the groups claim into the access tokens of Mailr's client too
when Speakr uses `SSO_ALLOWED_GROUPS`: Speakr reads the groups of an exchanged token from the
token itself.

### Mailr and Speakr on one provider

Both apps follow the same rules for the same settings, so one provider and one directory serve
both:

| Purpose | Mailr | Speakr |
|---|---|---|
| The claim with the groups | `MAILR_OIDC_GROUPS_CLAIM` | `SSO_GROUPS_CLAIM` |
| Who may sign in | `MAILR_OIDC_ALLOWED_GROUPS` | `SSO_ALLOWED_GROUPS` |
| Administrators | `MAILR_OIDC_ADMIN_GROUPS` | `SSO_ADMIN_GROUPS` |
| Domains for new accounts | `MAILR_OIDC_ALLOWED_DOMAINS` | `SSO_ALLOWED_DOMAINS` |
| Rejoin by verified email | `MAILR_OIDC_RELINK_BY_EMAIL` | `SSO_RELINK_BY_EMAIL` |
| LDAP sign-in | `MAILR_LDAP_*` ([LDAP](ldap.md)) | `LDAP_*` |

- Use the same group names in both apps, spelled the same way. Speakr compares group names from
  the provider exactly, Mailr without regard to case; with the same spelling both agree.
- Use the same administrator group in both, for example `mailr-admins` in `MAILR_OIDC_ADMIN_GROUPS`
  and in `SSO_ADMIN_GROUPS`, so that one membership makes a person an administrator of both apps.
- In both apps, a missing group claim counts as membership in no group, the last administrator
  keeps the role, and Entra's "too many groups" answer is refused with a line in the log.
- The allowed groups of Speakr must include everyone who connects Speakr from Mailr. A person in
  Mailr's allowed groups and outside Speakr's sees "You are not in a group that may use this Speakr
  server" in the Speakr settings of Mailr.
