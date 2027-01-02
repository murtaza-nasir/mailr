# Organisations and small businesses

Mailr can be run for a household as well as for a small business, a club or an office. Each person still has their own mail store, accounts, labels and the assistant (Ambrose), and no person can see another person's mail. The settings below apply to a server run for people at work.

## Sign-in and groups

- Use the organisation's identity provider (Authentik, Keycloak, Microsoft Entra ID, Pocket ID and others) for sign-in, with groups such as `staff` or `office`. See [Sign-in and OIDC](sign-in.md). Without such a provider, people can sign in with their directory password over [LDAP](ldap.md).
- Limit sign-in to the people of the organisation with `MAILR_OIDC_ALLOWED_GROUPS`, and make the administrators a group at the provider with `MAILR_OIDC_ADMIN_GROUPS` ([Who may sign in](sign-in.md#who-may-sign-in)).
- With Speakr on the same provider, use the same group names and the same administrator group in both apps ([Mailr and Speakr on one provider](sign-in.md#mailr-and-speakr-on-one-provider)).
- Give each group an [access policy](access.md): which models, Ambrose, web search and API tokens are available to its members.
- With [Prepare a new user](users.md#prepare-a-new-user), choose the look, inbox and notifications before someone's first sign-in, for one address or a whole group.

## Mailboxes assigned by the organisation

When the organisation assigns mailboxes to people, an administrator can connect them:

1. Turn on **Administrators may connect mail accounts for members** in **Settings → Admin → Access policies**.
2. For someone who has signed in: **mail accounts** in their row. For someone who has not: **Connect a mail account for them** in [Prepare a new user](users.md#prepare-a-new-user), connected at their first sign-in.

See [Connect a member's mail account](users.md#connect-a-members-mail-account) for the details. The member can see who connected the mailbox and can disconnect the mailbox. With the switch off, the default, each person connects their own.

Choose **Keep in sync** for mailboxes on the organisation's own mail server, so the organisation's mail server is kept as the source of truth.

## Rules for work mail

- [Local-only domains](users.md#instance-policies): mail at the work domain is never sent to a hosted model.
- [Hosted models for everyone](models.md): local models only, for every person.
- [Calendars](calendars.md): built-in calendars, group calendars (for example `Front desk`), and who may share with whom.

## Phones

- Publish the [phone apps](phone-apps.md) on the server, so people can install them from the server.
- Push: with a self-hosted ntfy server, each person pastes its address once. See [Member setup](push.md#member-setup).
- Invite people with a link or QR code: [Invite someone](users.md#invite-someone).
