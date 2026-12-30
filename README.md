<h1 align="center">Svara Python SDK</h1>

<p align="center">Streaming text to speech in 82 languages.</p>

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/kenpath-labs/svara-python/main/assets/readme/hero-dark.png">
  <img alt="Svara by Kenpath Labs. One waveform spoken in Hindi, Tamil, Swahili, Arabic, Bengali, French, Korean and Spanish." src="https://raw.githubusercontent.com/kenpath-labs/svara-python/main/assets/readme/hero-light.png" width="100%">
</picture>
</p>

<p align="center">
  <a href="https://pypi.org/project/svara-voice/"><img alt="svara-voice on PyPI" src="https://raw.githubusercontent.com/kenpath-labs/svara-python/main/assets/readme/pill-pypi.png" height="28"></a>
  <a href="https://pypi.org/project/svara-voice/"><img alt="Python 3.9 or newer" src="https://raw.githubusercontent.com/kenpath-labs/svara-python/main/assets/readme/pill-python.png" height="28"></a>
  <a href="https://github.com/kenpath-labs/svara-python/blob/main/LICENSE"><img alt="License: Apache-2.0" src="https://raw.githubusercontent.com/kenpath-labs/svara-python/main/assets/readme/pill-license.png" height="28"></a>
  <a href="https://docs.kenpathlabs.com"><img alt="Svara documentation" src="https://raw.githubusercontent.com/kenpath-labs/svara-python/main/assets/readme/pill-docs.png" height="28"></a>
  <a href="https://platform.kenpathlabs.com"><img alt="Get a Svara API key" src="https://raw.githubusercontent.com/kenpath-labs/svara-python/main/assets/readme/pill-api-key.png" height="28"></a>
</p>
<p align="center">
  <a href="https://huggingface.co/kenpath"><img alt="Kenpath on Hugging Face" src="https://raw.githubusercontent.com/kenpath-labs/svara-python/main/assets/readme/pill-huggingface.png" height="28"></a>
  <a href="https://x.com/KenpathLabs"><img alt="Kenpath Labs on X" src="https://raw.githubusercontent.com/kenpath-labs/svara-python/main/assets/readme/pill-x.png" height="28"></a>
  <a href="https://www.linkedin.com/company/kenpathlabs/"><img alt="Kenpath Labs on LinkedIn" src="https://raw.githubusercontent.com/kenpath-labs/svara-python/main/assets/readme/pill-linkedin.png" height="28"></a>
  <a href="https://www.instagram.com/kenpathlabs/"><img alt="Kenpath Labs on Instagram" src="https://raw.githubusercontent.com/kenpath-labs/svara-python/main/assets/readme/pill-instagram.png" height="28"></a>
  <a href="https://www.youtube.com/@KenpathLabs"><img alt="Kenpath Labs on YouTube" src="https://raw.githubusercontent.com/kenpath-labs/svara-python/main/assets/readme/pill-youtube.png" height="28"></a>
</p>

