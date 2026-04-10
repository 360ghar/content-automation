#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../apps/backend"

exec uv run --locked --extra dev pytest tests/test_migration_contracts.py
