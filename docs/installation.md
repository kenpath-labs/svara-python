# Installation

Requires Python 3.9 or newer. The core package depends on `httpx` (≥ 0.27) and
`websockets` (≥ 14) only — no audio libraries, no compiled extensions.

```bash
pip install svara-voice
```

The distribution is `svara-voice`; the import is `import svara`. (The bare
`svara` name on PyPI belongs to an unrelated placeholder package.)

## Extras

| Install | Adds | For |
|---|---|---|
| `svara-voice` | `httpx`, `websockets` | the SDK: synth, stream, input streaming, voices, CLI |
| `svara-voice[livekit]` | `livekit-agents` | `svara.livekit.TTS`, the LiveKit Agents plugin |
| `svara-voice[pipecat]` | `pipecat-ai` | `svara.pipecat.SvaraTTSService`, the Pipecat TTS service |

```bash
pip install "svara-voice[livekit]"
```

## From source

```bash
pip install git+https://github.com/kenpath-labs/svara-python.git            # latest main
pip install "svara-voice @ git+https://github.com/kenpath-labs/svara-python.git@v0.2.2"
```

## Authentication

Create a key in the [Kenpath Labs console](https://platform.kenpathlabs.com)
and set it once in the environment:

```bash
export SVARA_API_KEY="sk_live_..."
```

or pass it explicitly: `Svara(api_key="sk_live_...")`. The SDK also honours
`SVARA_BASE_URL` (default `https://api.kenpathlabs.com`) for regional
gateways and self-hosted deployments.

### Self-hosted servers: no key needed

The key is only mandatory for the hosted API. With `base_url=` or
`SVARA_BASE_URL` pointing anywhere else, the client constructs without one and
sends no key header at all; the server decides whether to accept the call.

```bash
export SVARA_BASE_URL="http://localhost:8080"
svara doctor
```

```python
client = Svara(base_url="http://localhost:8080")
```

If your own server does check keys, pass `api_key=` as usual and it is sent as
`xi-api-key`. With no key and the hosted base URL, the constructor still
raises `MissingAPIKeyError` straight away, before any request.

## Checking the install

```bash
svara --version
svara voices --language hi
svara usage
```
