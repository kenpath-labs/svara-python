"""ca_file is opt-in: unset, TLS trust is untouched; set, the CA is added to
the public roots for HTTP and the WebSocket."""
from __future__ import annotations

import ssl

import svara._client as sc
from svara import AsyncSvara


def test_no_ca_file_changes_nothing():
    c = AsyncSvara(api_key="sk_test", base_url="https://example.invalid")
    assert c._ssl_context is None  # shared default context, as before


def test_ca_file_adds_to_default_trust(monkeypatch):
    loaded = []

    class Ctx:
        def load_verify_locations(self, cafile=None):
            loaded.append(cafile)

    monkeypatch.setattr(sc, "_build_ssl_context", lambda: Ctx())
    ctx = sc._ca_file_ssl_context("/tmp/private-ca.pem")
    assert isinstance(ctx, Ctx) and loaded == ["/tmp/private-ca.pem"]


def test_ca_file_reaches_websocket_and_http(monkeypatch):
    ctx = ssl.create_default_context()
    monkeypatch.setattr(sc, "_ca_file_ssl_context", lambda f: ctx)
    seen = {}
    real = sc.httpx.AsyncClient

    def spy(*a, **kw):
        seen.update(kw)
        return real(*a, **kw)

    monkeypatch.setattr(sc.httpx, "AsyncClient", spy)
    c = AsyncSvara(api_key="sk_test", base_url="https://example.invalid", ca_file="x.pem")
    assert c._ssl_context is ctx
    assert seen.get("verify") is ctx


def test_explicit_ssl_context_wins(monkeypatch):
    mine = ssl.create_default_context()
    monkeypatch.setattr(sc, "_ca_file_ssl_context", lambda f: ssl.create_default_context())
    c = AsyncSvara(api_key="sk_test", base_url="https://example.invalid",
                   ssl_context=mine, ca_file="x.pem")
    assert c._ssl_context is mine
