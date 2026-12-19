# API reference

`svara-voice` 0.2. Everything public is importable from `svara`.

## Clients

### `Svara(api_key=None, *, base_url=None, timeout=None, max_retries=2, http_client=None, default_headers=None)`

Synchronous client. `api_key` falls back to `$SVARA_API_KEY`; `base_url` to
`$SVARA_BASE_URL`, then `https://api.kenpathlabs.com`.

The key is required for the hosted API (any `kenpathlabs.com` host): without
one the constructor raises `MissingAPIKeyError` before any request. With any
other `base_url` (a self-hosted server) the key is optional. `client.api_key`
is then `None`, no key header is sent on HTTP requests or the WebSocket
handshake, and the server decides whether to accept the call.

- `timeout` — a float (applied to every phase, connect included, as in httpx)
  or an `httpx.Timeout`; pass `httpx.Timeout(60, connect=5)` to keep a short
  connect. Default `Timeout(120.0, connect=5.0)`: a non-streaming
  `create()` of the 5,000-character maximum takes ~50 s to render.
- `max_retries` — retries for connection errors, 429 and 5xx, with jittered
  exponential backoff (0.5 s → 8 s cap) and `Retry-After` honoured. Streams
  retry only until the first byte. `insufficient_quota` is never retried.
- `http_client` — your own `httpx.Client`. The SDK then neither closes it nor
  writes headers onto it; auth goes per request. Without one, the SDK builds a
  client whose pool keeps idle connections for 120 s (httpx's default of 5 s
  cost +140 ms per voice-agent turn, measured).
- `default_headers` — sent on every request, after the SDK's own.

Resources: `.speech` (also reachable as `.audio.speech`, the OpenAI SDK's
path), `.voices`, `.languages`, `.models`, `.usage`,
`.pronunciation_dictionaries`. Methods: `warm_up()` (opens the connection
now; ~100 ms off the first call), `with_options(timeout=, max_retries=,
default_headers=)` (a copy with different defaults that shares this client's
connection pool), `close()`. Usable as a
context manager. A `Svara` may be shared across threads (httpx's pool is
thread-safe).

### `AsyncSvara(..., ssl_context=None)`

Same arguments; `http_client` is an `httpx.AsyncClient`. Close with
`await client.aclose()` or `async with`. Belongs to one event loop. `.speech`
adds `prepare()`. `ssl_context` overrides the process-wide TLS context used
for the WebSocket path (built once, shared: 9–17 ms per connect saved).

A `SpeechStream`, `AsyncSpeechStream` or `PreparedStream` has one consumer.

## `client.speech`

### `create(*, input, voice, response_format="mp3", model="svara-tts-turbo", sample_rate=None, speed=None, language=None, normalize=None, bitrate_kbps=None, temperature=None, top_p=None, top_k=None, repetition_penalty=None, presence_penalty=None, pronunciation_dictionary_id=None, extra_body=None, extra_headers=None, extra_query=None, timeout=None) -> SpeechResponse`

Synthesize `input` and return the whole clip. Async variant is awaitable.

`SpeechResponse` is `bytes` plus `headers`, `content_type`, `sample_rate`,
`request_id`, `rate_limit` (`RateLimitInfo`) and `save(path)`. It also answers
to the OpenAI SDK's names: `.content`, `.read()`, `.iter_bytes(chunk_size)`,
`.write_to_file(path)`, `.stream_to_file(path)`.

### `stream(*, …same as create…, chunk_size=None) -> SpeechStream`

Same parameters; `response_format` defaults to `"pcm"`. The request is sent on
the first iteration. Yields audio blocks as they arrive; `chunk_size=None`
means no client-side re-buffering. Pass a number only for fixed-size frames
(telephony: 160 B = 20 ms of 8 kHz µ-law). Async variant returns
`AsyncSpeechStream`; iterate with `async for` (no `await` on the call).

`SpeechStream` / `AsyncSpeechStream`: `headers`, `content_type`,
`sample_rate`, `request_id`, `rate_limit`, `time_to_first_audio` (seconds,
measured at this client), `bytes_received`, `read()` (drain to bytes),
`stream_to_file(path)`, `iter_bytes()`, `close()` / `aclose()`; context
manager. `speech.with_streaming_response.create(...)` is the OpenAI SDK's
spelling of the same call and returns the same object.

