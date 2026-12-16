#!/usr/bin/env bash
# Real run: N (default 10) sessions x 8 turns per variant, variants alternated. Provider: gemini (default) or openai.
set -euo pipefail
cd "$(dirname "$0")/.."
PROVIDER="${1:-gemini}"
N="${2:-10}"
.venv/bin/python -u -m cache_breaker.experiment --provider "$PROVIDER" --sessions "$N" --sentry real --pace-s 5 --label full | tee /tmp/cache_breaker_full.log
RUN=$(ls -d results/real/*-full/ | tail -1)
cp /tmp/cache_breaker_full.log "$RUN/run.log"
.venv/bin/python -m cache_breaker.report "$RUN"
if command -v sentry >/dev/null; then
  sleep 60   # give Sentry time to ingest the spans
  .venv/bin/python -m cache_breaker.verify_sentry_run "$RUN"
fi
