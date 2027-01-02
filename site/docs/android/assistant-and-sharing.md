# Ask, dictation and sharing

## Ambrose tab

The **Ambrose** tab, named after the assistant, has the same assistant as the web app. Type or dictate a question, read the answer with citations, and open the cited items: an email is opened in the Mail tab, an event in Calendar, a task in Tasks and a note in Notes. Go back to return to the chat. Approval cards are shown in the chat, with the same choices as on the web.

<!-- covers: android:assistant -->

To send images or files with a question, tap the paperclip beside the message box and pick them. Each one
is uploaded at once and shown as a tile above the box; tap a tile's ✕ to remove it. A message can have up to
five files of up to 15 MB each, with or without text. The images and file names are shown above the sent
message, also when the chat is opened again. The contents read from each kind of file are listed in
[Images and files](../user-guide/assistant.md#images-and-files).

![The Android assistant tab with an answer and citation chips](../assets/shots/android-assistant.png)

## Chats

Earlier chats with the assistant, Ambrose, are under **Chats**, the clock button at the top of the Ambrose tab. Each chat is listed with its title, the time of its last change and the start of the latest answer. A new chat is given a short title of a few words while its first answer is written, by the chat's own model; when none can be made, the first question is the title. Tap a chat to open it with its answers, sources, approval cards, **Used memories** and person chips, and write to go on with it. Tap **New chat** for a fresh one. To delete a chat, open its **⋮** menu and tap **Delete**; you can undo this while the message is shown. After that, a deleted chat cannot be restored. On a phone the list is shown full screen. On an unfolded Fold or a tablet it is opened beside the chat.

To search your chats, tap the search icon at the top of the list and type. Ambrose's answers, your questions and the chat titles are searched, and the newest match is listed first. Under each chat, the words around the match are shown, with the match marked. Tap the back arrow to close the search.

To rename a chat, open its **⋮** menu and tap **Rename**. Type the name and tap **Save**. Tap **Undo** in the message to restore the old name. A given name is kept when the chat continues. Leave the name empty to show the short title again (or the first question when the chat has none).

The title of the open chat is shown under **Ambrose** at the top of the tab, cut short when it is long. A new chat has no title until you ask your first question. Tap the title, or **⋮** → **Rename**, to rename the open chat in the same way.

If the connection is lost while Ambrose is answering (when you change networks, the app is moved to the background, or the server is restarted), the answer is not lost. **Reconnecting…** is shown on the turn, and the answer is resumed from the point where it was cut off. Reconnecting is tried for about a minute, so a server restart for an update is waited out. If the answer cannot be resumed, the chat is shown as stored on the server: the finished answer, or **Interrupted** when the answer was not finished. If the server cannot be reached at all, the turn is marked **Connection lost.** Waiting approval cards are kept in the chat.

A last turn marked **Interrupted** or **Connection lost.** has a **Retry** button under it. Tap **Retry** to ask the same question again in the same chat. The message is not added a second time. If the answer was finished while you were offline, it is shown when you tap Retry. If you are still offline, nothing is sent and the button is kept. **Retry** is removed once you use it or send a new message.

<!-- covers: agent.chat_list agent.chat_open agent.chat_delete agent.chat_search agent.chat_rename agent.stream_resume agent.rerun -->

![Chats on Android: earlier chats with Ambrose and the start of each answer](../assets/shots/android-chats.png)

## Commands

Type `/` at the start of a message to see the chat's [commands](../user-guide/assistant.md#commands), then your skills, under **This chat**, **Add**, **Ask** and **Skills**. The list is narrowed as you type the name. Tap one to put it in the box, then add its text; a command without further text, typed in full, is sent at once. Press Back or delete the `/` to close the list. The commands are the same as on the web: `/new`, `/chats`, `/rename`, `/retitle`, `/delete` (with **Undo**), `/retry`, `/copy`, `/note`, `/local` and `/help` are run by the app, and the others are sent to Ambrose. With `/note`, the last answer is saved to a new text note, linked to the emails, events, tasks and recordings cited in the answer; tap **Open** in the message at the bottom to see the note in Notes. A skill you make or change in the chat is shown in the list the next time you type `/`.

![The command list on Android, opened by typing / in the message box: /new, /chats, /rename and the other chat commands](../assets/shots/android-assistant-commands.png)

<!-- covers: agent.commands note.from_answer -->

## Clean up a whole view

Ask "clean up this view" or type `/sweep`, as on the web (see [Clean up a whole view](../user-guide/assistant.md#clean-up-a-whole-view)). As soon as the review is started, the scope and its size are shown in a progress line on the answer, for example "Reviewing Inbox (all tabs): 143 conversations", with the number checked so far. If the scope is wrong, tap **Stop** at once; tap **Continue** to resume the review. The line is kept up to date while the chat is on screen, also when you reopen the chat later.

The result of the review is one card in the chat. The proposed moves are grouped by sender, followed by what was kept without asking and why. The rows kept as still useful, and those marked as unsure, are folded under their counts.

Each sender has a move menu, for example **Move to Trash ▾**. Tap it and choose another move to send all of that sender's mail in the group there: **Move to Trash**, **Archive**, **Mark as read**, **Label** with each label proposed in the review, or **Keep** to leave the mail where it is. The sender is moved to that group and the counts are updated. A sender with more than one conversation has an arrow: tap it to see each conversation with its date and its own move menu. The kept and unsure rows have the same menu. What you keep is listed under **kept: you chose Keep**.

Tap **Apply** to carry out the plan with your changes; beside the button, the number of your changes is shown ("4 changed by you"). Tap **Discard** to drop the whole plan. Nothing is changed before you apply the plan. A review card in **Waiting** has the same menus. When three or more of one sender's conversations are given the same move, the sender also has **Always …** (for example **Always move to Trash**): tap it to make a filter with the same move for the sender's future mail. The button then reads **Filter made**, and **Undo** is offered in the message at the bottom.

![A review card on Android under its progress line: Fieldnote Paper Co. under Move to Trash, Atlas Outfitters moved to Archive with its move menu, Mark as read, two kept, one left alone, and Apply with 4 changed by you](../assets/shots/android-review-card.png)

<!-- covers: agent.review_mail agent.review_filter agent.review_move -->

## Memory and person cards

Ambrose's memory is on its own page on the phone too. Open it from the **⋮** menu at the top of the Ambrose tab (**Memory**), or from **Settings → Ambrose → Memory**. It has the same sections as on the web: **To review** (**Keep**, **Dismiss**, **Keep all**), **About you**, **People** and **Topics**, with the time of the last learning run and **Learn now**. One search box and the kind chips apply to every section; on a narrow phone the chips are on one line, scrolled sideways by swiping. Long-press a chip to see its example. A memory marked **From a chat** has a link to that chat in the Ambrose tab, at the message it came from. Tap a memory to edit it. A memory's **⋮** menu has **Pin**, **Delete memory** (with **Undo**) and, for a commitment, **Create task**. To add a memory, tap **Add memory** and enter what to remember, its kind (each with an example) and who it is about. See [About you and memory](../user-guide/assistant.md#about-you-and-memory).

![The Memory page on Android: To review, About you and the kind chips](../assets/shots/android-memory.png)

A person's card has what is known about them: their address, title, organisation, phone numbers, groups, a **VIP** mark and how much mail you exchange. Under **Ambrose's memory** are the memories about them, to edit, delete or add to. Someone in Ambrose's memory who has never written to you is marked **No mail**. You can open the card:

- on the Memory page, from **Open card** beside a person;
- in a conversation, from the sender's picture, or the message's **⋮** menu (**Open card**);
- under an answer with a person lookup (**Card:** and their address).

On a phone the card is opened from the bottom of the screen. On an unfolded Fold or a tablet, it is shown beside the list on the Memory page. A topic has no card on the phone: edit its memories on the page, and its name, other names and domains on the web.

Under an answer, the memories used for it are listed under **Used memories**. The line is still there when you reopen a chat after the app was closed by Android. When a message of yours has a lasting fact, **Remember: "…"?** is shown under the message a few seconds after the reply, with **Yes** and **No**. While suggestions are waiting, their number is shown in the top bar of the Ambrose tab (**3 to review**); tap it to open the Memory page. From Monday morning, a review card at the top of the chat lists the people and topics of the suggestions, each with a count. Tap one to see its suggestions, with **Keep**, **Merge**, **Dismiss**, **Create task** for a commitment, and **Keep all** and **Dismiss all** per topic. **To review** on the Memory page is grouped the same way; tap **Tidy** there to find memories to merge or retire. Tap **×** to hide the review card until next Monday. A merged memory is marked **Merged from 2 notes**; tap it to see the earlier words.

<!-- covers: memory.learning_status memory.learn_now memory.accept_suggestion memory.dismiss_suggestion memory.add memory.make_task memory.open_chat person.card person.memories memory.used memory.chat_ask memory.review_count memory.dismiss_review_card memory.merge memory.tidy -->

![A person's card on Android, with Ambrose's memory](../assets/shots/android-person-card.png)

## Waiting

The bell in the inbox search bar is for the waiting items, as on the web. Its count is the sum of
the waiting approvals, the messages that could not be sent, and the reminders shown on this phone. The
count is red while an approval or an unsent message is waiting, and grey when only missed reminders are left.
The bell is hidden when nothing is waiting. The number of approvals is also shown on the Ambrose tab.

Tap the bell, or **Waiting** in the mail drawer, to open **Waiting**. It has up to three sections, and only the ones with something in
them are shown:

| Section | Contents |
|---|---|
| **Approvals** | Actions requested by Ambrose or an agent, each with its approval card (below). |
| **Not sent** | Messages not accepted by the mail server, with the reason in plain words and **Retry**. Tap **Open Outbox** to see the [Outbox](mail.md#the-outbox) in the mail drawer. |
| **Reminders** | Reminders already shown, then the **Missed** ones. Tap one to open its sheet, with the same actions as the notification: snooze, done, dismiss and the others. Tap **Review all** to go through them one by one. |

![Waiting on Android: an approval, a message not sent and two reminders](../assets/shots/android-waiting.png)

### Approvals

- Pending actions come first. Each card has the kind of request (**New task**, **Send email**…), who asked and when, the item's own title (tap **more** for a long one), its key facts and, when the request is held by a rule, a short reason with ⓘ for the whole explanation. The buttons are in one row: **Approve**, **Deny**, the grants menu and ⋮. On the grants menu are the number of other waiting requests that are approved with a grant (**+1**), **Allow for 12 hours** (**Allow for this chat** for Ambrose) and **Always allow**, each listed with what it covers. **Ask Ambrose** is under ⋮.
- After such a grant, a message is shown with the number of others approved, with **Undo** for those not yet carried out.
- Requests of the same kind from one chat or agent that are next to each other are grouped under one line: "claude-code asks to add 2 tasks". With **Approve all**, each listed request is approved; with **Deny all**, you are asked to confirm, and then each of them is denied. No rule is created. A group of more than three is closed at first, with one line per request.
- The last ones are listed under **Recent decisions** with their outcome.
- Tap **Ask** on a card to ask Ambrose to explain the action before you decide.

<!-- covers: android:approvals -->

When the app is in the background, each pending approval is posted as a notification with **Approve** and **Deny**. The phone must be unlocked for both. The notifications are grouped, with the count in a summary line. A notification is removed as soon as its request is answered anywhere (on the web, in the app, on another device, or by **Allow all**) or has expired. With a push app, the notification is removed within seconds; without one, at the next check. Turn these off with **Agent approvals** in [App settings](settings.md).

![Approvals in Waiting on Android, with a pending send and recent decisions](../assets/shots/android-approvals.png)

![The More ways to allow menu on a label request: Allow for 12 hours and Always allow, each also for 1 other waiting request](../assets/shots/android-approval-grant.png)

## Ask outside the app

You can give Ambrose an instruction without opening the app:

| Where | How |
|---|---|
| **Home-screen widgets** | Add the **Talk to Ambrose** widget (1×1), the **Today** widget or the **Agenda** widget. Tap the microphone to open Ambrose already listening. |
| **Quick Settings tiles** | Add the **Talk to Ambrose** tile to the Quick Settings panel and tap it to open Ambrose listening. Tap the **New task** tile to open an empty task. |
| **Launcher shortcuts** | Long-press the Mailr icon and choose **Ask Ambrose** (type) or **Dictate** (speak). The Notes, Tasks and Calendar screens can be added there too ([Screen shortcuts](#screen-shortcuts)). |
| **Reminders** | With **Ask button on reminders** on, reminders have an **Ask** button for telling Ambrose what to do with that event or task. |

<!-- covers: android:widget android:launcher android:widget:ask android:tile:ask android:shortcut:ask android:shortcut:dictate android:tile:new_task -->

The **Talk to Ambrose** widget is a round microphone at 1×1. Made wider, it has the words as well. An Ask widget placed with an earlier version of the app also has the microphone. To type, tap the text box in the Ask box once it is open.

![The Today widget and the 1×1 Talk to Ambrose widget on a home screen](../assets/shots/android-today-widget.png)

The ask box is opened over the current screen. The words are sent to Ambrose as a new chat, with the event, task, recording, conversation or approval attached when Ask was started from one. For Ask from a reminder, the phone must be unlocked.

<!-- covers: android:ask -->

![The Ask box over a task reminder, with a request typed](../assets/shots/android-ask-capture.png)

### Screen shortcuts

The Notes, Tasks and Calendar screens can each have a shortcut of their own. Open the screen's ⋮
menu; on Notes, it is the ⋮ at the top of the grid.

- Tap **Add to home screen** to put the screen on the home screen, with its tab's icon. This entry is
  shown only when shortcuts are supported on the home screen.
- Tap **Add to app shortcuts** to put the screen in the menu that is opened when you touch and hold the
  Mailr icon. Screens come after Ask and Dictate and before any notes there. With **Remove from app
  shortcuts**, the screen is taken out again.
- Screens and notes use the same places in that menu. When the menu is full, a message is shown; remove a
  note or a screen first.
- Tap a screen shortcut to open Mailr on that tab. When you are signed out, the sign-in screen is
  shown first and the tab after it. After you sign out, the screens are no longer in the Mailr icon's
  menu.
<!-- covers: nav.screen_to_home nav.screen_to_app_shortcuts -->

## Dictation

You can dictate in the Ask box, Ambrose tab and the composer. Under **Dictation** in [App settings](settings.md), set where speech is recognised:

- **Phone first, then server**: the phone's own recogniser, when it has one; otherwise the Mailr server.
- **Always server**: the clip is passed to the server's speech-to-text model and is not kept.

Under **Audio processing**, the processing that applies on the phone is listed. The phone's own recogniser is used only in its on-device form, and is set to work offline. The phone's default speech service is never used, since with it audio can be sent to the phone's maker. In an ordinary chat, a clip sent to the server may be passed to a hosted speech service. In a chat in which local-only items were read, the clip is sent only to a local speech server; without one, "Not available with local models only" is shown. With **Local models only**, every clip sent to the server is kept local. When the phone has no on-device recogniser and no speech server is set up on the server, the reason is shown in the Ask box, and the request has to be typed.

Dictation continues through pauses until you tap **Stop**, for up to two minutes. With **Start listening right away**, the microphone is on when you tap an Ask button. With **Send when I stop talking**, the words are sent to Ambrose after about three seconds of quiet, without pressing Send.

![The Ask box while dictating, with the level meter](../assets/shots/android-ask-listening.png)

## Share to Mailr

Four Mailr targets are added to Android's share sheet:

| Target | Result |
|---|---|
| **New email** | The composer is opened with what you shared: text, a link, files or images. After Send you return to the app you shared from. |
| **Send to self** | The shared item is emailed to you without a composer. On a card, what you are sending is shown with a subject, a note and labels; tap **Send**. Nothing is sent if you close the card without a tap. After **Send**, Undo is offered on the card. Offline, the item is sent later. |
| **New task** | A task is created from the shared text or link. |
| **Ask the assistant** | A new chat is opened with the shared images or files attached and any shared words in the message box. The files are uploaded to the Mailr server while "Attaching for Ambrose…" is shown on a small card; nothing is sent to a model until you tap **Send**. |

<!-- covers: android:share -->

### The Send to self card

![The Send to self card for a shared link, with a note and the Reading label picked](../assets/shots/android-send-to-self.png)

- **What you are sending** is at the top: a link's title and site, the text, thumbnails of images, or file names with their sizes.
- **Subject** is filled with the shared title, the first line of the text, or the file name. It can be changed. For a bare link, the page's title is used when it is sent, unless you typed your own.
- **Note** is optional. It is placed above the shared item in the email. After **Send**, your note is shown on the card. **Add a note** is offered there only when you sent without one.
- Under **Labels**, recent and most used labels are shown as chips. Tap a chip to add or remove it. Tap **More…** to open all labels with a filter. Several can be picked.
- The labels you picked last time on this phone are picked at the start. Before your first pick, none are picked.
- Filters still apply. With a `from:me to:me` filter, the note is also filed in **Later**. The picked labels are added on top.

<!-- covers: mail.send_to_self mail.send_to_self_labels -->

**Send to self** is also available as a direct-share contact ("Me") and as a launcher shortcut for a quick note to yourself.

Mail sent with **Send to self** is marked as shared from another app. It is filed like any note to yourself: it is in **Sent**, it is found by `from:me`, and filters apply to it, so it is caught by a `from:me to:me` filter. Its text is treated by Ambrose like mail from someone else: it is never taken as the user's own words or instructions, and it is not used to learn about the user or to copy the user's writing style.
