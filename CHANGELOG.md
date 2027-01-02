# Changelog

The changes in each Mailr release are listed here, newest first. A release is tagged `v<version>`
on GitHub, and its image is published as `ghcr.io/murtaza-nasir/mailr:<version>`. The Android app
of a release has the same version number; the separate Notes app has its own.

## 0.40.73

- **Approve all:** each approved card now shows its outcome ("Approved · added the task") instead of
  staying at "Approved · in progress" until the Waiting panel is closed.
- **For administrators who relied on the default:** `MAILR_LDAP_LINK_BY_EMAIL` is off by default
  now, so an existing Mailr account is no longer joined to a directory entry with the same email
  address. Set `MAILR_LDAP_LINK_BY_EMAIL=true` to keep the old behaviour, only if nobody can set
  their own address in the directory. An administrator's account is never joined by email, by LDAP
  or single sign-on.
- **Password sign-in with single sign-on:** an account joined to single sign-on signs in through the
  provider. Only administrators can still sign in with a Mailr password. Accounts that are already
  joined are refused at their next password sign-in; their people use the single sign-on button.
- Single sign-on sessions in the browser end after 12 hours (`MAILR_OIDC_MAX_SESSION_HOURS`), and the
  person signs in through the provider again. The limit applies to browser sessions only.
- A new provider check (`MAILR_OIDC_CHECK_MINUTES`, hourly) turns off an account that was deleted or
  turned off at the identity provider, or that left the allowed groups, and keeps groups and the
  administrator role in step between sign-ins. It needs `offline_access` in `MAILR_OIDC_SCOPES`; see
  **When access ends** in the admin guide for the provider settings.
- A turned-off account keeps its API tokens and push notification targets: they stop working while
  the account is off and work again when it is turned on. App passwords made in other apps are
  paused too. Scheduled sends, approved actions and changes for mail providers wait until the
  account is on again; forwards, away replies, reminders and outside calendar and Speakr syncs are
  skipped.
- The directory check changes nothing when every account would be turned off, or when no groups can
  be read while a group rule is set, and shows the reason under **Admin → Diagnostics**. It also
  follows `MAILR_LDAP_USER_FILTER` and, in Active Directory, disabled and expired accounts.
- **Admin → Users** marks accounts turned off by the directory or the sign-in provider.
- Joining an account to single sign-on by email, relinking it, and **Unlink single sign-on** end the
  account's earlier sessions, API tokens and app passwords.
- With `MAILR_LDAP_GROUP_BASE` set, only groups under it count; a warning is shown at start for an
  administrator group given without its DN. Group names match without regard to letter case in
  note, calendar and group calendar sharing.
- Every form of a directory login shares one limit of failed sign-ins.
- Each back-channel logout token is accepted once, and single sign-on refuses an ID token issued to
  another app.
- Speakr is not connected for a turned-off account, and deleting a user revokes their Speakr
  connection.
- Changing the group rules (`MAILR_OIDC_ALLOWED_GROUPS` and related settings) updates group
  calendars and group shares at the next start.

## 0.40.72

- Sign-in with an LDAP directory (Active Directory, OpenLDAP, lldap and others): the directory
  password, allowed and admin groups, nested groups in Active Directory, accounts linked by the
  directory's stable ID, passwords managed by the directory, and `mailr ldap-check` to test the
  settings. See **LDAP sign-in** in the admin guide.
- Single sign-on groups: the claim name can be set (also a path such as `realm_access.roles`),
  groups are read from the provider's userinfo endpoint when the ID token has none, a person who
  leaves every group has no groups at the next sign-in, and new settings allow sign-in only to
  listed groups or email domains. Several admin groups can be listed, and the last administrator
  is never demoted.
- Access ends at the provider: Mailr accepts back-channel logout, so a sign-out or a removed
  session at the identity provider ends the Mailr session. With LDAP, a directory check every hour
  refreshes groups and disables accounts that have left the directory or the allowed groups.
- Admins can unlink single sign-on from an account, and a temporary setting links accounts again by
  verified email after a move to another provider.
- Speakr: a Speakr refusal for group membership is shown as such, and the admin guide lists the
  Speakr settings for Mailr and Speakr on one identity provider.
- Events marked Private on a shared or group calendar show as "Private event" busy blocks to
  everyone but the owner, on the web, on Android and in phone and desktop calendar apps, and cannot
  be changed by them.
- When someone with edit rights adds guests to an event on another person's calendar, the owner is
  the organizer and the editor is named as sending on their behalf; replies reach the owner.
- Sharing: the history of a table shared at View starts at the share; people without the right to
  share see names instead of addresses; notices and open notes, lists and tables update when a
  share ends or someone leaves a group; an admin outside a group can no longer delete its lists.
- Group members see their group's calendars also when their own Mailr calendar is turned off.
- Approval cards: a waiting reply's heading no longer opens the email it answers; a **Reply to**
  line opens that email instead.
- Android: dictation keeps listening through pauses until **Stop**; hands-free dictation ends after
  about three seconds of quiet.

## 0.40.71

- After an approved change to a note or table, Ambrose's reply links to it as a numbered source
  instead of showing a raw note reference.

## 0.40.70

- Mail lists, tables and the calendar load faster: their pages need fewer database queries.
- The web app's first page loads less code: Settings and a few rarely used screens load when they
  are opened, and the mail list re-renders less while scrolling and dragging.
- Dates follow a change of the computer's time zone without a reload.
- An undo in Activity also refreshes the open conversation.

## 0.40.69

- The web app starts faster: the styles of the calendar, tasks, notes, onboarding and the assistant
  load when those screens open, so the first page loads about 150 kB less.
- In the Office style, a custom accent colour keeps text readable on the active folder and the
  selected message (WCAG AA), on the web and on Android.
- Clearer wording for a shared calendar, note or table owned by a group, a cancellation from an
  unverified sender and a routine action already done by another routine.

## 0.40.68

- Filters can forward mail again. **Settings → Mail → Filters** has a new **Forwarding addresses**
  list: add an address, enter the code sent to it, and filters can forward to it. Before, no screen
  could confirm an address, so a filter with **Forward it to:** could not be saved.
- Admins can let filters forward to any address without a code: untick **Filters forward only to
  verified addresses** under **Settings → Admin → Data & privacy → Data policies**. Local-only mail,
  Spam, Trash and mail from blocked senders are never forwarded.
- The assistant: **Stop** also stops a search or tool that is still running. A tool that keeps
  failing ends the answer with a short note instead of more attempts. An answer that was cut off
  says so, and an empty answer is asked for once more.
- The assistant asks before it creates a skill, or makes a skill run on its own or on more mail,
  after it has read email in the same conversation.
- The assistant finds labels whatever their capitals, and an assistant without access to local-only
  mail no longer sees the addresses and signatures of local-only accounts.
- An assistant conversation can be continued only by the person or app that started it.
- `MAILR_ALLOW_SIGNUP` is gone: no screen offered sign-up. Admins add people or send invites.
- Requests slower than one second are now logged (`MAILR_SLOW_REQUEST_MS`, was two seconds).
- The server image is about 260 MB smaller. Learned models (importance, categories and label
  suggestions) are retrained once after the upgrade; until then Mailr uses its built-in rules for
  them.
