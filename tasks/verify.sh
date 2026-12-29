#!/usr/bin/env bash
# Wrapper for tasks/verify (Python). From repo root:
#   ./tasks/verify.sh --task 10
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec uv run python "$ROOT/tasks/verify" "$@"