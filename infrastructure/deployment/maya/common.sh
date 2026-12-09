#!/usr/bin/env bash
# Shared helpers for the AWS and Azure Maya runtime scripts. Sourced, not executed.

MAYA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$MAYA_DIR/../../.." && pwd)"
STATE_DIR="$REPO_ROOT/.local/maya"
RUNTIME_SRC="$REPO_ROOT/backend/runtimes/maya"
mkdir -p "$STATE_DIR"
chmod 700 "$STATE_DIR"

die() { echo "error: $*" >&2; exit 1; }
need() { command -v "$1" >/dev/null || die "'$1' is required (see the guide)"; }

my_public_ip() {
  curl -fs https://checkip.amazonaws.com | tr -d '[:space:]'
}

runtime_token() {
  local file="$STATE_DIR/runtime-token"
  if [ ! -s "$file" ]; then
    python3 -c "import secrets; print(secrets.token_urlsafe(32))" > "$file"
    chmod 600 "$file"
  fi
  cat "$file"
}

upload_and_bootstrap() {
  local user="$1" host="$2" key="$3"
  local ssh_opts=(-i "$key" -o StrictHostKeyChecking=accept-new -o ConnectTimeout=20)
  echo "Waiting for SSH on $host"
  for _ in $(seq 1 60); do
    ssh "${ssh_opts[@]}" "$user@$host" true 2>/dev/null && break
    sleep 5
  done
  ssh "${ssh_opts[@]}" "$user@$host" "mkdir -p ~/synora-maya"
  scp "${ssh_opts[@]}" "$RUNTIME_SRC/server.py" "$RUNTIME_SRC/voices.py" "$RUNTIME_SRC/Dockerfile" \
    "$MAYA_DIR/bootstrap-host.sh" "$user@$host:~/synora-maya/"
  ssh "${ssh_opts[@]}" "$user@$host" \
    "SYNORA_RUNTIME_TOKEN='$(runtime_token)' bash ~/synora-maya/bootstrap-host.sh ~/synora-maya"
}

open_tunnel() {
  local user="$1" host="$2" key="$3"
  echo "Tunnel: localhost:8200 -> $host:127.0.0.1:8200 (Ctrl+C to close)"
  echo "Set in .env:  SYNORA_MAYA_RUNTIME_URL=http://localhost:8200"
  echo "              SYNORA_MAYA_RUNTIME_TOKEN=$(runtime_token)"
  ssh -i "$key" -o StrictHostKeyChecking=accept-new -o ServerAliveInterval=30 \
    -N -L 8200:127.0.0.1:8200 "$user@$host"
}

save_state() { printf '%s=%q\n' "$1" "$2" >> "$STATE_FILE"; }
load_state() { [ -f "$STATE_FILE" ] && . "$STATE_FILE" || true; }
