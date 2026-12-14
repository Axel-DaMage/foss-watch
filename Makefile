.PHONY: setup lint format check test scan services rea-apk

setup:
	uv sync

lint:
	uv run ruff check tools tests

format:
	uv run ruff format tools tests

check:
	uv run python -m compileall -q tools
	uv run ruff check tools tests
	uv run pytest -q

test:
	uv run pytest -q

scan:
	uv run python tools/ble_probe.py scan

services:
	@test -n "$$WATCH_ADDRESS" || (echo "Set WATCH_ADDRESS locally first; never commit it" >&2; exit 2)
	uv run python tools/ble_probe.py services --address "$$WATCH_ADDRESS"

rea-apk:
	./scripts/rea inspect-android-package artifacts/apks/extracted/com.yue.smartwear.complex.android.apk --detail summary --evidence_output artifacts/rea-evidence/doufit-android-package.reabundle --format json
