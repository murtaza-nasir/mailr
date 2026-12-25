---
search:
  boost: 2
---

# Routines and briefs

A **routine** is an instruction to the assistant, Ambrose, that is run in the background, with the same permissions and approvals as a chat. A routine is run when certain mail is received ("When a bill reminder arrives, label it Bills and tell me the due date."), when a new recording is added, or on a schedule ("Every weekday at 8:00, list what needs a reply.").

Mail is never sent from a routine. A draft prepared by Ambrose is held on an approval card, and once the draft is approved and saved, you send it yourself. To forward matching mail automatically, use a [filter](organize.md#filters) with **Forward it to:** instead.

Open **Settings → Ambrose → Routines**.

![Settings, Routines, with mail routines, a recording routine and scheduled routines](../assets/shots/assistant-orders-list.png)

## Create a routine

1. Click **New routine** (or **New scheduled routine**, or **New recording routine** when you have a Speakr account).
2. Give it a name.
3. Narrow the mail with a **search**, using the usual [search operators](../reference/search-operators.md), for example `from:billing@ is:unread` or `is:needs_reply newer_than:1d`.
4. To act only on mail you forward from your work address or another [trusted address](forwarded-notes.md), tick **Only mail I forward from my trusted addresses**. Mail without a passing domain check is never matched.
   When the search matches on a recipient address (`to:`, `cc:`, `deliveredto:`), **Only from me or my trusted addresses** is also shown in the editor: with this option, the routine is run only on mail from one of your own addresses or a confirmed trusted address, verified by its domain. See [Routines on a recipient address](#routines-on-a-recipient-address).
5. Optionally add a **question** in plain English, such as "Is this a bill or payment reminder?". The decision model is asked this question for each message that matches the search. The routine is run only when the answer is yes with enough confidence. The list shows the threshold in words: "(when Ambrose is at least 70% sure)".
6. Choose the **instant actions**: add labels, **Star**, **Mark as important**, **Mark as read**, **Archive**, set a category, **Notify me**, or **Add the invitation to my calendar** (the event is added as accepted, and no reply is sent to the organiser; whether approval is required first depends on the permission **Create events**).
7. Optionally give Ambrose **work to do**, for example "Summarise the amount and the due date." Then choose the destination of the result: **A brief on the email** or a notification.
8. Save.

You can also ask in the chat: *"When a bill reminder arrives, label it Bills."* Ambrose drafts the routine, and the draft is shown on an approval card. Nothing is saved until the routine is approved.

<!-- covers: order.create -->

![The routine editor with a search, a question, instant actions and work for Ambrose](../assets/shots/assistant-order-editor.png)

Instead of a yes/no question, the model can be asked in a routine to **pick one of several options** ("Which project is this about?"). Each option has a short description and its own actions. The model's answer is one option or none, and only that option's actions are run.

### Scheduled routines

A scheduled routine is run in your time zone: every morning, every Friday, or a custom schedule. The list shows a custom schedule in words, such as "Weekdays at 8:00" or "Monday and Thursday at 9:00", with the raw schedule in the tooltip. The mail matched by its search is read by Ambrose. With a Speakr account, today's meeting recordings can also be read by Ambrose in a routine. The result is delivered as a notification and under **Activity**.

With **Add today's meetings to digests** on (under **On a schedule**), today's remaining meetings that have guests are added at the end of a scheduled routine's digest, each with a link to its [meeting prep](calendar.md#meeting-prep). The setting is `meeting_prep_digest`; it is off by default.

With a scheduled routine, a whole list can also be reviewed and a clear-out proposed, for example "every Sunday, review my promotions". The review card is held in the approvals; nothing is moved before you apply it. See [Clean up a whole view](assistant.md#clean-up-a-whole-view).

While the [Screener](screener.md) is on, a routine's digest also shows the number of first-time senders waiting in the Screener, with a **review** link.

### Recording routines

A recording routine is run once on each new Speakr recording after it is transcribed. Recordings are narrowed with a filter on words in the title or participants, a tag or a participant. With a question, the answer is judged from the summary ("Is this a client meeting?"). The follow-up can then be drafted, tasks proposed or the recording linked to its meeting. See [Recordings](recordings.md).

## Follow my forwarded notes

Every account has one built-in routine at the top of the list: **Follow my forwarded notes**. When you forward an email from one of your [trusted addresses](forwarded-notes.md) with a note on top, the instructions in the note are followed by Ambrose. Only your note counts as an instruction; the forwarded email is read as data.

- **Mail**: from your trusted addresses, with a note above the forwarded email. The checks are those under [Checks on a forward](forwarded-notes.md#checks-on-a-forward).
- **Permission**: with **Ask me** (the default), each note requires approval; with **Allow**, the routine is started at once. Each step is still subject to its own permission, and sending mail always requires approval. **Allow** is given only by a permission rule that names forwarded notes (`agent.forwarded_instructions`): a wildcard rule such as `*` or `agent.*` is not enough, and the routine is still stopped by a broad **Deny** rule.
- **Off**: turn the routine's switch off. Forwarded notes are then ordinary mail.

The built-in routine can be moved like any routine but cannot be edited or deleted. Through Ambrose, the routine can only be paused or resumed, after approval.

<!-- covers: order.permission -->

![Routines with the built-in routine Follow my forwarded notes at the top](../assets/shots/assistant-orders-builtin.png)

## Several matching routines

Routines are run from the top of the list. Use the arrows on a routine to move it up or down. The routine at the top is run first.

<!-- covers: order.move -->

An action already taken for the same email by a routine higher in the list is not repeated:

- **Notify me**: one notification is sent per email.
- **Add the invitation to my calendar**: the invitation is added once, by its ID. It is also skipped when the event is already in your calendar, or when an approval to add it is waiting.
- When the event of an email invitation is created by Ambrose as work for a routine, the event is also given the invitation's ID, so it is not added twice.

Under **Activity**, a skipped action is listed with the name of the routine that ran first, for example "Add to calendar skipped: already done by Work invites". Labels, stars and the other instant actions are the same however often they are run.

## Routines on a recipient address

A routine's search can match on a recipient address, for example an alias such as `to:memory@example.com`. Anyone who knows the address can send mail there. When such a routine makes changes (invitations added to your calendar, or work for Ambrose in which memories, tasks or drafts may be saved) and has no condition on the sender, a warning with one button is shown in the editor: **Only from me or my trusted addresses**. Click the button to add that condition.

Existing routines are unchanged. The condition is off by default.

If another assistant program is already set up on that address, list the address under [Addresses for other assistants](forwarded-notes.md#addresses-for-other-assistants). Mail sent only to that address is then left alone by Mailr's routines, unless the address is named in a routine's search.

## Test a routine

Click **Test and run on recent mail** on a routine. The newest conversations matched by its search are listed, with whether the routine would be run on each one and the answer to the question with its confidence. Nothing is changed by a test. Tick conversations and run the routine on them when the result looks right.

<!-- covers: order.test -->

![Testing a routine on recent mail, with matched and skipped conversations](../assets/shots/assistant-order-test.png)

## Run, pause, edit and delete

- Use **Run now** to run a routine at once. On a recording routine, it is run on the newest matching recording. <!-- covers: order.run -->
- Use the switch on each routine to pause or resume it. The settings of a paused routine are kept, and the routine is not run. <!-- covers: order.pause -->
- In the Android app, **Settings → Ambrose → Routines** lists the routines with their switches, and the permission of **Follow my forwarded notes**. Create, edit and move routines on the web.
- Use **Edit** to open the editor again. A routine can also be changed through Ambrose on request, after approval. <!-- covers: order.edit -->
- Use **Delete** to remove the routine after you confirm. <!-- covers: order.delete -->

## Activity

**Activity**, at the bottom of the page, lists every run: the trigger, the answer to the question and its confidence, the instant actions, and the text written by Ambrose. Open a run to see every step of the run. **Why this is here** in the reader also lists the routines that were run on the message.

A routine cannot be started by another routine, and a routine is never run again on its own changes. The number of background errands per hour is also limited.

When one routine run fails, for example because the model could not be reached, the run is listed as failed with the reason, and the other routines are still run on the message. An errand that was interrupted by a server restart after something had already been changed, such as an added event, is not started again, so nothing is done twice. Its run is listed as failed with that reason; open it to see the steps that were taken.

## Briefs

When the result of a routine is **a brief on the email**, the report from Ambrose is shown as a card on that conversation, with the routine's name. Briefs have citations like chat answers.

The text of a brief is written at the end of the routine run. When approvals were requested in the run, each one is listed under the text with its current state, for example **Waiting for approval** (a link to the card) or **Approved: Draft saved**, so a decision made after the run is shown on the card.

![A conversation with Ambrose's brief above the messages](../assets/shots/assistant-brief-top.png)

<!-- covers: brief.read -->

In a long conversation, a brief above the messages is folded at first into one strip with the summary, with the first line of the brief shown. Click the strip to open the brief. See [The summary card](reading.md#the-summary-card).

Briefs can be placed **above the messages** or **beside the messages**. Use the dock button on the card, or **Settings → Ambrose → Mail help**. Beside the messages, the brief is kept in view while you scroll. The setting is `brief_position`.

<!-- covers: brief.dock -->

![The same brief docked beside the messages](../assets/shots/assistant-brief-side.png)

To change a brief, ask Ambrose with the conversation open: "Make the brief shorter" or "Translate the brief into Spanish." The card is rewritten, and the original is kept. Ask Ambrose to restore the original text at any time.

<!-- covers: brief.rewrite brief.restore -->

Briefs are also shown in the Android app's reader.
