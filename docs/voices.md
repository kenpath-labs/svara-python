# Voices & languages

## Listing voices

```python
for v in client.voices.list(language="hi", gender="female"):
    print(v.voice_id, v.name, v.accent_family, v.quality_band, v.preview_url)
```

`list()` returns the whole catalogue (300+ voices, about 300 KB) and filters it
client-side; `use_cache=True` reuses the last download.

Each `Voice` has `voice_id`, `name`, `gender`, `accent_family`, `description`,
`category`, `curated`, `is_default`, `preview_url`, `quality_warning`,
`hours`, a `labels` dict (`native_language_code`, `region`, `age`,
`quality_band`, `tags`, …) and the untouched `raw` record. Properties
`.language` (ISO code) and `.quality_band` (`A` is best) read from the labels.

```python
client.voices.retrieve("sv_enhdbrj5")     # one voice
client.voices.preview("sv_enhdbrj5")      # a sample clip, audio/mpeg bytes
```

Voice ids look like `sv_enhdbrj5` and are stable across renames; use them in
code rather than display names.

## Cloning a voice

One reference clip becomes a voice you can use in every speech call,
streaming and WebSocket included:

```python
voice = client.voices.clone(
    "Asha",                       # display name
    "asha.wav",                   # a path, or the audio as bytes
    description="warm, conversational",
    labels={"accent": "tamil"},
)
client.speech.create(input="नमस्ते!", voice=voice.voice_id)

client.voices.update(voice.voice_id, name="Asha v2")    # name, description, labels
client.voices.delete(voice.voice_id)
```

- **One clip.** The server clones from a single reference clip. `files` takes
  a path, bytes, or a list with one item; more than one raises
  `InvalidRequestError` instead of silently using only the first.
- **Where it works.** A self-hosted Svara server offers cloning to everyone.
  On the hosted API every account can clone, up to its plan's voice allowance
  (voices made in the console and by API count together). Where cloning has
  been turned off for an account, or the server has no cloning at all, these
  calls raise
  `VoiceCloningUnavailableError`; catch it to fall back to a library voice.
- **Refusals you can act on** are ordinary errors with the server's `code`
  and message, not `VoiceCloningUnavailableError`: the account's voice limit
  (`PermissionDeniedError`, `voice_limit_reached`), a name already in use
  (`ConflictError`, `voice_name_taken`), a clip the server cannot use
  (`UnprocessableEntityError`: `invalid_audio`, `audio_too_short`,
  `audio_too_long`), and the clone rate limit (`RateLimitError`,
  `clone_rate_limited`, with `retry_after`).
- **Never retried.** `clone`, `update` and `delete` are sent once, whatever
  `max_retries` says. A repeated clone could create the voice twice.
- **The catalogue cache.** `clone`, `update` and `delete` drop the cached
  voice list, so `client.voices.list(use_cache=True)` reflects the change.
- `update` changes only the fields you pass; `labels` replaces the whole dict
  and `description=""` clears the description. Library voices cannot be edited
  or deleted (`NotFoundError`).

From the shell: `svara clone "Asha" asha.wav` (add `--base-url
http://localhost:8080` for a self-hosted server).

## Languages

```python
for lang in client.languages.list():
    print(lang.iso1, lang.iso3, lang.name, lang.region, lang.aliases)
```

You do not pick a language per voice: Svara reads the script of `input` and
switches automatically, mid-sentence if need be (Devanagari + Latin in one
line is the normal case). Every voice has a home accent but speaks the other
languages too.

Pass `language=` — any of `iso1`, `iso3`, the name, an alias, or a BCP-47 tag
like `hi-IN` (or `ja`, `zh-CN`, `ko`) — to force a language. Doing so also
enables number, date and unit normalisation for that language. Leave
normalisation on; `normalize=False` exists for the rare case where the text is
already in spoken form.

## Pronunciation dictionaries

Respelling rules created in the console (or with
`client.pronunciation_dictionaries.create_from_rules(...)`) apply to a request when you pass the
dictionary's id (a UUID): `pronunciation_dictionary_id="…"` on `create`,
`stream`, `stream_input`, `prepare` and the timestamps calls, and on the
LiveKit and Pipecat integrations. An id the server cannot find is not an
error — the global rules apply instead — so the SDK warns when the response
reports a miss. Rules are written the way the word should be read
(`SQL` → `sequel`, `NASA` → `नासा`), not in IPA.
See https://docs.kenpathlabs.com/pronunciation.
