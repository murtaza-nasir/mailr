# Make Mailr your email app

An email link (a `mailto:` link) is a link for writing an email: "Write to us" on a website, an
address in a PDF, "Send by email" in another program. In Mailr, such a link is opened as a draft in Mailr's
own composer, with the recipients, the subject and the text filled in. Browsers and computers can be set
up so that email links everywhere else are opened in the same way. Nothing is sent by a link; the draft is sent only
with **Send**.

At most 50 recipients (To, Cc and Bcc together) and 50,000 characters of text are filled in from a
link. Each recipient is shown by name; point at the name, or move to its **×** with the keyboard, to
see the address.

<!-- covers: compose.deeplink settings.mail_handler -->

## Email links inside Mailr

These links are opened as a draft in Mailr, in the current style:

- an email link in a message you read;
- an address in an answer from the assistant, Ambrose;
- the address on a person's card (**Settings → Mail → People & groups**, or a card opened from Ambrose);
- **Email it** in the invite dialog (**Settings → Admin → Users → Invite someone**): the draft is
  addressed to the person you invited and holds the link and its last day.

Hold `Ctrl` (or `⌘` on a Mac) while you click an email link to open the link in the browser instead.

## Compose links

Any link of this form, on your own server's address, is opened as a draft in Mailr:

```text
https://mail.example.com/compose?to=dana@example.com&cc=sam@example.com&subject=Plans&body=Hello
https://mail.example.com/compose?mailto=mailto%3Adana%40example.com%3Fsubject%3DPlans
```

- `to`, `cc` and `bcc` hold one address or several, separated by commas. Names may be included:
  `"Dana Lee" <dana@example.com>`.
- `subject` and `body` are the subject and the text. Write a line break as `%0A`.
- `mailto` holds a whole email link. This form is used by other email programs and the browser.

When you are signed out, the sign-in page is shown first, and the draft is opened after you sign in.

## Browsers

![Settings → You → Devices & apps → Email links in Chrome](../assets/shots/settings-email-links.png)

In Chrome, Edge, Brave, Opera, Vivaldi and Firefox on a computer, the email links of every website
can be opened in Mailr:

1. Open **Settings → You → Devices & apps** and go to **Email links**.
2. Click **Use Mailr for email links**.
3. Confirm in the browser. In Chrome and Edge, an icon is shown at the right end of the address
   bar; in Firefox, a bar is shown at the top of the page.
4. Click **Try an email link** to check. Your confirmation is not reported to websites, so the
   setting cannot show whether you confirmed.

To stop, choose another app for email links: in Chrome and Edge under **Settings → Privacy and
security → Site settings → Additional permissions → Protocol handlers**, in Firefox under
**Settings → General → Applications → mailto**.

The installed Mailr app (in Chrome or Edge, see [The web app on a phone](phone.md)) can also be set
as the email app. A confirmation is requested the first time an email link is opened with the
installed app.

In Safari, on a Mac, an iPhone or an iPad, email links cannot be passed to a website. **Email links**
is marked as unavailable when you open the section in Safari. On a Mac, use Chrome, Edge or Firefox
for this.

## Linux desktops

After these steps, email links in every program are opened as a draft in Mailr in the default browser:
links in PDFs, "Send by email" in a file manager, links in other browsers.

1. Save this helper as `~/.local/bin/mailr-compose`, with your server's address in place of
   `https://mail.example.com`, and make it executable (`chmod +x ~/.local/bin/mailr-compose`):

    ```sh
    #!/bin/sh
    exec xdg-open "https://mail.example.com/compose?mailto=${1:-}"
    ```

2. Save this as `~/.local/share/applications/mailr-compose.desktop`, with your home folder in the
   `Exec` line:

    ```ini
    [Desktop Entry]
    Type=Application
    Name=Mailr
    GenericName=Email
    Exec=/home/you/.local/bin/mailr-compose %u
    Icon=mail-message-new
    Terminal=false
    Categories=Network;Email;
    MimeType=x-scheme-handler/mailto;
    ```

3. Make it the default for email links:

    ```sh
    xdg-mime default mailr-compose.desktop x-scheme-handler/mailto
    ```

4. On KDE Plasma, also open **System Settings → Default Applications** and choose **Mailr** under
   **Email client**. On GNOME, Mailr is also listed under **Settings → Apps → Default apps → Mail**.
5. Test the handler: `xdg-open 'mailto:someone@example.com?subject=Hello'`.

With a copy of Mailr's source, run `tools/desktop/install-mailto-handler.sh https://mail.example.com`
to do steps 1 and 2.

## Windows and macOS

Use the browser handler above, in Chrome, Edge or Firefox, and make that browser the default
browser. Email links are then passed to that browser and opened with the app chosen there. On
Windows, if email links are still opened in another program, open **Settings → Apps → Default apps**, search for `MAILTO`
and choose your browser.

## Android

In the Mailr app, email links are opened in the app's composer with the recipients, Cc, Bcc, subject and
text filled in. To make Mailr the phone's email app, open the phone's **Settings → Apps → Default
apps** (the name differs between phones) and choose Mailr for email. Or tap an email link once and
choose **Mailr** with **Always**. See [Mail on the phone](../android/mail.md#writing).
