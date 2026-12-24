# Settings

Open **Settings** from the gear at the top (**See all settings**) or with `Ctrl + ,`. Settings are grouped by
task. The groups are along the top; the pages of a group with several are shown as
chips under it.

![Settings → You → Region in the Classic style](../assets/shots/settings-region.png)

| Group | Contents |
|---|---|
| **You** | **Profile** (picture, name, preferred and sign-off names, the setup guide), **Region**, **Sign-in** (password, sign out everywhere), **Devices & apps** (signed-in devices, installing the app, app passwords, phone calendars, [email links](email-links.md)) and **Data** ([Activity](activity.md), notes export, recent imports). |
| **Look** | The **Style** (Classic, Workspace, Focus, Desk or Cards), **Light or dark**, **Text & spacing**, the options of the current style only (**Options for** the style, for example **Options for Cards**: its reading pane, the Cards bundles) and keyboard shortcuts. |
| **Mail** | **Reading**, **Writing** (reply, undo send, signature, addresses you send from, templates, away message), **Inbox** (inbox type, custom layouts, inbox count, categories), **Importance** (markers, VIP senders, review importance), **Labels & folders**, **Filters**, **Junk & Screener** (spam, blocked addresses, the Screener), **People & groups** and **Accounts** (mail accounts, Speakr). |
| **Calendar & tasks** | **Accounts** (calendar & task accounts) and **Preferences** (working hours, reminder defaults, invitations and repeating tasks, and sharing free/busy with contact groups). |
| **Notifications** | Notification types on every device, quiet hours, this browser's notifications and reminders. |
| **Ambrose** | **About you**, **Memory**, **Routines** (automatic routines, skills, sweep rules), **Mail help** (briefs, reply suggestions, trusted addresses), **Models** and the **Lab**. |
| **Agents & API** | With **Advanced settings** on: permissions, API tokens and the audit log. |
| **Admin** | For administrators: users, access policies, models, web search, calendars and sharing, phones and apps, integrations, diagnostics, and data and privacy. See the [Admin guide](../admin/index.md). |

Turn on **Advanced settings** at the top to see the detailed parts: the Agents & API page, the filter rules, the
learning detail and the decisions lab. Administrators always see every part.

![Settings → Look in the Desk style, dark](../assets/shots/settings-look-desk-dark.png)

## Changes are saved at once

<!-- covers: settings.undo_change -->

Every change is saved as soon as you make it. A notice shows **Saved.** with **Undo**, to put the
old value back. A text field (your name, the away message, a section's search) is saved when you
leave the field or stop typing for a moment. No edit is lost when you move to another page. No settings
page has a Save button.

![Settings → Mail → Junk & Screener in the Focus style, with the Saved notice](../assets/shots/settings-spam-focus.png)

## Region

<!-- covers: settings.region -->

**Settings → You → Region** holds the language and the settings for dates, times and money, for
every part of Mailr:

| Setting | Description |
|---|---|
| Language | The language of Mailr's words: English, Deutsch, Español, Français, Português (Brasil), Русский or 中文（简体）. With **Automatic**, this browser's language is used when that language is available in Mailr, and English otherwise. A language chosen here is required for notifications sent to your phone or computer; with **Automatic** they are in English. After a change, the page is reloaded, so every word is changed at once; the notice that follows still has **Undo**. Dates and numbers are written in the format of the language, in the browser's variant of that language (6 October with English and a British browser). |
| Time zone | The home time zone. Times you type are read in it, the calendar is shown in it, and "today" for the assistant, Ambrose, is the day there. With **Automatic**, the zone of the browser or phone you last used Mailr on is used, also for what is done on the server: Ambrose's times, notifications, quiet hours, dates in templates and the away reply. |
| Clock | 12-hour or 24-hour times: in the mail list, the calendar, tasks, reminders and their notifications. Ambrose writes times the same way ("5:08 PM" or "17:08"). With **Automatic**, the clock of the browser or phone you last used Mailr on is followed. |
| Week starts on | The first day of the week. |
| Dates like 12/10 | Month first or day first, for tables and CSV imports. |
| Currency | For new currency columns in tables. |

## Find a setting

<!-- covers: settings.find -->

Press `Ctrl + K` and type what you are looking for, such as "time zone", "signature" or "dark".
The palette lists **Settings: …** entries for the pages with that setting. Choose one to open the page
at that setting.

![Settings → Ambrose → About you in the Workspace style](../assets/shots/settings-ambrose-office.png)

## Sign-in and devices

<!-- covers: settings.password_change settings.sign_out_everywhere -->

**Settings → You → Devices & apps → Signed-in devices** lists every browser and phone signed in to the account.
You can sign any of them out there.

**Settings → You → Sign-in** holds **Password** and **Sign out everywhere**. When you change your password (password sign-in only), your other devices are signed out and your
API tokens are revoked. **Also sign out mail and calendar apps** is ticked at first. With this option
ticked, the IMAP password and the app passwords of [phone and desktop calendar apps](phone-calendar.md)
can no longer be used either. Make a new IMAP password and new app passwords for the apps you still use. Untick it
only when you change your password as a routine, not because someone else may have had your account.

With **Sign out everywhere**, the same is done without a new password, for example when you sign in
with single sign-on. Every other device is signed out, every API token is revoked, and mail and
calendar apps are signed out. The device you use remains signed in.

With both, the push notification targets of every other device are also removed, so that
notifications are no longer sent to a phone, browser or ntfy topic that someone else added. When you
sign out of a browser, its push notifications are turned off as well.

### Review after signing out

Someone who had your account for a while could have set up settings that remain active after that
person is signed out. With a password change, **Sign out everywhere** or an administrator's password
reset, the following is taken back for everything set up since the sign-in of the oldest signed-out
device, and at least in the last 14 days:

- **Follow my forwarded notes** set to Allow is reset to Ask me, so a forwarded note is held for
  approval.
- Permissions added in that time for Ambrose to act without approval are reset, so approval is
  required first again.
- [Trusted addresses](forwarded-notes.md) confirmed in that time must be confirmed again with a new code.
- Forwarding addresses confirmed in that time must be confirmed again with a new code; no mail is
  forwarded to them until then.

Older choices are kept as they are. **Review after signing out** under **Settings → You → Sign-in** lists what was taken back, with links to each place. Turn back on what you set up
yourself, remove the rest, then choose **Dismiss**. After an administrator's reset, the list is
shown at your next sign-in.

## Two-factor sign-in (2FA)

Mailr has no two-factor codes of its own. Two-factor sign-in is available through single sign-on,
set up by the administrator with an identity provider that has a second factor, such as a
passkey or a one-time code (see [Sign-in and OIDC](../admin/sign-in.md)).

## Delete your account

Only an administrator can delete a Mailr account, under **Settings → Admin → Users** (see
[Users](../admin/users.md)). To remove one of your mail accounts from Mailr, see
[Remove an account](../getting-started/connect-accounts.md#remove-an-account).

## On a phone

The groups and the page chips can be scrolled sideways. The current group or page is kept in view.

![Settings → Mail → Writing on a phone, in the Cards style, dark](../assets/shots/settings-mail-phone-cards.png)

The Android app has its own settings for this phone. See [App settings](../android/settings.md).

## Old links

Links to the old settings tabs, such as `/settings/general` or
`/settings/assistant?section=models`, are redirected to the page that now holds those settings.
Links now have the form `/settings/<group>/<page>#<section>`, such as `/settings/mail/accounts` or
`/settings/ambrose/models`.
