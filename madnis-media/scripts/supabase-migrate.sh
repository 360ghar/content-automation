#!/usr/bin/env bash
set -euo pipefail

command_name="${1:-}"

case "${command_name}" in
  up)
    shift
    supabase db push "$@"
    ;;
  status)
    shift
    supabase migration list "$@"
    ;;
  create)
    shift
    if [ $# -lt 1 ]; then
      echo "usage: scripts/supabase-migrate.sh create <migration_name>" >&2
      exit 1
    fi
    supabase migration new "$1"
    ;;
  reset)
    shift
    supabase db reset "$@"
    ;;
  *)
    echo "usage: scripts/supabase-migrate.sh <up|status|create|reset> [args...]" >&2
    exit 1
    ;;
esac
