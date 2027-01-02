# Calendar sharing and import

This page covers the Mailr calendar on the server, sharing, connecting another CalDAV account, importing files,
calendar links and moving calendars into Mailr. Using the calendar day to day is covered in
[Calendar](calendar.md).

## The Mailr calendar

The administrator can provide every user with a calendar on the Mailr server itself. It is then
listed as **Mailr calendar** under **Settings → Calendar & tasks → Accounts**, with the badge **On this
server**. It is connected from the start; no setup is required.

- It holds a calendar named **Calendar** and a task list named **Tasks**. They are your default
  calendar and default task list, unless you already used another calendar for events or tasks.
- You can rename, recolour and add calendars and task lists in it, as in any other account.
- It cannot be removed, and its address and sign-in cannot be changed. To hide it,
  turn off the switch on its card. Its events and tasks are then hidden, and they are kept on the
  server. Turn the switch on again to bring them back.
  <!-- covers: calendar.builtin_hide -->
- Existing calendars can still be connected next to it.

![Settings, Calendar & Tasks, with the Mailr calendar](../assets/shots/cal-builtin-settings.png)

### Shared group calendars

The administrator can attach calendars to a group, such as a family or a team. They are listed
under **Shared** in the calendar list, each with the line **Shared with the … group**.

![The calendar list with a Shared heading and two group calendars](../assets/shots/cal-shared-group.png)

- In most group calendars every member can add and change events.
- Some are view only: they are marked **view only** and have a lock. Only the editors
  named by the administrator can change it. A view-only calendar is not offered
  when you create an event, and nothing is written into it by the assistant, Ambrose, either.
- Some are shared as free/busy only. The line reads **Shared with the … group · free/busy only**. Each
  busy time is shown as **Busy**, without a title or details. The busy times count when you look for a
  free time, and they are also treated as busy times in Ambrose's answers. You cannot change them. Busy times are
  shown from about two months back to a year ahead. The editors named by the administrator see
  the events in full.
