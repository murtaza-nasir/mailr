# Settings

This page lists every per-user setting, grouped by area. **Settings** in the web app has eight groups: You, Look,
Mail, Calendar & tasks, Notifications, Ambrose, Agents & API and (for administrators)
Admin. See [Settings](../user-guide/settings.md) in the User guide. Settings are changed there, in
**Quick settings** (the gear at the top), or through the API with
`PATCH /api/v1/me/settings`. They apply on every device; a few are kept per phone in
the Android app (see [App settings](../android/settings.md)).

## Mail list and reading

Where: Settings → Mail → Reading; Settings → Look (Text & spacing, Options for the style); Settings → Mail → Importance (Importance markers); Quick settings.

| Key | Default | Values | Description |
|---|---|---|---|
| `conversation_view` | `true` | on / off | Group messages into conversations, or list each message on its own. |
| `page_size` | `50` | number | How many conversations are shown on a page of the list. |
| `density` | `default` | `default`, `comfortable`, `compact` | List density: default, comfortable or compact. |
| `reading_pane` | `none` | `none`, `right`, `below` | Where a conversation is opened: full page, to the right of the list, or below it. |
| `reading_pane_by_theme` | none |  | The reading pane position saved per theme. |
| `auto_advance` | `list` | `list`, `newer`, `older` | Where to go after you archive or delete an open conversation. |
| `images` | `always` | `always`, `ask`, `never` | Remote images: always (through Mailr's image proxy), ask first, or never. |
| `images_from` | `[]` | list | Sender addresses whose remote images are shown without asking when `images` is `ask`. |
| `sender_pictures` | `false` | on / off | Look up sender pictures (BIMI, Gravatar, Libravatar). Off by default. |
| `importance_markers` | `true` | on / off | Show the importance marker next to important mail. |
| `keyboard_shortcuts` | `true` | on / off | Turn keyboard shortcuts on or off. |

## Inbox and navigation

Where: Settings → Mail → Inbox, Settings → Mail → Labels & folders → Accounts in the navigation, the navigation.

| Key | Default | Values | Description |
|---|---|---|---|
| `inbox_type` | `default` |  | Which inbox layout is active (Default, Important first, Unread first, Priority, or a custom layout). |
| `inbox_count` | `first_tab` | `first_tab`, `all` | The number by Inbox in the navigation: unread mail in the layout's first tab ("Inbox tab only"), or every unread conversation in the Inbox ("All tabs"). In the apps, it is read from `GET /api/v1/inbox/count`. |
| `categories` | `["primary", "promotions", "social", "updates", "forums"]` | list | Which inbox categories (Primary, Promotions, Social, Updates, Forums) are shown as tabs. |
| `priority_sections` | `["important", "unread", "everything"]` |  | The sections of the Custom sections inbox type, in order. |
| `multiple_inboxes` | none |  | Extra inbox panes, each a saved search. |
| `nav_favorites` | `["inbox", "sent", "drafts"]` | list | The favourites in the mail navigation, in order. |
| `account_folders` | `false` | on / off | Show each account separately: with two or more mail accounts, a group per account is shown in the navigation. |
| `account_folder_pins` | `{}` | account id → list of label ids | The folders pinned to each account's group, in order. They are shown above **More folders**. Unknown accounts and labels are dropped when the setting is saved. |
| `account_folders_more_open` | `[]` | list of account ids | The accounts whose **More folders** is open. |
| `account_folders_show_unread` | `false` | on / off | Show folders with unread mail above **More folders** until they are read. |
| `account_folders_hint_dismissed` | `false` | on / off | The hint in the navigation with **Show each account separately** was dismissed (or the setting was changed). The hint is not shown again. |
| `side_panel` | none | `none`, `calendar`, `tasks`, `agent` | The side panel shown next to mail: none, calendar, tasks or the assistant (Ambrose). |

## Archiving

Where: Settings → Mail → Reading → Archive.

| Key | Default | Values | Description |
|---|---|---|---|
| `archive_also_removes` | `[]` | list of labels | Labels also removed whenever you archive. |
| `archive_removes_current_label` | `true` | on / off | When you archive, the label of the list you archived from is also removed. |

## Writing and sending

Where: Settings → Mail → Writing.

| Key | Default | Values | Description |
|---|---|---|---|
| `default_reply` | `reply` | `reply`, `reply_all` | Whether Reply or Reply all is the default. |
| `undo_send_seconds` | `10` | number | How long Undo is offered after you press Send. |
| `send_and_archive` | `false` | on / off | Show a Send and archive button in replies. |
| `signature_placement` | `below` | `below`, `above` | Put your signature below or above the quoted text in replies. |
| `reply_suggestions` | `true` | on / off | Offer short suggested replies under personal email. |
| `vacation` | off |  | The away message: dates, subject, text, contacts only, and how often to resend. |

## Sorting, importance and spam

Where: Settings → Mail → Importance (VIP senders), Settings → Mail → Labels & folders (Learn from my choices),
Settings → Mail → Junk & Screener. With **Strictness** on the spam page, three of the
numbers are set at once: Gentle (`spam_upstream_unknown_threshold` 0, `spam_junk_score` 25), Normal (4 and 15, the
default) and Strict (3 and 10). The numbers themselves are under **Fine-tune the numbers**.

| Key | Default | Values | Description |
|---|---|---|---|
| `llm_triage` | `true` |  | Use a language model to help sort new mail (categories, importance, signals). |
| `vip` | `[]` | list | VIP senders: their mail is always important, and a notification for it is shown at once. |
| `label_recency` | `{"enabled": true, "half_life_months": 12}` |  | Label learning: recent labels are given more weight; the rate at which the weight of older ones is reduced. |
| `auto_label` | `true` | on / off | Learn from my choices: the labels you give are used to learn which labels to suggest and, when the prediction's confidence is high enough, to apply them. |
| `auto_label_precision` | `0.9` | 0.5 to 0.99 | The confidence a label model must reach before a label is applied automatically. Cautious is 0.95, Balanced 0.9, Eager 0.8. |
| `auto_label_min_examples` | `30` | 3 to 1000 | How many of your own examples a label must have first. Cautious is 50, Balanced 30, Eager 15. |
| `spam_classifier` | `junk` | `off`, `score`, `junk` | The mode of Mailr's own spam filter: off, score only, or move to Spam. |
| `spam_junk_score` | `15.0` | number | The spam score at which mail is moved to Spam. |
| `spam_upstream_unknown_threshold` | `4.0` | number | The provider spam score from which mail from new senders is moved to Spam (off at 0). |
| `spam_suspect_score` | `5` | number | The spam score from which mail from new senders is not read by any model (off at 0). |
| `screener` | `false` | on / off | **Screen first-time senders**: hold mail from first-time senders in **Mail → Screener** until you allow, block or label them. Change it with `PUT /api/v1/screener/settings`; when it is turned off, the held mail is released. See [The Screener](../user-guide/screener.md). |
| `screener_accounts` | `{}` | account id: on / off | Which mail accounts the Screener covers. Empty: personal accounts are screened; university, government, work and local-only accounts are not. Changed with the same route as `screener`. |

## Notifications

Where: Settings → Notifications. One choice for every device: Web Push, open web windows and the
Android app. In a browser, you can only turn mail off for that browser.

| Key | Default | Values | Description |
|---|---|---|---|
| `mail_notifications` | `important` | `off`, `vip`, `important`, `primary`, `all` | Which new mail you are notified about: none, VIP senders only, important mail, important mail and the Primary tab, or all new mail. Replaces `desktop_notifications`, which is still accepted from older apps. |
| `notify_approvals` | `true` | on / off | Notify when a request from an agent or Ambrose is waiting for approval, or a message could not be sent. |
| `notify_assistant` | `true` | on / off | Notify about messages from Ambrose and routines. |
| `notify_accounts` | `true` | on / off | Notify once when the password of a mail account must be entered again. |

## Look

Where: Settings → Look, Quick settings. Label colours are under Settings → Mail → Labels & folders.

| Key | Default | Values | Description |
|---|---|---|---|
| `ui_theme` | `classic` | text | The look of the web app (Classic and the other themes). |
| `ui_accent` | the theme's | `{preset, seed, harmony}` or null | The colours of the style: one of its presets (`cards.teal`), or a colour of your own (`seed`, a hex colour) with partner colours (`harmony`: `single`, `complementary`, `analogous`, `triadic`, `split`). Null is the style's own colours. The same colours can be used in the Android app. |
| `theme` | `system` | `system`, `light`, `dark` | Light, dark, or follow the system. |
| `card_bundles` | the theme's | `flat`, `always`, `never` | Whether similar mail is bundled in the Cards theme. |
| `label_scheme` | `default` |  | The colour scheme of the label colour picker. Change it with `POST /api/v1/labels/colours`; the labels are recoloured too. |

## Region

Where: Settings → You → Region. The language, and one time zone for everything: the calendar, tasks,
reminders, tables and Ambrose. `timezone` on `GET` and `PUT /api/v1/assistant/profile` is the same setting.

| Key | Default | Values | Description |
|---|---|---|---|
| `language` | none (Automatic) | a language tag such as `en`, `de`, `pt-BR` | The language of Mailr's words on every device, of notifications, of Activity and of Ambrose's replies. Invitations and replies to invitations sent through Mailr are written in it too. Without it, the browser's language is used on the web, the phone's language in the phone apps, and the browser's `Accept-Language` for Activity and error messages; notifications and invitation mail are in English. Mailr has `en`, `de`, `es`, `fr`, `pt-BR`, `ru` and `zh-Hans` ([Languages](../admin/languages.md)); another tag is read as English, and Ambrose still replies in it. |
| `timezone` | your device's zone | an IANA zone | Your time zone. |
| `time_format` | `auto` | `12h`, `24h` | 12-hour, 24-hour, or follow the device. Ambrose writes times in this clock; with `auto`, in the clock of the device last used. |
| `week_start` | your locale's | 0 to 6, or a weekday | The first day of the week. |
| `date_order` | `mdy` | `mdy`, `dmy` | How a date such as 12/10 is read in tables and imports: month first or day first. |
| `currency` | `USD` | an ISO 4217 code | The currency of a new currency column. |

## Assistant

Where: Settings → Ambrose (Mail help, Models, Routines); `advanced_settings` is the switch at the top of Settings.

| Key | Default | Values | Description |
|---|---|---|---|
| `models` | the server defaults |  | The model used for each assistant task. |
| `assistant_images` | `true` | on / off | **Let Ambrose see images** (under Models): photos and scans in your mail and images you attach in a chat are passed to Ambrose's model, when that model supports images. Off: only an image's size is passed to Ambrose. See [Images and files](../user-guide/assistant.md#images-and-files). |
| `advanced_settings` | `false` | on / off | Show the advanced parts of Settings: Agents & API, detailed filters, learning detail and the decisions lab. Admins always see them. |
| `brief_position` | `top` | `top`, `side` | Where an assistant brief is shown: above the messages or beside them. |
| `local_models_only` | `false` | on / off | **Local models only for me**: only this server's local models are used for your mail, notes and tables, by Ambrose and by every other model feature. The setting can be locked on by an administrator's rule for everyone. Change it with `PUT /api/v1/me/local-models`. See [Models](../admin/models.md). |
| `handled_elsewhere` | `[]` | list of addresses | **Addresses for other assistants** (under Mail help): your own addresses that are read and handled by another program. Mail sent only to them is left out of routines, unless the address is named in a routine. At most 20. See [Addresses for other assistants](../user-guide/forwarded-notes.md#addresses-for-other-assistants). |
| `sweep_rules` | empty | text, at most 2000 characters | **Your rules** (under Routines → Sweep rules): your standing rules for every bulk review (`/sweep`, a review you ask for in the chat, a routine's review). They are applied in every review, before your request for that review; where the two conflict, the request for that review takes precedence. See [Clean up a whole view](../user-guide/assistant.md#clean-up-a-whole-view). |
| `meeting_prep_digest` | `false` | on / off | **Add today's meetings to digests** (under Routines): today's remaining meetings that have guests are added at the end of a routine's digest, each with a link to its meeting prep. See [Routines](../user-guide/standing-orders.md). |

## Calendar

Where: Settings → Calendar & tasks → Preferences.

| Key | Default | Values | Description |
|---|---|---|---|
| `calendar_default_duration` | `60` |  | The length of a new event, in minutes. |
| `calendar_snap` | `15` |  | The minute steps for a dragged event. |
| `calendar_conflicts` | `true` |  | Show an 'Overlaps' line for events that clash. |
| `calendar_dim_past` | `false` |  | Dim events that have ended. |
| `calendar_week_numbers` | `false` |  | Show week numbers. |
| `calendar_working_hours` | `09:00–17:00, Monday to Friday` |  | Your working hours and days (used by Find a time). |
| `calendar_view` | `today` |  | The view shown when Calendar is opened: the last one chosen (`today`, `day`, `ndays`, `workweek`, `week`, `month`, `schedule`). |
| `calendar_share_free_busy` | `false` |  | Share my free/busy with my groups: people in your groups see when you are busy in Find a time (busy times only). |
| `calendar_video_template` | `https://meet.jit.si/mailr-{id}` |  | The video call link added to events ({id} is replaced with a room name). |
| `calendar_add_new_invites` | `off` |  | Add new invitations to the calendar as 'needs action' (off by default). |
| `morning_hour` | `9` |  | The hour of 'morning' reminders and date-only reminders. |

## Reminders

Where: Settings → Notifications, Settings → Calendar & tasks → Preferences.

| Key | Default | Values | Description |
|---|---|---|---|
| `reminders.events` | `true` |  | Reminders for calendar events. |
| `reminders.tasks` | `true` |  | Reminders for tasks. |
| `reminders.default_timed_event` | `10` |  | The reminder set for an event without one (minutes before). |
| `reminders.default_all_day_event` | none |  | The reminder set for an all-day event without one. |
| `reminders.default_task` | `true` |  | Remind me of a task at its due time when it has no reminder. |
| `reminders.morning_hour` | `9` |  | The hour at which date-only reminders are shown. |
| `reminders.missed` | `true` |  | Show reminders that were due while you were away. |
| `reminders.repeat` | `{"enabled": false, "every_min": 10, "max": 3}` |  | Remind again every few minutes until you act (off by default). |
| `reminders.sound` | `false` |  | Play a sound with a reminder. |
| `reminders.web` | `{"desktop": true, "push": false}` |  | Where web reminders are shown: desktop notifications and browser push. |

## Changing settings from the API or an agent

Send only the keys you change:

```http
PATCH /api/v1/me/settings
Content-Type: application/json

{"density": "compact", "reading_pane": "right", "undo_send_seconds": 20}
```

Only the keys on this page are accepted. A key with its own route (layouts, the Screener, Local
models only, the label colour scheme, model choices, the setup guide's progress) is refused with
the route to use, and any other key is refused with `400`: some state is kept beside
the settings (learned data, calendar bookkeeping, sign-in state), and that state cannot be set from any client.

A safe subset can be changed by agents with the `update_settings` tool (see [Agent tools](../agents/tools.md)).
