#!/usr/bin/env bash
# Real smoke run: 1 session per variant. Provider: gemini (default) or openai.
# Needs SENTRY_DSN (env or .env) and GEMINI_API_KEY / OPENAI_API_KEY (env or .env).
set -euo pipefail
cd "$(dirname "$0")/.."
PROVIDER="${1:-gemini}"
.venv/bin/python -m cache_breaker.experiment --provider "$PROVIDER" --sessions 1 --sentry real --label smoke
RUN=$(ls -d results/real/*/ | tail -1)
.venv/bin/python -m cache_breaker.report "$RUN"
