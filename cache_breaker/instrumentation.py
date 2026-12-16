"""Sentry setup.

Modes:
  real  - send to the project in SENTRY_DSN (environment variable, or repo-root .env).
  local - capture envelopes to a JSONL file with a custom transport (nothing leaves
          the machine). Used by mock mode so the instrumentation itself is testable.
  off   - Sentry disabled.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from pathlib import Path

import sentry_sdk
from sentry_sdk.envelope import Envelope
from sentry_sdk.integrations.google_genai import GoogleGenAIIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.transport import Transport

from . import __version__
from .envfile import load_dotenv

LOCAL_DUMMY_DSN = "https://00000000000000000000000000000000@o0.ingest.invalid/0"


class JsonlCaptureTransport(Transport):
    """Writes every envelope item to a JSONL file instead of sending it."""

    path: Path | None = None
    _lock = threading.Lock()

    def __init__(self, options=None):
        super().__init__(options)

    def capture_envelope(self, envelope: Envelope) -> None:
        path = JsonlCaptureTransport.path
        assert path is not None
        with self._lock, path.open("a") as f:
            for item in envelope.items:
                payload = item.payload.json if item.payload.json is not None else None
                if payload is None and item.payload.bytes:
                    try:
                        payload = json.loads(item.payload.bytes)
                    except Exception:
                        payload = {"_raw_len": len(item.payload.bytes)}
                f.write(json.dumps({"type": item.headers.get("type"), "headers": item.headers, "payload": payload}, default=str) + "\n")

    def flush(self, timeout, callback=None):
        return None

    def kill(self):
        return None


def init_sentry(mode: str, environment: str, capture_path: Path | None = None) -> str:
    release = f"cache-breaker@{__version__}"
    common = dict(
        traces_sample_rate=1.0,
        environment=environment,
        release=release,
        # SDK 3.x replaced send_default_pii for AI data: record prompts, tool args and outputs.
        data_collection={"gen_ai": {"inputs": True, "outputs": True}},
        # Sentry Logs: SDK 3.x sends logs by default (no enable flag). Structured logs go
        # through sentry_sdk.logger; stdlib logging records at WARNING+ are forwarded too.
        integrations=[LoggingIntegration(level=logging.WARNING), GoogleGenAIIntegration()],
        _experiments={"agent_setup_complete": True},
    )
    if mode == "off":
        sentry_sdk.init(dsn=None)
        return "off"
    if mode == "local":
        assert capture_path is not None
        capture_path.parent.mkdir(parents=True, exist_ok=True)
        capture_path.touch()
        JsonlCaptureTransport.path = capture_path
        sentry_sdk.init(dsn=LOCAL_DUMMY_DSN, transport=JsonlCaptureTransport, **common)
        return f"local ({capture_path})"
    if not os.environ.get("SENTRY_DSN"):
        load_dotenv()  # fall back to the gitignored .env
    dsn = os.environ.get("SENTRY_DSN")
    if not dsn:
        raise SystemExit("SENTRY_DSN is not set; use --sentry local or --sentry off")
    sentry_sdk.init(dsn=dsn, **common)
    return "real"
