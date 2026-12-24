# Snooze, follow-ups and reminders

## Snooze a conversation

A snoozed conversation is taken out of the Inbox until the chosen time, and then put back at the
top as if it had just been received.

Press `b`, or choose **Snooze** in the toolbar, the reader or the row's menu, and pick a time:

| Choice | When |
|---|---|
| **Later today** | 18:00 (offered until 17:00) |
| **Tomorrow** | Tomorrow at 8:00 |
| **This weekend** | Saturday at 8:00 (offered Monday to Thursday) |
| **Next week** | Monday at 8:00 |
| **Pick date & time** | Any moment you choose |

**Pick date & time** has the same quick picks above a date field and a time field, as in the
calendar's event editor. You can type a date such as "fri", "dec 20" or "tom", or pick one from the
month under the field, and pick a time from the list. **Save** is unavailable until the time is in the
future. The same fields are used for Schedule send, a follow-up's own date, and reminders on tasks and notes.

Snoozed conversations are kept in **Snoozed** (`in:snoozed`). Open one and choose **Unsnooze** to bring
it back now. On the phone, snooze from the reader.
<!-- covers: mail.snooze -->

![The Snooze menu](../assets/shots/mail-snooze-menu.png)

## Follow-ups: remind me if nobody replies

After you write to someone, the conversation can be set to be moved back to the Inbox if nobody answers.
Choose **Remind me if no reply** in the reader or in the row's menu, and pick **Tomorrow**, **In 2 days**, **In 3 days**, **In a week** (each at 9:00) or a date.

- The reminder is cancelled when someone else replies.
- If nobody replies in time, the conversation is moved back to the Inbox with a **No reply** chip, and a
  notification is shown, "No reply from Marco". The conversation is kept as read.
- The chip is removed when someone replies, when you write again, or when you archive, delete or dismiss
  it.

Search with `is:follow_up` for conversations with a reminder set, and `is:nudged` for conversations
that were moved back. On the phone, set a follow-up from the reader or the list.
<!-- covers: mail.follow_up -->

![A conversation back in the Inbox with the No reply chip](../assets/shots/mail-no-reply.png)

## Reminders for events and tasks

Reminders for events and tasks are delivered when they are due. On the web, a reminder is shown in three ways:

- as a **desktop notification**, while Mailr is open in a tab;
- as a **push notification**, when the browser is open but Mailr is not (if push is turned on);
- under **Reminders** in the bell at the top of every page (**Waiting**), with a count of
  the reminders waiting. See [Waiting](waiting.md).
<!-- covers: reminder.fire -->

![The bell open on its Reminders section](../assets/shots/mail-reminder-tray.png)

A reminder is kept until you act on it. When you click a notification or a row in the bell, the
reminder is only opened, not dismissed.

Notes can have reminders too ([Notes: Reminders](notes.md#reminders)). Note reminders are shown the
same way, with **Snooze** and **Dismiss**, and you open the note by clicking its reminder.

### The reminder sheet

Click a notification or a row in the bell to open the reminder's sheet. The sheet shows the event or task with
its actions:

| Action | For | Effect |
|---|---|---|
| **Done** | Tasks | The task is completed. |
| **Snooze** | Tasks | The reminder is shown again later: In 10 min, In 1 hour, In 3 hours, This evening, Tomorrow, Next week, or a time you pick. The task's due date is not changed. |
| **Reschedule** | Tasks and events | The task's due date, or the event itself, is moved. |
| **Snooze** | Events | Remind me again: In 5 min, In 10 min, At start time, or a time you pick. |
| **Remind before** | Events | This reminder is closed and a new one is set: at the start, or 5, 10, 15 or 30 minutes, 1 or 2 hours, or 1 or 2 days before. Only offsets still in the future are offered. |
| **Dismiss** | Both | The reminder is closed. The event or task is not changed. |
| **Ask Ambrose** | Both | Ask the assistant, Ambrose, about the item. |

After every action, **Undo** is shown for a few seconds.
<!-- covers: notification.open task.snooze event.snooze event.remind_before reminder.dismiss -->

![The reminder sheet for an event](../assets/shots/mail-reminder-sheet.png)

### Review several at once

When more than three reminders are due together, one notification is shown, "4 reminders". Click
that notification, or **Review all** in the bell, to open the triage queue: missed reminders first,
then the others, oldest first. Act on each one or step past it with the arrows; the reminders you
leave are kept in the bell.
<!-- covers: notification.open_stack -->

![The triage queue on reminder 2 of 4](../assets/shots/mail-reminder-triage.png)

### Clear all

Use **Clear all** on the bell's Reminders section to dismiss every reminder listed there, missed ones
included. **Clear all** is shown only when reminders are waiting. With one **Undo**, all of them are restored. Like a
dismiss, **Clear all** applies on every device: the phone's notifications for those reminders are removed too.
A reminder you snoozed to a later time is not in the bell, so it is left alone. On the phone, you can
do the same with the notification shade's own **Clear all**, or with a swipe on the group of reminders.
<!-- covers: reminder.dismiss_all -->

![The bell's Reminders section with Clear all](../assets/shots/mail-reminder-clear-all.png)

### Missed reminders

A reminder that was due while the computer was off or asleep is listed under **Missed** in the bell.
One quiet notice is shown for them instead of a burst of notifications.

### Reminders on several devices

When you act on a reminder on one device, the reminder is removed from every other device: the
browser notification is closed, the bell is updated and the phone's notification is removed. A
device that was offline is brought up to date the next time it is online.
<!-- covers: reminder.sync -->

### Remind again

With **Remind again** in Settings → Notifications (`reminders.repeat`, off by default), a reminder
nobody acted on is repeated every 5, 10, 15 or 30 minutes, at most 3 times. The first notification
is replaced by each repeat; no new one is added. No more repeats are sent once you act on the
reminder on any device. Event reminders are repeated only until 15 minutes after the start, and
missed reminders are never repeated. The
phone has its own **Remind again** switch.
<!-- covers: reminder.repeat -->

## Reminder defaults

Reminder defaults are in **Settings → Calendar & tasks → Preferences**:

| Setting | Default |
|---|---|
| `reminders.default_timed_event` | 10 minutes before an event that has no reminder of its own. |
| `reminders.default_all_day_event` | None for all-day events. |
| `reminders.default_task` | For a task without a reminder, at its due time. |
| `reminders.morning_hour` | Date-only reminders are delivered at 9:00. |

Which kinds of reminders are delivered (`reminders.events`, `reminders.tasks`, `reminders.missed`) and
how (`reminders.web`, `reminders.sound`) are set in [Notifications](notifications.md).
