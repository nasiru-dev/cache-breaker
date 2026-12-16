#!/usr/bin/env bash
# No keys needed. MOCK data only: fake model, simulated prompt cache, Sentry captured locally.
# Usage: scripts/mock.sh [sessions] [gemini|openai]
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
$PY -m cache_breaker.experiment --mock --sessions "${1:-3}" --provider "${2:-gemini}"
RUN=$(ls -d results/mock/*/ | tail -1)
$PY -m cache_breaker.verify_spans "$RUN"
$PY -m cache_breaker.report "$RUN"
