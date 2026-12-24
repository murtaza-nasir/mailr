# Notifications

Notifications for new mail, and reminders of events and tasks, can be shown on a computer. The phone
app has its own notifications; see [Calendar, tasks and reminders](../android/calendar-and-reminders.md)
and [App settings](../android/settings.md). For Mailr added to a phone's home screen (new mail,
approvals and the assistant (Ambrose), also on an iPhone), see [The web app on a phone](phone.md#notifications).

## Notification choices

Open **Settings → Notifications**. **Notification types** is one choice per kind, the same on every
device: this browser, other browsers, Mailr on a phone's home screen and the Android app.

| Choice | Setting | Notified about |
|---|---|---|
| **New mail** | `mail_notifications` | **Off**, **VIP senders only**, **Important mail** (the default), **Important and Primary**, or **All new mail**. Mail from your [VIP senders](triage.md#vip-senders) is always important. |
| **Approvals and failed sends** | `notify_approvals` | A request for approval from an agent or Ambrose, or a message that was not sent. |
| **Ambrose** (**Messages from Ambrose**) | `notify_assistant` | Messages from Ambrose and from routines. Inside Mailr these messages are always shown. |
| **Accounts** (**Mail account password required**) | `notify_accounts` | One notice when a mail account can no longer be synced because its password is no longer accepted. |

An approval notification is removed once the request is answered, wherever it is answered: in
this browser, in another browser, on the phone or from the phone's notification. The notification is
also removed when the request expires, or when you send or cancel the draft in the request. The same
applies on every device with approval notifications.
<!-- covers: approval.sync -->

The message text is never shown in a notification. Click the notification to open the conversation. No notification is sent for
mail waiting in the [Screener](screener.md); once the sender is allowed, notifications are sent for the sender's later mail.

<!-- covers: notification.choose -->

## Quiet hours

During **Quiet hours** (**Settings → Notifications → Quiet hours**), notifications from Ambrose and from routines are held back. One summary is sent afterwards.

## On this device

**On this device** holds the choices for this browser only. The page shows whether notifications
are allowed in this browser, and permission is asked for the first time you turn a switch on.

| Switch | Effect |
|---|---|
| **While Mailr is open** (**Desktop notifications**) | In a background tab: the notifications chosen under **Notification types**, and reminders with Snooze and Done or Dismiss. |
| **When Mailr is closed** (**Push to this browser**) | The notifications chosen under **Notification types**, and reminders, are delivered to this browser through Web Push even when no Mailr tab is open. Each browser is set up on its own. |
| **Mail on this browser** | Shown while push is on. With **Off**, mail notifications are turned off in this browser only. Notifications for approvals, Ambrose and reminders are still delivered. |

The bell (**Waiting**) also has a one-time banner, **Get reminders on this computer**, with **Turn
on** and **Not now**.
<!-- covers: notification.subscribe -->

![Settings → Notifications](../assets/shots/mail-notification-settings.png)

!!! note
    For push to a closed browser, the server must be reachable over HTTPS. If push is marked as
    unavailable for this browser at the switch, ask your administrator; see
    [Push notifications](../admin/push.md).

### The buttons on a reminder notification

| Reminder | Buttons |
|---|---|
| Task | **Done**, **Snooze 1 h** |
| Event, more than 5 minutes before the start | **Snooze 5 min**, **Remind before…**, **Dismiss** |
| Event with guests, more than 5 minutes before the start | **Snooze 5 min**, **Prep**, **Remind before…** |
| Event, about to start | **Snooze 5 min**, and **Join** when the event has a video link (otherwise **Dismiss**). An event with guests also has **Prep**. |

Use **Prep** to open the event with its [meeting prep](calendar.md#meeting-prep). The reminder
is kept as it is. Only two buttons are shown in some browsers. Click the notification itself to open the reminder sheet
in Mailr. See [Snooze, follow-ups and reminders](snooze-and-reminders.md#the-reminder-sheet).

![A desktop notification for an event reminder](../assets/shots/mail-reminder-notification.png)

When desktop notifications are off and a reminder is due while Mailr is open, the reminder is shown
as a small notice inside the page with **Open** and **Ask**.

### Reminder kinds

The switches under **Reminders** apply to every device with reminders from the server.

| Switch | Setting |
|---|---|
| **Events** | `reminders.events` |
| **Tasks** | `reminders.tasks` |
| **Missed** (one quiet notice for reminders that were due while the computer was off or asleep) | `reminders.missed` |
| **Remind again** (every few minutes until you act, at most 3 times) | `reminders.repeat` |
| **Sound** (a short chime with each reminder) | `reminders.sound` |

The places where web reminders are shown (desktop notifications and browser push) are stored in `reminders.web`.
