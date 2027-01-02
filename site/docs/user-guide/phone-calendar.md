# The Mailr calendar on iPhone, Mac, Android, Thunderbird and KOrganizer

Mailr calendars, task lists and contacts can be used in other calendar and contacts apps: Calendar, Reminders and Contacts on an iPhone, iPad or Mac, any calendar app on
Android through DAVx5, and Thunderbird or KOrganizer on a computer. Changes are synchronised in both
directions: an event added on the phone is shown in Mailr, and an event added in Mailr is shown on the
phone.

A connection from these apps is possible only when:

- the account has a **Mailr calendar** (it is listed under **Settings → Calendar & tasks → Accounts**), and
- the administrator has turned on phone access. Otherwise a note about it is shown in the section below.

In the Mailr app for Android, the calendars are shown without any setup; this page applies only to other apps.

## Make an app password

Each device has its own app password. An app password is valid for calendars, task lists and
contacts only. Mail cannot be opened with an app password, and calendars cannot be shared with other
people through it.
The Mailr password is not accepted in these apps.

1. Open **Settings → You → Devices & apps**. **App passwords** shows the server and
   the username.
2. Click **New app password**, give the device a name such as "Sam's iPhone", and click
   **Create password**.
3. Copy the password into the app on the device now. It is shown only once.

![App passwords in Settings → You → Devices & apps](../assets/shots/settings-phone-apps.png)

![A new app password, shown once, with the profile for iPhone and Mac](../assets/shots/settings-phone-password.png)

The username is the account's email address. The server is the address the administrator set up for
phones, for example `dav.example.com`.

<!-- covers: settings.phone_passwords -->

## iPhone and iPad

On an iPhone, use the profile. Make the app password in Safari on the iPhone itself:

1. Open Mailr in Safari, go to **Settings → You → Devices & apps** and make a new app password.
2. Tap **Download profile for iPhone and Mac** and allow the download.
3. Open the **Settings** app. Tap **Profile Downloaded** near the top, then **Install**. The profile
   is marked as not verified, because it is not signed.
4. The calendars are then listed in **Calendar**, the task lists in **Reminders**, and the contacts
   in **Contacts**.

The profile holds the app password. Delete the file afterwards if you saved it somewhere.

Without the profile: open **Settings → Calendar → Accounts → Add Account → Other → Add CalDAV
Account**. Enter the server, your username and the app password. For contacts, do the same with
**Add CardDAV Account** under **Settings → Contacts → Accounts**.

## Mac

Download the profile in the same dialog on the Mac, double-click it, and install it under
**System Settings → Privacy & Security → Profiles** (on older versions of macOS: **System
Settings → General → Device Management**). Or add the accounts by hand in **Calendar → Settings →
Accounts** (type **Other CalDAV Account**) and **Contacts → Settings → Accounts** (type **Other
CardDAV Account**).

## Android with DAVx5

1. Install **DAVx5** from Google Play or F-Droid.
2. Tap **+** and choose **Login with URL and user name**.
3. Enter the server address with `https://` in front, for example `https://dav.example.com`, your
   username and the app password.
4. Choose which calendars, task lists and address books to sync. The calendars are then shown in
   the phone's calendar app. For task lists, a tasks app such as jtx Board or Tasks.org is
   suggested in DAVx5.

## Thunderbird

- **Calendar:** in the Calendar tab, choose **New Calendar → On the Network**. Enter your username
  and the server address with `https://` in front. The calendars are found, and the password is asked
  for once.
- **Contacts:** in the Address Book, choose **New Address Book → Add CardDAV Address Book**, with
  the same username and address.

## KOrganizer (KDE)

In KOrganizer and the other KDE apps (Kontact, Merkuro, the clock in the panel), calendars are read
through one **DAV groupware resource**.

1. In KOrganizer, open **Settings → Configure KOrganizer → General → Calendars** and choose **Add**,
   then **DAV groupware resource**.
2. Enter your username and an app password. When **Store password** is offered, tick it so the
   password is kept in KWallet.
3. Choose **Configure the resource manually**. None of the listed servers apply.
4. Under **Server configuration**, choose **Add**, select **CalDAV**, and enter
   `https://<server>/dav/cal/<username>/` as the remote URL, with the `@` in the username written
   as `%40` (for example `https://cal.example.com/dav/cal/rosa%40northwind.example/`). Choose
   **Fetch**, and tick the calendars and task lists you want.
5. For contacts, add a second entry with **CardDAV** and `https://<server>/dav/card/<username>/`.
6. Finish the wizard. Events, tasks and contacts are shown after the first synchronisation.

When nothing is listed after **Fetch**, enter `https://<server>/dav/cal/` instead: your calendars are then
found from there. When you move from another calendar server, remove that server's resource
afterwards, so events are not shown twice.

## Reminders of completed tasks

In some desktop apps, KOrganizer among them, reminders are shown for tasks that are already done. To
prevent such reminders, the reminders of a completed task are set aside when the task is completed,
and no reminder is shown for the task in any app. The reminders are put back when the task is reopened. When a task is
completed or reopened in another app, its reminders are moved at the next synchronisation, within
15 minutes.

## Invitations made on a phone are not sent

When you add guests to an event in a phone or desktop calendar app, the event is saved, but
nobody is invited. No warning is shown on the phone. To invite people, make the event in Mailr
(the web app or the Android app). The invitation is sent from your address, after the usual
approval step. The same applies to replies to invitations: answer them in Mailr.

## Calendars shared with you and group calendars

Calendars shared with you, and group calendars, are shown on the devices too. Rights in Mailr also
apply on the device: a view-only calendar is read-only there too, even if an app has an edit option.
Calendars can be shared only in Mailr, not in these apps.

Someone else's private event on a shared or group calendar is shown on a device as in Mailr: as a
busy time titled **Private event**, in your language, without its title or details
([Private events](calendar.md#private-events)). It cannot be changed, moved or deleted from the
device (an error is shown in the app). It is not found by a search in the app for its title or
place. On the owner's own devices, the owner's private events are shown in full.

## Lost or replaced devices

Under **App passwords** each password is listed with its name and its creation date.
Click the bin next to a password to delete it. Syncing with the device that used the password is
stopped at once. Then make a new password for the new device.

A password marked **Paused** cannot be used at the moment. A password is paused when the
administrator turns phone access off, or when the account has no Mailr calendar for the moment.
The password can be used again, unchanged, when phone access is restored.
