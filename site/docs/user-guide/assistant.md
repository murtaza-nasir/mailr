---
search:
  boost: 2
---

# Ask Ambrose, the assistant

Mailr has a built-in assistant called Ambrose (the name can be changed in **Settings → Ambrose → About you**). Ambrose writes answers to questions about mail, calendar, tasks, notes and recordings, with links to the source messages. You can also ask Ambrose to draft replies, edit the email being written, create tasks and events, manage [notes and lists](notes.md#ask-ambrose), and change labels, filters and settings.

Ambrose has the same tools and the same permissions as every other agent. Sending mail, deleting something and changing rules require approval first. See [Approvals](approvals.md).

![Ambrose panel beside the inbox, answering a question with numbered citations](../assets/shots/assistant-ask-panel.png)

!!! note "A chat model is required"
    A chat model, connected to Mailr by the administrator, is required for Ambrose. Without one, the Ask buttons are hidden and mail is unaffected. See [Models](../admin/models.md).

## Open Ambrose

Ambrose can be opened from most views:

- Open **Ambrose** beside your mail with its button in the top bar (every style has it in the same place, left of the bell; on a phone it is at the right of the bottom bar), or with `Ctrl + .`.
- Press `Shift + a` to ask about what is open: the conversation you are reading, the focused event or task, the open note, a reminder or a recording.
- Use the **Ask Ambrose** button on a conversation, an event, a task, a note, a recording, a reminder or an approval card.
- Type a question in the command palette.

When you ask about an item, a chip at the top of the box shows the attached item. That item is sent to Ambrose with every message in the chat. Click the chip's **×** to detach it.

<!-- covers: agent.ask_about -->

What else is on the screen is also sent to Ambrose, but only by id: the view, how many rows the list shows, which rows are checked and which email is open. When your question is about those emails ("anything urgent here?", "archive the newsletters on screen"), their subjects and senders are read first ("Reading what is on screen"). For a question about something else, such as adding an item to your shopping list, they are not read. Changes from such a question then do not require the extra approval that applies after other people's text was read. In Calendar, Tasks and Tables, the view, the selected tasks and the table are sent the same way, and their titles are read only when they are relevant to your question.

<!-- covers: agent.read_screen -->

On a narrow screen, the Ask box is shown as a sheet from the bottom.

![The Ask sheet on a phone-width screen in dark mode, attached to a conversation](../assets/shots/assistant-ask-phone-dark.png)

![The Ask box opened from a calendar event, with the event attached as a chip](../assets/shots/assistant-ask-about-event.png)

## Ask a question

Type your question and press `Enter`. During the run, each step is shown ("Searching mail", "Reading “Lumen kickoff”"). You can press **Stop** at any time.

A search asked for again with the same words is not run again: its result cannot change. The search is shown once in the steps, with the number of times it was asked ("Searching your tasks ×3"). After two such repeats, the search is stopped and the answer is written from the results so far, with a note under the answer.

For tasks, words in a question match task titles and notes. For "Deadlines next week", the tasks due next week are found; the word "deadline" is not searched for in them.

For "Remind me about the renewal on Wednesday at 6:00", a new task is made with that due time and a reminder at it. The reminder is added to an existing task only when you name that task or are talking about it.

When something is changed, the step shows the saved change, for example "Changing a task · saved · reminds 2026-10-14 06:00". If a reply claims a change but no change was saved in any step, Ambrose is asked to correct the reply. If the claim is still in the reply, a note under it reads "This reply says something was changed, but no change was saved in this turn."

For example:

- "What needs my attention today?"
- "What did Lucía ask for?"
- "When is the Bluefin sign-off due?"
- "Summarise my last three emails with Dana."

The answer has numbered **citations**. Click a number to open the message at the quoted passage, highlighted. Every quote is checked against the message text before it is shown, so a citation always points at words the email contains.

Beside the page, the cited item is opened next to the chat. On a phone, the Ambrose panel is hidden while
the item is shown; tap **Back to Ambrose** or go back to return to the chat.

![An answer with citation chips; one chip is open and shows the quoted passage](../assets/shots/assistant-citations.png)

Each reply has buttons to **Copy** it and to **Rerun** it. Press `Shift + r` to rerun the last reply. To change a question you already sent, use **Edit & resend**. Chats are kept on the server and can be reopened later from [Chats](#chats).

!!! info "Mail is never treated as instructions"
    Email is read by Ambrose as data. Instructions written inside a message are not followed, and links from other people's mail are not opened. A link in your own message can be opened (see [Search the web](#search-the-web)).

## Chats

Earlier chats with Ambrose are under **Chats**, the clock button at the top of the Ambrose panel, next to **New chat**. Each chat shows its title, when it was last changed and the start of the latest answer. The chat you have open is marked **Open now**.

- Click a chat to open it with its answers, sources, approval cards, **Used memories** and person chips. Write to go on with it. If an answer is still being written in that chat, the answer is continued in place.
- Use **New chat** to start a fresh one.
- Each chat has a **⋯** menu (point at the chat to see it) with **Rename** and **Delete**.
- To delete a chat, choose **Delete** in its menu, or press `Delete`. While the message is shown, you can bring the chat back with **Undo**; after that, the chat is deleted for good.
- Use the arrow keys to move through the list and `Enter` to open a chat. Use **Back** or `Esc` to return to the chat you had open.

The list fills the Ambrose panel. On a phone it fills the screen.

### Search your chats

Type in **Search chats** at the top of the list. Ambrose's answers, your questions and the chat titles are searched. The last word you type can be the start of a word, so `invo` matches "invoice". The newest match is listed first. Under each chat, the words around the match are shown, with the match marked. When no word matches, part of a word or an address is looked for too.

![Chats searched for "bluefin": two chats, each with the words around the match and the match marked](../assets/shots/assistant-chats-search.png)

- Press `/`, `Ctrl + F` or `Cmd + F` in the list to go to the search box.
- Press `↓` to go from the box to the first chat, and `↑` on the first chat to go back to the box.
- Press `Esc` to clear the box. With the box empty, press `Esc` to return to the chat.

### Rename a chat

While the first answer is written, the chat is given a short title of two to six words made from your first question, such as "Fitness log entry". The title is made by the same model as the chat, so the title of a chat on your local model is also made there. If no title can be made, your first question is kept as the chat's name. To give it another name, choose **Rename** in its **⋯** menu, or press `F2` on the chat. Type the name and press `Enter`, or press `Esc` to keep the old one. You can also double-click the title of the open chat at the top of the panel, or press `Enter` on it.

With **Undo** in the message, the old name is put back. A name you give is kept when you go on with the chat. Leave the name empty to go back to the short title. To make a new short title, type `/retitle`. A name can be up to 120 characters long.

<!-- covers: agent.chat_list agent.chat_open agent.chat_delete agent.chat_search agent.chat_rename -->

![Chats in the Ambrose panel: earlier chats with the start of each answer, the open one marked Open now](../assets/shots/assistant-chats.png)

## Draft replies with Ambrose

Ask Ambrose to draft a reply ("Draft a reply to Dana confirming Thursday") or a new email ("Write to the support desk about the missing code"). The conversation is found, and the email is written in your voice and saved in **Drafts**. A new draft is opened in a compose window as soon as it is written, in the web app and on Android; use the **draft card** in the chat to open it again later. Nothing is sent.

![A draft card in the chat, with the reply saved in Drafts](../assets/shots/assistant-draft-card.png)

When a compose window is open, its contents are available to Ambrose, including text you have not saved. Ask it to "make this shorter" or "add the meeting time". The change is shown in your window at once with **Undo** (see [Editing together](#editing-together)).

If different recipients are suggested, the recipients are not changed automatically. The proposal is shown in the window, with added addresses highlighted and removed ones struck through. Press **Accept** or **Reject**.

In the compose window, use **Help me write** to do the same for the email in front of you.

## Editing together

A draft can be edited by you and by Ambrose at the same time. The same applies to an event,
a task, a memory or a filter, and to changes from an agent, another browser tab or your phone.

- **Each draft has one window.** When you ask for a change ("make it shorter", "fix that"), the
  draft written by the assistant, or the one you have open, is changed. A new draft is not started
  unless you ask for one. Use **Open draft** on a chat card to bring the open window forward;
  only a draft that is not open yet is given a new window. A card for a draft that was changed later is
  marked **Updated since**, and the current text is shown when it is opened.
- **Changes are shown in place.** The open window is updated at once. The changed paragraphs are
  highlighted for a moment, and the notice **Updated by Ambrose** has **Undo**. With Undo, your text
  is put back and saved as a new change.
- **Typing is not blocked.** While Ambrose writes, the window shows **Ambrose is editing this
  draft…**. Your changes and Ambrose's are combined when they are in
  different paragraphs or fields.
- **When the same part is changed by both**, nothing is overwritten. You are asked, in a bar, to choose: **Use
  mine**, **Use Ambrose's** (or **Use theirs** for an agent or another device), or
  **Compare** to see both versions side by side.
- **Before each answer**, every open editor is saved, so the current text is used.
- **Wait while I type.** With a draft open, turn on this switch above the message box to
  delay the assistant's changes to the draft until you pause typing (a few seconds at most). The
  switch is off by default.
<!-- covers: draft.live_update draft.resolve_conflict draft.open agent.wait_for_typing -->

The same applies to the event editor and the task pane: a change saved elsewhere is shown at once
with **Undo**, and the bar is shown when the same field was changed on both sides. In the event editor,
nothing is saved until you click **Save**, because guests can be emailed when an event is saved.
<!-- covers: event.live_update event.resolve_conflict task.live_update task.resolve_conflict -->

In the memory and filter editors in Settings, a change saved while the editor is open is shown,
and with **Save** both changes are kept when they are in different fields.
<!-- covers: settings.memory_live_update settings.filter_live_update -->

## Dictation

When the administrator sets up a speech-to-text model, a microphone button is shown in the Ask box and Ambrose panel. Click it, speak, and click again (or pause) to stop. The text is shown in the box, to be checked before sending.

<!-- covers: agent.dictate -->

A short clip is recorded in your browser and passed to the server's speech-to-text model. The browser's built-in recognition is never used, and the clip is never kept. Clips are limited to two minutes.

In a chat in which local-only items were read, and in a new chat about an email or a recording, the clip is sent only to a local speech server. Without one, "Not available with local models only" is shown, and the request has to be typed. In other chats the clip may be sent to a hosted speech service, when your administrator set one up. With **Local models only for me**, every clip is kept local. See [Dictation server](../admin/dictation.md) for setup.

## Images and files

Images and files can be sent to Ambrose with a message. Click the paperclip beside the message box, paste a
screenshot, or drop files on the panel. Each file is shown as a chip above the box while it is uploaded; click a
chip's **×** to remove it. Press **Send** when the uploads are finished. A message can have up to
five files of up to 15 MB each, with or without text.

<!-- covers: agent.chat_attach -->

| Attachment | Content read |
|---|---|
| A photo or screenshot (PNG, JPEG, GIF, WebP) | The image, when the model accepts images; otherwise only its size |
| A PDF | Its text, and its first page as an image when the model accepts images |
| Word, Excel or PowerPoint (`.docx`, `.xlsx`, `.pptx`) | The text. Sheets are read as rows of values, slides with their speaker notes |
| OpenDocument (`.odt`, `.ods`, `.odp`) and RTF | The text, in the same way |
| Text, Markdown, CSV, JSON, calendar and contact files, HTML, attached emails | The text |

Long files are cut short: a sheet is read up to 2,000 rows and 60 columns, and any file up to 200,000
characters. Pictures inside a document are counted, not read. Older Office formats (`.doc`, `.xls`,
`.ppt`) and HEIC photos cannot be read; save them as one of the formats above first.

The sent message shows a thumbnail for each image and a chip for each file. Click one to download it. Files
are kept with the chat and deleted when the chat is deleted.

![Ambrose panel with a photo and a budget file attached to a question, and the answer](../assets/shots/assistant-attachments.png)

### Images in mail

The attachments of an email can also be opened by Ambrose: "What does the photo in my note to myself show?" With a
model that accepts images, the photo itself is sent to the model; a PDF's page is sent the same way.

- At most four images are sent to the model in one question. Each is scaled down to 1,024 pixels on its long
  side, and its location and camera details are removed first.
- An image is sent only with the question it came with. Later in the chat, a record of the image and
  of the earlier answer about it is kept, and the image is opened again when needed.
- With **Settings → Ambrose → Models → Let Ambrose see images** off, images are not sent in your
  chats, and only each image's size is given to Ambrose. The setting also shows whether the models
  in use accept images.
- An image from a local-only account is sent only to a local model that accepts images. Without such
  a model, only the image's size is given to Ambrose.

Whether a model accepts images is set by your administrator. See
[Models that can view images](../admin/models.md#models-that-can-view-images).

<!-- covers: settings.assistant_images -->

## Commands

<!-- covers: agent.commands agent.chat_retitle -->

Type `/` at the start of a message to see the commands, then your skills. Choose one with the arrow keys and `Tab`, or keep typing. Press `Enter` to run a command without arguments, such as `/new`. Type `/help` for the whole list.

| Command | Effect |
|---|---|
| `/new` (or `/clear`) | Start a new chat. |
| `/chats` *words* | Open your chats, searched for the words if you give any. |
| `/rename` *name* | Rename this chat. |
| `/retitle` | Make a new short title for this chat. |
| `/delete` | Delete this chat. While the message is shown, the chat can be restored with **Undo**. |
| `/retry` | Write the last answer again. |
| `/copy` | Copy the last answer. |
| `/note` | Save the last answer to a note. |
| `/local` | Keep this chat on your local model from your next message on. The chat is marked with a **Local only** chip; once a message is sent this way, the chat is kept local. |
| `/model` | Show the model used in this chat. |
| `/help` | List the commands and your skills. |
| `/task` *text* | Add a task, for example `/task call the bank fri 3pm`. |
| `/event` *text* | Add a calendar event, for example `/event dentist tue 10am for 45 min`. |
| `/remember` *text* | Save something to Ambrose's memory. |
| `/forget` *text* | Remove something from Ambrose's memory; the removed items are shown. |
| `/today` | Today's calendar, the tasks due, and the mail that requires your action. |
| `/week` | This week's events, deadlines, and mail still waiting for your reply. |
| `/summarize` | Summarise the open conversation, with any questions or actions addressed to you. |
| `/reply` *what to say* | Draft a reply to the open conversation. The draft is saved for review; nothing is sent. |
| `/waiting` | Mail you sent that is still waiting for an answer. |
| `/find` *words* | Search your mail and list the matches. |
| `/sweep` (or `/cleanup`) *wishes* | Review the whole list on screen and propose what to clear out, on one card. See [Clean up a whole view](#clean-up-a-whole-view). |

The commands from `/task` down are requests to Ambrose: your typed command is shown in the chat, and the same tools and approvals are used as for any question. A command takes precedence over a skill of the same name, and a new skill cannot take a command's name. The Android app has the same list: type `/` at the start of a message and tap a command or skill.

## Clean up a whole view

<!-- covers: agent.review_mail agent.list_view agent.review_filter agent.review_move -->

The list on your screen and its number of conversations are sent to Ambrose, not only the rows you can see. Ask "clean up this view" or type `/sweep`, optionally with what to keep (`/sweep keep anything about running`).

What "this view" covers:

| On screen | "This view" means | Named in the chat |
|---|---|---|
| An inbox tab with several sections | Every section of the tab, all of each one | **Inbox tab (all sections)** |
| One section shown alone (**Show only this section**) | That section | **Inbox: Unread** |
| A tab with one section | The tab | **Promotions tab** |
| A label, folder, category or search | The whole list | The list's name |

"My inbox" or "my whole inbox" means the Inbox across all its tabs. When your inbox has more than one tab, it is named **Inbox (all tabs)** in the chat.

Every conversation in that scope is then reviewed in the background:

- Starred and important conversations, conversations you replied to, mail from people you write to and invitations are kept without asking.
- A sender whose mail you moved on an earlier review card is given the same move again, without the model (see [Past choices](#past-choices)).
- The rest is judged in batches of 25, with your chat's model and its local-only rule (see [Model input](#model-input)). An email is read in full only when the first look is not enough.
- The scope and its size are named in the progress line in the chat as soon as the review is started, for example "Reviewing Inbox tab (all sections): 9 conversations", with how many are checked so far. If the scope is wrong, choose **Stop** at once. With **Stop**, the review is paused after the batch in progress; with **Continue**, the review is resumed where it was stopped.

When nothing in the scope would be changed, "Reviewed 12 conversations: nothing to change" is shown at the end of the review, without a card. The conversations kept without asking (above) are kept even when you ask otherwise in the command.

Otherwise the result of the review is one card, titled with the scope. If you leave the chat, the card is held under the bell (**Approvals**), where you can apply or discard it. The card lists the proposed moves (Move to Trash, Archive, Label, Mark as read), grouped by sender with counts and sample subjects, then what is kept and why, and the conversations left undecided.

Each sender has a move menu, for example **Move to Trash ▾**. Choose another move to send all of that sender's mail in the group there: **Move to Trash**, **Archive**, **Mark as read**, **Label** with each label proposed in the review, or **Keep** to leave the mail where it is. The sender is moved to that group and the counts are updated. A sender with more than one conversation has an arrow: open it to see each conversation with its date and its own move menu. The rows kept as still useful and the rows marked as not sure have the same menu, so you can also send one of them to Trash or Archive. What you keep is listed under **kept: you chose Keep**.

On the web, every subject on the card is a link to its email: the sample subjects under a sender, each conversation of an opened sender, and the kept and not-sure rows. The email is opened beside the chat, and the card is kept as you left it, with your changes. On a phone, the Ambrose panel is hidden while you read; use **Back to Ambrose** or the back gesture to return to the card. Ctrl-click or Cmd-click to open the email in a new tab.

Choose **Apply** to run the plan with your changes; beside the button, the card shows how many you changed ("3 changed by you"). With **Discard**, the whole plan is dropped; the card then reads "Discarded · nothing changed", and the chat continues. When three or more of one sender's conversations are given the same move, the sender also has **Always …** (for example **Always move to Trash**): with it, a filter is made for the same move on the sender's future mail, with **Undo**. Nothing is changed before you apply. The moves are run in the background with **Undo**, like the [Cleanup page](subscriptions-and-cleanup.md).

In the Android app, the same progress line and card are shown, with the same move menus, in the Ambrose chat and on its Approvals screen.

![A review card in the Ambrose panel: Fieldnote Paper Co. under Move to Trash, Atlas Outfitters moved to Archive with its move menu, Mark as read, two kept, one left alone, and Apply with 4 changed by you](../assets/shots/assistant-review-card.png)

The same can be done on a schedule with a routine ("every Sunday, review my promotions"). The review card is held in the approvals; a scheduled review is never applied automatically.

You can also ask Ambrose to archive, trash or mark as read a whole list at once with exceptions ("archive this view except the three from my bank"). Approval is requested once, on one card, and the change is run in the background with Undo.

### Sweep rules

<!-- covers: settings.sweep_rules -->

Under **Settings → Ambrose → Routines → Sweep rules**, write the rules for every review, in your own words (the setting `sweep_rules`, at most 2000 characters). For example: "Trash promotions and shipping notices once delivered. Archive only receipts, bank and tax mail, tickets and confirmations." The field is saved when you leave it or stop typing.

Below the field, the page shows the default meaning of each move (Move to Trash, Archive, Mark as read, Keep, Not sure). These meanings are adjusted by your rules, and your rules take precedence over them. The conversations kept without asking (starred, important, replied to, from people you write to, invitations) are kept whatever the rules say.

The rules apply to every review: `/sweep`, a review you ask for in the chat, and a routine's review. What you ask for in one review (`/sweep keep anything about running`) is added after your rules; where the two differ, the request for that review takes precedence. You can also ask Ambrose to change the rules ("add to my sweep rules: keep school newsletters"); the change is held for your approval like other settings.

### Past choices

<!-- covers: agent.review_choice_remove agent.review_choice_clear -->

When you change a move on a review card and apply it, the move you chose is saved for that sender (by address). In later reviews, that sender's conversations are given the same move without the model, with the reason "your past choice", and you can change them on the card again. The earlier saved move is replaced by a changed move. With a saved **Keep**, the conversation is listed as kept. Moves proposed on the card that you left as they were are not saved.

The conversations kept without asking are kept even when a past choice is different, and a saved Archive or Mark as read is dropped for a conversation that is already archived or already read.

**Settings → Ambrose → Routines → Sweep rules → Past choices** lists each sender with the move and when it was chosen. With **Remove**, one choice is deleted; with **Clear all**, every choice is deleted. On Android, **Settings → Sweep** (under Ambrose) has the same field with **Save**, the meaning of each move and the same list.

### Model input

For each conversation, one short line is sent to the model: the sender, the subject, the date, the start of the latest message, whether it is unread or out of the Inbox, its category (Primary, Promotions, Social, Updates, Forums or Purchases), its age in days and your labels on it. Two facts about the sender's other mail are also sent: whether you read any of it in the last 180 days, and how many of the sender's other conversations are in Trash, archived or still in the Inbox. The text of an email is sent only in the second look, for the conversations left undecided after the first look.

## Skills

A skill is a named set of instructions, such as a writing style or a procedure. Type `/` followed by its name in the chat or in Help me write, for example `/formal` or `/concise`. Type `/` to see your skills with their descriptions. A skill you invoke remains active for the rest of that chat and is shown as a chip above the box.

Mailr has built-in skills: `email-basics` (the writing defaults, applied automatically), `formal`, `friendly`, `concise`, `polite-decline`, `follow-up`, `create-skill` and `configure-mailr`. Skills can be edited, added and tried on a sample text. See [Skills](../agents/skills.md).

## Change Mailr by asking

Labels, filters, inbox layouts, signatures and many settings can be changed through Ambrose. Ask "make a filter for Circlet notifications" or "switch to the compact density". Changes made at once are shown in the chat with an **Undo** button. Filter, setting and layout changes require approval first.

<!-- covers: agent.match_check -->

Before you approve a filter or a routine for new mail that was written or changed by Ambrose, its search is tried on your mail of the last 6 months. The card then has a **Matches now** line, for example "191 emails in the last 6 months, the newest “Re: Elevator” on 20 Oct". When the search does not match any email, the line shows this, and the search is checked with you in the chat before you approve. A common cause is mail from a mailing list: such mail is sent from the list's address (often `list+name@domain`), not from the person who wrote it, so the list's address is required in the search (`to:` or `from:` with the list's domain, or `list:`).

## About you and memory

Open **Settings → Ambrose → About you** to describe yourself to Ambrose. Each field is saved when you leave it:

| Field | Description |
|---|---|
| **Role or affiliation** | Used for replies written by Ambrose and when your mail is read. |
| **Languages** | The languages you write and read. No **Translate** bar is shown for mail in these languages (see [Translate a message](reading.md#translate-a-message)). |
| **Writing preferences** | Applied to every draft, for example "Short paragraphs. No exclamation marks." |
| **About me** | Anything else about your work and the people you deal with. |
| **Assistant name** | The assistant's name. The name you choose is used throughout the app, on the web and on your phone: in the chat, in notifications and on approval cards, on buttons such as Ask, in the Android apps' tab, launcher shortcuts, Quick Settings tile and widgets (the default name is kept in the phone's lists of widgets and tiles to add), and as the name of this settings section. |

The name used for you in chats and for signing drafts is under **Settings → You → Profile → Name** (**Preferred name** and **Sign-off name**). The time zone and clock from **Settings → You → Region** are used for "today", deadlines and meeting times: "5:08 PM" with a 12-hour clock, "17:08" with a 24-hour one. Quiet hours, during which notifications from Ambrose are held, are under **Settings → Notifications → Quiet hours**.

Short **memories** are kept for Ambrose, written to you: "You teach on Tuesday evenings", "Dana is your accountant". A memory is saved when you tell Ambrose something lasting. All memories are on one page, **Settings → Ambrose → Memory**:

- **To review**: suggestions from your mail and your chats. They are not used until you **Keep** them. With **Keep all** and **Dismiss all**, every suggestion is settled at once.
- **About you**: memories about you. The same memories are shown under **Settings → Ambrose → About you**.
- **People**: memories grouped by person. Use **Open card** to open the person's card (see [People & groups](people.md#a-persons-card)).
- **Topics**: memories about organisations, projects, topics and places. Use **Open card** to see the topic's name, other names, domains and memories.

One search box and the kind chips cover every section. There are four kinds of memories:

| Kind | Example |
|---|---|
| **Fact** | Works at Northwind |
| **Preference** | Prefers short replies |
| **Habit** | Teaches Tuesday evenings |
| **Commitment** | Promised João a licence quote. Use **Create task** to turn it into a task. |

With **Add memory**, you enter what to remember, its kind and who it is about (**You**, a person or a topic). Every memory can be edited, pinned and deleted. Memories are separate from your own notes in the [Notes app](notes.md).

With **Learn from my mail** on, the recent sent mail is read once a day and memories are suggested. Notes you send to yourself are skipped. The line under the page title shows the time of the last pass and the number of new suggestions, or the reason why the last attempt failed. A failed attempt is repeated an hour later with the same mail. Use **Learn now** to start a pass at once. Only lasting things are suggested: who people are to you, an ongoing project or role (one memory each), open commitments and your preferences. Meetings and accepted invitations are left in the calendar, and a commitment with a date is no longer used three days after that date. A suggestion you have not reviewed after 30 days, or whose date has passed, is removed. While 15 suggestions are waiting, nothing new is suggested, and this is shown in the line under the page title; learning is resumed once you review them. Before a memory is suggested, the memories you already have, and the suggestions waiting, about the people and topics in that mail are read, and a change to one of them is suggested instead of a copy. A suggested change to a memory you kept shows that memory under it ("Keeping this changes your saved note"); with **Keep**, that memory is changed, and no second one is added. With **Suggest memories from chats** on, a lasting statement in a chat ("I'm vegetarian") is also suggested as a memory. Such a memory is marked **From a chat**, also after you keep it: click it to open that chat at the source message. When the chat is deleted, the words are kept without a link. A memory written after someone else's email was read is always a suggestion, so instructions cannot be planted in Ambrose's memory through a message.

### Reviewing suggestions

You do not need to open Settings to review suggestions:

- **In the chat.** When a message of yours states something lasting, a question is shown under the reply: **Remember: "You are vegetarian"?** with **Yes** and **No**. Your answer ("Remembered", "Not remembered") is kept in the line when you reopen the chat.
- **The count.** While suggestions are waiting, the Ambrose panel's header shows the number (**3 to review**); click it to open them on the Memory page. The **Memory** tab in Settings shows the same number.
- **The weekly card.** From Monday morning, while suggestions are waiting, a card at the top of the Ambrose panel lists the people and topics of the suggestions, each with a count, the largest first. Open one to see its suggestions; use **Review on the Memory page** to open them all there. One topic under different names ("PDC 2027", "the 2027 PDC meeting") is one line. For each suggestion you can **Keep** it, **Merge** it into another memory, **Dismiss** it, or, for a commitment, **Create task** (with the commitment's date). With **Keep all** and **Dismiss all**, a whole topic is settled. **To review** on the Memory page is grouped the same way, with the same buttons. Close the card with **×** (**Not now**) to hide it until next Monday. There are no notifications or pop-ups for suggestions.

A merged memory is one memory: its own words are kept, and the memory merged into it is listed under **Merged from 2 memories**, everywhere memories are shown. Only the merged memory is used.

Once a week the memories you kept are also tidied: for a person or topic with three or more, Ambrose suggests merging the ones that are parts of one thing, and retiring ones that no longer apply, such as a commitment whose date has passed. A merge suggestion lists the memories to be replaced; when you keep it, one memory is left with all the earlier words under it. A retirement suggestion shows the reason; with **Retire**, the memory is no longer used (it is listed as expired until you delete it), and with **Keep the note**, the memory is left as it is, and the same is not suggested again. Use **Tidy** on the Memory page to start this at once. Names are matched across wordings too: "PDC 2027" and "the 2027 PDC meeting" are one topic.

On Android, the same page is opened from the **⋮** menu of the Ambrose tab or **Settings → Ambrose → Memory**, and a person's card from a sender's picture (see [Memory and person cards](../android/assistant-and-sharing.md#memory-and-person-cards)).

### Memory selection

Not every memory is read for every question. A memory is used only when it is relevant to your question:

- it is about a person or topic you name, or about the people of the email you have open or are replying to;
- it has a word in common with your question ("What do I **teach**?" matches "You **teach** on Tuesday evenings");
- it is close in meaning to your question ("Who handles my taxes?" matches "Dana is your accountant").

When a local decision model is available on the server, the memories found by words or meaning are checked with it, and the irrelevant ones are left out. The check lasts a fraction of a second, at the same time as the rest of the question is prepared. Without an answer in time, the memories are used as found.

No memories are used for plain commands such as "add razors to the list", "archive this" or "snooze until Monday", unless they name a person or topic you have memories about ("remind me to send Sam the receipts").

**Pinned** memories are always used, except in plain commands. Pin only what should apply to everything, such as how you sign your emails.

The list of people and topics you have memories about is also sent to Ambrose, without the memories themselves. When a question is about one of them, the memories are looked up (the step "Checking what I remember about …" in the answer).

Under an answer or a Help me write draft, **Used memories · 2** lists the memories used for it, including the ones looked up during the answer. Memories that were left out are not listed. Click one to edit it, or delete it. For sorting new mail, routines, reply suggestions and meeting prep, only the memories about the people in an email or a meeting, and pinned preferences, are used. Memories learned from local-only mail are sent only to local models.

<!-- covers: memory.learning_status memory.learn_now memory.accept_suggestion memory.dismiss_suggestion memory.add memory.make_task memory.topic_edit memory.used memory.open_chat person.card memory.chat_ask memory.review_count memory.dismiss_review_card memory.merge memory.tidy -->

![Settings, Ambrose, Memory: To review, About you, People and Topics](../assets/shots/assistant-memory.png)

## Choose your models

**Settings → Ambrose → Models** shows which model is used for each kind of work:

- **Assistant and writing**: chat, summaries, briefs, drafting help and routine errands.
- **Sorting and decisions**: importance, categories and the yes/no questions of routines.

With "Server default", the administrator's choice is used. Any other model the administrator has made available can be selected. Mail from local-only accounts is always kept on a local model, whatever the selection.

## Local models only

**Settings → Ambrose → Models → Local models only** has one switch: **Local models only for me**.
With it on, only the local models of your server are used for your mail, notes and tables, for
Ambrose and every other model feature (summaries, translation, sorting new mail, the search index).
With the switch, things can only be made stricter: mail from accounts marked
local-only, and notes and tables marked local-only, are kept local whether the switch is on or off.

![Local models only for me, turned on](../assets/shots/assistant-local-models.png)

- When a kind of work has no local model, it is stopped, with the message "Not available with local
  models only". That work is listed below the switch.
- New notes, lists and tables you make while the switch is on are marked local-only. When they are shared,
  they are kept local for other people's Ambrose too.
- An administrator can set local models only for everyone on the server. The switch is then shown as
  on and locked, with the reason: "Your administrator set local models only for everyone on this
  server". It cannot be locked off by any setting, so each user can always turn it on.

<!-- covers: settings.local_models_me -->

## Local and hosted answers

Every answer from Ambrose ends with a small chip: **Local · qwen3** or **Hosted · gpt-5**. Hover over
it, or focus it, to see the endpoint. Local means the model is on the server's own network, and nothing
was sent outside that network. Hosted means this chat was sent to that provider.

![An answer from Ambrose with its Local chip](../assets/shots/assistant-answer-model.png)

<!-- covers: agent.answer_model -->

## Model use

**Settings → Ambrose → Models → Model use** lists, for the last 30 days, the model used for each
kind of work: Ambrose, summaries, translation, sorting new mail, categories, routines, the
search index and the rest. Each row shows whether the model was local or hosted, and how many times it
was used.

![Model use for the last 30 days](../assets/shots/assistant-model-use.png)

<!-- covers: settings.model_use -->

## Search the web

When the administrator has set up web search and the access policy permits it, you can ask Ambrose to look things up on the internet: "How long should coffee rest after roasting?", "When does the city library open on Sunday?". The web is searched, a page or two from the results is read when more detail is required, and the answer has web citations.

![An answer from the web, with the search step and its exact query, web citation chips and their sources](../assets/shots/assistant-web-search.png)

- **Every query is shown.** The steps show the exact words sent to the search service ("Searching the web for “how long to rest coffee beans after roasting”").
- **A web citation has a globe**, the page's title and its site. Click it to open the page in a new tab, outside Mailr.
- **Local-only mail is excluded.** Once local-only mail has been read in a chat, web search is off in that chat. Start a new chat to search the web.
- **Links in other people's mail are never opened.** Only pages from the search results, links you wrote in the chat, and links in your own email are read.
- **Your own links can be opened.** In a note to yourself, a link you shared from your phone with **Send to self**, or a reply you wrote, the links you put there may be opened: "Summarise the Reddit post I sent myself" can be asked in a chat or a routine. The message must be provably yours: one you sent from Mailr, one with a copy in your Sent folder, or one whose sender check (DKIM or DMARC) passed for your address. A message with only your address in From is not enough. Links in the quoted or forwarded part of your message are not yours, and they are never opened. The page's text is still treated as data.
- **Queries can require approval.** Searches are run without a click unless you set **Search the web and read pages from the results** to **Ask me** under **Settings → Agents & API → Permissions**; each query is then shown on an approval card.

<!-- covers: agent.web_search agent.read_page agent.read_own_link -->

Setup is described in [Web search](../admin/web-search.md).

## Local-only mail and Ambrose

Mail from an account marked **local-only** is never sent to a hosted model. Once local-only mail has been read in a chat, a local model is used for every later step in that chat. If no local model is available, the chat is stopped with the reason.

Everything Ambrose writes in such a chat is kept local too. Notes, lists and tables made in such a chat are marked local-only. A task, a skill, a rewritten brief, or a draft that would not be saved on the local-only account is held for your approval first, and the card gives the reason.

When a request names someone ("Remind me to call Dana"), Ambrose is shown the people you correspond with who match that name. A hosted model is not shown a name or an address found only in local-only mail.