- Settings has eight groups instead of nine, and fewer, clearer pages. You: Profile (picture and
  all your names), Region, Sign-in, Devices & apps (signed-in devices, app installation and every
  app password), Data (activity, notes export, recent imports). Mail: Importance and Junk &
  Screener are pages of their own; blocked addresses are under Junk & Screener, and Speakr is
  under Mail → Accounts. Calendar & tasks: Accounts and Preferences. Notifications: one page,
  with quiet hours. Ambrose: six pages, with Routines (automatic routines, skills and sweep rules)
  and Mail help. Admin: Calendars & sharing and Phones & apps. Old links and bookmarks still open
  the right place.
- Approvals and failed messages are no longer in Settings. Pending approvals and the approval
  history are in the Waiting panel; failed messages are in the Outbox. Both are there in simple
  mode too.
- Reminder sound and the missed-reminders notice are one setting for the account, the same in every
  browser and on the phone. "Tomorrow morning" uses the morning hour from Settings, and the
  morning hour follows the 12- or 24-hour clock.
- Settings → You → Data → Recent imports lists the last imports of notes, events and contacts, each
  with Undo.
- Change password shows only to people who sign in with a password.
- Admin → Users asks before making someone an admin or turning off their sign-in, and says when it
  is done. On a phone, each user is a card with its actions in view.
- Label list choices are menus, so the choice is read out and visible in every style.
- Unblocking one address no longer leaves it selected, and a failed unblock says so.
- The setup card counts the steps the guide shows (seven when the assistant is off).
- Buttons and labels in Settings are in sentence case, row labels have no colons, and the last
  English words in the translated settings pages are translated.
- The memory kind "Routine" is now "Habit", so it is not mixed up with the assistant's routines.

- Someone who leaves a group no longer keeps access to the group's "Can view" and "Free/busy only"
  calendars they were an editor of. Before, they could still see and change those calendars, on
  the web and on their phone.
- Changing a table column's type no longer breaks a saved view that filters or totals on it.
  Filters and totals that do not work with the new type are taken out of the view, and Undo puts
  them back. Before, the table did not open, the Notes page looked empty, and the nightly copy of
  notes and tables stopped.
- Android calendar: changing the colour or reminders of "All events" from one event of a repeating
  series keeps the series' first date. Moving it with "All events" moves every event by the same
  change. Before, the series started again at the event you changed, and the earlier events were gone.
- Android Notes: a note you leave right after typing keeps its last words.
- Android Notes: undoing a change made offline, such as a new colour, keeps the earlier edits to the
  same note or row.
- Notes app: signing out removes the account's notes, unsent changes and reminders from the phone.
- Notes app: the first reminder you set asks to allow notifications, so reminders show on Android 13
  and later. When notifications are off, the reminder window says so and has "Turn on".
- Android: signing out stops sending the phone's calendars, and the next account to sign in on the
  phone does not send them.
- Android Settings has the same groups as the web: You, Look, Mail, Calendar & tasks,
  Notifications and Ambrose, each on a page of its own. Reminder alerts and the privacy switches
  are under Notifications.
- Android composer: **Help me write…** in the ⋮ menu asks Ambrose to write the message or edit the
  text already there, with Undo. **Insert free times…** adds a free time from the calendar as a line.
- Android Notes: **Remind me** has **Pick a date and time**, and **Add link** under a note links it
  to an email, event or task.
- Android: a reply in a conversation that was already notified notifies again, and an expired
  sign-in is noticed in the background with a notification.
- Android: Back from a search or folder returns to the view before it, and the search bar has a
  clear button. Back on a Calendar, Tasks, Notes or Ambrose tab opened in the app returns to Mail.
- Android: email text follows the phone's font size.
- Android: when push messages stop arriving for three days, mail is checked every 15 minutes, and
  Settings says that no push message arrived.
- Android calendar and tasks: a change that fails because the server is busy is sent again later
  instead of being lost. Undo after a delete is offered only while it can still work.
- Android calendar: the side pane's editors ask before closing with unsaved changes, and keep what
  was typed after a rotation. An RSVP or new date from a reminder applies to that one occurrence.
- Android calendar: the hour column fits a large font size, widgets show each event's own colour and
  update at once, and a full-screen reminder lets the screen turn off after a minute.
- Android calendar: when event or task reminders are switched off in Android settings, Calendar and
  Tasks say so, with a button to that setting. A refused change names what was refused, such as a
  delete or a completion.
- Android Notes: a list title or line typed just before leaving is kept, a duplicate line offers
  **Add anyway**, and **Add all** has one Undo. Deleting a table or a section asks first.
- Notes app: shared text keeps its hashtags as text, the counts after sharing or speaking say how
  many lines were added, and **Continue as** still signs in when Android closed the app during
  the question.
- A scheduled email is no longer listed in Drafts, where changes to it were saved but the earlier
  version went out and the changed draft was then deleted. Editing it from the conversation now
  cancels the scheduled send first and says so; send or schedule it again when it is ready. The
  same holds for an email during the seconds before it is sent.
- Undo of an email sent before it was saved as a draft now keeps it in Drafts. Before, the text
  was lost when the page was reloaded or closed.
- Changing "This and following events" of a repeating event keeps the number of times it repeats.
  An event set to repeat 10 times used to repeat without end after such a change. Moved, edited and
  deleted single occurrences after that point now stay as they were, and a change that fails part
  way leaves the event as it was.
- Shorter, plainer wording throughout the app, and one word for each idea on the web, the phone
  and in the help pages.
- A reply that arrives at the same moment as the email it answers now joins that email's
  conversation. Before, the two could end up in separate conversations.
- Deleting a label with _ or % in its name no longer removes other labels' folders on Gmail and
  IMAP accounts.
- Merging two conversations keeps their linked events, assistant work and waiting sends.
- Emails with a very long sender name or address are stored. Before, they were left out.
- Searching for text with _ or % in it finds only that text.
- An away message replies once to each sender. It does not reply to mail that does not name you
  in To or Cc, nor to mail that came in before the away period started.
- Approving a scheduled send from the assistant keeps its scheduled time.
- Moving held mail from the Screener to the Inbox allows its sender. "Forget" on a blocked domain
  unblocks every address in that domain.
- Importing a contact card keeps every email address on the card. A card with one address that is
  too long no longer stops the import.
- A calendar import that stops part way can still be undone for the events it added.
- A mail file import that restarts after an interruption reports the counts of the whole import.
- Removing a mail file import also removes its uploaded file. Uploads nobody imported are removed
  after 7 days.
- Deleting a label on an IMAP account no longer waits for good when some of its mail was never
  synced. That mail is kept in Archive.
- A send that stopped half way is marked "may have been sent" and checked against Sent mail,
  instead of staying in the Outbox.
- A reply still goes out in its conversation when the email it answers was deleted for good.
- Wrong current passwords on the change-password form count towards the sign-in limits.
- Confirmation codes for forwarding addresses can no longer be sent again after too many wrong
  tries, and the code email is in your language.
- Unsubscribe uses the web link when the mail address in the unsubscribe header lists several
  addresses.
- Summaries link only to emails in the conversation they summarise. A summary that fails says
  so, and tries again after ten minutes.
- Zip codes, course numbers and tax numbers in an email are no longer shown as sign-in codes.
- Action buttons from an email's built-in markup show only for verified senders that link to
  their own site.
- Admin → Models: an empty, long or repeated endpoint name is refused with a reason. Renaming an
  endpoint keeps the models that people chose on it. A model removed from an endpoint's list is no
  longer used for people who chose it.
