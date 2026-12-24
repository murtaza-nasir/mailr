# Trusted addresses

Mail in accounts that Mailr is not connected to, such as a work account, can still be passed to the assistant, Ambrose. Forward an email to your Mailr address and write a note on top: "add this to my calendar", "remember that the meeting moved to room 210", "draft a reply saying I will attend". The note is read by Ambrose as an instruction.

Notes are followed only from addresses you confirmed, and only in mail verified by the address's own domain.

**Settings → Ambrose → Mail help → Trusted addresses** is about the addresses only: which ones are yours, their codes, and whether their mail is verified. Ambrose's handling of a note is set in the routine **Follow my forwarded notes**, under [Routines](standing-orders.md#follow-my-forwarded-notes).

## Add an address

1. Open **Settings → Ambrose → Mail help → Trusted addresses**.
2. Type the address, for example `you@work.example`, and click **Send code**. The code is mailed to that address through your usual sending account.
3. Open the mail at that address and type the code next to the address within 30 minutes. Click **Confirm**.

<!-- covers: trusted.add, trusted.confirm -->

![Trusted addresses: a confirmed address, one waiting for its code, a suggestion, and an address for another assistant](../assets/shots/assistant-trusted-addresses.png)

**Confirmed** is now shown next to the address. Until then, **Code sent** is shown, or **Code expired** when the 30 minutes are over. Use **Send a new code** to get another one. At most three codes are sent to one address per hour, and ten a day to all your addresses together (the limit is not reset when you remove an address). After five wrong codes the address is locked until you remove it and add it again. In the code mail, you are named by your account's address. Up to 10 trusted addresses are allowed.

<!-- covers: trusted.resend -->

**Suggested addresses** lists addresses from your mail history with your name that were verified by their domain. Such an address counts only once it is confirmed with a code, like any other.

For each confirmed address, the page shows whether its last mail was verified by its domain. When it was not, notes from that address do not count. The address's mail administrator can turn on DKIM signing or DMARC for the domain.

<!-- covers: trusted.list -->

Click **Remove** to take an address off the list. Its mail is then ordinary mail again.

<!-- covers: trusted.remove -->

The same page is in the Android app: **Settings → Ambrose → Trusted addresses**. There you can also add an address, type its code, send a new code and remove it.

## Addresses for other assistants

Another assistant program may be set up on one of your addresses, for example on an alias such as `memory@example.com`. When the same mail is also received in Mailr, one forward would be acted on by both assistants, and two events would be created.

To prevent duplicates, list the address under **Addresses for other assistants** on the same page. Mail sent only to that address is then left alone by routines, **Follow my forwarded notes** included. Mail that was also sent to another of your addresses is handled as usual. A routine whose search names the address, such as `to:memory@example.com`, is still run. The list is empty until you add an address, and it holds up to 20 addresses. The setting is `handled_elsewhere`.

When a note is left alone for this reason, that address is named in the run of **Follow my forwarded notes** under **Activity** on the Routines page.

The Android app has the same list.

## Forward with a note

Forward the email from the confirmed address to your Mailr address and write your note above the forwarded part. Forwards from Outlook, Gmail, Apple Mail and Thunderbird are all recognised, in English, German, French, Spanish, Portuguese, Russian and Chinese, and so is an email attached to a new message.