### `stream_input(text, *, voice, response_format="pcm", mode="eager", chunk_words=4, peek_words=2, max_chunk_words=20, sample_rate=None, speed=None, language=None, normalize=None, <sampling>, pronunciation_dictionary_id=None, on_event=None)`

Eager input-streaming over the WebSocket. `text` is any iterable of strings
— an LLM token stream — and audio is yielded as the model speaks. Speech
starts after `max(2 × chunk_words, chunk_words + peek_words)` words (8 with the
defaults, measured; `chunk_words` below 4 is raised to 4); `peek_words` (1–5) is the lookahead held
back; `max_chunk_words` caps a chunk once text has queued. `mode="sentence"`
(the server's own default) waits for sentence boundaries instead. `sample_rate`
takes the same values as HTTP. Yield `svara.FLUSH` from `text` to have
everything buffered spoken now. `on_event(ChunkEvent)` fires per spoken chunk
with `.text` and `.peek`. Chinese and Japanese are written without spaces, so
there the server counts one word per two characters and prefers to cut at
`。！？，、`.

- On `AsyncSvara`: `text` may be sync or async iterable; returns an async
  iterator of `bytes`.
- On `Svara`: `text` is a sync iterable; returns an iterator of `bytes`. The
  text is fed from a helper thread; the socket opens on the first `next()`.

The stream ends with the server's `done`; if the socket closes before that,
`StreamInterruptedError` (with `.frames` delivered and `.close_code`) is
raised rather than silently returning truncated audio.

### `prepare(*, …same as stream_input minus text…) -> PreparedStream` *(async only)*

Open the socket now; feed text later with
`async for audio in prepared.stream(text, on_event=None)`. Voice, format and
sampling were fixed at `prepare()` time. One utterance per prepared socket — the server closes it after `done`. Measured: first audio 427 ms after
`stream_input()` on a fresh socket, 132 ms on a prepared one.

`PreparedStream`: `idle_seconds`, `closed`, `expired` (closed, or idle past
`IDLE_BUDGET_SECONDS` = 240; measured usable at 300 s), `aclose()`; async
context manager that closes an unused socket.

### `create_with_timestamps(*, input, voice, response_format="mp3", sample_rate=None, bitrate_kbps=None, speed=None, language=None, normalize=None, pronunciation_dictionary_id=None, timeout=None) -> TimestampedAudio`

The clip plus per-character timings: `.audio` (bytes in `response_format`)
and `.alignment` (`Alignment`: `characters`, `start_times`, `end_times` in
seconds; `.text`, `.duration`, `.words()` → `(word, start, end)`). Chunk
boundaries are sample-exact and characters are spread uniformly inside each
chunk, so timings are word-accurate and character-approximate — right for
subtitles and karaoke highlighting.

### `stream_with_timestamps(*, …same…) -> Iterator[TimestampedAudio]`

One `TimestampedAudio` per synthesis chunk, offsets relative to the start of
the clip; `response_format` defaults to `"pcm"`. Async variant is an async
iterator.

### `save(path, **create_kwargs) -> str`

`create(...)` then write to `path`.

### Parameters

| Param | Meaning |
|---|---|
| `input` | Text, 1–5,000 characters. Any language or script; code-switching is automatic. No SSML. |
| `voice` | Voice id, e.g. `sv_enhdbrj5` (see `voices.list()`). |
| `response_format` | `mp3` · `opus` · `aac` · `flac` · `wav` · `pcm` · `ulaw` · `alaw`. |
| `sample_rate` | 8000 · 16000 · 22050 · 24000 (default, native) · 32000 · 44100 · 48000. Applies to every format; `opus` only at 8000/16000/24000/48000. **`ulaw`/`alaw` are also 24 kHz unless you say 8000** — the SDK warns. |
| `speed` | 0.7–1.5, pitch preserved; 1.0 is the voice's natural pace. |
| `language` | Force a language: ISO-1 (`hi`), ISO-3 (`hin`), name, alias, or BCP-47 (`hi-IN`); e.g. `ja`, `zh-CN`, `ko`. Sent as `lang`. Also enables number/date/unit normalisation for that language. |
| `normalize` | `False` to skip text normalisation (default on when `language` is set). |
| `bitrate_kbps` | 8–320, validated server-side (the SDK does not check it), for `mp3` (default 128), `opus` (64), `aac` (96). |
| `temperature`, `top_p`, `top_k`, `repetition_penalty`, `presence_penalty` | Sampling. Omit to use the server's certified defaults. |
| `pronunciation_dictionary_id` | Respelling rules created in the console. |
| `extra_body` | Extra JSON fields merged into the request: `min_p`, `max_tokens`, `buffer_ms`, `chunk_codes`, and the server's `chunk_size` (characters per synthesis chunk, unrelated to the SDK's byte `chunk_size`). |
| `timeout` | Per-call override, float or `httpx.Timeout`. |
| `model` | Optional. `svara-tts-turbo` is the one model the API serves and the default sent; any other value is accepted and ignored. |
| `extra_headers`, `extra_query` | Per-call headers and query parameters, merged over the client's. |

