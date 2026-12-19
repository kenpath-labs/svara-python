"""Voice cloning (``voices.clone/update/delete``) and keyless self-hosted mode.

Same approach as the rest of the offline suite: ``httpx.MockTransport`` for
HTTP, a real local ``websockets`` server for the handshake. No network, no
real key. Sync and async are pinned as pairs.
"""

from __future__ import annotations

import asyncio
import http.server
import json
import threading
import urllib.parse

import httpx
import pytest

import svara._client as core
from svara import (
    APIStatusError,
    AsyncSvara,
    AuthenticationError,
    ConflictError,
    InternalServerError,
    InvalidRequestError,
    MissingAPIKeyError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
    Svara,
    SvaraError,
    UnprocessableEntityError,
    VoiceCloningUnavailableError,
)
from svara._cli import main as cli_main

LOCAL = "http://127.0.0.1:8080"


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    """The developer's own key or base URL must not leak into these tests."""
    monkeypatch.delenv("SVARA_API_KEY", raising=False)
    monkeypatch.delenv("SVARA_BASE_URL", raising=False)


def _client(handler, **kw) -> Svara:
    kw.setdefault("base_url", LOCAL)
    kw.setdefault("max_retries", 0)
    return Svara(http_client=httpx.Client(transport=httpx.MockTransport(handler)), **kw)


def _async_client(handler, **kw) -> AsyncSvara:
    kw.setdefault("base_url", LOCAL)
    kw.setdefault("max_retries", 0)
    return AsyncSvara(http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)), **kw)


# ── keyless: construction ────────────────────────────────────────────────────

@pytest.mark.parametrize("cls", [Svara, AsyncSvara])
def test_no_key_against_the_hosted_default_still_fails_before_any_request(cls):
    with pytest.raises(MissingAPIKeyError) as e:
        cls()
    assert "SVARA_API_KEY" in str(e.value) and "base_url" in str(e.value)


@pytest.mark.parametrize("cls", [Svara, AsyncSvara])
def test_no_key_against_a_regional_hosted_gateway_fails_too(cls, monkeypatch):
    monkeypatch.setenv("SVARA_BASE_URL", "https://in.api.kenpathlabs.com")
    with pytest.raises(MissingAPIKeyError):
        cls()


@pytest.mark.parametrize("cls", [Svara, AsyncSvara])
def test_no_key_with_a_custom_base_url_constructs(cls):
    c = cls(base_url=LOCAL)
    assert c.api_key is None and c.base_url == LOCAL
    # The transport we own must not carry a key header either.
    assert "xi-api-key" not in c._http.headers
    assert "xi-api-key" not in c._request_headers()


@pytest.mark.parametrize("cls", [Svara, AsyncSvara])
def test_no_key_with_svara_base_url_env_constructs(cls, monkeypatch):
    monkeypatch.setenv("SVARA_BASE_URL", "http://tts.internal:9000/")
    c = cls()
    assert c.api_key is None and c.base_url == "http://tts.internal:9000"


def test_a_lookalike_host_is_not_treated_as_hosted():
    assert core._is_hosted("https://api.kenpathlabs.com")
    assert core._is_hosted("https://eu.api.kenpathlabs.com/")
    assert not core._is_hosted("https://kenpathlabs.com.example.org")
    assert not core._is_hosted("https://notkenpathlabs.com")
    assert not core._is_hosted(LOCAL)
    assert core._is_hosted("api.kenpathlabs.com")            # scheme forgotten
    assert not core._is_hosted("localhost:8080")


def test_with_options_keeps_a_keyless_client_keyless():
    c = _client(lambda r: httpx.Response(200, content=b"OK"))
    assert c.with_options(max_retries=3).api_key is None


# ── keyless: what goes on the wire ───────────────────────────────────────────

