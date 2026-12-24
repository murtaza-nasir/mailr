# Waiting

The bell at the top of every page holds the items waiting for attention. Its count is the sum of
pending approvals, messages that could not be sent, and reminders. The count is grey when only missed
reminders are left. The bell is in the same place in every layout, and on a phone too.

Click the bell to open **Waiting**. The panel has up to three sections, and only the sections with
something in them are shown:

| Section | Contents |
|---|---|
| **Approvals** | Actions from the assistant (Ambrose) or an agent that are held for approval, each with its approval card. Decide them right there. |
| **Not sent** | Messages not accepted by the mail server, with the reason in plain words, each with **Retry**. Under **Open Outbox**, they are listed with **Edit** and **Discard**. |
| **Reminders** | Reminders that are due, then the **Missed** ones. Click one to open it. |

![The bell open with an approval and a message not sent](../assets/shots/waiting-bell.png)

When nothing is waiting, the bell panel is marked as empty. Use the links at the bottom to open [Activity](activity.md)
(recent changes, with Undo), the approval history and rules, and Settings → Notifications.

## Approvals

Each approval card shows the kind of request, who asked and when, and its choices. See
[Approvals](approvals.md) for the effect of each choice. Requests of the same kind from one chat or
one agent that are next to each other are grouped, with **Approve all** and **Deny all** for the
requests listed. See [Allow or deny several at once](approvals.md#approve-or-deny-several-at-once).

When you follow an approval link from an agent or a push notification, the bell panel is opened at that request.

## Not sent

A message that could not be sent is also marked **Not sent** in its conversation, and the **Outbox**
is shown in the mail folders while something is queued or not sent. Use **Retry** to send it again. If
an address was refused, **Open Outbox** and choose **Edit** to fix it.

## Reminders

Use **Review all** to open the reminders one by one, and **Clear all** to dismiss them with one
**Undo**. See [Snooze, follow-ups and reminders](snooze-and-reminders.md#reminders-for-events-and-tasks).