Client-side validation raises `InvalidRequestError` (also a `ValueError`) for
an empty or over-long `input`, `speed` outside the range, and unsupported
`sample_rate` or `response_format`, before any network call.

### `svara.output_format(name) -> dict`

Translate an ElevenLabs-style name into request fields, ready to splat:
`output_format("mp3_44100_128")` → `{"response_format": "mp3", "sample_rate": 44100, "bitrate_kbps": 128}`.
Raises `ValueError` for a rate the server cannot render.

## `client.voices`

- `list(*, language=None, gender=None, curated=None, use_cache=False) -> list[Voice]` — the catalogue (300+ voices, about 300 KB), filtered client-side. `use_cache=True` reuses the last download.
- `search(query, *, language=None, gender=None, use_cache=True) -> list[Voice]` — every word of `query` must appear in the voice's id, name, accent, language, description or labels. Client-side over the cached catalogue, so repeated searches cost no request.
- `retrieve(voice_id) -> Voice` — falls back to the catalogue on a 404.
- `preview(voice_id) -> SpeechResponse` — a sample clip, `audio/mpeg`.
- `clone(name, files, *, description=None, labels=None) -> Voice` — `POST /v1/voices/add` (multipart, ElevenLabs-shaped). `files` is a path, `bytes`, or a list holding exactly one of them: the server clones from a single reference clip, so more than one raises `InvalidRequestError` before anything is sent. `labels` is a dict. Returns the stored voice (`category == "cloned"`); its `voice_id` works as `voice=` immediately. Not retried.
- `update(voice_id, *, name=None, description=None, labels=None) -> Voice` — `POST /v1/voices/{voice_id}/edit`. Only the fields passed change; `labels` replaces the whole dict. `description=""` clears it. A library voice cannot be edited (`NotFoundError`).
- `delete(voice_id) -> None` — `DELETE /v1/voices/{voice_id}`. An unknown id, a library voice, or another account's voice is `NotFoundError`.

`clone`, `update` and `delete` drop the cached catalogue, so the next
`list(use_cache=True)` asks the server. None of the three is ever retried, a
429 or 503 included: `retry_after` on the error says when the server wants to
be asked again. A self-hosted server offers cloning to everyone; on the hosted
API every account can clone, up to its plan's voice allowance.

`VoiceCloningUnavailableError` means cloning is not there to be used: the
server answered `voice_cloning_not_enabled` (hosted, cloning has been turned
off for the account) or `feature_unavailable` (self-hosted), or it has no cloning routes and
answered a bare 404/405. Every other refusal is the ordinary error for its
status, with the server's `code` and message:

