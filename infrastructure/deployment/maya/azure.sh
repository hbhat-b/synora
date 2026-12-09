#!/usr/bin/env bash
# Manage a private Azure GPU VM running the Synora Maya runtime.
# Commands: create | bootstrap | start | stop | status | tunnel | ssh | destroy
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/common.sh"

LOCATION="${AZURE_LOCATION:-centralindia}"
SIZE="${SYNORA_AZURE_VM_SIZE:-Standard_NC24ads_A100_v4}"
DISK_GB="${SYNORA_AZURE_DISK_GB:-128}"
GROUP="${SYNORA_AZURE_RESOURCE_GROUP:-synora-maya-rg}"
VM="synora-maya-runtime"
IMAGE="Canonical:0001-com-ubuntu-server-jammy:22_04-lts-gen2:latest"
STATE_FILE="$STATE_DIR/azure.env"
KEY_FILE="$STATE_DIR/azure-key"
SSH_USER="synora"
load_state

public_ip() {
  az vm show -d -g "$GROUP" -n "$VM" --query publicIps -o tsv
}

allow_current_ip() {
  local ip
  ip="$(my_public_ip)"
  az network nsg rule create -g "$GROUP" --nsg-name "${VM}NSG" -n allow-ssh-owner --priority 1000 \
    --access Allow --protocol Tcp --direction Inbound --destination-port-ranges 22 \
    --source-address-prefixes "$ip/32" -o none
}

create() {
  need az
  [ -z "${CREATED:-}" ] || die "a VM already exists in $GROUP; run destroy first"
  [ -f "$KEY_FILE" ] || ssh-keygen -t ed25519 -N "" -f "$KEY_FILE" -C synora-maya >/dev/null
  echo "Location $LOCATION · $SIZE · Ubuntu 22.04 · SSH allowed only from $(my_public_ip)/32"
  az group create -n "$GROUP" -l "$LOCATION" --tags app=synora -o none
  az vm create -g "$GROUP" -n "$VM" --image "$IMAGE" --size "$SIZE" \
    --admin-username "$SSH_USER" --ssh-key-values "$KEY_FILE.pub" \
    --os-disk-size-gb "$DISK_GB" --public-ip-sku Standard --nsg-rule NONE \
    --security-type Standard --tags app=synora -o none
  allow_current_ip
  echo "Installing the NVIDIA GPU driver extension (several minutes)"
  az vm extension set -g "$GROUP" --vm-name "$VM" --name NvidiaGpuDriverLinux \
    --publisher Microsoft.HpcCompute --version 1.6 -o none
  az vm restart -g "$GROUP" -n "$VM" -o none
  save_state CREATED yes
  echo "VM ready at $(public_ip). Next: $0 bootstrap"
}

case "${1:-}" in
  create) create ;;
  bootstrap) allow_current_ip; upload_and_bootstrap "$SSH_USER" "$(public_ip)" "$KEY_FILE" ;;
  start)
    az vm start -g "$GROUP" -n "$VM" -o none
    allow_current_ip
    echo "Started at $(public_ip). The runtime container restarts automatically. Next: $0 tunnel" ;;
  stop)
    az vm deallocate -g "$GROUP" -n "$VM" -o none
    echo "Deallocated: compute billing stopped; disks are still billed until destroy." ;;
  status) az vm show -d -g "$GROUP" -n "$VM" --query "[name,hardwareProfile.vmSize,powerState,publicIps]" -o tsv ;;
  tunnel) allow_current_ip; open_tunnel "$SSH_USER" "$(public_ip)" "$KEY_FILE" ;;
  ssh) allow_current_ip; ssh -i "$KEY_FILE" "$SSH_USER@$(public_ip)" ;;
  destroy)
    read -r -p "Delete resource group $GROUP and everything in it? [y/N] " answer
    [ "$answer" = "y" ] || exit 0
    az group delete -n "$GROUP" --yes
    rm -f "$STATE_FILE" "$KEY_FILE" "$KEY_FILE.pub"
    echo "All Azure resources for the Synora Maya runtime were removed." ;;
  *) echo "Usage: $0 create|bootstrap|start|stop|status|tunnel|ssh|destroy"; exit 1 ;;
esac
