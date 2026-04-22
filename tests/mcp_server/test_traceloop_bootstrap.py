"""Tests for optional Traceloop bootstrap."""

import os

import pytest


@pytest.fixture(autouse=True)
def clear_traceloop_env(monkeypatch):
    for key in list(os.environ):
        if key.startswith("TRACELOOP_") or key.startswith("OTEL_EXPORTER_OTLP"):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.delenv("OTEL_SERVICE_NAME", raising=False)


def test_init_skipped_when_disabled(monkeypatch):
    monkeypatch.delenv("TRACELOOP_ENABLED", raising=False)
    from mcp_server.traceloop_bootstrap import init_traceloop_from_env

    init_traceloop_from_env()  # no crash


def test_init_skipped_without_endpoint_or_key(monkeypatch, caplog):
    import logging

    caplog.set_level(logging.WARNING)
    monkeypatch.setenv("TRACELOOP_ENABLED", "true")
    from mcp_server.traceloop_bootstrap import init_traceloop_from_env

    init_traceloop_from_env()
    assert any("skipping Traceloop" in r.message for r in caplog.records)


def test_resolve_instruments_all(monkeypatch):
    monkeypatch.setenv("TRACELOOP_INSTRUMENTS", "all")
    from mcp_server.traceloop_bootstrap import _resolve_instruments

    assert _resolve_instruments() is None


def test_resolve_instruments_anthropic_default(monkeypatch):
    monkeypatch.delenv("TRACELOOP_INSTRUMENTS", raising=False)
    from traceloop.sdk.instruments import Instruments

    from mcp_server.traceloop_bootstrap import _resolve_instruments

    inst = _resolve_instruments()
    assert inst == {Instruments.ANTHROPIC}