- An event set to **Private** is shown to every member as a busy time labelled **Private event**,
  without its title or details, and nobody can change it, in Mailr or in a phone or desktop app.
  This includes the person who made it: a group calendar has no owner. See
  [Private events](calendar.md#private-events).
- You can hide a group calendar with its box, like any calendar, and give it a custom colour. The
  colours of other members are not affected.
- A group calendar cannot be renamed or deleted by members. Only the administrator can.
- When you leave the group, its calendars are removed from your list. Your own calendars are left as they are.
<!-- covers: calendar.group_shared -->

### Share a calendar

Your own calendars in the Mailr calendar can be shared with other people on this server. The
administrator sets who calendars can be shared with: anyone on the server, only people in the
same groups, or nobody.

1. In Calendar, open the menu of a calendar in the left column (the three dots) and choose
   **Share…**. In **Settings → Calendar & tasks → Accounts** you can use the share button next to the
   calendar instead.
2. Type part of a name or an address to find someone.
3. Choose what they can do, then select **Add**:
    - **Free/busy only**: they see when you are busy, without titles, places or other details.
      This level is listed only when the server supports it.
    - **View**: they see every event and change nothing.
    - **Edit**: they add, change and delete events.
    - **Edit and share**: they edit, and they can share the calendar with other people too.

![The Share dialog with two people and three more to add](../assets/shots/cal-share-dialog.png)

- An event you set to **Private** is shown to the people you share with only as a busy time
  labelled **Private event**, at View and at Edit, in Mailr and in their phone and desktop apps.
  They cannot open, change or delete it. You see it in full. See
  [Private events](calendar.md#private-events).
- To change what someone can do, choose another level next to their name.
- To stop sharing with someone, select the cross next to their name. The calendar is removed from
  their list within a minute or two.
- Under your calendar, the calendar list shows **Shared with 2 people**, for example.
- Only calendars can be shared, not task lists. Calendars from other accounts you connected
  (Google, Fastmail, your own server) are shared in those services, not in Mailr.
- If the administrator later limits sharing, the people you already shared with keep the
  calendar until you stop sharing it.
<!-- covers: calendar.share -->

### Calendars shared with you

When a calendar is shared with you, a line is shown above the calendar list, for example
**Rosa Alvarez shared “Clinic rota” with you.** Select the cross to dismiss it. If Mailr is open,
a short message is also shown. No email is sent about it.
<!-- covers: calendar.share_notices -->

The calendar is listed under **Shared**, with the line **Shared by** and the owner's name.

![The Shared heading with a calendar to view and a calendar to edit](../assets/shots/cal-shared-user.png)

- If you can only view it, it is marked **view only** and has a lock. It is not offered
  when you create an event, and nothing is written into it by Ambrose either.
- If the owner shares only free/busy, the line reads **Shared by … · free/busy only**. Each busy
  time is shown as **Busy**, without a title or details, and a tentative event is shown as a tentative busy
  time. The busy times count when you look for a free time. You cannot change them. They are also
  treated as busy times in Ambrose's answers. Busy times are shown from about two months back to a year ahead.
- The owner's private events are shown as busy times labelled **Private event**, without a title
  or details, also when you can edit the calendar, and on your phone and desktop apps too. They
  cannot be opened, changed or deleted.
- Someone can also give access to a group you are in, for example in the mail server's own
  settings. Your rights are then the widest of your grants. When a group grant is wider than your
  own level, this is shown on the line, for example **Shared by Rosa · can edit (through Family)**.
- You can hide it and give it a custom colour. The colours of the owner and other people are not affected.
- You cannot rename or delete it. Only the owner can.
- If the owner allows resharing, **Share…** is shown in its menu, and you can add people within
  the same limits as your own calendars. You cannot change your own level.
- Shared calendars are read by Ambrose like the user's own, and a calendar is never shared by Ambrose.
<!-- covers: calendar.user_shared -->

### Invitations on a calendar someone else owns

When you can edit someone's calendar and add guests to an event there, the owner is the
event's organizer, and you send the invitations for them, as in Exchange and Google
Calendar.

- The invitation is sent from your own address, through your own approvals and undo window, and a
  copy is kept in your Sent folder. The mail begins with, for example, **Rosa Alvarez (sent by
  Sam Lee) invited you to this event.** In the guests' calendar apps, the owner is the organizer
  and you are named as the person who sent it.
- The guests' answers are sent to the owner. They are added to the owner's calendar, and you see
  them there too.
- You and the owner can both change and cancel the event. Updates and cancellations that you send
  name the owner as organizer and you as sender. Those the owner sends come from the owner alone.
- Mail is never sent from the owner's account when you make a change.
- On a group calendar there is no owner: the person who adds the guests is the organizer, as on
  their own calendar.
- Events on your own calendars are not affected: you are their organizer.

### Move your calendars into the Mailr calendar

If you already keep your calendars on another server, such as Davis, Nextcloud or Fastmail, you
can copy them into the Mailr calendar. Connect that account first (see
[Connect a calendar](#connect-a-calendar)). Then:

1. Open **Settings → Calendar & tasks → Accounts**.
2. On the card of that account, click **Copy into my Mailr calendar…**.
3. Read the preview. The preview lists each calendar, task list and address book, its place in the
   Mailr calendar and its number of items. A calendar with the same name as one of yours is
   merged into it. Any other one is copied as a new calendar with the same name and colour.
4. Click **Copy**. A progress bar is shown during the copy. The copy is not stopped when you close
   the window.

![The preview of a copy from Davis, with the counts and the items that are not copied](../assets/shots/cal-migrate-preview.png)

Details of the copy:

- Events are copied with their repeats, the changed and cancelled dates of a series, time zones,
  reminders, guests and links to attachments. Tasks are copied with their subtasks, and contacts
  with their photos.
- Nothing is deleted, here or on the other server. The other account remains connected and
  unchanged.
- The copy can be repeated later. Items already there are skipped.
- When an item differs between the two places, the version in the Mailr calendar is kept. These
  items are counted under **Differ** in the preview. Tick the **Replace** box below the table to take
  the other server's version instead.
- Some things cannot be copied. They are listed under **Set up again by hand**, each with
  instructions: people you shared a calendar with, assistants who could act for you (delegates), calendars
  other people shared with you, subscriptions to calendar links, and invitations still waiting on
  the other server.
<!-- covers: calendar.migrate -->

After the copy, the same events are shown twice, once from each account. To avoid the duplicates, tick one or
both choices under **Switch over**. Both are off until you tick them, and both apply to Mailr only:

- With **Use the Mailr calendar for new events and tasks**, the copies are set as your default
  calendar and default task list.
- With **Hide the copied calendars of …**, the other account's calendars are hidden in Calendar. Show them
  again with their boxes in the calendar list.

Click **Apply**. The other account can be disconnected later.
<!-- covers: calendar.migrate_cutover -->

![The report after the copy, with the Switch over choices](../assets/shots/cal-migrate-done.png)

## Connect a calendar

1. Open **Settings → Calendar & tasks → Accounts**.
2. Choose **Connect a calendar**. In the dialog "Connect a calendar", enter the **Calendar server address** (the CalDAV address the provider gives for other apps, or the server's address, for example `https://dav.example.com/`), your **Username** and your **Password**. When the name is left empty, the server's name is used, such as fastmail.com.
3. Save. Your calendars and task lists are found automatically.

Several accounts can be connected. Each account card shows the server's host, not the full address. The calendars and task lists of each one are listed on the same
settings page, where they can be renamed, recoloured or deleted. The columns **Shows events** and **Shows tasks** show where each calendar is used: a calendar's events are shown in Calendar, its tasks in Tasks, or both, as reported by its server. Change a tick when a calendar is shown in the wrong app. If the same server also holds
address books, contacts are read from it too (see [People & groups](people.md)).

![Settings, Calendar & Tasks, with a connected account and its calendars](../assets/shots/cal-settings.png)

## Import and calendar links

<!-- covers: event.import_ics calendar.subscribe calendar.unsubscribe import.undo -->

The **⋮** at the right of the calendar's top bar has **Import an .ics file…**, **Subscribe to a
calendar link…** and **Calendar settings**.

Use **Import an .ics file** for a calendar file, for example a Google Calendar export (Google
Takeout, or **Settings → Import & export** in Google Calendar). Choose the file and the destination
calendar. Before anything is changed, a summary shows how many events will be added and how many
are already in the calendars, with a few examples. Click **Import** to add them. Events already in the
calendars are left alone, and no invitations are sent. The message afterwards has **Undo**, to
delete every imported event.

![Importing an .ics file, with the counts before the import](../assets/shots/calendar-import-ics.png)

Use **Subscribe to a calendar link** to add a calendar that someone else keeps, such as public holidays
or your children's school terms. Paste its address (`https://…` or `webcal://…`), optionally give it a
name, and choose how often it is checked for changes (every 6 hours to once a week). It is listed
in the left column with your other calendars, read-only: its events cannot be edited, and they do
not count as busy when people look for a free time. Its menu shows the source address, and has
**Refresh now** and **Remove**. The link is fetched by the server, under the same guard as every
other outside address the administrator allows. Without a calendar yet, Calendar shows "No calendar connected yet" with **Connect a calendar** and **Subscribe to a calendar link…**.

A few limits apply to calendar links:

- The address must start with `https://` or `webcal://`. A plain `http://` address can be used only for
  a calendar on the local network, and only when the administrator allows private addresses. A
  link with a redirect from `https://` to `http://` is refused.
- The file can be at most 5 MB, with at most 10,000 events, and at most 5 redirects are followed.
- At most 30 calendar links can be subscribed to.
- The feed's own reminders are not used. Its events are given your default reminders, as set in
  **Settings → Calendar & tasks → Preferences**.
- A time zone defined in the file itself is used only when it is simple. Otherwise that zone's fixed
  offset is used for its events. See [Invitations](invitations.md#time-zones-in-invitations).
- When a link cannot be fetched, the next attempt is delayed: by a day after the first failure, then
  twice as long after each failure in a row, up to a week. With **Refresh now**, the link is fetched at once.

![Subscribing to a holiday calendar](../assets/shots/calendar-subscribe.png)

When an email has a calendar file that is not an invitation, such as a conference schedule,
**Add to calendar** is shown in the reader, with a calendar picker. One event is added for each
event in the file. See [Invitations](invitations.md#calendar-files).

To export, use **Download .ics first** in a calendar's delete dialog, in the left column or in
**Settings → Calendar & tasks → Accounts**. On Android, the calendar and task list menus also have an export.
