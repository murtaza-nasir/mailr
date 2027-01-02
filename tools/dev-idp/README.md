# Test directory and identity provider (internal)

For tests of sign-in, groups and sharing on this machine. Not for production.

- **lldap** (`lldap/lldap`, 127.0.0.1:3890 LDAP, 127.0.0.1:17170 web): the users and groups.
- **Keycloak** (127.0.0.1:8180, realm `mailr-dev`): OIDC sign-in. Its users and groups are read
  from lldap (user federation, read only), so the groups are the same over LDAP and OIDC.

```sh
tools/dev-idp/setup up                    # start and seed (safe to repeat)
tools/dev-idp/setup status                # users and groups
tools/dev-idp/setup groups-claim userinfo # groups only at the userinfo endpoint (as with Authelia)
tools/dev-idp/setup groups-claim idtoken  # back to the default
tools/dev-idp/setup stop | reset
```

Users (all `@example.com`, addresses verified; Speakr refuses `.test`):

| Login | Groups |
|---|---|
| ada | staff, mailr-admins, speakr-users |
| ben | staff, speakr-users |
| cleo | family |
| dev | none |
| eve | staff |
| fay | family, staff, speakr-users |
| kim | Keycloak only, address **not** verified |

Also listed: `front-desk` (a group with no members) and lldap's own `admin` account (no address).

Generated passwords and client secrets are in `~/.cache/mailr-dev-idp/` (mode 600) and are never
printed: `users.json` (logins), `mailr.env` (`MAILR_OIDC_*` for a Mailr under test, client
`mailr-web`, native client `mailr-native`) and `speakr.env` (`SSO_*` for a Speakr, client `speakr`).
LDAP bind for tests: `uid=admin,ou=people,dc=example,dc=test`, the password is
`LLDAP_ADMIN_PASSWORD` in `secrets.env`; users are under `ou=people`, groups under `ou=groups`.

Group membership is changed in the lldap web page or with its GraphQL API; Keycloak reads it at
the next sign-in (no cache).

Back-channel logout: the `mailr-web` client sends a logout token to
`http://host.docker.internal:18099/api/v1/auth/oidc/backchannel-logout` when someone signs out at
Keycloak or an admin ends their sessions. `host.docker.internal` is the host's address on docker0
(`extra_hosts: host-gateway` in `compose.yml`). Mailr's development servers listen on 127.0.0.1
only, which Keycloak's container cannot reach; `backend/tests/test_identity_backchannel.py`
listens on the docker0 address on port 18099 while it runs and passes the token to Mailr.