- Admin: deleting a model endpoint is recorded in the audit log.
- `mailr rethread` is removed; `mailr rethread-split` does the same work and keeps mute, snooze
  and follow-ups. Repair commands are now under `mailr maintenance`, and the one-off repairs of
  a new version run once on their own after the upgrade.

- Compose: a file that failed to upload now has a **Retry** button, and **Send** asks before the
  message goes out without it. Before, the file was left out without a word.
- Compose: turning the signature off is kept when the draft is opened again or a send is undone.
- Compose: **Discard** right after typing now deletes the draft. Before, a save still on its way
  could bring the draft back.
- An inline reply is saved when the conversation is left with **Back** or another conversation is
  opened at once.
- **Send and archive** archives the conversation once the message has gone. An undone or failed
  send leaves the conversation in the Inbox.
- **Undo** after sending a saved draft opens it as it was sent, without an "Updated by" notice.
- The assistant: **Stop** followed at once by a new question no longer stops the new answer.

- Long conversations keep every unread message in view. Before, unread messages in the middle
  could be hidden behind the "older messages" button.
- Plain-text emails with answers written between quoted lines show all of the answers. Before,
  everything after the first quoted line was folded away.
- Dark mode: emails coloured with old-style font colours are shown on a light background, so dark
  text stays readable.

- Advanced search: sizes in megabytes or kilobytes work in French and Russian. Before, the size
  was read as bytes, so the search (or a filter made from it) matched almost every message.
- Image attachments show as small previews in a message, so opening a message with many photos
  no longer downloads every photo at full size.

- A message from an account without an outgoing server now says "This account has no outgoing
  server" and offers **Mail accounts** instead of a **Retry** that could not work.

- Signing out now also clears recent searches, folded labels, the pinned notes list and other
  things remembered for that person, so the next person on the same browser does not see them.

- Side panels: the Tasks panel asks to connect a calendar when none is connected. When tasks,
  calendars or lists fail to load, the panels say so and offer **Retry**, instead of asking to
  connect a calendar that is already connected.
- Notes panel: items typed into the add line stay there when saving them fails.
- Tasks panel: **Completed** shows "20+" when there are more completed tasks than it lists.
- Calendar panel and quick add: "Nothing today", "Next:" and "(new)" are translated.

- Tasks panel: **Delete** in a task's sheet or editor now offers **Undo**, as the Tasks app does.

- Command palette: **New event**, **New task**, **New list** and **Go to** work in every app
  language. Before, they worked only with the English words.

- Sidebar labels: the arrow that folds a nested label works with the keyboard and tells screen
  readers whether the label is open. A folded label stays folded after a rename.
- Sidebar labels: **Enter** in the rename dialog saves. The menu now says **Rename** and **Delete
  label**. Deleting the label that is open goes back to the Inbox.

- Mail review card: two senders with the same name (two "Amazon" addresses) get a row each, with
  the address shown, so **Always …** applies to the sender it names.

- **Reply all** to a message I sent leaves out my own other addresses.
- Forwarding a message with many attachments no longer slows the app for a moment.

- A very wide HTML message on a phone no longer shrinks to unreadable size: it shrinks to half size
  at most, and the rest scrolls sideways. A long unbroken string in a table no longer makes the
  message tiny or cuts it off.
- The organiser line of an invitation reads as one line of text on a phone.

- The mail list leaves a gap between the names and the message count.
- Outbox and Scheduled no longer show a "0 of 0" counter over their list.
- Every theme says "No conversation open" when the reader is empty.

- An image that is held back or does not load shows a muted box with a picture sign, not the
  browser's broken-image icon.
- The reader's "to" line says "me" for the account's own addresses.

- Texts in the sidebar, the palette and Ambrose that stayed in English now follow the app
  language: "Open note", "Open event", "Open task", "tried again", task hints and more. File sizes
  and account counts use the language's number format.
- Quick settings headings are in sentence case; "Text & spacing" is now "Density".

- Ambrose with a screen reader: a streaming answer is no longer read again on every change; one
  "Answer ready" line says when it is complete. The / list says which option the arrow keys reach.

- Ambrose: two quick pastes no longer go past the five-file limit, and files attached but never
  sent are deleted when the panel closes. An edit Ambrose made to a draft is not made a second
  time when the chat reconnects.
- The calendar beside mail becomes editable again as soon as the connection returns.
- Moving mail into the Inbox raises the Inbox count at once.

- Ambrose's finished answers show how long they took and how many conversations Ambrose looked at.
- Search across apps: a long note match is cut with an ellipsis and leaves the title its room.

- Ambrose's Chats list has **Show older** at its end, so chats past the newest 50 can be opened
  without a search.

- On a phone the inline reply takes the whole width.
- A send that may have gone out shows as not sent in the conversation, with its choices, not as
  "Sending".
- Invitation replies ("Ann accepted"), "repeats", "me" and the Back tip follow the app language.

- The wait while Mailr reads an email for **Create event** or **Add to tasks** has **Cancel**, and
  Escape leaves it.
- A conversation summary that does not arrive stops being asked for after two minutes and offers
  **Retry**.

- **Translate** puts a message into the app's language, not always into English.

- Compose uses the server's attachment limit (35 MB unless the server says otherwise), not a
  fixed 25 MB, and asks before sending files that add up to more than that.

- Compose: when **Replace image** or **Send at full size** cannot upload, the image that was
  there stays in the message.

- **Always display images from** is saved to the account, so every browser and device shows that
  sender's images. Senders chosen earlier in this browser are added to the list once.

- A message's **⋮** menu has the same **Create from email** choices as the reader's toolbar
  (Event, Task, Note, List), for that message. A new note opens at once in both places.

- Remote images fetched through the egress proxy are refused when their host name points at a
  local or private address.

- An email that Ambrose or an agent asked to send, once approved, waits the same undo window as
  a normal Send, with **Sending… Undo**; Undo opens it to edit.

- Search box texts such as "Search calendar" are worded whole in each language, so German nouns
  keep their capitals; section names keep their own capitals in "No … conversations".

- Enter in an empty search box no longer jumps to the Mail inbox from Calendar, Settings or
  People.

- Approval grant messages ("Allowed for 12 hours", "Undone for …") read correctly in every
  language.

- **Print** in a message's menu prints that message only; **Print all** opens every message
  before printing.

- A send whose attempt failed says **Retrying at …** with the reason in the Outbox, the thread
  and the toast, instead of **Sending…**; a Retry that works ends with **Message sent.**

- A reply scheduled for later says **Scheduled for …** in its conversation, with **Edit**, which
  cancels the scheduled send and opens the draft.

- Settings → Activity names a conversation by the subject the list shows, not the latest
  message's "Re: …".

