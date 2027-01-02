---
search:
  boost: 2
---

# Approvals

By default, mail is sent, things are deleted and rules are changed by the assistant (Ambrose) and outside agents only after approval. Such an action is shown on an **approval card** and held until it is approved or denied.

Approvals apply only to Ambrose and to agents with API tokens, never to your own clicks in Mailr.

## Approval defaults

By default, these actions require approval:

- sending an email, and releasing a scheduled send;
- moving mail to Trash or Spam, deleting forever, unsubscribing and blocking senders;
- creating, changing and applying filters;
- creating, changing and deleting events, answering invitations, and anything that emails guests;
- deleting tasks, and renaming or deleting task lists;
- creating, renaming and deleting calendars;
- changing settings, layouts, signatures, skills and routines;
- deleting labels;
- sending an attachment to Speakr, and creating a public recording link.

Reading, drafting, labelling and creating tasks are done without approval. Each of these defaults can be changed under **Settings → Agents & API → Permissions**.

!!! warning "First messages to new addresses"
    Approval is always required for the first email to an address you have never written to, whatever the rules. This also applies to invitations to new guests.

## The approval card

An approval card shows the action that will be run. Its top line shows the kind of request, such as **New task**, **New event**, **Send email** or **Change draft**, and the requester and the time ("claude-code · 1 hour ago"). The heading is the item's own title: the task's or event's title, or the email's subject. When the request is about one item, such as an email, a draft, a task, an event or a note, the heading is a link to that item. Click it to open the item, before or after you decide. A draft is opened in a compose window, and the **Waiting** list is closed. A new item has no link until it is made. A new reply or forward that waits for approval has a line under its heading, **Reply to “…”** or **Forward of “…”**, which opens the email it answers. A long heading is shown on two lines; click **more** to see all of it. Below the heading, the key facts are on one or two lines, for example "Due Mon 30 Nov, 09:00 · List Work". Longer parts are shown next: the text of an email, a list, a search, the old and new value of a change. A draft card shows that nothing is sent.

When approval is required by a rule, the reason is shown in one short line, such as "Asks first: written after reading email". Click ⓘ beside the line for the whole explanation. People who were not in the conversation are named on the line itself: "Asks first: Marco Silva was not in that conversation."

During an Ambrose run, each step and its result are shown. Nothing more is shown for a failed step, or **retried** when the next attempt succeeded; the tool's own message is under **Technical details**.

For a change to an event, the card shows which event and, for a repeating event, how much of the series: "Tue 6 Oct, 10:00–11:00 AM (this occurrence only)", "This and following occurrences, from Tue 6 Oct" or "The whole series (weekly on Tuesday)". For each change, the old value is crossed out next to the new one: the time, the title, the place, the repeat rule and the calendar. Times are in your time zone with the weekday, in your 12-hour or 24-hour setting. For an event kept in another time zone, that zone's time is shown too. Calendars are named as in the calendar list, with "shared by …" or the group for a calendar someone else owns.

For an email, the card shows the whole text, including any quoted part. Where the text has "[image]", the card lists the address each remote image is loaded from under **Remote images**, and **Links to** lists the sites linked from the message. At the end of a very long message, a note gives the length of the rest.

![An approval card in Ambrose panel for a reply to Marco, with Approve, Deny, the grants menu and ⋮](../assets/shots/assistant-approval-card.png)

The buttons are in one row: **Approve** and **Deny**, then the grants menu (the menu shows the number of other waiting requests that are also approved with a grant, such as **+1**), then **⋮**.

| Choice | Result |
|---|---|
| **Approve** | This request is run now. Nothing else is changed. Approval is required again for the next one. |
| **Deny** | This request is not run. Ambrose is told that the request was denied. |
| **Allow for this chat** (grants menu) | This request is run. The same kind of action, with any input, is run without asking in this chat for the next 12 hours. For an agent with a token, it is labelled **Allow for 12 hours** and covers that token. |
| **Always allow…** (grants menu) | A standing permission rule is created for this agent and this kind of action. On the web it is narrowed to this calendar, task list, recipients' domain or labels, where the request has one. It can be changed under **Settings → Agents & API**. |
| **Ask Ambrose** (under ⋮) | Ambrose writes an explanation of the action and of the effect of each choice. The decision is still made on the card. |

