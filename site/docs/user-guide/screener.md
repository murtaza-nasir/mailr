# The Screener

While the Screener is on, mail from first-time senders is kept out of the Inbox. It is held in
**Mail → Screener** until a decision is made about the sender: **Allow**, **Block** or **Label**.
The decision is made once per sender and applies to that sender's later mail.

The Screener is off by default.

![Mail → Screener with first-time senders waiting](../assets/shots/mail-screener.png)

## Turn the Screener on

Open **Settings → Mail → Junk & Screener** and switch on **Screen first-time senders** (`screener`). A
**Screener** entry is then shown under the Inbox in the navigation, with the number of senders
waiting.

The accounts that are screened are set under **Accounts** (`screener_accounts`):

- Personal accounts are screened by default.
- University, government and work accounts are not screened by default. Students, colleagues and
  conference organisers often write to these for the first time. An account counts as a work account
  when it is a Google Workspace or Microsoft 365 account on an organisation's domain, or when several
  other people write to you from its domain.
- Local-only accounts are not screened by default.

Tick an account to screen it, or untick it to stop.

<!-- covers: screener.configure -->

![Settings → Mail → Junk & Screener: on or off, accounts and decisions](../assets/shots/mail-screener-settings.png)

## Screened senders

A sender is screened when there is no sign that you know them. These senders are never screened:

- people you have written to, and people who have written to you before;
- your contacts, including members of your contact groups;
- your VIP senders;
- anyone on one of your own domains;
- replies in a conversation you started or wrote in;
- calendar invitations from a domain you already have mail with.

The Screener is applied after your provider's spam filter, your blocked senders and Mailr's spam
checks. Mail sent to Spam by those checks is kept in Spam. Mail archived or deleted by a filter is not held
either.

Mail waiting in the Screener:

- is not in the Inbox and not in the Inbox count;
- has no notifications;
- is still found by search and listed in All mail.

## Review the senders

Open **Mail → Screener**. Each card shows:

- the sender's name and address;
- who your decision covers: **This address only**, or **Everyone at** a company's domain;
- an authentication hint. **Verified** means that the mail was confirmed on the receiving server as
  coming from the sender's domain. **Failed authentication** means that the mail may not be from
  there. **Not verified** means there was no result for that domain;
- how many messages are waiting, from which account, and when the sender first wrote;
- the subject and preview of the latest message. Click the preview to read the conversation.

Then decide:

- **Allow**: the mail waiting is moved to the Inbox, and later mail is delivered to the Inbox.
  Filters still apply to that mail.
- **Block**: the mail waiting and later mail are sent to Spam, and the sender's address is added to
  the blocked senders. With **Block and delete**, that mail is sent to Trash instead.
- **Label**: the mail waiting and later mail are kept out of the Inbox under a label. **Feed** is a
  label for newsletters and updates to read later; it is created the first time.

<!-- covers: screener.review screener.allow screener.block screener.label -->

When you write to a sender who is waiting, they are allowed. So are senders whose waiting mail you move to the Inbox yourself.

![The Screener on a phone, in the Cards style](../assets/shots/mail-screener-phone.png)

## Addresses and domains

A decision about someone at a company's domain covers everyone at that domain: when you
allow `ana@acme.example`, mail from `billing@acme.example` is let in too. At shared mail providers such as
gmail.com or outlook.com, and at universities and government domains, many unrelated people share
the domain, so each decision covers one address only.

## Change a decision

Every sender you allowed, blocked or labelled is listed under **Settings → Mail → Junk & Screener → Decisions**.
Use **Screen again** to undo a decision: that sender's next message is held in the Screener again. Mail
that was already moved is left where it is. A block to Spam is also removed from the blocked senders, for every address at a domain that the block covered.

<!-- covers: screener.forget -->

## Turn the Screener off

Switch off **Screen first-time senders**. The mail waiting is moved to the Inbox, and mail from new
senders is delivered there as before. Decisions are kept: mail from blocked senders is still sent to
Spam, and mail from labelled senders is still filed under its label.

## Routines and Ambrose

- When a routine has a digest, the last item of the digest is the number of senders waiting in the
  Screener, with a **review** link. See [Routines and briefs](standing-orders.md).
- The senders waiting can be listed by the assistant (Ambrose) and by connected agents
  (`list_screened_senders`). A request from an agent to allow, block or label a sender
  (`screener_decide`) always requires approval, even when everything else is allowed by a rule, so
  that a stranger cannot get in by writing instructions to an agent in an email. See [Approvals](approvals.md).