- Offline: the **Queued until online** toast and its Undo go once the change is sent; a
  conversation opened offline shows one offline notice (the page's), and a cut preview ends
  with "…". Shorter offline and install texts.

- Shorter, plainer texts in the reader, invitations and compose ("Opened the saved draft.",
  "New reply", "Added to calendar", "Sender not verified …"); Help me write's button reads
  **Write** or **Rewrite**; Insert free times says when the times could not load.

- Plainer assistant and panel texts; the assistant's intro now says that sending and changes
  need approval unless allowed in Settings → Agents & API.
- Nightly backups of calendars, contacts, notes and tables are much smaller: files are gzipped, a
  file that did not change is not stored again, and a night with no change reads and writes
  nothing. Opening, pinning or labelling a shared note no longer makes a new notes backup. Restore
  reads old and new backups.
- Group notes, lists and tables are backed up once per group, and stay in the backup (and open for
  the group) when the person who made them is removed.
- The calendar backup keeps calendar links (subscriptions), and `mailr calendars restore`
  subscribes to them again. Restore no longer matches a backup to a user by number when the email
  address differs.
- Calendar: an event whose end is before its start, whose repeat ends before it starts, or with a
  repeat count or interval of 0 is refused with a clear message, and so is a guest address that is
  not an email address. Before, such events were saved and some vanished or failed later.
- Calendar: an event at the hour the clocks change keeps its length. A 2:30 AM start on the
  spring-forward night moves to 3:30 AM and stays an hour long; the repeated autumn hour no longer
  makes a one-hour event two hours long.
- Calendar: "this and following" on a series without a time zone no longer keeps the chosen day in
  the old series.
- Calendar API: a start or end without an offset is read in the zone named in `tz` (as the field
  says), and an app token that sends an unknown field (such as `rrule` for `recurrence`) gets an
  error instead of a plain event. Errors from the calendar server no longer show its addresses.
- Calendar: when a shared calendar or task list becomes view-only, new events and tasks go to a
  calendar you can change instead of failing, and a view-only calendar can no longer be chosen as
  the default.
- Reminders: "Done" on a notification for a repeating task completes that one occurrence and moves
  the task to its next date, as the checkbox does. Before, it completed the whole series.
- Calendar: after you remove a calendar account, the Android app drops its events and tasks.
- API: a token's rule that blocks one task list now also holds for bulk actions and tag changes
  that touch a task in that list.
- Notes: Undo after removing a reminder that has already rung puts it back. Before, Undo failed
  with "That time has passed".
- Tables: a date and time typed or imported with a UTC offset (such as 14:30+05:00) is shown at
  the right time in your time zone. Before, the offset was dropped.
- Recordings: news from Speakr that arrives while Mailr is already reading recordings is picked
  up at once, not at the next check ten minutes later.
- Reminders: the reminder list no longer keeps reminders for tasks that were completed or deleted
  in Tasks, on the phone or by the assistant.
- Calendar links: a feed that changes only its download stamps (as Google's public calendars do)
  no longer makes every event download again on each refresh, on the web and on phones.
- Invitations: changing one occurrence of a repeating event sends an update that names that
  occurrence, its new time and its old one. Cancelling an occurrence that was moved earlier now
  reaches guests whose calendar apps had refused the cancellation as out of date.
- Lists: a phone whose clock runs fast no longer blocks later ticks and unticks from other devices.
- Calendar: a large .ics import runs on the server, and the import dialog shows how far it has
  got. Undo takes back everything written, even when the import stops part way.
- Notes: pasting more than 20,000 characters into a note keeps the first 20,000 and says so.
  Before, the editor dropped the rest without a word, and the capture box showed an error in English.
- Notes: when the notes cannot be loaded, the page says so and offers Retry, instead of "Notes
  you add show here".
- Calendar: an event without reminders of its own shows the default reminder that will ring, such
  as "10 minutes before (default)", instead of "No reminders".
- Calendar on phones: Today is an icon, so the header keeps room for the month or week shown.
- Recordings: a paused recording is no longer offered for recovery or deletion in another tab.
- Reminders: the result line of a custom reminder and its units ("hours before") are in your
  language.
- Tables: a double click on Save in the row form adds one row, not two, and "Save and add
  another" shows one "Row added" message.
- Recordings: when the list cannot be loaded, the page no longer also says "No recordings yet".
- Lists: an item typed as "1/0 cup sugar" keeps its text as typed instead of reading a quantity of 1.
- Tables: a "last N days" or "next N days" filter takes a whole number up to 3,650 days; a larger
  number no longer breaks the table.
- Calendar links: removing a link while it refreshes no longer brings its events back.
- Reminders: an event or task without a title is shown as "(No title)" in your language.
- Recording orders and assistant decisions: a model answer with a confidence of 0, or a test
  threshold of 0, is taken as 0.
- Tablets (720 to 1023 pixels wide) get their own layout: the side bar folds away and the menu
  button opens it over the mail. Phone layout now starts below 720 pixels.
- Dates follow your region when English is the language: "Dec 3" in the US, "3 Dec" in the UK.
- On a short screen, such as a phone turned sideways, **Compose** is in the top bar instead of a
  floating button that covered the mail.
- Selecting a whole page of mail no longer pushes the list down when the "Select all" banner appears.
- The tip about an account's own folders is now at the foot of the side bar, with a light bulb.
- A search with parts Mailr does not understand says so under the search box ("Not understood:
  …"); before, those parts were quietly ignored.
- Compose on a phone: the window buttons that do nothing there are hidden, and **Send** and
  **Discard** stay in view at the two ends of the button row.
- The command palette finds settings by the start of any word in their name.
- Mailr opens faster: the first download is about 15% smaller, and the command palette, the date
  pickers and **Insert as draft** load only when needed. Archiving no longer reloads the counts and
  labels each time, and an open tab asks the server for changes less often.
- Typing in a long message no longer slows down.
- Tables show counts in your language ("3 Zeilen", not "3 rows").
- Keyboard and screen reader fixes: every button shows a focus ring, the arrow keys move into a
  row's buttons, dialogs keep the focus inside and give it back when they close, a dialog no longer
  closes on a stray click after you typed in it, and buttons and areas have names that match what
  they show. In Tasks, **Delete** questions put the focus on **Cancel**.
- Phone: buttons are at least 44 pixels tall, and the screen no longer jumps when the keyboard opens.
- Quick add takes a weekday next to a time from the middle of the text: "Call Dana fri 3pm 1400"
  is due Friday at 15:00, titled "Call Dana 1400".
- Calendar: a cancelled occurrence of a series you organise is left out of the calendar views. The
  details of the series give the number cancelled.
- Calendar: changing or deleting one occurrence at a time where the series has none is refused
  with a message, not saved as a stray change.
- Calendar: time zone ids with a vendor prefix that ends in a one-word zone, such as
  `/mozilla.org/20070129_1/Japan`, are read correctly.
- Calendar: the outcome of an invitation, reply or cancellation on its card is in your language.
- Notes: a person with view access sees only the versions saved since the note was shared with
  them.
- Undo labels, table history, note approval cards and the errors of sharing, lists and edit
  conflicts are in your language.
- Tables: a CSV value such as "1.2.3" or "1,234,56" stays text and is no longer read as a number.
- Lists: checks that reach the server late, from a phone that was offline, are learned as a trip
  of their own, and of two taps within two minutes the later one counts.
- French: the Waiting panel is "À traiter", so it no longer shares a word with snoozed mail.
  Brazilian Portuguese: a digest is a "compilado", distinct from briefs and summaries.
- The assistant sends only the tools a question needs, so a question costs fewer tokens.

## 0.40.67

- New email from someone who writes often no longer waits behind other emails from the same
  person. Such emails used to wait up to five minutes before they appeared.
- Nightly database backups are smaller and are written in about a third of the time. The
  search data for similar emails is left out, and is computed again from the mail after a restore.
- Archiving, marking read and labelling are faster, most of all for many emails at once.
- Emails larger than about 10 MB are now checked for spam. The check failed for them on every
  try, so such an email was never scored.
- Pictures in an email now show when the sender's mail program broke a picture's web address over two
  lines. Before, none of that email's pictures were loaded ahead of time.
- An email dated in the future, by a wrong clock or by spam, is dated when it arrived. It used to
  stay at the top of the inbox until that date.
- Notes on the web: when a new note cannot be saved, for example a pasted text longer than 20,000
  characters, the "Take a note" card stays open with your text. The text used to be lost.
- A title, note, label or event text with an invisible NUL character, which text copied from some
  PDFs has, is saved without that character. Saving used to fail, and a calendar event or task was
  made although an error was shown, so trying again made it twice.
- With a hosted model through OpenRouter, summaries, triage, translations and other short tasks no
  longer spend time thinking first. They come back sooner, cost less, and are no longer cut short
  when the thinking used up their length limit.
- The Docker image is about 1.15 GB instead of 2.25 GB.
- The web app opens faster: it loads only the look you use, and asks for the other inbox tabs in one
  request instead of one each.

## 0.40.66

- On the web, when you delete or archive mail with the pointer over the list, the email under the
  pointer stays where it is, even at the end of the list. The list closes up when you move the
  pointer away from it.
- On the web, when you delete several emails quickly, each next email opens in order, and an email
  you have just deleted no longer comes back for a moment while the others are being deleted.
- A new event made without choosing a calendar no longer goes to a read-only calendar when that
  calendar was listed first while the calendar account was connected.
- On the web, the menu you open by right-clicking an email no longer grows a moment after it opens.
  "Remind me if no reply" is always in it, dimmed when you have not written in the conversation,
  so the item under your pointer stays the one you aimed at.

## 0.40.65

- On Android, the Notes, Tasks and Calendar screens can be added to the home screen or to the menu
  that opens when you touch and hold the Mailr icon, from each screen's ⋮ menu. A tap on the
  shortcut opens Mailr on that screen. In the Mailr icon's menu, screens come after Ask and Dictate
  and before your notes.

## 0.40.64

- Emails are grouped into one conversation only when they reply to each other. Separate emails with
  the same subject from one sender, such as card alerts, receipts and shipping notices, are now
  separate conversations, so a new alert no longer brings earlier archived ones back into the
  Inbox. A reply with a new subject starts a new conversation. A reply whose mail program left out
  the reply headers still joins its thread when its subject starts with "Re:" and its sender took
  part in the conversation in the previous 45 days, and calendar answers such as "Accepted:" stay
  with the invitation.
- For administrators: `mailr rethread-split` (previously `mailr rethread-automated`) separates
  conversations that were grouped by subject alone under the earlier rules. Conversations split or
  merged by hand are left alone.

## 0.40.63

- On Android, a note or list can be added to the app's long-press menu from its menu, beside Ask and
  Dictate. The shortcut opens the note in Mailr and shows its current title, as does a note added to
  the home screen. While a note is archived or in Trash, it leaves the long-press menu and its
  home-screen shortcut is turned off.
- On Android, checking or unchecking an item in a store group of a checklist no longer makes the
  item jump for a moment.
- On the web, in the Workspace look with compact rows, an email's labels show as small tags beside
  the account dots. They used to be hidden with the preview line.
- Settings → Agents & API shows the five latest approval decisions, with "Show more" for the rest,
  so the sections below the list are no longer pushed far down.

## 0.40.62

- On the web, when you delete, archive or move mail in an inbox section, the next email takes its
  place at once, so the rows below no longer jump a second later. While your pointer is over the
  list, new mail waits to appear until you move away or pause, and mail removed on another device
  stays in its place, faded, until then.

## 0.40.61

- On the web, picking a date and time for snooze, follow-up reminders, scheduled sending, task and
  note reminders and Find a time now uses the same fields as the calendar: you can type a date such
  as "fri" or pick one from a month, and pick a time from a list.
- Bulk mail that mentions a discount, a webinar or a deal once in passing, such as a conference
  acceptance with an early-registration discount, is no longer put in Promotions on that word
  alone. Clear sales mail ("30% off", "shop now", a sales word in the subject) still is.
- On the web, when an approval card is about one email, draft, task, event or note, its title is a
  link: you can open that item from the card, before or after you decide. A draft opens in a
  compose window.

## 0.40.59

- On the web, on a review card in the Ambrose chat, every email's subject is a link: it opens that email
  beside the chat, and the card stays as you left it. On a phone, Ambrose steps aside and "Back
  to Ambrose" returns to the card.

## 0.40.58

- A picture sent as an inline image that the message body never shows, such as a photo booth's
  photo under a one-line message, is now listed with the attachments. It used to show nowhere.
- Remind before on a calendar event is saved again. It failed with "Server error. Try again", so
  the change stayed in the phone's sync banner and the reminder never came.

## 0.40.56

- On the mail list, when you delete, archive or move every conversation on a later page, the
  list goes back a page, and the range above it counts what the list holds now. It used to stay
  on an empty page under the old count.
- Later pages stay in step with the list when new mail arrives or conversations leave an earlier
  page, so no conversation falls between two pages. Pressing Older twice quickly moves one page
  at a time.
- When Ambrose writes a new draft in the chat, the draft opens in a compose window, so you no
  longer look for it in Drafts (web and Android).
- In messages such as "Message sent", the button sits next to the close cross.
- When you ask Ambrose about an event or a task with its Ambrose button, "this" in your question
  means that item, also when the inbox is on screen. Ambrose used to pick an email from the list
  instead.
- A reply from Ambrose that says nothing has been changed yet no longer shows the warning "no
  change was saved", and the reply after you approve a change is judged on its own.
- Notes: the "Take a note" box grows with its text, so a pasted note shows in full. An open note
  appears in the middle of the notes in the Classic and Focus themes, also with the sidebar or a
  side panel open.

## 0.40.53

- No changes to the app: corrected examples in the source code and the release notes.

## 0.40.52

- The weekly review card of memories is short: one line per person or topic with a count, and
  a topic's suggestions show when you open it. One conference or project under several names is
  one topic there and on the Memory page (web and Android).
- After you approve two of Ambrose's cards one after the other, Ambrose reports both. The second
  approval used to be left out when the reply to the first was still being written (web and
  Android).
- On the mail list, a row's buttons go away when the mouse leaves, also after you click one of
  them or come back from a message.

## 0.40.51

- Ambrose's memory: no more copies of what it already knows. Before suggesting memories from your
  mail or a chat, Ambrose reads the memories and waiting suggestions about the same people and
  topics, and updates one of them instead of adding another. A suggestion that says the same as
  one already waiting is merged into it.
- A suggested change to a memory you kept shows that memory under it. Keep changes the memory in
  place (web and Android).
- Reviewing suggestions without opening Settings: Ambrose asks "Remember …?" with Yes and No
  under the reply to a message that states something lasting, the Ambrose panel shows how many
  suggestions wait, and from Monday morning a review card at the top of the chat lists them by
  topic, to keep, merge into another memory, drop or make into a task (web and Android).
- A merged memory is one memory, with "Merged from 2 notes" and the earlier words under it.
- Once a week Ambrose looks for saved memories to merge or retire (a commitment past its date, an
  event that is over) and suggests it; nothing changes until you keep the suggestion. Tidy on the
  Memory page does it now. To review is grouped by person or topic.
- The same project or conference under another name ("PDC 2027", "the 2027 PDC meeting") is one
  topic, and an agent's "remember" no longer adds what a memory already says.

## 0.40.50

- Ambrose's memory: fewer and better suggestions from your mail. Ambrose is told today's date and
  suggests only lasting things (one memory per project, open commitments), and no longer suggests
  meetings, accepted invitations, details inside one project, or the same thing in other words.
  Suggestions it is unsure of are left out.
- A commitment with a date stops being used three days after that date, and one whose date has
  already passed is not suggested.
- Suggestions not reviewed in 30 days, or past their date, are removed. While 15 wait, nothing new
  is suggested and the Memory page says so (web and Android).

## 0.40.49

- Reminders on the web: a reminder is shown once per browser. It reaches a browser as a Web Push
  and through every open Mailr tab; each alert now carries one id, and the service worker shows it
  once. Before, Firefox on a Linux desktop showed a popup for each copy (three for one reminder
  with two tabs open). A repeat (Remind again) still alerts again.

## 0.40.48

- Admin: the Speakr section is now called **Speakr server**, and its checkbox **Connect Speakr when
  people sign in**. Its descriptions and the **Check** result are clearer.

## 0.40.47

- Forwarded notes: Ambrose reads the whole forward, including the forwarded email, and is told when
  Mailr found a meeting invitation in it. Before, a note such as "Add this to my calendar" above an
  Outlook forward was answered with "no invitation", because only the note was read.
- Ambrose: in a conversation, a message that forwards an email is marked, so the forwarded email is
  read in full. Replies, whose quotes are the earlier messages of the thread, are not marked.

## 0.40.46

- Speakr for everyone: Speakr accounts are not created from Mailr. A person without a Speakr
  account signs in to Speakr with single sign-on once, and is connected at their next Mailr
  sign-in; Mailr tries again after an hour instead of a week. The message to that person and the
  admin **Check** say so.

## 0.40.45

- Speakr for everyone: an admin can set one Speakr address for the server (Settings → Admin →
  Integrations). It is filled in when people add Speakr, and with single sign-on people can be
  connected at each web sign-in without a step of their own. Each person sees a notice, and an
  account they remove is not connected again. The sign-in never waits for Speakr. **Check** asks
  the Speakr server what it supports. Nothing changes until an admin sets the address.
- Speakr: removing an account that was connected with single sign-on also revokes its token in
  Speakr. A pasted token is left alone.
- Speakr: an account connected with single sign-on gets instant updates right away, and its
  webhooks permission is no longer shown as a warning.
- Speakr: when Speakr has no account for you, the reason is named (sign-up closed, an existing
  account to link, or the server's email rules).

## 0.40.44

- Speakr: a Speakr account can be connected with single sign-on, when Mailr and Speakr use the
  same sign-on and the Speakr server allows token exchange. You sign in again, and a token for
  Mailr is created in Speakr; nothing has to be copied. The same button renews the token, and the
  old token is revoked in Speakr when the Speakr version permits it. Pasting a token still works.

## 0.40.43

- Tasks: a completed task keeps no reminders in the calendar store, so desktop apps such as
  KOrganizer no longer show reminders for tasks that are done. The reminders are set aside on
  completion and put back on a reopen. Tasks completed or reopened in another app are corrected
  at the next sync, and so are completed tasks from earlier releases.

## 0.40.42

- Web notes: Clear checked right after checking an item now clears it too; before, the clear could
  reach the server before the check and leave the item behind.

## 0.40.41

- Group calendars can be shared with the group as **Free/busy only** (Stalwart 1.0 or later).
  Members see "Busy" blocks with no titles, places or guests, in Calendar, Find a time and Ambrose;
  the calendar's editors see and change everything. Admins can switch a group calendar between
  Can view and Free/busy only; members' copies drop or regain the details at their next sync. On
  Stalwart 0.16 the level is not offered, and the API refuses it.
- Web notes: a checklist item checked while the note is open, here or on another device, now stays
  in its place, ticked and struck through, until the note is opened again; "N checked" and Clear
  checked include these rows, and the move into the fold after 600 ms is gone.

## 0.40.40

- Android (both apps): a checked item on an open list stays where it is, ticked and struck
  through, until the list is opened again, so the list no longer moves while you check items off.
  "N checked" counts these items and Clear checked removes them.
- Android (both apps): checking an item on a list opened from a link no longer scrolls back to the
  linked item. That item's mark fades after 3 seconds or at the first touch. Notes app 2.1.5 (32).
- Ambrose can see images: photos and scans in your mail and PDF pages reach the chat model when it
  can view images, at most four per question, never a local-only image to a hosted model.
  Settings → Ambrose → Models → "Let Ambrose see images".
- Attach images and files to a message to Ambrose: paperclip, paste or drop on the web, the attach
  button and the new "Ask Ambrose" share target on Android. Thumbnails and file chips stay in the
  chat and are deleted with it.
- Word, Excel, PowerPoint, OpenDocument and RTF files are now read as text by Ambrose and by
  `get_attachment` (MCP and REST), with caps against ZIP bombs and huge sheets.
- Admin → Models shows which models can view images, detected from the server (OpenAI-compatible
  `/models`, llama.cpp `/props`, Ollama `/api/show`), with a per-model override and a Detect
  button. Existing endpoints are checked automatically at worker start and daily until their
  server answers, and an admin's override is never changed.

## 0.40.39

- Approval cards show the kind of request and who asked at the top, the item's own title as the
  heading (two lines, with "more"), its key facts on one line, and a short reason with ⓘ for the
  whole explanation.
- Approval card buttons fit on one row: Allow once, Deny, a grants menu that shows how many other
  waiting requests a grant also approves, and ⋮ with Ask.
- Consecutive requests of one kind from one chat or agent are grouped ("claude-code wants to add 2
  tasks"), with Allow all and Deny all for exactly the listed requests (web and Android).
- `POST /approvals/decide-many` reports an unknown id as `not_found` and still decides the others;
  every approval card carries `head` (kind, label, name, short reason).
- Fixed: an agent token with a long name could not make audited requests (error 500).

## 0.40.38

- The message details (web and Android) now show which of your accounts collected a message and
  the address it was delivered to, marked "(Bcc)" when the To and Cc lines don't name you; the line
  under the sender then says "Bcc to you". Envelope-To, X-Envelope-To and the Received header's
  `for` clause are read too, and `mailr delivered-to-backfill` re-reads them for stored mail.
- `mailr decisions reattribute-orders` records the labels, importance marks and categories that
  standing orders set before 0.40.37 as the orders' decisions instead of yours, and retrains the
  models they changed; `--dry-run` counts them per order and per label first.

## 0.40.37

- Mail that Gmail (or another provider) moves to its Spam folder after delivery now goes to Spam
  in Mailr, not to the Inbox with Spam next to it. Its labels stay on it but it leaves label views
  while in Spam, and "Not spam" puts it back in the Inbox.
- "Not spam" on Gmail mail now moves the message out of Gmail's Spam folder, so Gmail learns the
  verdict too.
- Labels, importance and categories set by a standing order now show as "Standing order “name”"
  with the model's reason, instead of "You", and Mailr's models no longer learn from them as if you
  had chosen them.
- Docs: the assistant, Ambrose, is introduced as the assistant at its first mention on each page.

## 0.40.36

- A draft shown in its conversation now updates as soon as it changes, including edits by Ambrose
  after you approve them, and says who changed it. A draft you are editing shows only once, in the
  editor. The Android app also shows a changed draft's new text.
- The mail store runs on Stalwart 1.0.1 (moved on 2 November 2026); the "Free/busy only" sharing
  level is now offered.

## 0.40.35

- Shared calendars follow the mail server's grant rules: on Stalwart 1.x a calendar is editable
  when any of your grants allows it, including a group's, and the calendar list and Share dialog
  show "can edit (through Family)". On 0.16 the server's own rule for writes is shown.
- New "Free/busy only" sharing level (Stalwart 1.0 or later): the other person sees busy times
  without titles or details in Calendar, Find a time and Ambrose.
- Household free/busy no longer includes calendars other people share with you.
- Calendar accounts that stop syncing now say what went wrong and what to do (address no longer
  has calendars, password refused, certificate, unreachable, server error, address not allowed,
  partial listing), on the web and on Android; the technical message is under Details.
- Settings → Calendar & tasks and the Android calendar drawer list calendars under where they come
  from: the Mailr calendar, each account (name and address), Shared with you, Calendars from your
  phone, Calendar links. The default calendar and task list pickers use the same groups.
- A calendar deleted in Mailr no longer comes back as an empty row when the calendar server keeps
  listing it for a while.
- Fixed: an account in error with no calendars made the calendar list fail to load.

## 0.40.34

- The mail store code works with Stalwart 1.0.1 as well as 0.16.27, chosen by the server's
  version; production stays on 0.16.27 until the move to 1.0 (docs/design/stalwart-1.0-cutover.md
  in the repository). On 1.x the store's own full-text index is off; on 0.16 it is turned back on
  and rebuilt after a rollback.
- The Stalwart container's start-up check no longer sends a forwarded-address header, which 1.0
  refuses when phone access is on.
- Calendar sharing: grants left to deleted accounts are removed.
- Docs: connecting KOrganizer (KDE) to Mailr's calendars.

## 0.40.33

- Calendar: on the night clocks go back, an event in the repeated hour keeps its real times and
  length. It is drawn at full height with its Join link, offers Record this meeting, shows as the
  calendar panel's next meeting, and can be edited and saved. A new event created during that
  hour no longer starts an hour in the past.
- Snooze and the when-sheet: times picked during the repeated autumn hour no longer land an hour
  early.
- Backups: with a backup target set, the mail export's message files are kept on the target only.
  Files already in `/data/exports` are moved there and removed locally once the target's copy is
  verified; `mailr export-move --dry-run` shows what will be moved. While the target is offline,
  the export waits and no new mail counts as backed up.
- The mail store moves to Stalwart 0.16.27. Its internal log no longer grows without limit, old
  stored files are no longer rewritten on every compaction, and an IMAP sign-in with a wrong app
  password is refused at once.

## 0.40.32

- Android: a change to a phone calendar now reaches the server within a few minutes while Mailr
  is closed (before, it could wait for the 30-minute check, or longer at night), and opening
  Mailr sends the current phone calendars.
- Calendar: the "Synced … ago" line covers the synced calendars only; a quiet phone calendar no
  longer makes it read as hours old.
- Reminders: snoozing or dismissing a reminder records the device kind (android or web) instead
  of "session".

## 0.40.31

- Android: a phone calendar event that is also in Mailr's calendar (same time and title) is shown
  and counted once, from Mailr's calendar. Meetings declined or cancelled in Mailr no longer appear
  from the phone or count as busy; phone events titled "Canceled:" are skipped too.
- Phone calendars have a fourth choice, Show and send details, which also sends each event's title
  and place to your Mailr server; guests, descriptions and notes are never sent, and busy times
  only stays the default. On the web, such events show their title and place, read-only, with the
  "Updated from …" line, and Ambrose reads them like other read-only events. Switching a calendar
  back to busy times removes its titles and places from the server at once. Settings → Calendar
  → Phone calendars on the web says what each calendar sends.
- API: `PUT /calendar/phone-calendars/{key}` accepts `details` and per-entry `title` and
  `location` (at most 300 characters); a title or place without `details: true` is refused with
  422. The phone calendar list and the calendar list gain `details`; event reads gain
  `phone_details`.
- Web: the day arrows in the calendar panel no longer move when the list of calendars finishes
  loading.

## 0.40.30

- Phone calendars. On Android, Settings → Calendar & tasks → Phone calendars shows the phone's
  own calendars (for example an Exchange account added through the Gmail app) in Mailr's
  calendar, read-only and marked "On this phone", with "Open in Calendar". Each calendar is Off,
  Show on this phone, or Show and send busy times; all start Off.
- For calendars set to "Show and send busy times", only the start, end and all-day flag of busy
  or tentative events are sent to the server; titles, places, guests and descriptions stay on the
  phone. On the web they are shown as read-only "Busy" blocks with the device and the time of
  the last update, they count as busy in free/busy and Find a time, and Ambrose sees them as
  "Busy (calendar name)". They are not shared with household members, not written to the
  calendar server and not exported. Settings → Calendar → Phone calendars on the web lists them
  with Remove.
- API: `PUT`/`GET`/`DELETE /api/v1/calendar/phone-calendars[/{key}]`; calendars carry `phone`
  and events carry `phone_busy`. New permission class `calendar.phone_sync`, allowed by default
  with the `calendar` scope.
- A new event's default calendar is now always one that can be edited.
- Android: on a locked phone, a full-screen reminder shows only "Task reminder" or "Event
  reminder" with Unlock; the title, details and buttons appear after the phone is unlocked, and
  the reminder sheet asks for the unlock first.
- Notes (both apps): an edit made while an autosave was finishing is kept and saved; before, it
  could stay unsaved and the older text was written back. Undoing back to the original text is
  saved too. The Notes app is 2.1.4.
- Android: when chat titles are changed quickly in a row (a rename, then `/retitle`), the newest
  change wins; a late answer to the first no longer puts the old title back.
- Sent mail is stored with the time it went out, so a storing step retried after a database error
  no longer leaves a second copy of the sent message.
- Web: renaming a chat while its list is reloading (a search cleared right after Enter) no
  longer puts the old title back.
- Gmail accounts: new mail is picked up within seconds. IDLE watched only an inbox folder, which a
  Gmail account (synced from All Mail) does not have, so Gmail mail waited for the next full pass
  (typically 3 to 6 minutes); IDLE now watches All Mail.

## 0.40.26

- Calendar panel: Today sits beside the date, and the day arrows stay at the row's end.
- Mailr's spam score no longer moves mail that Gmail delivered outside its Spam folder, or mail
  whose sender passes DMARC for the From domain; the score is still recorded and shown.

## 0.40.25

- A brief from a standing order or routine lists the approvals its run asked for, with their current
  state ("Waiting for your approval", "Approved: Draft saved", "Denied", "Expired"), on the web and in
  the Android app. A decision made after the run finished is shown on the card, and the card checks
  again while an approval is open.
- Background runs never send mail and end with their answer; Ambrose now says so when a draft waits for
  approval instead of promising to send it later. The user guide points to filters with
  **Forward it to:** for automatic forwarding.
- Top-level web files without a precompressed copy (the app icons) answer a cache check with 304
  instead of an error.
- A table column changed to a choice list gets its options in the table's row order.
- A stopping worker no longer claims again a job it has just handed back to the queue.
- An invitation answer whose calendar copy fails says why (for example, the calendar server's HTTP
  status) on the web and in the Android app, and the failure is logged.
- Calendar panel: the day arrows stay in place while clicking through days, and the weekday and
  date stay on one line.
- On a calendar server that schedules by itself (Davis, Nextcloud and other SabreDAV servers), each
  copy written from Mailr is marked `SCHEDULE-AGENT=CLIENT`, so the server sends no duplicate
  invitation or reply mail, and a server without mail settings no longer fails the write (HTTP 500).

## 0.40.21

The first public release. Mailr is a self-hosted mail store with a web client and an Android app.
The existing mail provider continues to receive and send the mail. New mail is collected within
seconds and kept on the server, together with a calendar, tasks, notes and an assistant, Ambrose.

### Mail

- IMAP accounts are connected in one of three modes: **Keep in sync** (`mirror`: the provider stays
  the source of truth, and labels, read state and moves go back to it), **Mailr keeps the mail**
  (`store`: Mailr is the store of record, and mail at the provider is deleted after a retention
  window once deletion is turned on) and **Copy once** (`import`: a one-time copy). Gmail is imported with its labels and
  threads, and mbox and Maildir archives through the API.
- The provider remains the receiving server for the address and the relay for outgoing mail. Mail
  is never sent from Mailr directly to the internet.
- For an account kept in sync, a copy of each message sent from Mailr is saved in the provider's Sent
  folder (**Save sent mail at the provider**: Automatic, On or Off). Automatic leaves it to Gmail
  and Microsoft, which save their own copy. Mail sent before the setting was on can be copied
  afterwards, from the account or with `mailr sent-backfill`.
- The stored mail is kept in a bundled Stalwart mail server and can be read in any mail app over
  IMAP.
- The web client has conversations, labels, categories, custom inbox sections and tabs, snooze,
  follow-up reminders, scheduled send, undo send, templates, Gmail's search operators and keyboard
  shortcuts, in five styles, each in light and dark.
- **Delete forever** in Trash and Spam removes a message from the mailbox, from the database (its
  text, search index, vectors and everything derived from it) and from the daily mail export and its
  backup copy. It asks for confirmation and has no undo.
- Importance and labels are learned from the user's actions and from review-queue verdicts. Filters
  written by the user take precedence, and the reason for each automatic decision is shown.
- The Screener holds mail from first-time senders until the sender is allowed, blocked or given a
  label.
- The Subscriptions and Cleanup pages group newsletters, offers, notifications and old archived
  mail, for unsubscribing and for clearing it in bulk.
- Remote images are fetched on the server and served from Mailr's own address, so senders do not
  see when a message was opened or from which address.

### Calendar, tasks, notes and tables

- Built-in calendars, or any CalDAV server. Invitations are answered from the message, free times
  can be found, and an email can be turned into an event or a task.
- Quick add creates an event or a task from one line, such as `Lunch with Dana fri 12:30`.
- Calendars, task lists and contacts are synchronised in both directions with other calendar and
  contacts apps over CalDAV and CardDAV.
- Notes, checklists and tables are kept on the same server, shared with people and groups, and
  exported every day as plain files.

### Ambrose and approvals

- Ambrose answers questions about mail, events and tasks with citations, takes dictation, and
  follows standing orders, briefs and routines.
- `/sweep` (or "clean up this view") reviews every conversation of the list on screen in the
  background and ends in one review card of proposed moves (Move to Trash, Archive, Label, Mark
  read), grouped by sender. Each sender's move can be changed before **Apply**. Starred and
  important mail, conversations the user replied to, mail from people the user writes to and
  invitations are kept without asking. A routine can run the same review on a schedule; its card
  always waits for approval.
- The user's own sweep rules (Settings → Ambrose → Sweep) apply to every review, and the moves
  chosen on earlier cards are remembered per sender and can be removed.
- By default, sending, deleting and rule changes by Ambrose or by an agent are held on an approval
  card, on the web or on the phone. Each default can be changed.
- No language model is required. When models are connected, an admin sets which mail may be sent to
  which model. Mail from a local-only account is sent only to endpoints marked **Local**, with no
  hosted fallback, and never to an agent that uses a hosted model. An admin can also require local
  models for everyone, or let each person turn on **Local models only for me**.
- One rule decides where data may go. Local-only mail, notes, tables, memories, calendar items and
  recordings reach only local services, and a request or job that has read any of them keeps its
  later model, search and Speakr-model calls local. Every model, speech, search, reader and
  error-report connection goes through one checked client, and the build fails if code opens a
  connection of its own.
- An endpoint counts as local only when every address its name resolves to is private, checked on
  each connection. Admin → Models shows each endpoint as "local (checked)" or "hosted". Host names
  in `MAILR_OUTBOUND_ALLOW` no longer make an endpoint local; only IP addresses and CIDRs do.
- Dictation is the model task **Speech to text**. Hosted speech services can be used for ordinary
  chats, notes and drafts; clips spoken in a local-only context go to a local speech server only.
  `MAILR_ASR_URL` appears as a built-in local endpoint.
- Error reports hide addresses in URL paths and keep only the exception type when the error
  happened while handling local-only data or when the error tracker is hosted.
- Speakr's own models count as local only when Speakr reports them local and its host is on the
  local network. A local-only message's attachment is not sent to a Speakr account that is not
  local-only.
- Ambrose's calendar and Speakr writes from a chat that has read local-only content ask first,
  unless the target calendar or Speakr account is local-only. Switching an account to local-only
  also marks the memories, entities and summaries learned from its mail.
- Web search is available through a search provider set up by an admin; queries are shown, and no
  content from local-only accounts is used in a query.

### Agents and the API

- A REST API and an MCP server, with scoped tokens, approvals and an audit log. Claude Code and other
  MCP clients are connected with a token.
- The web app, the Android app and Ambrose use the same API.

### Android

- The Mailr app has mail, calendar, tasks, notes, reminders with full-screen alerts, approvals,
  bulk review cards, dictation and a share target. Actions taken offline are sent when the phone
  is back online.
- The separate Notes app has widgets, launcher shortcuts, a Quick Settings tile and a share target,
  and uses the same notes and sync as the Notes tab of the Mailr app.
- The Android app is published as an APK under GitHub Releases. A Mailr server can also serve
  both apps to phones (Settings → Admin → Phone apps).

### Administration

- Deployment with Docker Compose, from source or from the published image. The server shows its
  version at the bottom of the web app's Support menu and at the foot of the Android app's Settings.
- Backups: a nightly database dump, and daily plain-file exports of mail (Maildir), calendars and
  contacts, and notes and tables, optionally copied to a backup target. The mail export can be
  turned off (`MAILR_MAIL_EXPORT=false`); **Mailr keeps the mail** then cannot be chosen.
- Before mail of an account where Mailr keeps the mail is deleted at the provider, it is checked against the mail export by
  default. With `MAILR_STORE_BACKUP_CHECK=false`, that check is left to the administrator's own
  backups of the mail store, and the account and Admin → Diagnostics say so.
- Sign-in with email and password, single sign-on with any OIDC provider, or both. Access policies
  set the models and assistant features for each group at the identity provider.
- Notifications in open tabs over the event stream, in browsers through Web Push, and through
  UnifiedPush targets such as an ntfy topic.
- Optional integrations: a speech server for dictation, a web search provider, a VPN egress for the
  image proxy, and Speakr for meeting recordings.
- The interface is available in English, German, Spanish, French, Brazilian Portuguese, Russian and
  Simplified Chinese.
- The user and admin guides are part of the image and are served at `/help/` to signed-in users.
