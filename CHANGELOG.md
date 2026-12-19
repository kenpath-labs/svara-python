# Changelog

All notable changes to `svara-voice`. The format follows
[Keep a Changelog](https://keepachangelog.com/); versions follow
[SemVer](https://semver.org/) — until 1.0, minor versions may change behaviour
and this file says exactly where.

## [Unreleased]

## [0.3.0] — 2026-12-19

### Added
- **Voice cloning: `voices.clone()`, `voices.update()`, `voices.delete()`** on
  both clients. A self-hosted Svara server offers cloning to everyone; on the
  hosted API every account can clone, up to its plan's voice allowance.
  `clone(name, files, description=None, labels=None)` posts the
  ElevenLabs-shaped multipart `POST /v1/voices/add` and returns the new
  `Voice`; `update` is `POST /v1/voices/{id}/edit`, `delete` is
  `DELETE /v1/voices/{id}`. `files` is a path, bytes, or a list holding one of
  them. The server clones from a single clip, so more than one raises
  `InvalidRequestError` instead of the rest being dropped. All three drop the
  cached voice list, which `with_options()` copies now share with the client
  they came from. None is ever retried, a 429 or 503 included.
- **`VoiceCloningUnavailableError`** (an `APIStatusError`): cloning is not
  there to be used. Raised when the server answers `voice_cloning_not_enabled`
  (hosted: turned off for the account) or `feature_unavailable`
  (self-hosted), or has no cloning routes and answers a bare 404/405. Every
  other refusal is the ordinary error for its status with the server's `code`:
  `voice_limit_reached` (403, `PermissionDeniedError`), `voice_not_found`
  (404), `voice_name_taken` (409, `ConflictError`), the 422 codes
  (`UnprocessableEntityError`), `clone_rate_limited` (429, `RateLimitError`).
- **CLI: `svara clone NAME FILE`** (`--description`, `--labels JSON`, `--json`).

### Changed
- **The API key is optional against a self-hosted server.** With `base_url=`
  or `SVARA_BASE_URL` pointing anywhere other than the hosted API,
  `Svara()` / `AsyncSvara()` construct without a key, `client.api_key` is
  `None`, and no `xi-api-key` header is sent on HTTP requests or the WebSocket
  handshake; the server decides. With the hosted base URL (any
  `kenpathlabs.com` host) a missing key still raises `MissingAPIKeyError`
  before any request, as before. `svara.livekit.TTS` and
  `svara.pipecat.SvaraTTSService` inherit this. Combined with the LiveKit
  plugin's `default_headers=` (0.2.2), a gateway's own `Authorization` can be
  the only credential sent.
- **`svara doctor` works without a key against a self-hosted server.** The key
  row reports "not set, not needed" instead of failing, and a server with no
  `/v1/usage` shows `skip` rather than a warning. Against the hosted API
  nothing changes.

### Docs
- The docs and agent skills no longer state an exact voice count ("320
  voices"); the catalogue has grown and will again. They say "300+ voices".
  The catalogue snapshot in `skills/svara-voices/references/` is regenerated.

## [0.2.2] — 2026-12-10

### Added
- **LiveKit plugin: `default_headers=`.** `svara.livekit.TTS` passes them to its
  client, so every HTTP and WebSocket request carries them. This is for a
  self-hosted Svara behind a gateway that wants its own `Authorization` header;
  the Svara key still goes as `xi-api-key`.
- **Agent skills** in `skills/`, in the [agentskills.io](https://agentskills.io)
  format. There are seven: `svara-tts`, `svara-voices`, `svara-voice-agent`,
  `svara-telephony`, `svara-multilingual`, `svara-narration` and `svara-migrate`.
  - `svara-voices/scripts/find_voices.py` finds and previews voices against the
    public catalogue. It needs no key and no dependencies.
  - `svara-narration/scripts/narrate.py` narrates text of any length into one
    WAV, with SRT subtitles.
  - `.claude-plugin/` makes the repo a Claude Code marketplace.
  - Install with `npx skills add kenpath-labs/svara-python` or
    `/plugin marketplace add kenpath-labs/svara-python`.
  - `docs/agent-skills.md` lists where the skills are published.
  - Skills are not part of the PyPI package.
  - `plugin.json` carries docs, support, privacy and terms links and an icon
    for the Claude plugin directory listing.
  - The Claude Code plugin asks for the Svara API key as a masked setting,
    keeps it in the system keychain, and a SessionStart hook
    (`hooks/export_svara_key.sh`) exports it as `SVARA_API_KEY`. A key the
    user exported already wins.

- **`ca_file=` on `AsyncSvara` and `svara.livekit.TTS`.** An opt-in PEM CA,
  trusted on top of the public roots for both HTTP and the WebSocket, for a
  server with a private CA (a self-hosted gateway). Unset, nothing changes; an
  explicit `ssl_context` or `http_client` still wins.

### Changed
- **Licence: Apache-2.0.** The SDK, CLI, integrations, docs and skills are now
  open source. The Svara TTS Turbo model and the hosted API remain proprietary
  to Kenpath Labs; see `NOTICE`.

## [0.2.1] — 2026-09-29

### Fixed
- **LiveKit plugin, `mode="http"`: Chinese and Japanese replies now split into
  sentences.** A sentence end had to be followed by whitespace, which unspaced
  CJK text never has, so a whole reply went out as one request after the LLM
  finished. `。！？` and fullwidth `！？．` now end a sentence on their own;
  Latin and Indic ends (`. ! ? । ॥`) still need whitespace after them.

### Docs
- The API speaks **82 languages**: the previous 80 plus Chinese (`zh`, `zho`;
  aliases `cmn`, `mandarin`, `zh-CN`) and Japanese (`ja`, `jpn`). Korean
  (`ko`, `kor`) was already supported. Language is still auto-detected from the
  script; `language=` overrides it.
- `stream_input()`: for unspaced Chinese and Japanese text the server counts
  one word per two characters for `chunk_words` / `peek_words` /
  `max_chunk_words`, and prefers to cut at `。！？，、`.

## [0.2.0] — 2026-09-21

Production-readiness pass. The latency and timeout defaults below were set from
measurements on the live API; the numbers are in `MEASUREMENTS.md`.

### Changed
- **The default `model` is `svara-tts-turbo`** (was `svara-1`). It is the one
  id `GET /v1/models` reports; the server ignores the field either way.
- 422 raises `UnprocessableEntityError` (a `BadRequestError`, so existing
  handlers still catch it); 409 raises `ConflictError`.
- **Requires `websockets >= 14`** (was 12). The modern client is where
  `additional_headers` and handshake-refusal responses live; Pipecat itself
  needs 13.1+. On 12/13 the sync path could not connect over `wss://`.
- Abandoning a WebSocket stream now closes the socket within 1 s
  (`close_timeout`), not the library's 10 s — during which the server still
  counted the stream against your concurrency limit.
- **Connections stay open between turns.** The owned `httpx` transport now
  keeps idle connections for 120 s (httpx's default is 5 s). A voice agent's
  turns are further apart than 5 s, so every synthesis was re-doing TCP + TLS:
  +140 ms to first audio, measured. Pass your own `http_client` to override.
- **Read timeout 30 s → 120 s.** A non-streaming `create()` of the 5,000-character
  maximum renders in ~50 s and used to time out.
- `speech.create()` returns `SpeechResponse` — still `bytes`, plus `headers`,
  `content_type`, `sample_rate`, `request_id`, `rate_limit` and `.save(path)`.
- `speech.stream()` returns `SpeechStream` / `AsyncSpeechStream` — still an
  iterator of `bytes`, plus the response headers, `rate_limit`,
  `time_to_first_audio`, `bytes_received`, `.read()` and context-manager close.
- Error messages are readable: `Svara API error 401 (invalid_api_key): API key
  invalid or revoked.` instead of a JSON dump. All three server body shapes
  (gateway status/message, plain string, pydantic list) are parsed; the raw body
  stays on `.body`, the machine code on the new `.code`.
- `PreparedStream.IDLE_BUDGET_SECONDS` 20 → 240. A prepared socket measured
  usable after 300 s idle; at 20 s the LiveKit plugin discarded most of the
  sockets it had prewarmed.
- The LiveKit plugin reports `label="svara.TTS"`, `provider="svara"`,
  `model="svara-tts-turbo"` instead of `unknown`.
- The Pipecat service targets pipecat-ai ≥ 0.0.105's `run_tts(text, context_id)`
  contract and `TTSUpdateSettingsFrame`; the extra now pins that floor. It is
  PCM-only: Pipecat's frames assume 16-bit samples and its telephony
  serializers do the G.711 companding, so the old `response_format="ulaw"`
  option produced double-companded audio and is gone.
- A `{"type": "error"}` event on the input-streaming socket (unknown voice)
  now raises `NotFoundError` with the server's message instead of a
  `StreamInterruptedError` claiming truncation; interrupted-stream messages
  explain the close code. `normalize` is accepted on the WebSocket paths.
- WebSocket handshake refusals (401, 429 …) raise the matching `SvaraError`
  subclass instead of a `websockets` exception; connects honour the connect
  timeout.

### Added
- OpenAI-SDK spellings, so code ports by changing the client only:
  `client.audio.speech`, `speech.with_streaming_response.create()`,
  `SpeechResponse.write_to_file/.stream_to_file/.content/.read()/.iter_bytes()`,
  per-call `extra_headers` / `extra_query`, `client.with_options()` (shares the
  connection pool), `default_headers`, `PermissionDeniedError`.
- `client.models.list()`; `client.voices.search(query)`, client-side over the
  cached catalogue.
- `svara.play(audio_or_stream)` via `ffplay`, for quickstarts.
- `speech.create_with_timestamps()` / `speech.stream_with_timestamps()` —
  audio plus per-character `Alignment` (word-accurate), on both clients.
- `Svara().speech.stream_input(...)` — a blocking twin of the async eager
  WebSocket path, on `websockets.sync`, for code without an event loop.
- `svara.FLUSH` — yield it from a `stream_input` text source to have everything
  buffered spoken now (paragraph and turn boundaries).
- `client.warm_up()` / `await client.warm_up()` — open the HTTP connection at
  start-up instead of on the first utterance (~100 ms).
- `client.pronunciation_dictionaries.list()` / `.retrieve()` / `.create_from_rules()`
  with `PronunciationRule`; opus sample rates validated locally (8/16/24/48 kHz).
- `client.languages.list()`, `client.usage.get()`, `client.voices.preview(id)`;
  `voices.list(language=, gender=, curated=)` filters; `Voice.quality_warning`,
  `Voice.hours`, `Voice.quality_band`.
- Request fields `bitrate_kbps`, `normalize`, and a per-call `timeout`.
- `svara.output_format("mp3_44100_128")` translates ElevenLabs-style format
  names into `response_format` / `sample_rate` / `bitrate_kbps`.
- `InvalidRequestError` (also a `ValueError`) raised before the round trip for
  empty or over-long input, `speed` outside 0.7–1.5, an unsupported
  `sample_rate` or `response_format`.
- `QuotaExceededError` (a `RateLimitError`) for 429 `insufficient_quota`; it is
  never retried. `InternalServerError` for 5xx.
- Every request carries a client-chosen `x-request-id`; it is reported on
  `SpeechResponse.request_id`, `SpeechStream.request_id` and
  `SvaraError.request_id` (the server's own id wins when it sends one).
- A warning when `pronunciation_dictionary_id` is not found server-side
  (`x-svara-dictionary: miss`), instead of the global rules applying silently.
- CLI: `svara doctor` (DNS, TLS, key, HTTP and WebSocket synthesis with
  timings), `svara usage`, `svara languages`, `say --sample-rate`, `voices --gender`.
- `AGENTS.md` and `docs/llms.txt` for coding assistants; `docs/compatibility.md`;
  `docs/debugging.md`.

### Fixed
- `svara.pipecat` failed at import on pipecat-ai 0.0.105, the oldest release the
  extra admits. Both plugins are now tested end to end on livekit-agents 1.6.0 and
  1.8.2 and on pipecat-ai 0.0.105, 1.10.0 and 1.11.0.
- The LiveKit plugin no longer retries client-side validation errors or a
  spent quota through LiveKit's connection retries; a prewarmed socket opened
  for one voice/speed/language is discarded when `update_options()` changes
  them, instead of speaking the next turn with the old settings.
- `voices.retrieve()` falls back to the catalogue only on 404; a 401/429/5xx
  from the by-id endpoint is raised as itself.
- A WebSocket connect timeout is an `APITimeoutError` on every Python
  version (it was an `APIConnectionError` on 3.11+).
- The sdist lists what ships (a local build once included a 200 MB virtualenv).

## [0.1.0] — 2026-09-10

First PyPI release. Sync and async clients, HTTP streaming, the eager
input-streaming WebSocket with `prepare()`, retries with `Retry-After`,
pronunciation dictionaries, LiveKit and Pipecat integrations, the `svara` CLI.
