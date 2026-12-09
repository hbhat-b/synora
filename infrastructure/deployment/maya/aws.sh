#!/usr/bin/env bash
# Manage a private AWS EC2 GPU instance running the Synora Maya runtime.
# Commands: create | bootstrap | start | stop | status | tunnel | ssh | destroy
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/common.sh"

REGION="${AWS_REGION:-ap-south-1}"
INSTANCE_TYPE="${SYNORA_AWS_INSTANCE_TYPE:-g6.xlarge}"
DISK_GB="${SYNORA_AWS_DISK_GB:-100}"
NAME="synora-maya-runtime"
STATE_FILE="$STATE_DIR/aws.env"
KEY_FILE="$STATE_DIR/aws-key.pem"
AMI_PARAM="/aws/service/deeplearning/ami/x86_64/base-oss-nvidia-driver-gpu-ubuntu-22.04/latest/ami-id"
SSH_USER="ubuntu"
load_state
AWS=(aws --region "$REGION")

public_ip() {
  "${AWS[@]}" ec2 describe-instances --instance-ids "$INSTANCE_ID" \
    --query 'Reservations[0].Instances[0].PublicIpAddress' --output text
}

create() {
  need aws
  [ -z "${INSTANCE_ID:-}" ] || die "an instance already exists ($INSTANCE_ID); run destroy first"
  local ami ip sg
  ami="$("${AWS[@]}" ssm get-parameter --name "$AMI_PARAM" --query 'Parameter.Value' --output text)"
  ip="$(my_public_ip)"
  echo "Region $REGION · $INSTANCE_TYPE · AMI $ami · SSH allowed only from $ip/32"
  if [ ! -f "$KEY_FILE" ]; then
    "${AWS[@]}" ec2 create-key-pair --key-name "$NAME" --key-type ed25519 \
      --query 'KeyMaterial' --output text > "$KEY_FILE"
    chmod 600 "$KEY_FILE"
  fi
  sg="$("${AWS[@]}" ec2 create-security-group --group-name "$NAME" \
    --description "Synora Maya runtime: SSH from owner only" --query 'GroupId' --output text)"
  "${AWS[@]}" ec2 authorize-security-group-ingress --group-id "$sg" \
    --protocol tcp --port 22 --cidr "$ip/32" >/dev/null
  INSTANCE_ID="$("${AWS[@]}" ec2 run-instances --image-id "$ami" --instance-type "$INSTANCE_TYPE" \
    --key-name "$NAME" --security-group-ids "$sg" \
    --block-device-mappings "DeviceName=/dev/sda1,Ebs={VolumeSize=$DISK_GB,VolumeType=gp3,Encrypted=true}" \
    --metadata-options "HttpTokens=required" \
    --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=$NAME},{Key=app,Value=synora}]" \
    --query 'Instances[0].InstanceId' --output text)"
  save_state INSTANCE_ID "$INSTANCE_ID"
  save_state SECURITY_GROUP "$sg"
  echo "Launched $INSTANCE_ID; waiting until running"
  "${AWS[@]}" ec2 wait instance-running --instance-ids "$INSTANCE_ID"
  echo "Running at $(public_ip). Next: $0 bootstrap"
}

allow_current_ip() {
  local ip
  ip="$(my_public_ip)"
  "${AWS[@]}" ec2 authorize-security-group-ingress --group-id "$SECURITY_GROUP" \
    --protocol tcp --port 22 --cidr "$ip/32" >/dev/null 2>&1 || true
}

case "${1:-}" in
  create) create ;;
  bootstrap) allow_current_ip; upload_and_bootstrap "$SSH_USER" "$(public_ip)" "$KEY_FILE" ;;
  start)
    "${AWS[@]}" ec2 start-instances --instance-ids "$INSTANCE_ID" >/dev/null
    "${AWS[@]}" ec2 wait instance-running --instance-ids "$INSTANCE_ID"
    allow_current_ip
    echo "Started at $(public_ip). The runtime container restarts automatically. Next: $0 tunnel" ;;
  stop)
    "${AWS[@]}" ec2 stop-instances --instance-ids "$INSTANCE_ID" >/dev/null
    echo "Stopping $INSTANCE_ID. Compute billing stops; the disk is still billed until destroy." ;;
  status)
    "${AWS[@]}" ec2 describe-instances --instance-ids "${INSTANCE_ID:?no instance; run create}" \
      --query 'Reservations[0].Instances[0].[InstanceId,InstanceType,State.Name,PublicIpAddress]' --output text ;;
  tunnel) allow_current_ip; open_tunnel "$SSH_USER" "$(public_ip)" "$KEY_FILE" ;;
  ssh) allow_current_ip; ssh -i "$KEY_FILE" "$SSH_USER@$(public_ip)" ;;
  destroy)
    read -r -p "Terminate $INSTANCE_ID and delete its disk, key pair and security group? [y/N] " answer
    [ "$answer" = "y" ] || exit 0
    "${AWS[@]}" ec2 terminate-instances --instance-ids "$INSTANCE_ID" >/dev/null
    "${AWS[@]}" ec2 wait instance-terminated --instance-ids "$INSTANCE_ID"
    "${AWS[@]}" ec2 delete-security-group --group-id "$SECURITY_GROUP"
    "${AWS[@]}" ec2 delete-key-pair --key-name "$NAME"
    rm -f "$STATE_FILE" "$KEY_FILE"
    echo "All AWS resources for the Synora Maya runtime were removed." ;;
  *) echo "Usage: $0 create|bootstrap|start|stop|status|tunnel|ssh|destroy"; exit 1 ;;
esac