def test_keyless_http_requests_carry_no_key_header():
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req.headers)
        if req.url.path == "/v1/voices":
            return httpx.Response(200, json={"voices": []})
        return httpx.Response(200, content=b"AUDIO")

    c = _client(handler)
    c.speech.create(input="hi", voice="sv_x")
    b"".join(c.speech.stream(input="hi", voice="sv_x"))
    c.voices.list()
    assert len(seen) == 3
    for h in seen:
        assert "xi-api-key" not in h and "authorization" not in h
        assert h["user-agent"].startswith("svara-python/")


def test_async_keyless_http_requests_carry_no_key_header():
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req.headers)
        return httpx.Response(200, content=b"AUDIO")

    async def go():
        c = _async_client(handler)
        await c.speech.create(input="hi", voice="sv_x")
        async for _ in c.speech.stream(input="hi", voice="sv_x"):
            pass

    asyncio.run(go())
    assert len(seen) == 2 and all("xi-api-key" not in h for h in seen)


def test_a_key_is_still_sent_to_a_custom_base_url_when_given():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(req.headers)
        return httpx.Response(200, content=b"AUDIO")

    _client(handler, api_key="sk_test").speech.create(input="hi", voice="sv_x")
    assert seen["xi-api-key"] == "sk_test"


def _serve_ws(handler):
    from websockets.sync.server import serve

    server = serve(handler, "127.0.0.1", 0)
    port = server.socket.getsockname()[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, port


def _ws_handler(seen_headers):
    def handler(ws):
        seen_headers.append(ws.request.headers)
        for raw in ws:
            if json.loads(raw).get("text") == "":
                ws.send(b"\x01" * 32)
                ws.send(json.dumps({"type": "done"}))
                return
    return handler


def test_keyless_sync_websocket_handshake_carries_no_key_header():
    seen = []
    server, port = _serve_ws(_ws_handler(seen))
    try:
        c = Svara(base_url=f"http://127.0.0.1:{port}")
        assert list(c.speech.stream_input(["hello "], voice="sv_x")) == [b"\x01" * 32]
        c.close()
    finally:
        server.shutdown()
    assert len(seen) == 1 and "xi-api-key" not in seen[0]
    assert seen[0]["x-request-id"]


def test_keyless_async_websocket_handshake_carries_no_key_header():
    seen = []
    server, port = _serve_ws(_ws_handler(seen))

    async def go():
        c = AsyncSvara(base_url=f"http://127.0.0.1:{port}")
        out = [a async for a in c.speech.stream_input(["hello "], voice="sv_x")]
        prepared = await c.speech.prepare(voice="sv_x")
        out += [a async for a in prepared.stream(["again "])]
        await c.aclose()
        return out

    try:
        assert asyncio.run(go()) == [b"\x01" * 32, b"\x01" * 32]
    finally:
        server.shutdown()
    assert len(seen) == 2 and all("xi-api-key" not in h for h in seen)


def test_keyed_websocket_handshake_still_carries_the_key():
    seen = []
    server, port = _serve_ws(_ws_handler(seen))
    try:
        c = Svara(api_key="sk_test", base_url=f"http://127.0.0.1:{port}")
        list(c.speech.stream_input(["hello "], voice="sv_x"))
        c.close()
    finally:
        server.shutdown()
    assert seen[0]["xi-api-key"] == "sk_test"


# ── cloning: a fake of the worker's routes ───────────────────────────────────

class _Worker:
    """The three write routes plus the two reads, as the worker answers them."""

    def __init__(self):
        self.voices = {}
        self.requests = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        self.requests.append(req)
        path, method = req.url.path, req.method
        if method == "POST" and path == "/v1/voices/add":
            vid = f"clone{len(self.voices) + 1:02d}"
            self.voices[vid] = {"voice_id": vid, "name": "Stored Name", "category": "cloned",
                                "description": "from the server", "labels": {"accent": "tamil"},
                                "preview_url": None}
            return httpx.Response(200, json={"voice_id": vid, "requires_verification": False})
        if method == "GET" and path == "/v1/voices":
            return httpx.Response(200, json={"voices": list(self.voices.values())})
        vid = path.split("/")[3]
        if method == "POST" and path.endswith("/edit"):
            if vid not in self.voices:
                return httpx.Response(404, json={"detail": "only custom voices can be edited"})
            form = dict(urllib.parse.parse_qsl(req.content.decode()))
            if "name" in form:
                self.voices[vid]["name"] = form["name"]
            if "description" in form:
                self.voices[vid]["description"] = form["description"]
            if "labels" in form:
                self.voices[vid]["labels"] = json.loads(form["labels"])
            return httpx.Response(200, json={"status": "ok"})
        if method == "DELETE":
            if self.voices.pop(vid, None) is None:
                return httpx.Response(404, json={"detail": f"voice {vid!r} not found"})
            return httpx.Response(200, json={"status": "ok"})
        if method == "GET" and vid in self.voices:
            return httpx.Response(200, json=self.voices[vid])
        return httpx.Response(404, json={"detail": f"voice {vid!r} not found"})

    def of(self, method, path):
        return [r for r in self.requests if r.method == method and r.url.path == path]


AUDIO = b"RIFF\x00\x01fake-wav-bytes"


def test_clone_posts_elevenlabs_shaped_multipart_and_returns_the_voice(tmp_path):
    w = _Worker()
    ref = tmp_path / "ref.wav"
    ref.write_bytes(AUDIO)
    v = _client(w).voices.clone("My  Voice", str(ref), description="warm",
                                labels={"accent": "tamil"})

    (req,) = w.of("POST", "/v1/voices/add")
    assert req.headers["content-type"].startswith("multipart/form-data; boundary=")
    body = req.content
    assert b'name="name"\r\n\r\nMy  Voice\r\n' in body
    assert b'name="description"\r\n\r\nwarm\r\n' in body
    assert b'name="labels"\r\n\r\n{"accent": "tamil"}\r\n' in body
    assert b'name="files"; filename="ref.wav"' in body and AUDIO in body
    assert "xi-api-key" not in req.headers                      # keyless local server

    # The voice is the record the server stored, not an echo of the arguments.
    assert v.voice_id == "clone01" and v.name == "Stored Name" and v.category == "cloned"
    assert v.labels == {"accent": "tamil"}


@pytest.mark.parametrize("files", [AUDIO, bytearray(AUDIO), [AUDIO], (AUDIO,)])
def test_clone_accepts_bytes_and_single_item_lists(files):
    w = _Worker()
    assert _client(w).voices.clone("v", files).voice_id == "clone01"
    assert AUDIO in w.of("POST", "/v1/voices/add")[0].content


def test_clone_accepts_a_pathlike(tmp_path):
    w = _Worker()
    ref = tmp_path / "ref.wav"
    ref.write_bytes(AUDIO)
    assert _client(w).voices.clone("v", [ref]).voice_id == "clone01"


def test_clone_omits_optional_fields_that_were_not_given():
    w = _Worker()
    _client(w).voices.clone("v", AUDIO)
    body = w.of("POST", "/v1/voices/add")[0].content
    assert b'name="description"' not in body and b'name="labels"' not in body


@pytest.mark.parametrize("name,files,fragment", [
    ("v", [AUDIO, AUDIO], "2 clips"),
    ("v", [], "one reference clip"),
    ("v", b"", "empty"),
    ("v", 42, "path, bytes"),
    ("  ", AUDIO, "name"),
    ("v", "/no/such/clip.wav", "cannot read"),
])
def test_clone_rejects_bad_arguments_locally(name, files, fragment):
    w = _Worker()
    with pytest.raises(InvalidRequestError) as e:
        _client(w).voices.clone(name, files)
    assert fragment in str(e.value)
    assert w.requests == [], "nothing may be sent for a request that cannot succeed"


def test_more_than_one_file_is_refused_in_the_async_client_too():
    w = _Worker()

    async def go():
        with pytest.raises(InvalidRequestError):
            await _async_client(w).voices.clone("v", [AUDIO, AUDIO])

    asyncio.run(go())
    assert w.requests == []


def test_clone_falls_back_to_what_was_sent_when_the_voice_cannot_be_read_back():
    def handler(req: httpx.Request) -> httpx.Response:
        if req.method == "POST":
            return httpx.Response(200, json={"voice_id": "abc", "requires_verification": False})
        return httpx.Response(500, text="boom")

    v = _client(handler).voices.clone("Mine", AUDIO, description="d", labels={"k": "v"})
    assert (v.voice_id, v.name, v.description, v.labels, v.category) == (
        "abc", "Mine", "d", {"k": "v"}, "cloned")


def test_clone_is_not_retried():
    hits = {"n": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        hits["n"] += 1
        return httpx.Response(503, text="busy")

    with pytest.raises(SvaraError):
        _client(handler, max_retries=3).voices.clone("v", AUDIO)
    assert hits["n"] == 1, "a retried clone can create the voice twice"


def test_update_posts_only_the_given_fields_and_returns_the_voice():
    w = _Worker()
    c = _client(w)
    vid = c.voices.clone("v", AUDIO).voice_id
    v = c.voices.update(vid, name="Renamed", labels={"age": "young"})

    (req,) = w.of("POST", f"/v1/voices/{vid}/edit")
    form = dict(urllib.parse.parse_qsl(req.content.decode()))
    assert form == {"name": "Renamed", "labels": '{"age": "young"}'}
    assert v.name == "Renamed" and v.labels == {"age": "young"}
    assert v.description == "from the server"                    # untouched


def test_update_with_nothing_to_change_is_refused_locally():
    w = _Worker()
    with pytest.raises(InvalidRequestError):
        _client(w).voices.update("clone01")
    assert w.requests == []


def test_delete_sends_delete_and_returns_none():
    w = _Worker()
    c = _client(w)
    vid = c.voices.clone("v", AUDIO).voice_id
    assert c.voices.delete(vid) is None
    assert len(w.of("DELETE", f"/v1/voices/{vid}")) == 1 and w.voices == {}


def test_voice_ids_are_quoted_into_the_path():
    w = _Worker()
    with pytest.raises(SvaraError):
        _client(w).voices.delete("a/b c")
    assert w.requests[0].url.raw_path == b"/v1/voices/a%2Fb%20c"


def test_clone_update_and_delete_invalidate_the_cached_voice_list():
    w = _Worker()
    c = _client(w)

    def ids():
        return [v.voice_id for v in c.voices.list(use_cache=True)]

    assert ids() == [] and ids() == []
    assert len(w.of("GET", "/v1/voices")) == 1                   # second call was the cache
    vid = c.voices.clone("v", AUDIO).voice_id
    assert ids() == [vid]
    c.voices.update(vid, name="Renamed")
    assert [v.name for v in c.voices.list(use_cache=True)] == ["Renamed"]
    c.voices.delete(vid)
    assert ids() == []
    assert len(w.of("GET", "/v1/voices")) == 4


def test_a_clone_through_with_options_invalidates_the_parents_cache():
    """A slow clone is the natural place for with_options(timeout=...); the
    copy shares the parent's cache, so the parent must not keep a stale list."""
    w = _Worker()
    c = _client(w)
    assert c.voices.list(use_cache=True) == []
    patient = c.with_options(timeout=300)
    vid = patient.voices.clone("v", AUDIO).voice_id
    assert [v.voice_id for v in c.voices.list(use_cache=True)] == [vid]
    assert [v.voice_id for v in patient.voices.list(use_cache=True)] == [vid]
    c.voices.delete(vid)                       # and the other way round
    assert patient.voices.list(use_cache=True) == []


def test_async_with_options_copies_share_the_cache_too():
    w = _Worker()

    async def go():
        c = _async_client(w)
        assert await c.voices.list(use_cache=True) == []
        vid = (await c.with_options(timeout=300).voices.clone("v", AUDIO)).voice_id
        assert [v.voice_id for v in await c.voices.list(use_cache=True)] == [vid]

    asyncio.run(go())


def test_async_clone_update_delete_and_cache_invalidation():
    w = _Worker()

    async def go():
        c = _async_client(w)
        assert await c.voices.list(use_cache=True) == []
        v = await c.voices.clone("v", AUDIO, description="d", labels={"a": "b"})
        assert v.voice_id == "clone01" and v.name == "Stored Name"
        assert [x.voice_id for x in await c.voices.list(use_cache=True)] == ["clone01"]
        v = await c.voices.update("clone01", description="new")
        assert v.description == "new"
        assert (await c.voices.list(use_cache=True))[0].description == "new"
        assert await c.voices.delete("clone01") is None
        assert await c.voices.list(use_cache=True) == []

    asyncio.run(go())
    add = w.of("POST", "/v1/voices/add")[0]
    assert add.headers["content-type"].startswith("multipart/form-data")
    assert b'name="files"; filename="reference"' in add.content and AUDIO in add.content
    assert len(w.of("GET", "/v1/voices")) == 4


# ── cloning: the server says no ──────────────────────────────────────────────
# Bodies below are the real ones. Hosted (staging, 2026-12-19) answers
# {"detail": {"status", "message"}}; the self-hosted server adds "code" and an
# OpenAI-style "error" object; production, which has no cloning routes yet,
# answers a bare 404 {"detail": "Not Found"}.

def _hosted(status, message="..."):
    return {"detail": {"status": status, "message": message}}


def _self_hosted(status, message="..."):
    return {"detail": {"status": status, "code": status, "message": message},
            "error": {"message": message, "type": "invalid_request_error", "code": status}}


UNAVAILABLE = [
    (403, _hosted("voice_cloning_not_enabled", "Voice cloning by API is not enabled for this account."),
     "not enabled for this account"),
    (404, _self_hosted("feature_unavailable"), "not available on this server"),
    (404, {"detail": "Not Found"}, "not available on this server"),
    (405, {"detail": "Method Not Allowed"}, "not available on this server"),
]

CALLS = [
    ("clone", lambda c: c.voices.clone("v", AUDIO)),
    ("update", lambda c: c.voices.update("clone01", name="x")),
    ("delete", lambda c: c.voices.delete("clone01")),
]


@pytest.mark.parametrize("name,call", CALLS)
@pytest.mark.parametrize("status,body,fragment", UNAVAILABLE)
def test_cloning_switched_off_is_a_typed_cloning_unavailable_error(name, call, status, body, fragment):
    c = _client(lambda r: httpx.Response(status, json=body), api_key="sk_test")
    with pytest.raises(VoiceCloningUnavailableError) as e:
        call(c)
    err = e.value
    assert isinstance(err, APIStatusError) and isinstance(err, SvaraError)
    assert err.status_code == status and json.loads(err.body) == body
    assert fragment in err.message and str(status) in err.message
    assert "/v1/voices/" in err.message
    assert "does not offer" not in err.message          # hosted does, per account


def test_not_enabled_carries_the_servers_code_and_words():
    body = _hosted("voice_cloning_not_enabled", "Contact support to enable it.")
    c = _client(lambda r: httpx.Response(403, json=body), api_key="sk_test")
    with pytest.raises(VoiceCloningUnavailableError) as e:
        c.voices.clone("v", AUDIO)
    assert e.value.code == "voice_cloning_not_enabled"
    assert "Contact support to enable it." in e.value.message


@pytest.mark.parametrize("status,body,fragment", UNAVAILABLE)
def test_async_cloning_switched_off_is_the_same_typed_error(status, body, fragment):
    async def go():
        c = _async_client(lambda r: httpx.Response(status, json=body), api_key="sk_test")
        for call in (lambda: c.voices.clone("v", AUDIO), lambda: c.voices.update("x", name="y"),
                     lambda: c.voices.delete("x")):
            with pytest.raises(VoiceCloningUnavailableError) as e:
                await call()
            assert e.value.status_code == status and fragment in e.value.message

    asyncio.run(go())


# A request the server understood and refused is the ordinary error for its
# status, with the server's code: the caller can act on each of these.
ORDINARY = [
    (401, _hosted("invalid_api_key", "API key not recognised."), AuthenticationError, "invalid_api_key"),
    (401, _hosted("missing_api_key", "Provide xi-api-key."), AuthenticationError, "missing_api_key"),
    (401, {"detail": "Unauthorized"}, AuthenticationError, None),
    (403, _hosted("voice_limit_reached", "This account holds 10 voices."), PermissionDeniedError,
     "voice_limit_reached"),
    (403, {"detail": "Forbidden"}, PermissionDeniedError, None),
    (404, _hosted("voice_not_found", "Voice 'x' was not found."), NotFoundError, "voice_not_found"),
    (409, _hosted("voice_name_taken", "This account already has a voice named 'v'."), ConflictError,
     "voice_name_taken"),
    (413, _hosted("file_too_large", "Over 12 MB."), APIStatusError, "file_too_large"),
    (422, _hosted("invalid_audio", "That file could not be read as audio."), UnprocessableEntityError,
     "invalid_audio"),
    (422, _hosted("audio_too_short"), UnprocessableEntityError, "audio_too_short"),
    (422, _hosted("too_many_files"), UnprocessableEntityError, "too_many_files"),
    (422, _self_hosted("invalid_voice_request"), UnprocessableEntityError, "invalid_voice_request"),
    (429, _hosted("clone_rate_limited", "10 clones an hour."), RateLimitError, "clone_rate_limited"),
    (503, _hosted("cloning_unavailable", "Encoder unreachable."), InternalServerError, "cloning_unavailable"),
]


@pytest.mark.parametrize("name,call", CALLS)
@pytest.mark.parametrize("status,body,cls,code", ORDINARY)
def test_a_refused_request_is_the_ordinary_error_with_the_servers_code(name, call, status, body, cls, code):
    c = _client(lambda r: httpx.Response(status, json=body), api_key="sk_test")
    with pytest.raises(cls) as e:
        call(c)
    err = e.value
    assert not isinstance(err, VoiceCloningUnavailableError)
    assert err.status_code == status and err.code == code
    if isinstance(body["detail"], dict):
        assert body["detail"]["message"] in err.message


def test_a_bare_404_on_edit_or_delete_that_names_the_voice_is_not_found():
    """An older self-hosted server has no codes; its 404 says which voice."""
    w = _Worker()
    c = _client(w)
    for call in (lambda: c.voices.delete("nope"), lambda: c.voices.update("nope", name="x")):
        with pytest.raises(NotFoundError) as e:
            call()
        assert not isinstance(e.value, VoiceCloningUnavailableError)


@pytest.mark.parametrize("name,call", CALLS)
@pytest.mark.parametrize("status,headers", [(429, {"retry-after": "1800"}), (503, {"retry-after": "5"})])
def test_writes_are_never_retried_even_on_429_and_503(monkeypatch, name, call, status, headers):
    monkeypatch.setattr(core.time, "sleep", lambda s: pytest.fail("slept: a retry was scheduled"))
    hits = {"n": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        hits["n"] += 1
        return httpx.Response(status, json=_hosted("clone_rate_limited"), headers=headers)

    with pytest.raises(APIStatusError) as e:
        call(_client(handler, api_key="sk_test", max_retries=3))
    assert hits["n"] == 1, f"{name} was retried on {status}"
    assert e.value.retry_after == float(headers["retry-after"])    # the caller decides when


@pytest.mark.parametrize("status", [429, 503])
def test_async_writes_are_never_retried_either(monkeypatch, status):
    async def no_sleep(s):
        pytest.fail("slept: a retry was scheduled")

    monkeypatch.setattr(core.asyncio, "sleep", no_sleep)
    hits = {"n": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        hits["n"] += 1
        return httpx.Response(status, json=_hosted("clone_rate_limited"), headers={"retry-after": "5"})

    async def go():
        c = _async_client(handler, api_key="sk_test", max_retries=3)
        for call in (lambda: c.voices.clone("v", AUDIO), lambda: c.voices.update("x", name="y"),
                     lambda: c.voices.delete("x")):
            with pytest.raises(APIStatusError):
                await call()

    asyncio.run(go())
    assert hits["n"] == 3


def test_hosted_clone_roundtrip_shapes():
    """The hosted record: a UUID id and extra fields, all kept in ``raw``."""
    vid = "4dad7356-bc94-4687-89d9-85ef8f43fafe"
    record = {"voice_id": vid, "name": "Asha", "category": "cloned", "description": None,
              "labels": {"source": "sdk"}, "preview_url": None, "available_for_tiers": [],
              "high_quality_base_model_ids": [], "settings": None,
              "created_at": "2026-12-19T15:10:00Z", "reference_seconds": 8.9,
              "model_id": "svara-tts-turbo"}

    def handler(req: httpx.Request) -> httpx.Response:
        if req.method == "POST" and req.url.path == "/v1/voices/add":
            return httpx.Response(200, json={"voice_id": vid, "requires_verification": False})
        if req.method == "GET":
            return httpx.Response(200, json=record)
        return httpx.Response(200, json={"status": "ok"})

    c = _client(handler, api_key="sk_test")
    v = c.voices.clone("Asha", AUDIO)
    assert v.voice_id == vid and v.category == "cloned" and v.model_id == "svara-tts-turbo"
    assert v.raw["reference_seconds"] == 8.9 and v.raw["created_at"].startswith("2026")
    assert c.voices.update(vid, description="").voice_id == vid     # "" clears it on hosted
    assert c.voices.delete(vid) is None


def test_update_sends_an_empty_description_so_the_server_can_clear_it():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        if req.method == "POST":
            seen.update(urllib.parse.parse_qsl(req.content.decode(), keep_blank_values=True))
            return httpx.Response(200, json={"status": "ok"})
        return httpx.Response(200, json={"voice_id": "x", "description": None})

    _client(handler).voices.update("x", description="")
    assert seen == {"description": ""}


def test_a_refused_clone_leaves_the_cache_alone():
    def handler(req: httpx.Request) -> httpx.Response:
        if req.method == "GET":
            return httpx.Response(200, json={"voices": [{"voice_id": "sv_a"}]})
        return httpx.Response(404, json={"detail": "Not Found"})

    c = _client(handler)
    c.voices.list()
    with pytest.raises(VoiceCloningUnavailableError):
        c.voices.clone("v", AUDIO)
    assert c._voice_cache is not None


# ── CLI ──────────────────────────────────────────────────────────────────────

def _patch_cli_client(monkeypatch, handler):
    def factory(api_key=None, base_url=None, **kw):
        return _client(handler, api_key=api_key, base_url=base_url or LOCAL)

    monkeypatch.setattr("svara._cli.Svara", factory)


def test_cli_clone_prints_the_new_voice_id(monkeypatch, tmp_path, capsys):
    w = _Worker()
    _patch_cli_client(monkeypatch, w)
    ref = tmp_path / "ref.wav"
    ref.write_bytes(AUDIO)
    rc = cli_main(["--base-url", LOCAL, "clone", "My voice", str(ref), "-d", "warm",
                   "--labels", '{"accent": "tamil"}'])
    out = capsys.readouterr()
    assert rc == 0 and "clone01" in out.out
    body = w.of("POST", "/v1/voices/add")[0].content
    assert b"My voice" in body and b"warm" in body and b'{"accent": "tamil"}' in body


def test_cli_clone_json(monkeypatch, tmp_path, capsys):
    _patch_cli_client(monkeypatch, _Worker())
    ref = tmp_path / "ref.wav"
    ref.write_bytes(AUDIO)
    assert cli_main(["--base-url", LOCAL, "clone", "v", str(ref), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["voice_id"] == "clone01"


def test_cli_clone_reports_cloning_unavailable(monkeypatch, tmp_path, capsys):
    _patch_cli_client(monkeypatch, lambda r: httpx.Response(404, json={"detail": "Not Found"}))
    ref = tmp_path / "ref.wav"
    ref.write_bytes(AUDIO)
    assert cli_main(["--api-key", "sk_test", "clone", "v", str(ref)]) == 1
    assert "not available on this server" in capsys.readouterr().err


@pytest.mark.parametrize("labels", ["{not json", "[1, 2]"])
def test_cli_clone_rejects_bad_labels(monkeypatch, tmp_path, capsys, labels):
    w = _Worker()
    _patch_cli_client(monkeypatch, w)
    ref = tmp_path / "ref.wav"
    ref.write_bytes(AUDIO)
    assert cli_main(["--base-url", LOCAL, "clone", "v", str(ref), "--labels", labels]) == 2
    assert w.requests == []


def test_cli_without_a_key_against_hosted_exits_2_with_the_hint(capsys, tmp_path):
    ref = tmp_path / "ref.wav"
    ref.write_bytes(AUDIO)
    assert cli_main(["clone", "v", str(ref)]) == 2
    assert "SVARA_API_KEY" in capsys.readouterr().err


# ── svara doctor against a keyless self-hosted server ────────────────────────

def _serve_http(usage_status: int, seen: list):
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):  # keep pytest output clean
            pass

        def _send(self, status, body, ctype="application/json"):
            self.send_response(status)
            self.send_header("content-type", ctype)
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            seen.append((self.path, {k.lower(): v for k, v in self.headers.items()}))
            if self.path == "/v1/models":
                self._send(200, b'{"object": "list", "data": [{"id": "svara-tts-turbo"}]}')
            elif self.path == "/v1/usage" and usage_status == 401:
                self._send(401, b'{"detail": {"status": "missing_api_key", "message": "no key"}}')
            else:
                self._send(404, b'{"detail": "Not Found"}')

        def do_POST(self):
            seen.append((self.path, {k.lower(): v for k, v in self.headers.items()}))
            self.rfile.read(int(self.headers.get("content-length", 0)))
            self._send(200, b"\x00" * 4800, "audio/pcm")

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, server.server_address[1]


def test_doctor_passes_keyless_against_a_self_hosted_server(monkeypatch, capsys):
    http_seen, ws_seen = [], []
    http_srv, http_port = _serve_http(404, http_seen)
    ws_srv, ws_port = _serve_ws(_ws_handler(ws_seen))
    real_ws_url = core._ws_url
    # One origin in production; two local servers here, so point the socket at the second.
    monkeypatch.setattr(core, "_ws_url",
                        lambda base, params: real_ws_url(f"http://127.0.0.1:{ws_port}", params))
    try:
        rc = cli_main(["--base-url", f"http://127.0.0.1:{http_port}", "doctor"])
    finally:
        http_srv.shutdown()
        ws_srv.shutdown()
    out = capsys.readouterr().out
    assert rc == 0, out
    assert "All checks passed." in out and "FAIL" not in out and "WARN" not in out
    assert "(self-hosted)" in out
    key_row = next(line for line in out.splitlines() if line.strip().startswith("API key"))
    assert "ok" in key_row and "not needed" in key_row
    usage_row = next(line for line in out.splitlines() if "/v1/usage" in line)
    assert "skip" in usage_row
    assert {p for p, _ in http_seen} >= {"/v1/models", "/v1/usage", "/v1/audio/speech"}
    assert all("xi-api-key" not in h for _, h in http_seen)
    assert len(ws_seen) == 1 and "xi-api-key" not in ws_seen[0]


def test_doctor_keyless_says_so_when_the_server_wants_a_key(capsys):
    http_srv, http_port = _serve_http(401, [])
    try:
        rc = cli_main(["--base-url", f"http://127.0.0.1:{http_port}", "doctor"])
    finally:
        http_srv.shutdown()
    out = capsys.readouterr().out
    assert rc == 1 and "This server wants a key" in out
