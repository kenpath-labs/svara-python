"""The WebSocket path must trust what HTTP trusts: SSL_CERT_FILE when set."""
from __future__ import annotations

import ssl

import svara._client as sc


def test_ssl_cert_file_is_used(monkeypatch):
    seen = {}
    real = ssl.create_default_context

    def spy(*a, **kw):
        seen.update(kw)
        return real()

    monkeypatch.setenv("SSL_CERT_FILE", "/tmp/private-ca.pem")
    monkeypatch.setattr(ssl, "create_default_context", spy)
    sc._build_ssl_context()
    assert seen.get("cafile") == "/tmp/private-ca.pem"


def test_certifi_without_ssl_cert_file(monkeypatch):
    certifi = __import__("pytest").importorskip("certifi")
    seen = {}
    real = ssl.create_default_context

    def spy(*a, **kw):
        seen.update(kw)
        return real()

    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.setattr(ssl, "create_default_context", spy)
    sc._build_ssl_context()
    assert seen.get("cafile") == certifi.where()
