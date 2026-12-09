#!/usr/bin/env bash
# Start the full Synora development stack (Linux, macOS or WSL2).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOGS="$ROOT/.local/logs"
mkdir -p "$LOGS"
export PATH="$HOME/.local/bin:$HOME/.local/node/bin:$PATH"
cd "$ROOT"

if [ ! -f .env ]; then
  echo "Creating .env with freshly generated secrets"
  secret=$(python3 -c "import secrets; print(secrets.token_urlsafe(48))")
  password=$(python3 -c "import secrets; print(secrets.token_urlsafe(24))")
  sed -e "s|^SYNORA_SECRET_KEY=.*|SYNORA_SECRET_KEY=$secret|" \
      -e "s|^SYNORA_POSTGRES_PASSWORD=.*|SYNORA_POSTGRES_PASSWORD=$password|" \
      -e "s|CHANGE_ME|$password|g" .env.example > .env
fi

for tool in docker uv node ffmpeg; do
  command -v "$tool" >/dev/null || { echo "Missing prerequisite: $tool (see docs/development/running.md)"; exit 1; }
done

echo "Starting PostgreSQL and Redis"
docker compose --profile infra up -d
for _ in $(seq 1 60); do
  docker compose exec -T synora-postgres pg_isready -U synora -d synora >/dev/null 2>&1 && break
  sleep 1
done

echo "Installing dependencies and applying migrations"
backend/scripts/dev.sh sync >"$LOGS/sync.log" 2>&1
backend/scripts/dev.sh migrate >"$LOGS/migrate.log" 2>&1
(cd frontend && [ -d node_modules ] || npm install --no-audit --no-fund >"$LOGS/npm.log" 2>&1)

backend/scripts/dev.sh stop >/dev/null 2>&1 || true
pkill -f "next dev" >/dev/null 2>&1 || true
pkill -f "next-server" >/dev/null 2>&1 || true
setsid nohup backend/scripts/dev.sh api >"$LOGS/api.log" 2>&1 </dev/null &
setsid nohup backend/scripts/dev.sh worker >"$LOGS/worker.log" 2>&1 </dev/null &
(cd frontend && setsid nohup npm run dev:wsl >"$LOGS/frontend.log" 2>&1 </dev/null &)

echo "Waiting for services"
for _ in $(seq 1 90); do
  curl -fs http://localhost:8100/api/v1/health >/dev/null 2>&1 && \
    curl -fs -o /dev/null http://localhost:3100/auth/sign-in 2>/dev/null && break
  sleep 2
done
echo
echo "Synora is running:"
echo "  App        http://localhost:3100"
echo "  API docs   http://localhost:8100/api/docs"
echo "  Logs       $LOGS"
echo "Stop with: scripts/dev-down.sh"
