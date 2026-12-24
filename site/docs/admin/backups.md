# Backups

Back up three things. With all three, everything can be restored.

| What | Where | How |
|---|---|---|
| **Postgres** | the `postgres-data` volume | the nightly [database dump](#database-dumps), written by the worker |
| **The mail store** | the `stalwart-data` volume | a nightly snapshot of the volume (below); it contains mail, the Mailr calendars and their contacts |
| **Mailr's data** | the `mailr-data` volume (`/data`) | copy or snapshot it: uploads, caches, the exports and the mail export's state files |

The daily exports of mail, of calendars and contacts, and of notes and tables (below) are a second, plain-file copy. They are no substitute for the three backups.

Mail is stored unencrypted in the volumes, the exports and the dumps. [Data at rest](security.md#data-at-rest) lists every copy and how to protect them.

Keep a copy of `.env` too. Without `MAILR_SECRET_KEY` the stored account passwords cannot be read, and users must enter them again.

## Database dumps

Notes and their history, tables, task details, settings, layouts, the memory of the assistant (Ambrose), chats and approvals are stored only in Postgres. A snapshot of the host contains the database only as it was on disk at that moment. A database dump is a second, consistent copy that can be loaded into any Postgres 17 server.

A dump is written by the worker every night, at `MAILR_DB_DUMP_HOUR` (UTC, 9 by default). When the newest good dump is more than 26 hours old, for example after the server was off at that hour, a dump is written at once, and again every 6 hours while the dump fails.

### Dump location

| Backup target | Folder |
|---|---|
| set (`MAILR_BACKUP_TARGET`) | `postgres/` on the target, next to the mail export |
| not set | `/data/backups/postgres` in the data volume |

With `MAILR_DB_DUMP_DIR`, another folder is set. With a target set but not mounted (no marker file), no dump is written and the failure is reported: a dump on the local disk under an empty mount point is not a backup.

Each dump is two files:

```text
postgres/
  mailr-20261014T090012Z-nightly.dump        pg_dump, custom format, zstd-compressed
  mailr-20261014T090012Z-nightly.dump.json   the manifest
```

The manifest contains the time, the schema revision, the size, the SHA-256 checksum of the dump and the number of rows in every table. The counts and the dump are taken from one database snapshot, so a restore of the dump has exactly these counts. A dump is written under a temporary name and renamed when it is complete and read back with `pg_restore --list`, so a file with the final name is never a partial dump. A dump is refused when the folder has less than one and a half times the size of the last dump free.

### Dump retention

| Kind | Kept |
|---|---|
| `nightly` | the newest `MAILR_DB_DUMP_KEEP` (14) |
| `pre-migrate`, `pre-deploy` | as many days as `MAILR_DB_DUMP_KEEP`; the newest three always |
| `manual` (`mailr db-dump`) | until removed by hand |

The dump of the production database of a household with about 100,000 messages is roughly 800 MB, mostly search vectors, which compress poorly. Fourteen nightly dumps then take up about 12 GB on the target. Dumps are compressed with zstd; dumps written by earlier versions (gzip) can be restored as before.

By default, the rows of the message vectors are left out of the dumps, since they can be computed again from the mail. The table itself is kept in the dump, and the number of rows left out is recorded in the manifest, so every table is still compared in the restore check. After a restore, the missing message vectors are computed again within the hour from the stored passage vectors, without calls to the embedding model; an embedding endpoint must be configured. To keep them in the dumps, set `MAILR_DB_DUMP_SKIP_REGENERABLE=false`.

### Monitoring

The `db_dump` check of [Monitoring](monitoring.md) fails when the last dump failed or the newest good dump is more than 26 hours old. The backup heartbeat (`MAILR_BACKUP_HEARTBEAT_URL`) is sent only while the check passes, and it is also sent after a completed dump.

### A dump by hand

```sh
docker compose run --rm cli mailr db-dump              # into the dump folder, kept until removed
docker compose run --rm cli mailr db-dump --list       # the dumps and the last nightly result
```

### Before migrations

A dump (`pre-migrate`) is written when a new version starts and the database schema is behind, before any migration is run. It is written to the same folder as the nightly dumps: the backup target, `MAILR_DB_DUMP_DIR`, or `/data/backups/postgres` in the data volume. When that dump fails, nothing is migrated and the app does not start; the reason is in its log (`docker compose logs app`). After the target is fixed, the dump is written at the next start. With `MAILR_DB_DUMP_BEFORE_MIGRATE=false`, startup continues without it.

A dump is refused when it would leave less than `MAILR_DISK_FAIL_PERCENT` (5 %) of the disk free. In the data volume, startup then continues without the dump and a warning is logged, because Postgres and the mail store would also be stopped by a full disk. On the backup target or in `MAILR_DB_DUMP_DIR`, startup is stopped as for any other failed dump.

The app is down until that dump is written (about two minutes for a database of 750 MB). To avoid the wait, take the dump while the running version is still in service, immediately before deploying a version with migrations:

```sh
docker compose run --rm cli mailr db-dump --reason pre-deploy
```

A dump at the current schema revision that is at most `MAILR_DB_DUMP_FRESH_MINUTES` old (default 120) is used in place of the dump at start, so the migrations of the new version are run at once. Without such a dump, a new dump is written at start as before.

With the dump, the first start of a new version on a database of 2 GB takes about a minute longer. Five minutes are allowed for the start in the app's healthcheck.

## The daily export

A Maildir copy of every user's mail is written once a day. Only new messages are added in each run. The export is a plain copy in a standard format readable by any mail tool, independent of Mailr and of the mail server. Each file starts with an `X-Mailr-Labels:` header listing its labels and an `X-Keywords:` header readable by Thunderbird and Dovecot, followed by the original message.

The export contains the mail itself. A file is written once, when the message is first exported, so its folder, the `X-Mailr-Labels:` and `X-Keywords:` headers and the read and starred flags in its name are those of the message at that time: mail read, archived or labelled later is still shown as new in the Inbox there. The current labels and flags are kept in the database dumps ([Database dumps](#database-dumps)). With a restore from the export alone, every message is brought back, as unread mail in the folders where each one was first received.

The exports are run every 24 hours, counted from when the worker started. A new user's first export, and the first export after their first account, note, table or calendar, is queued within about 5 minutes, so the first export on a new server is not delayed by a day; a first export that fails is tried again at most once an hour. To write the exports at once:

```sh
docker compose exec app mailr export                                  # everyone
docker compose exec app mailr export --user alex@example.com --mail   # one user, mail only
```

### Mail export location

| Backup target | Message files | State files |
|---|---|---|
| not set | `/data/exports/user-<id>/` in the data volume | the same folder |
| set (`MAILR_BACKUP_TARGET`) | `user-<id>/` on the target only | `/data/exports/user-<id>/` in the data volume |

With a backup target, no message file is kept in the data volume: a second full copy on the server's own disk would only be a duplicate of the mail store. The state files are small and are kept in the data volume, so that they are not lost when the target is offline:

- `.exported`: the list of exported messages and their files. A message counts as exported only when its line is in this list. A copy of the list is kept on the target too.
- `.cursor`: the position of the last run, so only newer messages are read in each run.
- `.last_run`: the time of the last run that caught up (also written to the target).
- `.purged`: files removed with **Delete forever** while the target was offline, still to be removed there.
- `.forgotten`, `.lock`, `.verified` and `.on_target`: short records used by the export runs and the restore check.

The time of each run that catches up is recorded in `.last_run` in the export folder (and on the backup target). It is read in the `export` and `backup_target` checks of [Monitoring](monitoring.md).

For accounts in the mode "Mailr keeps the mail", once deletion at the provider is turned on, mail is deleted at the provider only after a message is in this export and older than the delay, unless `MAILR_STORE_BACKUP_CHECK=false`. See [Account modes](store-and-mirror.md).

A message deleted with **Delete forever** (also through **Empty Trash** and **Empty Spam**) is removed from the export: its file is removed, here and on the backup target, and its line is removed from the `.exported` list. When the backup target is not mounted at that moment, its copy is removed at the next export run after the share is back. When a user is removed, their export folders are removed too.

When a message is removed in the mail store by other means, such as another mail app or the store's own Trash expiry, its export file is kept. The same applies when mail is lost from the store or the store is restored from an older snapshot, and the export is then the only copy left (see [The mail store on the same server](#the-mail-store-on-the-same-server)). In the daily cleanup, the text of such messages is removed from the database; the cleanup is held back when most of a user's mail appears deleted (see [Data at rest](security.md#data-at-rest)). The database dumps are not edited; the nightly ones age out after `MAILR_DB_DUMP_KEEP` dumps, and the others as listed above. To run the cleanup at once, or to remove the export files of all deleted mail when you know the mail store is complete:

```sh
docker compose exec app mailr purge-deleted --dry-run             # count what would go
docker compose exec app mailr purge-deleted                       # remove the text of deleted mail
docker compose exec app mailr purge-deleted --exports --dry-run   # also count the export files
docker compose exec app mailr purge-deleted --exports             # also remove the export files
```

When the database is restored from an older dump, the export position (`.cursor`) is ahead of the restored rows. At the next export run, the mismatch is detected: every message is checked against the export again, only what is missing is written, and a warning is logged.

### Turn the mail export off

The mail export is on by default. To turn it off, set in `.env`:

```ini
MAILR_MAIL_EXPORT=false
```

Then run `docker compose up -d`.

Turn it off only when the whole server, or its Docker volumes, is backed up another way (a VM backup or volume snapshots, as in [Snapshot the Stalwart volume](#snapshot-the-stalwart-volume)). The mail is then kept at the provider and in the mail server's volume, and the export would be a third full copy on the same disk.

Where deletion at the provider is on, mail is deleted at the provider, and by default only mail that is in this export. To use that with the export off, set `MAILR_STORE_BACKUP_CHECK=false` as well:

```ini
MAILR_MAIL_EXPORT=false
MAILR_STORE_BACKUP_CHECK=false
```

Mail older than the delay is then deleted at the provider once it is in Mailr's mail store, with no backup check, so your own backups of the mail store's volume are the only copy outside it. See [Deletion without a backup check](store-and-mirror.md#deletion-without-a-backup-check).

While it is off:

- No mail export is run, daily or for a new user. With `mailr export`, the mail is skipped; `mailr export --mail` ends with an error.
- The calendar and contacts export, the notes and tables export and the nightly database dumps are run as before, and are copied to the backup target when one is set.
- "Mailr keeps the mail" (`store`) is unavailable, unless `MAILR_STORE_BACKUP_CHECK=false`. A new account cannot be added in that mode, and an account cannot be switched to it. In the web app, the mode is shown as unavailable with the reason. An account added through the API without a mode is added as `mirror` (Keep in sync).
- For an account in the mode "Mailr keeps the mail", nothing is deleted at the provider, and deletion at the provider cannot be turned on, unless `MAILR_STORE_BACKUP_CHECK=false`. The text "Deletion at the provider paused: the mail export is off" is shown on the account under **Settings → Mail → Accounts** and in **Settings → Admin → Diagnostics**. Deletion is resumed when the export is on again.
- The result of the `export` check of [Monitoring](monitoring.md) is `off`, and the check passes.

The mail exported before is kept where it is: in `/data/exports/user-<id>/`, or on the backup target. While the export is off, it is not updated and does not count for deletion at the provider. Remove the folders by hand when they are no longer needed. When the export is turned on again, every message received in the meantime is added in the next run.

## Notes, lists and tables

Notes, lists and tables are stored only in Postgres, so once a day each user's notes and tables are also exported as plain files, next to the mail export. Each user's export contains their own notes and tables. Group notes, lists and tables are exported once per group, in `group-<name>/`, so they are kept in the export when the person who made them leaves. A note shared with several people is in its owner's export only. Items in Trash are left out, and so is what one person sees of an item (pinned, archived, labels, read).

| File | Contents |
|---|---|
| `notes/<title>.md.gz` | one Markdown file per note or list. A list is written as `- [ ]` and `- [x]` lines, with `## Section` headings. These lines are read back to the same items. |
| `notes.json.gz` | every note in full: items, sections and links |
| `tables/<name>.csv.gz` | one CSV file per table, with every row and column |
| `tables.xlsx` | every table in one workbook, one sheet each, with typed cells (numbers, dates, currency) |
| `tables.json.gz` | every table in full: columns, views and every row with its raw values |
| `manifest.json` | the counts, the list of files and a hash of each |

```text
/data/exports/notes/
  user-<id>/
    2026-10-07T031500Z/
      manifest.json
      notes/Groceries.md.gz
      notes.json.gz
      tables/Trip costs.csv.gz
      tables.xlsx
      tables.json.gz
    LATEST
    .last_run
  group-<name>/               the group's notes, lists and tables, the same way
```

Snapshots, gzipped files, `LATEST`, `.last_run`, the copy to `notes/` on the [backup target](#the-backup-target) and the retention of snapshots are the same as for [calendars](#calendars-and-contacts) (the days for both are set with `MAILR_CALENDAR_EXPORT_KEEP_DAYS`). Local-only notes and tables are exported too. The export is kept on the server and on the backup target.

The `notes_export` check of [Monitoring](monitoring.md) fails when a user who owns notes or tables has no completed export in the last 26 hours, or, with a mounted target, no copy there. The backup heartbeat is also held until it passes.

## Calendars and contacts

Once a day each user's calendars, task lists and address books are exported as plain files, next to the mail export. The export contains:

- the user's Mailr calendar, with every calendar and task list in it;
- the calendar accounts the user connected (Nextcloud, Fastmail, iCloud, any CalDAV server);
- the address books of all those accounts;
- every [group calendar](calendars.md#group-calendars), once for the whole server. A group calendar is not repeated in each member's export.

Accounts that users marked as local-only are exported too, as their mail is. The export is kept on the server and on the backup target.

The files are standard formats readable by any calendar or contacts app:

- one `.ics` file per calendar or task list, with every event, task and journal entry and the time zones they use;
- one `.vcf` file per address book;
- a `manifest.json` with each calendar's name, colour, kind (Mailr calendar, connected account or group calendar), the group and what its members may do, the name of each item on the server, and the user's calendar links (subscriptions). It is used in `mailr calendars restore` to make the calendars again.

The `.ics` and `.vcf` files are gzipped (`.ics.gz`, `.vcf.gz`); they can be opened with `zcat` or any archive tool. A file without changes since the previous snapshot is a hard link to it, on the server and on the target, so a month of snapshots takes little more space than one. When nothing in a user's calendars changed since the last snapshot, nothing is read in the run, and only the run itself is recorded.

The export is written from Mailr's copy of the calendars in Postgres, so it does not depend on the mail server being up.

### Export location

```text
/data/exports/calendars/
  user-<id>/
    2026-10-07T031500Z/       one snapshot
      manifest.json
      calendars/01-Calendar.ics.gz
      calendars/02-Tasks.ics.gz
      contacts/01-Contacts.vcf.gz
    LATEST                    the name of the newest snapshot
    .last_run                 when the last run finished
  groups/                     the group calendars, the same way
```

Each snapshot is complete or absent: it is written to a temporary folder first and renamed when every file is on disk. When a run's content equals the newest snapshot, no new one is written, and only the run is recorded in `.last_run`.

With a [backup target](#the-backup-target), the newest snapshot, `LATEST` and `.last_run` are copied to `calendars/` on the target. Nothing is copied to a target without its marker file; the snapshots are copied once it is mounted again.

### Snapshot retention

The newest snapshot of each day is kept for 30 days, on the server and on the target. Set `MAILR_CALENDAR_EXPORT_KEEP_DAYS` for another number of days. The newest snapshot is always kept, however old.

### Monitoring

The `calendar_export` check of [Monitoring](monitoring.md) fails when a user's calendar export, or the group calendars' export, is more than 26 hours old. With a mounted target, the copy there counts too. The backup heartbeat (`MAILR_BACKUP_HEARTBEAT_URL`) is a single heartbeat, sent only while the mail, calendar and notes exports and the database dump checks all pass.

To write the export at once, for example before maintenance:

```sh
docker compose exec app mailr calendars export                  # every user and the group calendars
docker compose exec app mailr calendars export --user alex@northwind.example
```

## Snapshot the Stalwart volume

The `stalwart-data` volume contains the mail and the Mailr calendars and contacts. Back it up every night, in one of two ways.

**A filesystem or VM snapshot.** On ZFS, btrfs or LVM, or with a hypervisor backup of the whole VM (Proxmox Backup Server, for example), snapshot the volume while Stalwart is running. Such a snapshot is safe to restore: Stalwart's database is built to survive a power cut, and restoring a snapshot is the same as recovering from one. If your host is already backed up this way, check that the volume's folder is included and keep the job as it is.

**A short stop and a copy.** Stalwart is stopped for a few seconds. Mail sent in that time is retried by the sending servers, so none is lost. For example, as a nightly job on the host:

```sh
#!/bin/sh
# /usr/local/bin/mailr-stalwart-snapshot, run by cron at 02:30:
#   30 2 * * * /usr/local/bin/mailr-stalwart-snapshot
set -e
umask 077                   # the copies hold everyone's mail: readable by root only
out=/mnt/mailr-backup/stalwart
mkdir -p "$out" && chmod 700 "$out"
cd /home/you/mailr/deploy   # the deploy folder of your clone
docker compose stop stalwart
docker run --rm -v mailr_stalwart-data:/data:ro -v "$out":/out alpine \
  sh -c 'umask 077 && tar czf /out/stalwart-$(date +%F).tar.gz -C /data .'
docker compose start stalwart
find "$out" -name 'stalwart-*.tar.gz' -mtime +14 -delete
```

The volume's name is `mailr_stalwart-data` with the bundled compose file; it is listed by `docker volume ls`. Run the snapshot at another time than the daily export.

## The backup target

Keep a second copy of the export off the host before you turn on deletion at the provider. Mount a share on the host, such as a NAS share over NFS, then set in `.env`:

```ini
MAILR_BACKUP_DIR=/mnt/mailr-backup   # the host path, mounted at /backup in the app and worker
MAILR_BACKUP_TARGET=/backup
```

Then create the marker file `.mailr-backup-target` at the top of the share itself, while it is mounted (on the host: `touch /mnt/mailr-backup/.mailr-backup-target`). This file and the target folder are never created automatically. Without the marker the target counts as not mounted: nothing is copied there, no message counts as backed up, upstream deletion is held, and the `backup_target` health check fails. With the marker, an unmounted share (an empty mount point on the local disk) is never taken for a backup.

Run `docker compose up -d`. With a target set:

- every new export file is written to the target only, and fsynced there before it is listed in `.exported`;
- a message counts as backed up only when it is listed in `.exported` and its file exists on the mounted target;
- the sample for the restore check, which is run when deletion at the provider is turned on, is read from the target.

### Offline target

While the share is not mounted (no marker file) or cannot be written, no message file is written anywhere: no local copy is made in its place. The export is paused, no new message counts as backed up, and nothing more is deleted at the provider. The `backup_target` check of [Monitoring](monitoring.md) fails, and the problem is named in the result; a warning is logged at most once an hour. The mail is still in the mail store and at the provider. When the share is back, the export is continued from `.cursor` in the next export run, and every message received in the meantime is written to the target.

A message deleted with **Delete forever** while the target is offline is removed from `.exported` at once. Its file on the target is listed in `.purged` and removed at the next export run, or the next daily cleanup, after the share is back.

### Files from before the target was set

Files written to `/data/exports/user-<id>/` before a target was set, or by a release that kept a copy in the data volume, are moved to the target in the export runs:

1. Each file listed in `.exported` that is missing on the target, or has another size there, is copied to the target and fsynced.
2. A local file is removed only when the target's copy exists and has the same size. A file whose copy still differs is kept in the data volume, and the move is tried again an hour later.
3. A line of `.exported` whose file is neither in the data volume nor on the target is removed from the list, and the message is exported again from the mail store.
4. Files that are in no line of `.exported` are kept in the data volume.

The move can be interrupted at any point, for example when the share is disconnected, and is resumed at the next run. The number of files found on the target, copied and removed is logged at each run. To see what would be moved, or to run the move at once:

```sh
docker compose exec app mailr export-move --dry-run   # count only; change nothing
docker compose exec app mailr export-move             # move now
docker compose exec app mailr export-move alex@example.com
```

When `MAILR_BACKUP_TARGET` is later removed from `.env`, the files are kept on the share. At the next export run the old list is set aside (`.exported.on-target`), and every message is written to `/data/exports/user-<id>/` again. Until that run has caught up, no message counts as backed up.

!!! tip
    Give the share its own snapshots, so older copies cannot be removed by a mistake on the Mailr host.

## The restore check

When a user turns on deletion at the provider for an account, a random sample of exported files is read back, and each one is compared byte for byte with the mail store. If any file is missing or differs, deletion is kept off.

## The restore drill

A dump is tested by loading it:

```sh
docker compose run --rm cli mailr db-restore --check
```

The newest dump written on this server is checked against its checksum, loaded into a scratch database (`mailr_restore_check`) next to the live one, and the row count of every table is compared with the manifest.

The checksum of every dump is also kept in the database when the dump is written, because anyone who can write to the backup target could put a dump there with a manifest that matches it. Only dumps with a checksum on that record are loaded in the drill. A newer file without a record is listed as `NOT CHECKED` and is not loaded. A dump that differs from its recorded checksum is refused, in the drill and in a restore by hand. In the drill, the dump is loaded as a role without superuser rights (`mailr_restore`, created on first use), so no programs can be run on the database server from the dump's contents. The scratch database is dropped again. The command prints "every table has the row count of the dump", or lists each table that differs and exits with 1. For a database of 2 GB, the drill takes a few minutes, and as much free space is required in the Postgres volume while the drill is running. Run the drill once a month, and after any change to the backup setup.

## Restore

The mail export is in `/data/exports/user-<id>/` without a backup target, and in `user-<id>/` on the target with one (see [Where the mail export is](#mail-export-location)). On the target, each user's folder contains the Maildir folders and a copy of `.exported`, so it can be read without the server: it can be opened in any mail program with Maildir support, and each file is the original message after two header lines.

To bring mail from the export back into Mailr, use `mailr store import-export` (step 7 of [The mail store on the same server](#the-mail-store-on-the-same-server)). With a target set, the files are read from the target, which must be mounted and contain its marker file. When the data volume is lost but the target is not, the export on the target can still be imported: mount it, set `MAILR_BACKUP_TARGET` as before, and run the command.

Pick the procedure for what you restore. Each one is written for the bundled compose file, run in the deploy folder of your clone.

| You restore | Section |
|---|---|
| Postgres from a dump | [The database on the same server](#the-database-on-the-same-server) |
| the `stalwart-data` volume from a snapshot | [The mail store on the same server](#the-mail-store-on-the-same-server) |
| both, for example after a failed disk | [The database and the mail store](#the-database-and-the-mail-store) |
| everything, on another machine | [The whole server on a new host](#the-whole-server-on-a-new-host) |

### The database on the same server

A dump is never loaded over the live database. It is loaded into a new database, checked, and then renamed into place while the app and the worker are stopped:

1. Load the dump into a new database and compare the counts:

    ```sh
    docker compose run --rm cli mailr db-restore /backup/postgres/mailr-20261014T090012Z-nightly.dump --into mailr_restored
    ```

    When the restore is stopped by an error, the new database is dropped again, so the same command can be run again (with `--keep`, the new database is kept, to look into the error). A dump written on this server is checked against the checksum recorded for it. A dump from another server, or one older than the record, is loaded as it is: check where it came from first. The path is where your dumps are: `/backup/postgres/…` with a backup target, `/data/backups/postgres/…` without one (see [Where the dumps are](#database-dumps)). `docker compose run --rm cli mailr db-dump --list` lists their file names, and they are in that folder.

2. Stop the app and the worker: `docker compose stop app worker`.
3. Swap the databases:

    ```sh
    docker compose exec postgres psql -U mailr -d postgres \
      -c 'ALTER DATABASE mailr RENAME TO mailr_old' \
      -c 'ALTER DATABASE mailr_restored RENAME TO mailr'
    ```

4. Set every mailbox to be compared with the mail store when the worker starts: `docker compose run --rm cli mailr store resync`.
5. Start the app and the worker again: `docker compose up -d`. Migrations newer than the dump are applied at start.
6. When everything is working, remove the old database: `docker compose exec postgres dropdb -U mailr mailr_old`.

What happens at the start:

- Mail received after the dump is still in the mail store and in the daily export. It is added to the index again, with the mail account through which it was received. Mail of a local-only account is kept local-only.
- In the mail export, the restored database is detected as older than the export, and every message is checked against the export again. Messages already exported are not written twice.
- Messages that are queued or scheduled in the dump but were sent after the dump are not sent again: each message's Message-ID is noted in `/data/outbox/sent` when it is sent, and such a message is marked sent. A scheduled message that was made after the dump is lost with the rest of the database changes.

Notes, settings and other database-only changes made after the dump are lost.

### The mail store on the same server

Use this when the `stalwart-data` volume is restored from a snapshot, as in [Snapshot the Stalwart volume](#snapshot-the-stalwart-volume), while Postgres is kept as it is. Mail received after the snapshot is not in the restored volume. It is still in the daily export, and at the provider unless it was deleted there.

1. Stop the app and the worker, so that nothing is written to the mail store and the index is not compared with it too early: `docker compose stop app worker`.
2. With calendars or contacts in the Mailr calendars, write a fresh calendar export from Mailr's copy: `docker compose run --rm cli mailr calendars export`.
3. Restore the volume. With a snapshot from the script above:

    ```sh
    docker compose stop stalwart
    docker run --rm -v mailr_stalwart-data:/data -v /mnt/mailr-backup/stalwart:/in:ro alpine \
      sh -c 'find /data -mindepth 1 -delete && tar xzf /in/stalwart-2026-10-14.tar.gz -C /data'
    docker compose start stalwart
    ```

    With a filesystem or VM snapshot, roll the volume back with your snapshot tool while `stalwart` is stopped.

4. Forget the store sync state, and scan every mail account again from the start:

    ```sh
    docker compose run --rm cli mailr store resync --accounts
    ```

5. With calendars, put back what changed since the snapshot, as in steps 4 and 5 of [After restoring the Stalwart volume](#after-restoring-the-stalwart-volume) (with `docker compose run --rm cli` in place of `docker compose exec app`).
6. Start the app and the worker: `docker compose up -d`.

    At the worker's first store sync, each user's mailbox is compared with the index:

    - Messages missing from the snapshot are marked deleted. Their export files are kept, here and on the backup target.
    - When the restored server has given a message's store id to other mail, that message is marked deleted too, and the other mail is added to the index.
    - Mail that is in the snapshot but was deleted after it is in the store again and is shown in the mailbox again. Delete it again.

    With `--accounts`, the mail accounts are scanned again: mail that is missing from the snapshot but still at the provider is brought back. Messages already in Mailr are skipped.

7. Wait for the first store sync (a few minutes; `docker compose logs worker | grep 'store reconcile'` shows one line per user), then import the rest from the daily export:

    ```sh
    docker compose run --rm cli mailr store import-export
    ```

    Each user gets a file import account named "Mail export" with their whole export. Messages already in Mailr are skipped, so only the missing ones are imported. For a user whose mailbox has not been compared yet, nothing is imported and the command prints a message about it; run it again later. Messages that were deleted in another mail app before the restore are brought back this way too, because their export files are kept. Mail received after the last export run and no longer at the provider cannot be restored.

### The database and the mail store

Restore both from the same night when you can. Then:

1. Stop the app and the worker: `docker compose stop app worker`.
2. With calendars, write a fresh calendar export from the current database before you swap it: `docker compose run --rm cli mailr calendars export`.
3. Load the dump and swap the databases, as in steps 1 and 3 of [The database on the same server](#the-database-on-the-same-server).
4. Restore the volume, as in step 3 of [The mail store on the same server](#the-mail-store-on-the-same-server).
5. Continue with steps 4 to 7 of [The mail store on the same server](#the-mail-store-on-the-same-server).

The notes in [The database on the same server](#the-database-on-the-same-server) about the export and the outbox apply here too. With the data volume kept, a message sent after the dump is not sent again.

### The whole server on a new host

1. Install Mailr as in [Install with Docker Compose](../getting-started/install.md), with the same `.env`. Do not start it yet.
2. Restore the `stalwart-data` and `mailr-data` volumes from your copies.
3. Start Postgres alone and load the dump into the empty database:

    ```sh
    docker compose up -d postgres
    docker compose exec -T postgres pg_restore -U mailr -d mailr --no-owner --exit-on-error < mailr-20261014T090012Z-nightly.dump
    ```

4. Start the mail store and forget the store sync state: `docker compose up -d stalwart`, then `docker compose run --rm cli mailr store resync --accounts`.
5. Start everything with `docker compose up -d`.
6. When the Stalwart snapshot is older than the dump, or older than the last export run, import the rest as in step 7 of [The mail store on the same server](#the-mail-store-on-the-same-server).

To recover one user's mail without the rest, run `docker compose run --rm cli mailr store import-export --user alex@northwind.example`. Messages already present are skipped.

## Restore calendars and contacts

An export is put back into the Mailr calendars with `mailr calendars restore`:

```sh
docker compose exec app mailr calendars restore --from /data/exports/calendars --dry-run
docker compose exec app mailr calendars restore --from /data/exports/calendars
```

For `--from`, give the whole export folder, one user's folder (`/data/exports/calendars/user-7`), the group calendars' folder, one snapshot, or the backup target (`/backup`). For a folder above the snapshots, the newest snapshot of each user is used. With `--user alex@northwind.example` you restore one user, with `--groups` only the group calendars.

Restore behaviour:

- Calendars, task lists and address books that no longer exist are made again, with their names and colours. Group calendars are made again with the same access and the editors who are still members.
- The UID of each item is kept. An item already on the server with the same content is skipped. An item already there with other content is a conflict: it is listed and left as it is. Add `--overwrite` to put the export's version back instead.
- New items are created only where nothing exists yet, so nothing is created twice when you run the command twice.
- Calendar links (subscriptions) the user no longer has are subscribed again; their events are fetched from the link.
- Afterwards every affected user's calendar is resynced in full.
- Calendars of accounts that users connected themselves are not restored: their data is stored on that server. Their `.ics.gz` and `.vcf.gz` files are in the export to import there by hand.
- The export is matched to a user by email address. An export whose address is not on this server is reported and skipped.

With `--dry-run`, the server is read and the counts are printed. Nothing is changed.

The user must have a Mailr calendar on the server ([Built-in calendars](calendars.md) turned on for them).

### After restoring the Stalwart volume

A restored volume contains the calendars as they were at the snapshot. Mailr's copy in Postgres is newer. Separate steps are required for the mail in the volume: [The mail store on the same server](#the-mail-store-on-the-same-server) has both in one order. For the calendars alone, follow these steps, in this order:

1. Stop the worker, so that Mailr's copy is not synced to the old state: `docker compose stop worker`.
2. Write a fresh export from Mailr's copy: `docker compose exec app mailr calendars export`.
3. Restore the volume (stop `stalwart`, put the copy back, start `stalwart`).
4. Put back what changed since the snapshot. Check the counts first:

    ```sh
    docker compose exec app mailr calendars restore --from /data/exports/calendars --overwrite --dry-run
    docker compose exec app mailr calendars restore --from /data/exports/calendars --overwrite
    ```

5. Resync every Mailr calendar in full: `docker compose exec app mailr calendars resync --all`.
6. Start the worker: `docker compose start worker`.

Step 5 is required even when you skip the others. After a restore, the sync tokens stored in Mailr are still accepted by the server, although they are from its future, and no changes are reported. With `resync`, the stored tokens are cleared, so every item is compared at the next sync. With `--user`, one user is resynced, with `--include-external` also the accounts users connected themselves, and with `--dry-run` items are only counted.

Items deleted after the snapshot are restored in step 4, because a deleted item cannot be told apart from a lost one in a restore.

!!! warning "Test a restore"
    Restore to a spare host once before you rely on deletion at the provider.
