#!/usr/bin/env bash
# Real run: N (default 10) sessions x 8 turns per variant. Needs SENTRY_DSN and OPENAI_API_KEY.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${SENTRY_DSN:?set SENTRY_DSN}"; : "${OPENAI_API_KEY:?set OPENAI_API_KEY}"
.venv/bin/python -m cache_breaker.experiment --sessions "${1:-10}" --label full
.venv/bin/python -m cache_breaker.report --latest
