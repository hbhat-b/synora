#!/usr/bin/env bash
# Deploy, inspect or stop the Synora Maya runtime on Modal.
# Commands: deploy | stop | logs | env
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/common.sh"

APP="synora-maya-runtime"
MODAL_BIN="${MODAL_BIN:-modal}"
command -v "$MODAL_BIN" >/dev/null || die "modal CLI not found (see docs/deployment/maya-gpu-modal.md)"

print_env() {
  echo
  echo "Add these to Synora's .env (use the URL printed by the deploy above):"
  echo "  SYNORA_MAYA_RUNTIME_URL=https://<your-workspace>--${APP}-runtime.modal.run"
  echo "  SYNORA_MAYA_RUNTIME_TOKEN=$(runtime_token)"
  echo "  SYNORA_RUNTIME_TIMEOUT_SECONDS=900"
}

case "${1:-}" in
  deploy)
    echo "Storing the runtime token as Modal secret 'synora-maya'"
    "$MODAL_BIN" secret create synora-maya "SYNORA_RUNTIME_TOKEN=$(runtime_token)" --force >/dev/null
    echo "Deploying (the first build installs PyTorch and Maya and takes 10-20 minutes)"
    (cd "$RUNTIME_SRC" && "$MODAL_BIN" deploy modal_app.py)
    print_env ;;
  stop)
    "$MODAL_BIN" app stop "$APP"
    echo "Stopped. Nothing runs or bills until you deploy again." ;;
  logs) "$MODAL_BIN" app logs "$APP" ;;
  env) print_env ;;
  *) echo "Usage: $0 deploy|stop|logs|env"; exit 1 ;;
esac
