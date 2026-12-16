#!/usr/bin/env bash
# Real run: N (default 10) sessions x 8 turns per variant. Provider: gemini (default) or openai.
set -euo pipefail
cd "$(dirname "$0")/.."
PROVIDER="${1:-gemini}"
N="${2:-10}"
.venv/bin/python -m cache_breaker.experiment --provider "$PROVIDER" --sessions "$N" --sentry real --label full
.venv/bin/python -m cache_breaker.report --latest
