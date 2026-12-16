PY=.venv/bin/python

.PHONY: setup mock smoke experiment report

setup:
	python3 -m venv .venv && .venv/bin/pip install -r requirements.lock.txt

mock:            ## no keys needed; MOCK data, Sentry captured locally and verified
	$(PY) -m cache_breaker.experiment --mock --sessions 3
	$(PY) -m cache_breaker.verify_spans $$(ls -d results/mock/*/ | tail -1)
	$(PY) -m cache_breaker.report --latest --mock

smoke:           ## real: 1 session per variant
	$(PY) -m cache_breaker.experiment --sessions 1 --label smoke
	$(PY) -m cache_breaker.report --latest

experiment:      ## real: 10 sessions per variant
	$(PY) -m cache_breaker.experiment --sessions 10 --label full
	$(PY) -m cache_breaker.report --latest
