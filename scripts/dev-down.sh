#!/usr/bin/env bash
# Stop the Synora development stack. Pass --all to also stop PostgreSQL and Redis.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
backend/scripts/dev.sh stop
pkill -f "next dev" || true
pkill -f "next-server" || true
if [ "${1:-}" = "--all" ]; then
  docker compose --profile infra stop
fi
echo "Synora stopped."
