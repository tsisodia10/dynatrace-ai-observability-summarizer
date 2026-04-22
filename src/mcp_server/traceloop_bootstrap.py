"""Optional Traceloop (OpenLLMetry) initialization for LLM SDK tracing.

Enable with TRACELOOP_ENABLED=true. For Dynatrace OTLP, set standard OpenTelemetry
exporter env vars (see env.template). By default only Anthropic instrumentation
is registered; set TRACELOOP_INSTRUMENTS=all for every Traceloop-supported SDK.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, Optional, Set

logger = logging.getLogger(__name__)


def _env_truthy(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in ("1", "true", "yes", "on")


def _otlp_headers() -> Dict[str, str]:
    raw = os.getenv("OTEL_EXPORTER_OTLP_HEADERS", "").strip()
    if not raw:
        return {}
    try:
        from opentelemetry.util.re import parse_env_headers

        parsed = parse_env_headers(raw)
        return dict(parsed) if parsed else {}
    except Exception as e:  # pragma: no cover - defensive
        logger.warning("Could not parse OTEL_EXPORTER_OTLP_HEADERS: %s", e)
        return {}


def _resolve_otlp_endpoint() -> Optional[str]:
    return (
        os.getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", "").strip()
        or os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip()
        or os.getenv("TRACELOOP_BASE_URL", "").strip()
        or None
    )


def _resolve_instruments() -> Optional[Set[Any]]:
    """Return None for all instruments, or a set for a restricted set (default: Anthropic)."""
    from traceloop.sdk.instruments import Instruments

    raw = (os.getenv("TRACELOOP_INSTRUMENTS") or "anthropic").strip().lower()
    if raw in ("all", "*", "any"):
        return None
    mapping = {i.name.lower(): i for i in Instruments}
    mapping_val = {i.value.lower(): i for i in Instruments}
    out: Set[Any] = set()
    for part in raw.split(","):
        key = part.strip().lower()
        if not key:
            continue
        inst = mapping.get(key) or mapping_val.get(key)
        if inst:
            out.add(inst)
        else:
            logger.warning("Unknown TRACELOOP_INSTRUMENTS value %r; skipped", part)
    return out if out else {Instruments.ANTHROPIC}


def init_traceloop_from_env() -> None:
    """Initialize Traceloop when TRACELOOP_ENABLED is set; no-op otherwise."""
    if not _env_truthy("TRACELOOP_ENABLED"):
        return

    from traceloop.sdk import Traceloop

    app_name = os.getenv("OTEL_SERVICE_NAME", "openshift-ai-observability-summarizer")
    endpoint = _resolve_otlp_endpoint()
    headers = _otlp_headers()
    api_key = os.getenv("TRACELOOP_API_KEY", "").strip() or None

    if not endpoint and not api_key:
        logger.warning(
            "TRACELOOP_ENABLED is set but neither OTLP endpoint "
            "(OTEL_EXPORTER_OTLP_ENDPOINT / OTEL_EXPORTER_OTLP_TRACES_ENDPOINT / "
            "TRACELOOP_BASE_URL) nor TRACELOOP_API_KEY is set; skipping Traceloop.init"
        )
        return

    kwargs: Dict[str, Any] = {
        "app_name": app_name,
        "enabled": True,
        "instruments": _resolve_instruments(),
        "disable_batch": _env_truthy("TRACELOOP_DISABLE_BATCH"),
        "telemetry_enabled": _env_truthy("TRACELOOP_TELEMETRY_ENABLED"),
        "endpoint_is_traceloop": False,
    }

    if endpoint:
        kwargs["api_endpoint"] = endpoint
    if headers:
        kwargs["headers"] = headers
    elif api_key:
        kwargs["api_key"] = api_key

    try:
        Traceloop.init(**kwargs)
        logger.info(
            "Traceloop initialized (app_name=%s, instruments=%s)",
            app_name,
            os.getenv("TRACELOOP_INSTRUMENTS", "anthropic"),
        )
    except Exception:
        logger.exception("Traceloop.init failed; continuing without LLM tracing")
