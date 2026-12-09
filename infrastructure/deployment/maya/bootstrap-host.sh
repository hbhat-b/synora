#!/usr/bin/env bash
# Runs ON the GPU VM. Installs Docker + NVIDIA container runtime if needed, builds the
# Synora Maya runtime image and starts it bound to 127.0.0.1:8200 (reachable only via SSH tunnel).
# Usage: SYNORA_RUNTIME_TOKEN=... bash bootstrap-host.sh /path/to/maya-runtime-dir
set -euo pipefail

RUNTIME_DIR="${1:?path to the uploaded backend/runtimes/maya directory}"
: "${SYNORA_RUNTIME_TOKEN:?set SYNORA_RUNTIME_TOKEN (at least 24 characters)}"
MAX_SEATS="${SYNORA_MAYA_MAX_SEATS:-4}"
IMAGE="synora/maya-runtime:latest"
CACHE_DIR="/opt/synora/models"

log() { printf '\n==> %s\n' "$*"; }

log "Checking NVIDIA driver"
if ! command -v nvidia-smi >/dev/null || ! nvidia-smi >/dev/null 2>&1; then
  echo "nvidia-smi is not working. Install the NVIDIA driver (see the guide) and rerun." >&2
  exit 1
fi
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader

if ! command -v docker >/dev/null; then
  log "Installing Docker Engine"
  sudo apt-get update -y
  sudo apt-get install -y ca-certificates curl
  sudo install -m 0755 -d /etc/apt/keyrings
  sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  codename="$(. /etc/os-release && echo "$VERSION_CODENAME")"
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $codename stable" \
    | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
  sudo apt-get update -y
  sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin
fi

if ! command -v nvidia-ctk >/dev/null; then
  log "Installing NVIDIA Container Toolkit"
  curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey \
    | sudo gpg --dearmor --yes -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
  curl -fsSL https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list \
    | sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' \
    | sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list >/dev/null
  sudo apt-get update -y
  sudo apt-get install -y nvidia-container-toolkit
fi
sudo nvidia-ctk runtime configure --runtime=docker >/dev/null
sudo systemctl restart docker

log "Verifying GPU access from containers"
sudo docker run --rm --gpus all nvidia/cuda:12.8.1-base-ubuntu24.04 nvidia-smi -L

log "Building the Synora Maya runtime image (first build downloads several GB)"
sudo docker build -t "$IMAGE" "$RUNTIME_DIR"

log "Starting the runtime on 127.0.0.1:8200"
sudo mkdir -p "$CACHE_DIR"
sudo chown 10001:10001 "$CACHE_DIR"
sudo docker rm -f synora-maya-runtime >/dev/null 2>&1 || true
sudo docker run -d --name synora-maya-runtime --restart unless-stopped --gpus all \
  -p 127.0.0.1:8200:8200 \
  -e SYNORA_RUNTIME_TOKEN="$SYNORA_RUNTIME_TOKEN" \
  -e SYNORA_MAYA_MAX_SEATS="$MAX_SEATS" \
  -e HF_HOME=/models/huggingface \
  -v "$CACHE_DIR:/models" \
  "$IMAGE"

log "Waiting for the runtime health check"
for _ in $(seq 1 60); do
  curl -fs http://127.0.0.1:8200/health >/dev/null && break
  sleep 2
done
curl -fs http://127.0.0.1:8200/health && echo
echo "The model loads on the first /v1/info or synthesis request (weights download to $CACHE_DIR)."
