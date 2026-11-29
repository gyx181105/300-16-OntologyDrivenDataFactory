#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
uv sync
uv run python -m compileall -q app infrastructure odge
uv run pytest --tb=short "$@"