**svara-voice** is the official Python SDK for **Svara TTS Turbo**, the multilingual text-to-speech (TTS) API by [Kenpath Labs](https://kenpathlabs.com). It streams speech in 82 languages with 300+ voices, handles code-switching such as Hinglish, clones voices, and plugs into LiveKit Agents and Pipecat for real-time voice agents and phone calls.

```bash
pip install svara-voice
```

| | svara-voice |
|---|---|
| **Install / import** | `pip install svara-voice`, then `import svara` |
| **Model** | `svara-tts-turbo` |
| **Languages** | 82, with automatic code-switching |
| **Voices** | 300+, plus voice cloning from one clip |
| **Time to first audio** | 132 ms on a prepared WebSocket, 203 ms over HTTP ([conditions](#latency)) |
| **Voice agents** | LiveKit Agents, Pipecat, LLM token streaming |
| **Telephony** | G.711 µ-law/A-law at 8 kHz |
| **Requirements** | Python 3.9+, `httpx` and `websockets` only |
| **License** | Apache-2.0 for the SDK |

Docs: [docs.kenpathlabs.com](https://docs.kenpathlabs.com) · [API reference](https://github.com/kenpath-labs/svara-python/blob/main/docs/api-reference.md) · [llms.txt](https://github.com/kenpath-labs/svara-python/blob/main/docs/llms.txt) · [Changelog](https://github.com/kenpath-labs/svara-python/blob/main/CHANGELOG.md)

## Quickstart

Get a key at [platform.kenpathlabs.com](https://platform.kenpathlabs.com), then:

```python
from svara import Svara

client = Svara(api_key="sk_live_...")            # or set SVARA_API_KEY

audio = client.speech.create(
    input="नमस्ते! Welcome to Svara.",            # any language, mixed scripts are fine
    voice="sv_enhdbrj5",                         # any id from client.voices.list()
    response_format="mp3",
)
audio.save("hello.mp3")                          # it is bytes, with headers attached
```

Hear it instead (needs `ffplay`, which ships with FFmpeg):

```python
from svara import play
play(client.speech.stream(input="नमस्ते!", voice="sv_enhdbrj5"))   # starts at the first chunk
```

## Latency

First audio arrives 132 ms after the call on a prepared WebSocket.

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/kenpath-labs/svara-python/main/assets/readme/latency-dark.png">
  <img alt="Bar chart of median time to first audio against the hosted Svara API. Svara SDK prepared WebSocket 132 ms, ElevenLabs SDK HTTP 182 ms, OpenAI SDK HTTP 192 ms, Svara SDK HTTP 203 ms, Svara SDK new WebSocket 427 ms, ElevenLabs SDK realtime WebSocket 1047 ms." src="https://raw.githubusercontent.com/kenpath-labs/svara-python/main/assets/readme/latency-light.png" width="100%">
</picture>
</p>

| Client, all calling the Svara API | Path | First audio, median | Use it for |
|---|---|---|---|
| **Svara SDK** `prepare()` then `stream()` | WebSocket, opened earlier | **132 ms** | Voice agents |
| ElevenLabs SDK `text_to_speech.stream` | HTTP | 182 ms | Existing ElevenLabs code |
| OpenAI SDK `with_streaming_response`, plus `stream` | HTTP | 192 ms | Existing OpenAI code |
| Svara SDK `speech.stream()` | HTTP | 203 ms | Text you already have |
| Svara SDK `stream_input()` | WebSocket, opened on the call | 427 ms | LLM tokens, one-off |
| ElevenLabs SDK `convert_realtime` | WebSocket | 1,047 ms | Existing ElevenLabs code |

**How it was measured.** 17 September 2026, against the hosted API, from a laptop in India, so the network is included. These compare client paths to Svara, not the speed of other vendors' own services. Samples are small (4 to 6 calls for the Svara SDK rows). Method and raw tables: [MEASUREMENTS.md](https://github.com/kenpath-labs/svara-python/blob/main/MEASUREMENTS.md).

## Streaming

### Stream while it generates

```python
for chunk in client.speech.stream(input="...", voice="sv_enhdbrj5"):
    player.write(chunk)                          # pcm by default: 24 kHz, 16-bit, mono
```

### Speak an LLM's tokens as they arrive

Feed the token stream in. Svara starts speaking eight words in by default (`chunk_words=4`) and keeps prosody continuous across the whole reply.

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

## Voice agents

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

### Telephony

```python
ulaw = client.speech.create(input="...", voice="sv_enhdbrj5", response_format="ulaw", sample_rate=8000)
```

Always pass `sample_rate=8000` for a phone leg: the API renders every format at
24 kHz unless told otherwise, G.711 included, and 24 kHz µ-law on an 8 kHz leg
plays at three times speed. The SDK warns when the rate is missing.

## Voice cloning

Clone a voice from one reference clip and use the returned id like any other voice. A self-hosted server offers this to everyone; on the hosted API every account can clone, up to its plan's voice allowance. Clone only voices you have permission to use.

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

## Supported languages

| Region | Languages |
|---|---|
| Indic (28) | Assamese, Bengali, Bhojpuri, Bodo, Chhattisgarhi, Dhivehi, Dogri, Gujarati, Hindi, Kannada, Kashmiri, Konkani, Magahi, Maithili, Malayalam, Manipuri, Marathi, Nepali, Odia, Punjabi, Rajasthani, Sanskrit, Santali, Saraiki, Sindhi, Tamil, Telugu, Urdu |
| African (30) | Acholi, Amharic, Bainouk, Balanta, Bambara, Bau, Bube, Ewe, Fang, Fante, Fula, Guinea-Bissau Creole, Hausa, Igala, Igbo, Kanuri, Karon, Kikuyu, Luganda, Luo, Nigerian Pidgin, Nupe, Nyankole, Pular, Serer, Swahili, Twi, Urhobo, Wolof, Yoruba |
| European (10) | Dutch, English, French, Georgian, German, Italian, Polish, Portuguese, Russian, Spanish |
| Central, East and Southeast Asian (9) | Chinese, Indonesian, Japanese, Kazakh, Korean, Thai, Uyghur, Uzbek, Vietnamese |
| Middle Eastern and North African (5) | Arabic, Azerbaijani, Pashto, Persian, Turkish |

`client.languages.list()` returns the same list with the codes that `language=` accepts.

## Voices, usage and pronunciation

```python
from svara import PronunciationRule

client.voices.list(language="hi", gender="female")   # filtered client-side
client.voices.search("tamil male")                   # any words from name, accent, language, labels
client.voices.preview("sv_enhdbrj5")                 # a sample clip, audio/mpeg
client.languages.list()                              # 82 languages and the codes `language=` accepts
client.usage.get().characters_remaining              # plan, month-to-date, balance
client.pronunciation_dictionaries.create_from_rules(name="brand", rules=[PronunciationRule("SQL", "sequel")])
```

### Word timestamps

```python
r = client.speech.create_with_timestamps(input="...", voice="sv_enhdbrj5")
r.audio, r.alignment.words()                 # [(word, start_s, end_s), ...] for subtitles or karaoke
```

## Use the OpenAI or ElevenLabs SDK with Svara

Svara is request-compatible with both. Change the base URL, the key and the voice id:

```python
from openai import OpenAI

client = OpenAI(base_url="https://api.kenpathlabs.com/v1", api_key=SVARA_API_KEY)
client.audio.speech.create(
    model="svara-tts-turbo", voice="sv_enhdbrj5", input="नमस्ते!", response_format="mp3",
).write_to_file("hello.mp3")
```

```python
from elevenlabs.client import ElevenLabs

client = ElevenLabs(base_url="https://api.kenpathlabs.com", api_key=SVARA_API_KEY)   # no /v1 here
```

To stream with the OpenAI SDK, use `with_streaming_response` and pass `extra_body={"stream": True}`. Without it the server renders the whole clip first: 700 ms to the first byte instead of 192 ms.

It works the other way too: code written for the OpenAI SDK (`client.audio.speech.create(...)`, `.write_to_file()`, `with_streaming_response`) runs on a `Svara` client unchanged, provided it does not pass `instructions=` or `stream_format=`, which raise `TypeError`. Only this SDK exposes the native input-streaming socket. Field-by-field mapping: [compatibility.md](https://github.com/kenpath-labs/svara-python/blob/main/docs/compatibility.md).

## Self-hosted servers

Point the client at your own Svara server and leave the key out. No key header is sent, over HTTP or on the WebSocket handshake, and the server decides whether it wants one:

```python
client = Svara(base_url="http://localhost:8080")                 # or set SVARA_BASE_URL
client = Svara(base_url="https://tts.internal", api_key="...")   # if your server checks keys
```

Against the hosted API, a missing key raises `MissingAPIKeyError` before any request is made.

## Errors and retries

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

`Svara` may be shared across threads; an `AsyncSvara` belongs to one event loop; a stream object has one consumer.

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

## FAQ

### How do I replace OpenAI's `tts-1` or `gpt-4o-mini-tts`?

Keep the OpenAI SDK, set `base_url="https://api.kenpathlabs.com/v1"`, and change the key and the voice id. OpenAI has [scheduled](https://developers.openai.com/api/docs/deprecations) `tts-1`, `tts-1-hd` and `gpt-4o-mini-tts` for shutdown on 6 January 2027. Svara has no equivalent of `instructions`.

### Is Svara an alternative to ElevenLabs?

Yes, for text to speech, streaming and voice cloning. The official ElevenLabs Python SDK works against Svara with a different `base_url`, including its realtime WebSocket client.

### Which TTS API supports Hindi, Hinglish and other Indian languages?

Svara covers 28 Indic languages, among them Hindi, Bengali, Marathi, Telugu, Tamil, Gujarati, Kannada, Malayalam, Odia, Punjabi and Urdu. It reads Hinglish and other mixed-language text in one request.

### Which TTS API supports African languages?

Svara covers 30, including Swahili, Hausa, Yoruba, Igbo, Amharic, Wolof, Twi, Luganda and Nigerian Pidgin.

### Does Svara work with LiveKit and Pipecat?

Yes. Install `svara-voice[livekit]` or `svara-voice[pipecat]`. The LiveKit plugin keeps a socket ready between turns.

### How do I handle barge-in?

Stop reading and close the stream. Abandoning a stream returned in under 1 ms on the WebSocket path in our tests.

### How much does it cost?

The SDK is free and open source. API pricing, including the free tier, is at [kenpathlabs.com/pricing](https://kenpathlabs.com/pricing).

## Documentation

[docs/](https://github.com/kenpath-labs/svara-python/tree/main/docs) covers installation, streaming and latency, voices, the full API reference, compatibility with other SDKs, troubleshooting, and deployment guides for local, Docker, cloud, LiveKit + SIP and raw WebSocket telephony. [docs/llms.txt](https://github.com/kenpath-labs/svara-python/blob/main/docs/llms.txt) is the same material condensed for coding assistants.

## License

This SDK, its CLI, integrations, docs and agent skills are open source under
[Apache-2.0](https://github.com/kenpath-labs/svara-python/blob/main/LICENSE).
The Svara TTS Turbo model and the hosted API are proprietary to Kenpath Labs and
governed by its terms of service; see [NOTICE](https://github.com/kenpath-labs/svara-python/blob/main/NOTICE).

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/kenpath-labs/svara-python/main/assets/readme/demo-dark.gif">
  <img alt="Animation: a few lines of Python streaming Hindi, Tamil mixed with English, Swahili and Spanish speech, each word lit as it is spoken." src="https://raw.githubusercontent.com/kenpath-labs/svara-python/main/assets/readme/demo-light.gif" width="100%">
</picture>
</p>
