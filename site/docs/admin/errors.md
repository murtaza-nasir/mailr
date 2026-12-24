# Error reports

Unhandled errors of the app, the worker and the web app can be reported to an error tracker that is compatible with the Sentry protocol. The stack includes one, [GlitchTip](https://glitchtip.com), in the optional `errors` profile. GlitchTip is run on the same host, so reports are kept on that host. Without a DSN, nothing is reported and the reporting code in the web app is never loaded.

## Reported errors

| From | Reported |
|---|---|
| The app (`mailr serve`) | Unhandled errors in requests, and every log line at `ERROR` or above. |
| The worker | Background jobs that failed for good (after their last attempt), errors in the periodic tasks, and log lines at `ERROR` or above, such as a failed database dump. |
| The web app | Errors that were not handled in any part of the page (uncaught exceptions and rejected promises). |

Each report includes the release (`mailr@<version>`, set when the image is built), the environment (`MAILR_SENTRY_ENVIRONMENT`, `production` by default) and the process (`app`, `worker` or `web`).

Every report is cleaned before it is sent, in the process where the error occurred, and reports from browsers are cleaned again in the app before they are passed on:

- request bodies, cookies and headers (the sign-in cookie, `Authorization` and the CSRF token among them) are removed;
- only the path of each URL is kept: query strings and fragments, such as a search, are removed; addresses and tokens in the path and in the transaction name are replaced as in other texts;
- the values of variables in the stack trace are never collected;
- breadcrumbs (the steps before an error: clicks, log lines, requests) are never collected;
- email addresses in error messages are replaced by `<address>`;
- the values of a failed database query or a response check (a subject, a note) are left out, here and in the logs;
- of the user, only the numeric id is kept;
- for an error raised after local-only content was read for a request or job, only the type of the error is kept, without its text, and only the template of a log line is kept;
- when the tracker's host is not on the local network (every address of the DSN host is private or loopback), only the error type is kept in every report, and `mailr check-config` prints a warning.

No performance data is sent.

## Set up GlitchTip

1. Add to `.env`, with two new random values (for example from `openssl rand -hex 32`):

    ```ini
    COMPOSE_PROFILES=errors                  # with the other profiles, comma-separated
    GLITCHTIP_SECRET_KEY=<random value>
    GLITCHTIP_POSTGRES_PASSWORD=<random value, letters and digits>
    GLITCHTIP_DOMAIN=https://errors.example.com
    ```

    For alert mail, also set `GLITCHTIP_EMAIL_URL` (such as `smtp://user:password@smtp.example.com:587`) and `GLITCHTIP_FROM_EMAIL`. Without them, each alert mail is written to GlitchTip's log instead of being sent.

2. Start GlitchTip: `docker compose up -d`. Two containers are started: `glitchtip` (the web interface and its background worker in one process) and `glitchtip-postgres` (its own database). The GlitchTip port is published on `127.0.0.1:8027` (`GLITCHTIP_BIND`, `GLITCHTIP_PORT`).
3. Point a host name of the reverse proxy, such as `errors.example.com`, at that port. The address must match `GLITCHTIP_DOMAIN`.
4. Create the first account; sign-up from the web page is off:

    ```sh
    docker compose exec glitchtip python manage.py createsuperuser
    ```

5. Sign in at `GLITCHTIP_DOMAIN`, create an organisation, and in it two projects: one for the server (platform Python) and one for the web app (platform JavaScript). The DSN of each project is shown under **Settings → Client Keys (DSN)**, such as `https://3f2a…@errors.example.com/1`.
6. Put both DSNs in `.env`, with `http://` and the host `glitchtip:8000` in place of the public address. GlitchTip is reached directly from the app and the worker on the stack's own network, and reports from the web app are sent through the app:

    ```ini
    MAILR_SENTRY_DSN=http://3f2a…@glitchtip:8000/1
    MAILR_SENTRY_BROWSER_DSN=http://9c41…@glitchtip:8000/2
    ```

7. Apply the change: `docker compose up -d`. The line `error reporting on (mailr@<version>)` is logged by the app and the worker at start.
8. Send a test report:

    ```sh
    docker compose run --rm cli python -c "from mailr.core import errors; errors.init('cli'); \
      import sentry_sdk; sentry_sdk.capture_message('mailr test report'); sentry_sdk.flush()"
    ```

    The test report is shown in the server project within a few seconds.

Alerts are set per project in GlitchTip, under **Settings → Alerts**: for example, one mail for each new kind of error.

## Network layout

- GlitchTip, the app and the worker are on one shared network, `errors`. Mailr's database and the mail store cannot be reached from GlitchTip. The GlitchTip database is on an internal network with nothing else.
- The GlitchTip queue and cache are kept in its own Postgres; no Redis or Valkey container is needed. Uptime checks and log collection in GlitchTip are off.
- Events are kept for 90 days (`GLITCHTIP_RETENTION_DAYS`).
- Memory: about 300 MB for both containers; GlitchTip is limited to 1 GB (`GLITCHTIP_MEMORY`) and its database to 512 MB (`GLITCHTIP_POSTGRES_MEMORY`). Both are run with every capability dropped that is not required by their images, and with a read-only root filesystem ([Hardening](deployment.md#hardening)).
- Source files and source maps are never fetched by GlitchTip from the addresses in a report; only source maps uploaded to GlitchTip are used. Therefore, no request from GlitchTip to a page on the `errors` network can be caused by a report sent through Mailr.
- GlitchTip's database is not in Mailr's nightly dump. The GlitchTip volumes are `glitchtip-postgres-data` and `glitchtip-uploads`; they are included in a snapshot of the host.

## Another Sentry-compatible server

Any server that is compatible with Sentry's envelope format can be used, such as a GlitchTip or Sentry elsewhere: set the two DSNs to its projects. That server must be reachable from the app; it is never contacted from browsers.

## The web app's reports

At start, the DSN of the web app is requested from `GET /api/v1/errors/config`. With none, the reporting code is never loaded. With one, reports are sent to `POST /api/v1/errors/envelope` on Mailr's own address, since no other address is allowed by the page's content security policy. A report is accepted only from a signed-in browser, or with the key that is given to a page on the sign-in screen by `GET /api/v1/errors/config`. A separate key is issued for each page load, valid only from the same network address (an IPv6 address counts by its /64) for 6 hours, and up to 20 reports in 10 minutes may be sent with each key. Only reports for the configured DSN are accepted, at most 64 KB each, with at most 5 events, 10 exceptions of 100 frames and 20 tags, and not nested more than 24 levels deep. Up to 30 reports in 10 minutes and 60 in an hour are accepted from each network address, and 60 in 10 minutes from each user. Signed-in browsers have a shared limit of 600 reports an hour for the whole server, and signed-out pages a separate limit of 200, so the limit of the people signed in cannot be used up by reports from outside. More are refused with 429. A report of another shape is refused with 400. Only error events and the fields required in a report are kept. They are cleaned, given the user id of the session (none for a signed-out page) and the server's release, and passed to the tracker.

Reports are passed only to the host of `MAILR_SENTRY_BROWSER_DSN` (or `MAILR_SENTRY_DSN`); the destination cannot be chosen through anything in a report or a request.

- The DSN must have the usual form, `http(s)://<key>@<host>[:<port>][/<path>]/<project>`. With a DSN of another form, for example with a second `@`, a backslash or a query string, the web app's reports are turned off, and the response of `GET /api/v1/errors/config` does not include a DSN.
- The host name is resolved once for each connection, and the connection is made to the checked address. No proxy from the environment is used for the connection, and a redirect from the tracker is not followed.
- A link-local address (such as the cloud metadata address `169.254.169.254`), a multicast address or `0.0.0.0` is never contacted.
- A loopback or private address is contacted only when it is named in the DSN: as the address itself (`http://<key>@10.0.0.5:8000/2`), as `localhost`, or by a local name: one without a dot, such as the compose service `glitchtip`, or one ending in `.internal`, `.lan`, `.local` or `.home.arpa`. With a public name in the DSN, such as `errors.example.com`, only public addresses are contacted, whatever DNS answers are given later. Where a private address is returned by the local DNS for a public name, put that address or a local name in `MAILR_SENTRY_BROWSER_DSN`.
- A report that cannot be passed on is dropped, and one warning line is logged.
