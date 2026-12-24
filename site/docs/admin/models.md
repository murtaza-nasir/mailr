# Models

Mailr can be run with no models at all. Keyword search, threading, filters, the spam filter and the learned classifier can be used without them.

With models, the following are also available:

- meaning-based search and the citations in answers from the assistant, Ambrose;
- conversation summaries, briefs and translation;
- reply suggestions and drafting help;
- model-based importance, categories and triage signals;
- Ambrose and the background work of routines;
- dictation through the server (speech to text).

No model is ever run inside Mailr's own containers. Every model is an endpoint on an external server: vLLM, Ollama, llama.cpp, LM Studio, or a hosted provider. Any server with the OpenAI-compatible API (`/chat/completions`, `/embeddings`, `/audio/transcriptions`, `/models`) can be used.

## Add an endpoint

Open **Settings → Admin → Models → Model endpoints** and click **Add endpoint**.

![Model endpoints in the Admin settings](../assets/shots/admin-models.png)

| Field | Value |
|---|---|
| **Name** | A label, such as "Local vLLM". |
| **API** | **OpenAI-compatible** for most servers. The other choice is a [decision model](#decision-models), which is used only for sorting and yes/no decisions. |
| **Base URL** | The server's API root, such as `http://llm.local:8000/v1`. |
| **API key** | Optional. It is stored encrypted. |
| **Locality** | **Local**: on hardware you control, and allowed for local-only accounts, notes and tables. Every address of its host must be private or loopback. **Hosted**: a third-party service; local-only mail, notes and tables are never sent to it. |
| **Models** | The model names offered by the server. With **Discover**, the server is asked for its list. |

Turn **Enabled** off to stop using an endpoint without deleting it.

### Local endpoint check

The addresses of a local endpoint are checked when it is saved and again each time a connection to it is
made. Each connection is made only to an address that passed the check. When the host resolves to a public
address at that moment, the connection is refused and the call fails; it is never sent on to the public
address. The endpoint list shows each endpoint as **local (checked)**, as **local (check failed: …)** with
the reason, or as **hosted**.

In `MAILR_OUTBOUND_ALLOW`, only IP addresses and networks (CIDRs, such as `10.20.0.0/16`) count as local.
A host name listed there is still allowed as a connection target, but it counts as local only when every
address it resolves to is private or loopback.

## Test an endpoint

Click **test** in an endpoint's row. One tiny request is sent: a five-word chat, a one-word
embedding for an endpoint used only for the search index, one yes/no decision for a decision
model, or, for an endpoint used only for speech to text, a request for its model list (no audio is
sent). The row then shows the time the answer took, or what went wrong in plain words, such as
"The API key was refused." or "The address is wrong: the server has no such path (404)."

Without a test, the row shows the endpoint's last success and last error from real use.
**Models per task** shows the same for each kind of work, so a model that stopped working is
visible before anyone reports missing features.
<!-- covers: settings.model_test -->

## Image input { #models-that-can-view-images }

For some models, images as well as text are valid input. Such a model is given the photos and scans that
Ambrose opens in mail, and the images people attach in a chat. Other models are given only an image's size.

The **Can view images** column of the endpoint list shows each model's setting:

- **Automatic: yes** or **Automatic: no**: this was reported by the model server when the endpoint was added
  or saved, when **Detect** was clicked, or in the automatic check.
- **Automatic: not known (no)**: no answer was given by the server. The model is treated as text-only.
- **Yes** or **No**: a choice made by hand for that model. It is kept when **Detect** is run again.

The server is asked in three ways, and the first answer is used:

| Server | What is read |
|---|---|
| OpenAI-compatible, including OpenRouter and recent llama.cpp | `GET /models`: `image` in a model's `architecture.input_modalities`, or `vision` or `multimodal` in its `capabilities` |
| llama.cpp | `GET /props`: `modalities.vision` |
| Ollama | `POST /api/show`: `vision` in `capabilities` |

No mail is sent with these requests. For a hosted provider that does not answer any of them, the setting is
made by hand.

Endpoints are also checked automatically, so **Detect** is not required for existing endpoints: each time the
worker starts, and once a day, the servers of models that have never been checked are asked, with a
short time limit per endpoint. A server without an answer is asked again at the next check. A **Yes**
or **No** set by hand is never changed by a check. Each endpoint and the answer of its server are named
in the worker's log.

The same local-only rule applies to images as to text: an image from a local-only account is sent only to
a local model, and only when that local model can view images. Each person can also turn images off for their own
chats, under **Settings → Ambrose → Models → Let Ambrose see images**. See
[Images and files](../user-guide/assistant.md#images-and-files).

<!-- covers: settings.model_capabilities -->

## Models per task

Under **Models per task**, one server default and one model for local-only mail are set for each task.

| Task | Used for |
|---|---|
| **Ambrose and writing** | Chat, summaries, briefs, drafting help and the background work of routines. |
| **Sorting and decisions** | Importance, categories and the yes/no questions of routines. This model is used on every new email, so pick a fast one. |
| **Search index** | Embeddings for search and Ambrose's recall. One model for the whole server, so the index is kept consistent. |
| **Speech to text** | Dictation: a spoken clip from the web app or the Android app is turned into text. See [Speech to text](#speech-to-text). |

A chat model alone is enough to start: pick it for **Ambrose and writing** and **Sorting and decisions**, and leave **Search index** at **None** when the server has no embedding model. Matching in search and in Ambrose is then by words only; matching by meaning ("the conversation about the budget overrun") is available once an embedding model is set here and the index is built.

A model chosen for **Search index** is checked first with one short embedding request. A chat
model fails this check, and the choice is refused with "This model does not make search embeddings.
Choose an embedding model, or leave Search index at None." under the task. The previous choice
is kept. The **Search index** list shows the models that passed the check and the current choice;
models that failed it are greyed out under **Does not make embeddings**, and the others are listed
under **Not checked yet**, where the check is run when one is chosen. When an
endpoint's address is changed, its checks are cleared. **Ambrose and writing** and **Sorting and decisions** are
not checked this way.

![Models per task](../assets/shots/admin-model-defaults.png)

Users can pick a different model for **Ambrose and writing**, **Sorting and decisions** and **Speech to text** under **Settings → Ambrose → Models**, from the models allowed in their [access policy](access.md). The same page shows, for each task, which model is used for local-only items, or that none is available. The search index is the same for everyone, and only an administrator can rebuild it.

## Decision models

A decision model is optional. Without one, the features are the same: those questions are answered by
the chat model chosen for **Sorting and decisions**, with a short JSON reply.

A decision model is used for classification questions only, and its output is a probability for each
answer instead of free text. Its protocol is TypeSafe's System One: `POST <base URL>/systemone` with the
email as structured data and one or more questions, each a yes/no question or a choice between named
options. The answer is the probability of yes, or the chosen option with the probability of each.
TypeSafe offers it as a hosted service (base URL `https://api.typesafe.ai/v1`, with an API key), and
any local server with the same request format can be added as a **Local** endpoint.

To add one, choose **Decision model** under **API** when you add the endpoint, and pick it for
**Sorting and decisions** under [Models per task](#models-per-task). It is then used for:

- importance, the inbox category, deadlines and the main link of new mail;
- the yes/no and choice questions of routines ("Is this a job alert?", "Which project is
  this about?");
- the check of Ambrose's memories against a request, when the endpoint is **Local**
  (`MAILR_MEMORY_CHECK_ENDPOINT`, [Configuration](configuration.md)). A hosted decision model is
  never used for this check, because a memory may be based on local-only mail.

Chat, writing and embeddings are not possible with a decision model, so a chat model is still required
for Ambrose and writing. The rules for local-only mail apply to it as to any endpoint: local-only mail
is never sent to a hosted decision model.

## Thinking models

The reasoning of a thinking model is never shown in the chat or stored with the answer, whether it is sent by the server in its own field (`reasoning_content`) or inside `<think>` tags. When the reasoning is sent as plain text without a marker, it cannot be told apart from the answer: turn on the server's reasoning parser (llama.cpp `--reasoning-format auto`, vLLM `--reasoning-parser`) or turn thinking off for that model.

## Speech to text

Dictation is the task **Speech to text**. Any endpoint with the OpenAI transcription API
(`POST <base URL>/audio/transcriptions` with a `file` and a `model`) can be used for this task: a WhisperX or
faster-whisper server on the local network, or a hosted service such as OpenAI or Groq. Choose its model
under **Models per task** like the other tasks.

With `MAILR_ASR_URL`, a built-in local endpoint, **Speech server (server)**, is added, with `MAILR_ASR_MODEL`
as the task's default (see [Dictation server](dictation.md)). Its address, locality and API are set by the
environment and cannot be changed or deleted in the endpoint list. Its models, its task defaults and
**Enabled** can be changed.

In each dictation request, the target of the clip is named: a chat, a draft, a note, a task, or nothing.
A clip spoken into a chat in which local-only items were read, a draft of a local-only account, a local-only
note or a task in a local-only calendar is sent only to a local endpoint. Without one, "Not available
with local models only" is shown. A request from an older app without a target is treated the same
way. Other clips may be sent to a hosted speech service.

## Local-only mail

The content of a mail account marked local-only, by its user or by a [data policy](users.md#instance-policies), is sent only to endpoints marked **Local**, with no override. When a task has no local model, the features for that task are kept off for that mail; no hosted model is used as a fallback. With a hosted search-index model, local-only mail is not embedded at all and is searchable by keyword only.

The rule also applies to what was read for a request or a background job. When a local-only email, note,
table, memory, recording or calendar item is read for a request or a job, every later model call for that
request or job is treated as local-only, even when the content of the call is not. In a background job
with many items, each item is checked on its own, so the rest of a batch is not kept local because of one
local-only email.

The rule also applies to what is written from such an account. With **Help me write**, a draft saved on a local-only account or sent from one is written by a local model. In Ambrose's chat, the signature of a local-only account is given to the model only when the chat is already limited to local models. When Ambrose has read local-only mail, a meeting follow-up from Ambrose is also written by a local model.

## Hosted models for everyone

With **Settings → Admin → Models → Hosted models for everyone**, an administrator sets whether mail, notes
and tables may be sent to a hosted model. Content marked local-only is never sent to one, whatever the choice.

![Hosted models for everyone, with its two choices](../assets/shots/admin-local-policy.png)

| Choice | Effect |
|---|---|
| **Each person chooses** (the default) | Hosted models are used where they are allowed in the access policies. Each person can turn on **Local models only for me** in Settings → Ambrose → Models. The switch is off at first. |
| **Local models only for everyone** | Every model call, for every user and for the server's own jobs, is sent to a local endpoint. For a feature with no local model, "Not available with local models only" is shown. Everyone's switch is shown as on and locked, with the reason. |

A person's switch cannot be locked off. A person can always set a stricter rule for themselves.

The rule is checked in one place, where the model for every call is chosen, and again when the
request is sent. A call counts as local-only when the rule for everyone or the person's switch is set
that way, when the mail, note or table is marked local-only, or when local-only content has been read
for the request or job. The rule for everyone and the person's switch also apply to Speakr's own models. With a hosted search-index model, the content of a person with local
models only is not embedded and is searchable by keyword only.

Each Ambrose answer is labelled with the model that produced it and whether that model was local, and each person has a
**Model use** table for the last 30 days. The API routes are `GET /admin/models/local-policy` and
`PUT /admin/models/local-policy` (the rule for everyone), `GET /me/local-models` and `PUT /me/local-models`
(the person's switch) and `GET /me/model-use`.

<!-- covers: settings.local_models_household -->

## Seed endpoints from `.env`

With `MAILR_SEED_MODEL_ENDPOINTS`, endpoints are added to the registry on the first start. Its value is a JSON list:

```ini
MAILR_SEED_MODEL_ENDPOINTS=[{"name":"local-llm","base_url":"http://llm.local:8000/v1","locality":"local","models":["my-chat-model","my-embed-model"],"defaults":{"chat":"my-chat-model","classify":"my-chat-model","embed":"my-embed-model"}}]
```

| Key | Meaning |
|---|---|
| `name` | The label shown in the app. |
| `base_url` | The API root. |
| `api_key` | Optional. |
| `locality` | `local` or `hosted`. |
| `models` | The model names served. |
| `defaults` | Task to model: `chat`, `classify`, `embed`. |

After the first start, manage endpoints in the app.

## Embeddings

Each message is split into paragraph-sized passages, without signatures and quoted history, and the passages are embedded in the background. For search, these vectors are combined with full-text search in Postgres.

- 512-dimension vectors are requested. Models with adjustable dimensions (Matryoshka models such as Qwen3-Embedding or OpenAI's `text-embedding-3` models) are well suited; longer vectors are shortened.
- Identical text is embedded once. When an endpoint fails, embedding is paused for a few minutes while mail is still processed; the backlog is cleared later.
- When you change the search index model, everything is re-embedded in the background, and only vectors from the current model are used for search.

To start re-embedding at once:

```sh
docker compose exec app mailr reembed                       # every user, queued for the worker
docker compose exec app mailr reembed alex@northwind.example  # one user
docker compose exec app mailr reembed alex@northwind.example --inline  # run in this process
```

## Model calls outside the request path { #calls-stay-off-the-request-path }

Model work is done in the worker, in batches, and is cached. Page loads are never held for a model call; the exceptions are Ambrose and requested drafting help. When a model is down, mail can still be used and model jobs are held in the queue.