| Error | Status · `code` |
|---|---|
| `AuthenticationError` | 401 · `missing_api_key`, `invalid_api_key` |
| `PermissionDeniedError` | 403 · `voice_limit_reached` |
| `NotFoundError` | 404 · `voice_not_found` (unknown, deleted, a library voice, or another account's) |
| `ConflictError` | 409 · `voice_name_taken` |
| `APIStatusError` | 413 · `file_too_large` |
| `UnprocessableEntityError` | 422 · `invalid_name`, `invalid_description`, `invalid_labels`, `invalid_audio`, `audio_too_short`, `audio_too_long`, `too_many_files`, `invalid_request` |
| `RateLimitError` | 429 · `clone_rate_limited` (`retry_after` set) |
| `InternalServerError` | 503 · `cloning_unavailable` |

A cloned voice works everywhere a library voice does, the WebSocket calls
(`stream_input`, `prepare`) included.

`Voice`: `voice_id, name, gender, accent_family, description, model_id,
category, curated, is_default, preview_url, quality_warning: list[str],
hours, labels: dict, raw: dict`; properties `.language` (ISO code from
labels) and `.quality_band` (`A` best).

## `client.models`

- `list() -> list[Model]` — `id`, `name`, `description`, `max_characters`, `raw`. One model today: `svara-tts-turbo`.

## `client.languages`

- `list() -> list[Language]` — `iso3, iso1, name, region, aliases, raw`. Any of the codes is valid as `language=`.

## `client.usage`

- `get() -> Usage` — `plan_id, characters_used, characters_remaining, requests_per_minute, max_concurrent_streams` plus the raw `plan`, `month`, `balance`, `subscription` dicts. Counts as a request; poll at most once a minute.

## `client.pronunciation_dictionaries`

- `list() -> list[PronunciationDictionary]`, `retrieve(id)`,
  `create_from_rules(*, name, rules: list[PronunciationRule], description=None)`.
  A `PronunciationRule(text, pronunciation, case_sensitive=False,
  word_boundaries=True, only_languages=None, except_languages=None)` is a
  respelling (`SQL` → `sequel`), never IPA. Creation is all-or-nothing; 403
  when the plan has no room, 409 on a duplicate name. Deletion is console-only.
  Pass the dictionary's `id` as `pronunciation_dictionary_id` on speech calls.

## `RateLimitInfo`

From `x-ratelimit-remaining-*` on every successful response: `requests`,
`streams`, `characters`. `None` = header absent, `-1` = unlimited.

## Formats (`svara.FORMAT_INFO`)

| Format | Content-type | Container | Default rate | Notes |
|---|---|---|---|---|
| `mp3` | audio/mpeg | yes | 24 kHz | `bitrate_kbps` default 128 |
| `opus` | audio/ogg | yes | 24 kHz | default 64 |
| `aac` | audio/aac | yes | 24 kHz | default 96 |
| `flac` | audio/flac | yes | 24 kHz | |
| `wav` | audio/wav | yes | 24 kHz | streamed WAV has a placeholder length header; use `create()` for files |
| `pcm` | audio/pcm | no | 24 kHz | 16-bit LE mono |
| `ulaw` | audio/basic | no | **24 kHz** | G.711 µ-law; pass `sample_rate=8000` for telephony |
| `alaw` | audio/basic | no | **24 kHz** | G.711 A-law; same |

## Exceptions

```
SvaraError                      .message .status_code .code .body .request_id .retry_after
├── MissingAPIKeyError          (also ValueError) no key, and the base URL is the hosted API
├── InvalidRequestError         (also ValueError) rejected before sending
├── APIConnectionError          DNS / TCP / TLS / dropped connection
│   ├── APITimeoutError
│   └── StreamInterruptedError  .frames .close_code — stream ended before `done`
└── APIStatusError              non-2xx
    ├── AuthenticationError     401  invalid_api_key / missing_api_key
    ├── PermissionError_        403
    ├── NotFoundError           404  unknown voice
    ├── VoiceCloningUnavailableError  voices.clone/update/delete: cloning not enabled for the account (403), or no cloning on this server (404/405)
    ├── BadRequestError         400
    │   └── UnprocessableEntityError  422  (.code == "validation_error", message names the field)
    ├── ConflictError           409  a dictionary with that name exists
    ├── RateLimitError          429  rate_limit_exceeded / too_many_concurrent_requests — retried
    │   └── QuotaExceededError  429  insufficient_quota — not retried
    └── InternalServerError     5xx — retried
```

`code` is the server's machine-readable status; the vocabulary matches OpenAI's
and ElevenLabs'. `request_id` is the `x-request-id` the client sent with the
request — the server adopts it and echoes it on every response, so your logs
and ours share one id; quote it in a support ticket. `PermissionError_` carries a trailing
underscore so it does not shadow Python's builtin `PermissionError`;
`PermissionDeniedError` is the same class under the OpenAI SDK's name.

## `svara.play(audio, *, response_format=None, sample_rate=None)`

Play the bytes from `create()` or the stream from `stream()` through `ffplay`
(FFmpeg). A quickstart convenience; a stream starts sounding at its first
chunk. Raw formats need `response_format=` unless the object carries headers.
A-law always needs `response_format="alaw"`: it shares µ-law's content type.

## Framework integrations

### `svara.livekit.TTS(*, voice="sv_enhdbrj5", language=None, speed=None, mode="eager", chunk_words=4, peek_words=2, api_key=…, base_url=…, sample_rate=24000, pronunciation_dictionary_id=None, prewarm=True, default_headers=None, ca_file=None)`

LiveKit Agents plugin. `mode="eager"` forwards the LLM token stream over the
input-streaming WebSocket and keeps the next socket prewarmed between turns;
`mode="http"` buffers sentences over HTTP. `update_options(voice=, language=,
speed=, mode=, pronunciation_dictionary_id=)` changes them live. Reports
`label="svara.TTS"`, `provider="svara"`, `model="svara-tts-turbo"`.
`default_headers` are sent on every HTTP and WebSocket request, next to
`xi-api-key`: for example a gateway's own `Authorization` in front of a
self-hosted Svara. With no Svara key (allowed against a self-hosted
`base_url`), they are the only auth sent. `ca_file` is an opt-in PEM CA trusted on top of the public
roots, for HTTP and the WebSocket (e.g. that gateway's private CA); `AsyncSvara`
takes it too. Unset, TLS trust is unchanged.

### `svara.pipecat.SvaraTTSService(*, voice=…, api_key=…, base_url=…, model=…, language=…, speed=…, pronunciation_dictionary_id=…, sample_rate=None, client=None, settings=None, **kwargs)`

Pipecat `TTSService` (pipecat-ai ≥ 0.0.105). One HTTP stream per sentence,
always 16-bit PCM. `sample_rate=None` follows the transport's
`audio_out_sample_rate` (8000 on a phone transport) and the server renders at
that rate; Pipecat's telephony serializers do the G.711 companding, so never
ask for `ulaw` here. Settings change
live via `TTSUpdateSettingsFrame` (`SvaraTTSSettings` adds `speed` and
`pronunciation_dictionary_id`). Pass `client=AsyncSvara(...)` to share one
connection pool across services.

## CLI

```
svara [--api-key KEY] [--base-url URL] [--version] <command>
svara say TEXT --voice ID [--format mp3] [--sample-rate 8000] [--speed 1.1] [--language hi] [--out FILE]
svara voices [--language hi] [--gender female] [--json]
svara languages [--json]
svara usage [--json]
svara clone NAME FILE [--description TEXT] [--labels JSON] [--json]
svara doctor [--voice ID]        # DNS, TLS, key, HTTP and WebSocket synthesis, with timings
```

With `--base-url` (or `$SVARA_BASE_URL`) pointing at a self-hosted server, no
key is needed. `svara doctor` then reports the key as not needed, and a
server without `/v1/usage` shows `skip` on that row instead of a warning.

## HTTP endpoints (under the hood)

- `POST /v1/audio/speech` — synth (`stream: true` for chunked)
- `WS /v1/audio/speech/stream-input` — eager input-streaming
- `POST /v1/text-to-speech/{voice}/with-timestamps` and `…/stream/with-timestamps` — timestamps
- `GET /v1/voices`, `/v1/voices/{id}`, `/v1/voices/{id}/preview`
- `POST /v1/voices/add`, `POST /v1/voices/{id}/edit`, `DELETE /v1/voices/{id}` — voice cloning
- `GET /v1/languages`, `GET /v1/usage`, `GET /v1/models`
- `GET /v1/pronunciation-dictionaries`, `…/{id}`, `POST …/add-from-rules`

Auth header: `xi-api-key: <key>` (`Authorization: Bearer <key>` also works).
Omitted entirely when the client has no key.
Live OpenAPI document: `https://api.kenpathlabs.com/openapi.json`.
