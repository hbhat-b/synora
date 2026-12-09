#!/usr/bin/env bash
# Developer entry point for the Synora backend on Linux, macOS and WSL2.
set -euo pipefail

BACKEND_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PATH="$HOME/.local/bin:$PATH"
export UV_PROJECT_ENVIRONMENT="${UV_PROJECT_ENVIRONMENT:-$HOME/.venvs/synora-backend}"
export UV_LINK_MODE=copy
cd "$BACKEND_DIR"

usage() {
  cat <<'EOF'
Usage: scripts/dev.sh <command> [args]

  sync        Install backend dependencies (CPU ML stack included)
  migrate     Apply database migrations
  api         Run the API on http://localhost:8100 with reload
  worker      Run a Celery worker for all queues
  stop        Stop the local API and worker processes
  test        Run unit tests (pass extra pytest args)
  test-all    Run unit and integration tests
  lint        Ruff lint and format check
  typecheck   Mypy strict type checking
  run         Run an arbitrary command inside the backend environment
EOF
}

command="${1:-}"
shift || true

case "$command" in
  sync) uv sync --python 3.12 --extra ml "$@" ;;
  migrate) uv run alembic upgrade head ;;
  api) WATCHFILES_FORCE_POLLING=true uv run uvicorn app.main:app --host 0.0.0.0 --port 8100 --reload "$@" ;;
  worker)
    uv run celery -A app.workers.celery_app worker \
      -Q tts,stt,alignment,audio,video,render,semantic,model -l INFO --concurrency 2 "$@" ;;
  stop)
    for pattern in "celery -A app.workers.celery_app" "uvicorn app.main:app --host 0.0.0.0 --port 8100"; do
      pkill -f "$pattern" || true
      sleep 3
      pkill -9 -f "$pattern" || true
    done ;;
  test) uv run pytest -m "not integration and not model and not gpu" "$@" ;;
  test-all) uv run pytest -m "not gpu" "$@" ;;
  lint) uv run ruff check . && uv run ruff format --check . ;;
  typecheck) uv run mypy app ;;
  run) uv run "$@" ;;
  *) usage; exit 1 ;;
esac
