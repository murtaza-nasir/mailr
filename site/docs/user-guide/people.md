# People & groups

A list of the people you correspond with is built from the mail in the account. They are ranked by how much
and how recently you write to each other, their details are filled in from your address book and
their signatures, and groups of people you often write to together are suggested.

Open **Settings → Mail → People & groups** to see them.

![People & groups, with the ranked list and a person's card](../assets/shots/people-list.png)

## Find a person

Search by name, address or organisation in the People list. In this order, the people you write
to most, and most recently, are listed first; people who write back are ranked higher than people who never do. The
same order is used for the suggestions in the To, Cc and Bcc fields, the guest field of the calendar,
and the people search of the assistant, Ambrose.
<!-- covers: person.find -->

## A person's card

Click a person to open their card. The card shows:

- their name, addresses, organisation, title, phone numbers, postal address and birthday;
- how often you exchange mail, and whether mail is sent in both directions (**Two-way**);
- your recent conversations with them;
- their meeting recordings, when you use [Speakr](recordings.md);
- **Ambrose's memory**: the memories saved about the person. Use **Add memory** to add one; each memory can be edited, pinned or deleted.

The same card is also opened from **Settings → Ambrose → Memory** (**Open card**) and from a chat in which the person was looked up. People in Ambrose's memory without any mail are also in the list, marked **No mail**.

<!-- covers: person.memories -->

![The card of Dana Whitfield, with details found in her signature](../assets/shots/people-card.png)

### Details found in signatures

The signatures of the people you write to most are read, and the details found there are
suggested: a phone number, a title, an organisation or a postal address. They are shown under
**Found in their signature**, with the source message.

Click **Accept** to add a detail to the person.
<!-- covers: person.accept_detail -->

Click **Dismiss** to drop the detail. A dismissed detail is not suggested again.
<!-- covers: person.dismiss_detail -->

!!! note "Local-only mail"
    A detail found in a local-only account's mail is kept local: the detail is available only to
    local models and local-only tokens.

## Groups

A contact group is a named set of addresses, such as "Northwind team" or "Clients". Groups are
listed under **Groups** on the same settings page, each with its colour and members.

![Groups and a suggested group](../assets/shots/people-groups.png)

Groups can also be listed by Ambrose.
<!-- covers: group.list -->

### Create and edit groups

1. Click **New group**.
2. Enter a **Group name** and pick a colour.
3. Add members: type a name or an address in **Add a person or address**.
4. Click **Save**.

<!-- covers: group.create -->

Click a group to edit it. Change its name to rename it.
<!-- covers: group.rename -->

Add more people in **Add member**.
<!-- covers: group.add_members -->

Click × next to a member to remove them.
<!-- covers: group.remove_members -->

Use **Delete** to remove the group. The people are kept in the People list.
<!-- covers: group.delete -->

Groups from your address book have a lock: they are read-only in Mailr. Change them in your
address book, and the change is picked up in Mailr.

### Write to a group

Type a group's name in To, Cc or Bcc, or in an event's guest field, and choose it. Every member
is added under one chip, such as "Northwind team · 4 of 4". Click the chip to see the members
and remove anyone you want to leave out. A group can also be named in a request to Ambrose ("send the
agenda to the Northwind team").
<!-- covers: group.expand -->

The normal send rules still apply to every member. A person you have never written to is
treated as a new address, even inside a group.

![A group chip in the To field of a new message](../assets/shots/people-group-chip.png)

### Suggested groups

People you often write to together are found from the mail you send. They are suggested as
groups under **Suggested groups**, with a proposed name taken from the subjects or a shared
organisation. The suggestions are refreshed every day.
<!-- covers: group.suggest -->

Name the suggestion and click **Accept** to make it a group.
<!-- covers: group.accept_suggestion -->

Click **Dismiss** to drop the suggestion. A dismissed suggestion is not shown again.
<!-- covers: group.dismiss_suggestion -->

## Address books

When your calendar server also holds address books (CardDAV), they are read with the same
account. Names, organisations, titles and birthdays from a card take precedence over what was
learned from mail. Phones and postal addresses from the card are added to those you accepted from
signatures. Groups in the address book are shown as read-only groups in Mailr.

Address books are only read, never written to.

The **Address book** section shows each address book and when it was last read. Each address book
is read every 30 minutes. Click **Read now** to read the address books at once.
<!-- covers: contacts.sync -->

## Import contacts

<!-- covers: contacts.import_vcf import.undo -->

The **⋮** beside **People** has **Import contacts (.vcf)…**. Use a contacts file from Google
Contacts (**Export → vCard**), from your phone or from another mail program.

Each contact is matched by its email address. Before anything is changed, the counts are shown:
new people, people already known, and cards left out because they have no email address. For a
person already known, only empty details are filled in, such as a phone number or a birthday; no
value set by you or by the address book is replaced. A card's details are marked
"from an import" on the person's card.

The message afterwards has **Undo**. With **Undo**, the people added by the import are removed (unless
mail has been exchanged with them since), and the details filled in by the import are emptied.
Later, the same Undo is under **Settings → You → Data → Recent imports**, with the last 20 imports.

## Blocked senders

To block a sender, open their message and choose **Block** followed by their name from the message menu. Their
future mail is marked as spam. Blocked addresses are listed, and can be removed, under **Blocked
addresses** in **Settings → Mail → Junk & Screener**. See [Labels, filters and favourites](organize.md).
