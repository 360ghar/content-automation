#!/usr/bin/env bash
set -euo pipefail

backend_dir="$(cd "$(dirname "$0")/../../apps/backend" && pwd)"
exec uv run --project "${backend_dir}" --locked --extra dev pytest "$@"