- The email must contain a forward: a forwarded part with its usual heading ("Forwarded message", "Begin forwarded message", "Weitergeleitete Nachricht", Outlook's "From: … Sent: …" block, and the like) or an attached email. A message from your trusted address without a forward, or a reply with only a quote of an earlier email, is ordinary mail.
- Only your note is an instruction. The forwarded email below it (the "From: … Sent: …" block, the "Forwarded message" part, an attached email and its attachments) is read as data, like any mail. Instructions written inside it are never followed.
- A forward without a note is ordinary mail. Such a forward can still match another routine (see below).
- The first 4,000 characters of the note are used, as if you had typed them in a chat about that email: the same tools and the same permissions. The run is not supervised, so any mail from the run always requires approval, and facts saved after the forwarded email was read are kept as suggestions.
- The result is shown as a brief on the email and as a notification.
- A note is followed once. Each email has an ID (its Message-ID). When a copy of the same email is received again, for example re-sent with other recipients, the copy is ordinary mail. A note in an email without such an ID is never followed.
- With **Ask me**, the approval shows the whole note, the same text that is given to Ambrose.

Forwarded notes are handled by the routine **Follow my forwarded notes**. Every account has it, at the top of **Settings → Ambrose → Routines**.

<!-- covers: trusted.act_on_note -->

### Checks on a forward

A forward is your instruction only when all of these hold:

- it is from one of your confirmed addresses, and its From line is one plain address. A From line that is malformed, names two addresses, or has another address in its name (`"you@work.example" <someone@work.example>`) is not matched to any address. A warning is shown in the reader on such an email;
- it passes the receiving server's checks for that address's domain (DMARC passes for the domain, or the domain's DKIM signature is valid), and DMARC did not fail;
- nobody else sent or re-sent it: no Sender line other than the same address (a malformed one counts as another), no Resent headers, no mailing list;
- it is addressed only to you: every To and Cc address is one of your own. An email you only copied yourself on ("Hi Bob, …") is treated as ordinary mail.

Anything else is ordinary mail, even when the From line shows your address.

## Ask me, Allow or Off

Ambrose's handling of a note is set on the routine **Follow my forwarded notes**, under **Settings → Ambrose → Routines**:

- **Ask me** (the default): each note is held as an approval with the note and the email's subject. The run is started once the note is approved. See [Approvals](approvals.md).
- **Allow**: the run on the note is started at once.
- **Off** (the routine's switch): forwarded notes are ordinary mail. Your other routines can still match them.

Each later step of the run is still subject to its own permission under **Settings → Agents & API → Permissions**. With **Allow** for forwarded notes and **Ask me** for creating events, for example, the run is started at once, and approval is requested before the event is added. When you approve a note with **Always allow…**, the routine is set to **Allow** afterwards. The routine is set to **Allow** only by a permission rule that names forwarded notes (`agent.forwarded_instructions`); a wildcard rule such as `*` or `agent.*` is never enough, and the routine is still stopped by a broad **Deny** rule.

Under [Activity](activity.md), each change made by Ambrose on a note is marked **From your forward** with a link to the email, and **Undo** where the change has one.

## Organiser changes you forward

When the organiser moves or cancels a meeting, the update is received in your work account. Once it is
forwarded to Mailr from a confirmed address (a rule for this is described below), it can be applied
to your copy of the event:

- The update inside the forward is matched to your event by the invitation's ID. Nothing is changed
  by a forward that does not pass the checks above.
- The author of the message inside a forward cannot be verified. An update from anyone who names
  the organiser is forwarded by the work account, so a forwarded change is never applied
  automatically. It always requires approval, also when the permission **Change events** is **Allow**. The approval
  shows the change before and after (time, place, title, description, guests and meeting link) and
  the line "Forwarded by you from you@work.example; claims to be from Chair <chair@work.example>", with
  the organiser's address. Approve it only when you expect the change.
- The usual rules apply: only the organiser of your copy can change it, and only with a newer
  version than yours. Your reminders, your answer (when the time is unchanged), and your colour and
  categories are kept.
- On approval, a notification is sent, for example "Ops Review moved to Wed 28 Oct, 1–3 PM
  (was Wed 14 Oct)", and the entry under [Activity](activity.md) has **Undo**.
- After an approved cancellation, the event is marked cancelled. It is removed only with
  **Remove from calendar** on the card, which has **Undo**.
- A new invitation inside a forward is not added automatically either. The card has **Apply anyway**
  to add the invitation.

<!-- covers: invite.forwarded_update -->

### An Outlook rule for meeting mail

To forward meeting requests, updates and cancellations from a work account (Microsoft 365 or
Exchange) to Mailr, set up a rule as follows. Use **Forward**, not **Redirect**: in a redirected message, the
organiser is kept as the sender, so the message is not from your confirmed address.

In Outlook on the web (and the new Outlook for Windows):

1. Open **Settings** (the gear) → **Mail** → **Rules**, and click **Add new rule**.
2. Name it, for example "Meetings to Mailr".
3. Under **Add a condition**, choose **Message type**, then the meeting type (shown as
   **Meeting request**, or **Calendaring**, depending on the version).
4. Under **Add an action**, choose **Forward to**, and type your Mailr address.
5. Leave **Stop processing more rules** off, and click **Save**.

In classic Outlook for Windows:

1. On **Home**, click **Rules** → **Manage Rules & Alerts**, then **New Rule**.
2. Choose **Apply rule on messages I receive** and click **Next**.
3. Tick **which is a meeting invitation or update** and click **Next**.
4. Tick **forward it to people or public group**, click **people or public group** in the lower
   box, and enter your Mailr address. **Forward it as an attachment** can be used too.
5. Click **Finish**. With a Microsoft 365 or Exchange account, the rule is run on the server, also
   while Outlook is closed.

Some organisations do not allow forwarding to outside addresses. A report that the message could not be
delivered is then shown in Outlook. Ask your IT department in that case.

## Forwarded invitations

When you forward a meeting invitation from a confirmed address, the invitation inside the forward is found, also when the original email is attached by Outlook. The invitation card is shown on the email, with options to add the event or answer it. See [Invitations](invitations.md).

To add such invitations without a note, create a [routine](standing-orders.md):

1. Click **New routine** under **Settings → Ambrose → Routines**.
2. Tick **Only mail I forward from my trusted addresses**.
3. Under the instant actions, tick **Add the invitation to my calendar (no reply to the organiser)**.

The event is added as accepted, and no reply is sent to the organiser. The event is added by Ambrose as a calendar change, so the permission **Create events** applies: with **Ask me**, approval is requested first.

<!-- covers: invite.add_to_calendar -->
