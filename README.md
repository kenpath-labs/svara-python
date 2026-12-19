# svara-voice

Python SDK for **Svara**, [Kenpath Labs'](https://kenpathlabs.com) text-to-speech
API: 82 languages with automatic code-switching, 300+ voices, streaming over HTTP
and WebSocket, and G.711 µ-law/A-law at 8 kHz for telephony.

- Docs: https://docs.kenpathlabs.com · package reference: [api-reference.md](https://github.com/kenpath-labs/svara-python/blob/main/docs/api-reference.md) · [changelog](https://github.com/kenpath-labs/svara-python/blob/main/CHANGELOG.md)
- API base: `https://api.kenpathlabs.com` · keys: https://platform.kenpathlabs.com
- Requires Python 3.9+. Depends on `httpx` and `websockets` only.
- Agent skills for Claude Code, Codex, Cursor and other coding agents: `npx skills add kenpath-labs/svara-python` · [skills/](https://github.com/kenpath-labs/svara-python/tree/main/skills)

```bash
pip install svara-voice
```

The distribution is `svara-voice`; the import is `svara`.

## Quickstart

```python
from svara import Svara

client = Svara(api_key="sk_live_...")            # or set SVARA_API_KEY; keys come from the console

audio = client.speech.create(
    input="नमस्ते! Welcome to Svara.",            # any language, mixed scripts are fine
    voice="sv_enhdbrj5",                         # any id from client.voices.list()
    response_format="mp3",
)
audio.save("hello.mp3")                          # it is bytes, with headers attached
```

### Authentication and self-hosted servers

The hosted API needs a key: pass `api_key=` or set `SVARA_API_KEY`. Without
one, `Svara()` raises `MissingAPIKeyError` before any request is made.

Against a self-hosted Svara server, point the client at it and leave the key
out. No key header is sent, over HTTP or on the WebSocket handshake, and the
server decides whether it wants one:

```python
client = Svara(base_url="http://localhost:8080")          # or set SVARA_BASE_URL
client = Svara(base_url="https://tts.internal", api_key="...")   # if your server checks keys
```

### Voice cloning

Clone a voice from one reference clip and use the returned id like any other
voice. A self-hosted server offers this to everyone; on the hosted API every
account can clone, up to its plan's voice allowance:

```python
voice = client.voices.clone("Asha", "asha.wav", description="warm, conversational")
client.speech.create(input="नमस्ते!", voice=voice.voice_id).save("asha.mp3")

client.voices.update(voice.voice_id, name="Asha v2", labels={"accent": "tamil"})
client.voices.delete(voice.voice_id)
```

`files` is a path or the audio bytes. The server clones from a single clip, so
passing more than one raises `InvalidRequestError` rather than dropping the
rest. If cloning is not enabled for the account, or the server has none, the
call raises `VoiceCloningUnavailableError`. A voice limit, a taken name, a
rejected clip or a rate limit is the ordinary error for its status, with the
server's `code` and message. These three calls are never retried.

Hear it instead (needs `ffplay`, which ships with FFmpeg):

```python
from svara import play
play(client.speech.stream(input="नमस्ते!", voice="sv_enhdbrj5"))   # starts at the first chunk
```

### Stream while it generates

```python
for chunk in client.speech.stream(input="...", voice="sv_enhdbrj5"):
    player.write(chunk)                          # pcm by default: 24 kHz, 16-bit, mono; first audio ≈ 200 ms
```

### Speak an LLM's tokens as they arrive

The lowest-latency path for voice agents: first audio 427 ms after the call on
a fresh socket, 132 ms on a prepared one. Feed the token stream in; Svara starts speaking eight words in by default (`chunk_words=4`)
and keeps prosody continuous across the whole reply.

```python
import asyncio
from svara import AsyncSvara

async def speak(llm_token_stream):
    async with AsyncSvara() as client:
        async for audio in client.speech.stream_input(llm_token_stream, voice="sv_enhdbrj5"):
            player.write(audio)

asyncio.run(speak(my_llm_tokens()))
```

Open the socket before the text exists and first audio lands ~300 ms sooner:

```python
async def turn(client: AsyncSvara, get_llm_tokens):
    prepared = await client.speech.prepare(voice="sv_enhdbrj5")   # call while the user is still talking
    tokens = await get_llm_tokens()                               # the LLM request goes out here
    async for audio in prepared.stream(tokens):
        player.write(audio)
```

There is a blocking twin, `Svara().speech.stream_input(...)`, for code without an
event loop. Clients own a connection pool: use them as context managers, or
call `close()` / `aclose()` when done.

### Telephony

```python
ulaw = client.speech.create(input="...", voice="sv_enhdbrj5", response_format="ulaw", sample_rate=8000)
```

Always pass `sample_rate=8000` for a phone leg: the API renders every format at
24 kHz unless told otherwise, G.711 included, and 24 kHz µ-law on an 8 kHz leg
plays at three times speed. The SDK warns when the rate is missing.

### Timestamps

```python
r = client.speech.create_with_timestamps(input="...", voice="sv_enhdbrj5")
r.audio, r.alignment.words()                 # [(word, start_s, end_s), ...] for subtitles or karaoke
```

### Voices, languages, usage

```python
from svara import PronunciationRule

client.voices.list(language="hi", gender="female")   # filtered client-side
client.voices.search("tamil male")                   # any words from name, accent, language, labels
client.voices.preview("sv_enhdbrj5")                 # a sample clip, audio/mpeg
client.languages.list()                              # 82 languages and the codes `language=` accepts
client.usage.get().characters_remaining              # plan, month-to-date, balance
client.pronunciation_dictionaries.create_from_rules(name="brand", rules=[PronunciationRule("SQL", "sequel")])
```

### Errors

```python
from svara import SvaraError, RateLimitError, QuotaExceededError

try:
    client.speech.create(input="...", voice="sv_enhdbrj5")
except QuotaExceededError:      # 429 insufficient_quota — terminal until the month resets
    ...
except RateLimitError as e:     # 429 — already retried with backoff; e.retry_after in seconds
    ...
except SvaraError as e:
    print(e.status_code, e.code, e.message)
```

HTTP calls are retried twice on connection errors, 429 and 5xx, with jittered
backoff and `Retry-After` honoured; `stream()` only until its first byte, so a
retry never replays audio the caller is already playing. The WebSocket paths
(`stream_input`, `prepare`) are never retried: a refused connection raises at
once.

## Voice-agent frameworks

**LiveKit Agents** — `pip install "svara-voice[livekit]"`

```python
from svara.livekit import TTS
session = AgentSession(tts=TTS(voice="sv_enhdbrj5"), stt=..., llm=...)
```

**Pipecat** — `pip install "svara-voice[pipecat]"`

```python
from svara.pipecat import SvaraTTSService
pipeline = Pipeline([transport.input(), stt, llm, SvaraTTSService(voice="sv_enhdbrj5"), transport.output()])
```

The LiveKit plugin streams 24 kHz PCM over the input-streaming WebSocket and
keeps a socket prewarmed between turns; any telephony downsampling is left to
LiveKit. The Pipecat service asks the server for the transport's own rate, so
nothing is resampled in the pipeline.

## Using the OpenAI or ElevenLabs SDKs instead

Svara is request-compatible with both. Point `base_url` at Svara and they work
unmodified, including ElevenLabs' realtime WebSocket client. The other
direction is as short: code written for the OpenAI SDK
(`client.audio.speech.create(...)`, `.write_to_file()`,
`with_streaming_response`) runs on a `Svara` client unchanged, provided it does
not pass `instructions=` or `stream_format=` (Svara has no equivalent; they
raise `TypeError`).

See [compatibility.md](https://github.com/kenpath-labs/svara-python/blob/main/docs/compatibility.md) for the base URLs and a
field-by-field mapping. Only this SDK exposes the native input-streaming
socket: first audio arrives 0.6 s sooner than over the ElevenLabs realtime
protocol on a fresh connection (427 ms vs 1047 ms), 0.9 s sooner on a prepared
one (132 ms).

## CLI

```bash
svara say "नमस्ते दुनिया" --voice sv_enhdbrj5 --out hello.mp3
svara say "Your call is important" -v sv_enhdbrj5 -f ulaw -r 8000 -o prompt.ulaw
svara voices --language hi
svara languages
svara usage
svara clone "Asha" asha.wav      # voice cloning, on servers that offer it
svara doctor                     # connectivity + key check with timings
svara --base-url http://localhost:8080 doctor    # self-hosted: no key needed
```

## Formats

`mp3` · `opus` · `aac` · `flac` · `wav` · `pcm` (16-bit LE mono) · `ulaw` / `alaw` (G.711).
`sample_rate` ∈ 8000, 16000, 22050, 24000 (default), 32000, 44100, 48000.
`bitrate_kbps` for the lossy three. ElevenLabs-style names translate with
`output_format("mp3_44100_128")`.

## Agent skills

`skills/` holds [Agent Skills](https://agentskills.io) that teach coding
agents to build with Svara: speech generation, voice discovery, voice agents,
telephony, multilingual text, long-form narration, and migration from OpenAI or
ElevenLabs.

```bash
npx skills add kenpath-labs/svara-python        # Claude Code, Codex, Cursor, Gemini CLI, Copilot, ...
```

In Claude Code: `/plugin marketplace add kenpath-labs/svara-python`, then
`/plugin install svara@kenpath-labs`.

**Data the skills send.** Generating speech sends the text, voice and format
settings to Kenpath Labs' Svara API (`api.kenpathlabs.com`) with the user's own
API key; nothing goes to any other service. Browsing voices reads only the
public voice catalogue. The plugin itself stores nothing; in Claude Code the
optional API key is kept in the system keychain. See
https://kenpathlabs.com/privacy. See [skills/README.md](https://github.com/kenpath-labs/svara-python/blob/main/skills/README.md).

## Documentation

[docs/](https://github.com/kenpath-labs/svara-python/tree/main/docs) covers installation, streaming and latency (with the
measurements behind the defaults), voices, the full API reference,
compatibility with other SDKs, troubleshooting, and deployment guides for
local, Docker, cloud, LiveKit + SIP and raw WebSocket telephony.
[MEASUREMENTS.md](https://github.com/kenpath-labs/svara-python/blob/main/MEASUREMENTS.md) is the lab notebook.
[docs/llms.txt](https://github.com/kenpath-labs/svara-python/blob/main/docs/llms.txt) is the same material condensed for coding
assistants. Release notes: [CHANGELOG.md](https://github.com/kenpath-labs/svara-python/blob/main/CHANGELOG.md).

`Svara` may be shared across threads (httpx's pool is thread-safe); an
`AsyncSvara` belongs to one event loop; a stream object has one consumer.

## License

This SDK, its CLI, integrations, docs and agent skills are open source under
[Apache-2.0](https://github.com/kenpath-labs/svara-python/blob/main/LICENSE).
The Svara TTS Turbo model and the hosted API are proprietary to Kenpath Labs and
governed by its terms of service; see [NOTICE](https://github.com/kenpath-labs/svara-python/blob/main/NOTICE).
