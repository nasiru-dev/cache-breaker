#!/usr/bin/env python3
"""Send one verification error to Sentry through the app's own Sentry setup.

Runs the experiment harness entry point (cache_breaker.experiment) with the same
init_sentry() the agent runs use, inside an instrumented session span, and raises a
deliberately identifiable exception there. Needs SENTRY_DSN (environment or .env).
No OpenAI calls are made.

  .venv/bin/python scripts/verify_sentry.py
"""

from __future__ import annotations

import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import sentry_sdk  # noqa: E402

from cache_breaker import experiment  # noqa: E402,F401  (the app's entry point / init path)
from cache_breaker.envfile import load_dotenv  # noqa: E402
from cache_breaker.instrumentation import init_sentry  # noqa: E402


class SentryVerificationError(Exception):
    """Raised on purpose to verify that errors reach Sentry."""


def main() -> int:
    load_dotenv()
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    message = f"Sentry test error {stamp}"
    init_sentry("real", "verification")
    sentry_sdk.set_tag("cache_breaker.verification", "true")
    with sentry_sdk.start_span(name="verification_session", attributes={"sentry.op": "function"}) as span:
        trace_id = span.trace_id
        sentry_sdk.logger.warning(
            "cache_breaker verification run starting message={message}", attributes={"message": message}
        )
        try:
            raise SentryVerificationError(message)
        except SentryVerificationError:
            event_id = sentry_sdk.capture_exception()
    sentry_sdk.flush(timeout=10)
    time.sleep(1)
    print(f"sent: {message}")
    print(f"event_id: {event_id}")
    print(f"trace_id: {trace_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