A request held by a hard rule, such as text that Ambrose writes after mail was read, is decided on its own: the card has no grants menu, only **Approve** and **Deny**.

<!-- covers: approval.approve approval.deny -->

### Requests already waiting

With **Allow for 12 hours** (or **for this chat**) and **Always allow…**, the other waiting requests that the new rule covers are also approved: the same agent, the same kind of action, and the same calendar, list, domain or labels when the rule is narrowed. Each one is run as if allowed individually. The count is shown in advance: on the grants menu's button (**+2**), and under each grant in the menu ("also approves 2 other waiting").

Hard rules still apply: the first message to a new address, a Screener decision, a public recording link, an unsubscribe or cleanup plan, a bulk review card, and a request held because mail was read in that turn are kept waiting, whatever is allowed.

![An approval card for the new label Travel from Claude Code, with its grants menu open: each grant also covers 1 other waiting request](../assets/shots/approval-grant-covers.png)

After the tap, a message shows the result, for example "Allowed for 12 hours. Also approved 2 other requests." With its **Undo**, the new rule is removed and the other requests that have not been run yet are put back. If some were already run, the message shows that too. The request you tapped remains approved.

<!-- covers: approval.undo_grant -->

### Approve or deny several at once

Requests of the same kind from the same chat or agent that are next to each other in the list are grouped under one line, such as "claude-code asks to add 2 tasks". The group's cards are listed below the line. A group of more than three requests is collapsed at first, with one line per request; click the arrow beside the line to show or hide the cards.

- With **Approve all**, each request in the group is approved, as if you had clicked **Approve** on its card.
- With **Deny all**, you are asked to confirm, and then each request in the group is denied.

Only the requests listed in the group are decided. No rule is created, so approval is required again for the next request from that chat or agent. A request that was decided in the meantime is skipped, and the message shows this. Where a grant is possible for the requests, the group's grants menu has **Allow for 12 hours** (or **for this chat**), with the same effect as on a card.

![The Waiting bell with three label requests from one agent grouped under one line, with Approve all and Deny all](../assets/shots/waiting-allow-all.png)

<!-- covers: approval.approve_many -->

After a decision, the card is updated in place with the outcome, for example "Approved · sent" or "Denied". A red warning on the card means the action cannot be undone from Mailr.

## Approval locations

- **In the chat**, right at the request.
- **In the bell** at the top of every page, under **Approvals**. The bell's count includes the waiting approvals. See [Waiting](waiting.md).
- **From a link.** An approval link (`https://mail.example.com/approvals/aSChI8VY0d`) can come from an agent, and push notifications for approvals have the same link. When you follow the link, the bell panel is opened at that request, outlined. For a request that was already decided, the outcome is shown.
- **Under Approval history** at the foot of the Waiting panel (the bell), with recent decisions and their outcomes. The words of each card are kept with its decision: the event and its time, the calendar by its name.
- **On the phone**, as a notification with **Approve** and **Deny**, and in the app's **Waiting**. See [Ask, dictation and sharing](../android/assistant-and-sharing.md).

![The approvals list in Settings, with pending actions and recent decisions](../assets/shots/assistant-approvals-settings.png)

An approval expires after 24 hours by default. The administrator can change this period.

## Send hold and undo

An approved email from an agent is not sent at once. It is held for a short time (60 seconds by default), during which it can still be cancelled. Your own sends have the usual **Undo** window.

If a message cannot be sent, it is marked **Not sent** in its conversation and is shown in the
**Outbox** in the mail folders, with **Retry** and **Edit**. It is also listed in the bell under
**Not sent**, with **Retry**.

A draft written by Ambrose and awaiting approval is marked **Waiting for approval** in its
conversation, with **Approve** and **Edit**. With **Edit**, the draft is opened and
Ambrose's request withdrawn; the draft is then sent only when you send it.

## Change the permission rules

**Settings → Agents & API → Permissions** lists every kind of action with its current effect: **Allow**, **Ask me** or **Deny**. Add a rule for Ambrose, for one chat, for one token or for every agent. A **Deny** rule always takes precedence. See [Approvals for agents](../agents/approvals.md) for the full rule format.
