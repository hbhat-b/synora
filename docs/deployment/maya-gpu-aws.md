# Running Maya 2 Native on AWS

Synora keeps running on your laptop. Only the **Maya runtime** runs on a private AWS GPU server,
reached through an encrypted SSH tunnel. Nothing is exposed to the internet except SSH, and SSH
accepts only your own IP address.

```
Synora on your laptop ──SSH tunnel──▶ EC2 GPU instance (127.0.0.1:8200, Maya runtime in Docker)
```

## Cost (check current prices in the AWS console)
| Instance | GPU | VRAM | Typical on-demand price | Notes |
|---|---|---|---|---|
| **g6.xlarge** (default) | NVIDIA L4 | 24 GB | ~US$0.80/h (us-east-1) | Recommended |
| g5.xlarge | NVIDIA A10G | 24 GB | ~US$1.00/h | Use if g6 is unavailable in your region |
| g4dn.xlarge | NVIDIA T4 | 16 GB | ~US$0.53/h | Not recommended: no native bf16 |

- Compute is billed **only while the instance runs**. `stop` it when you are done.
- The 100 GB encrypted disk costs roughly US$8/month while the instance exists (also when stopped).
- `destroy` removes everything and ends all charges.
- Mumbai (`ap-south-1`, the script default) is closest to India; prices are usually slightly higher.
- Create a **budget alert** in AWS Billing before you start.

## 1. One-time setup on your laptop (in Ubuntu/WSL)
1. Create an AWS account and sign in to the console.
2. **Request GPU quota** — new accounts have none:
   Console → *Service Quotas* → *Amazon EC2* → **Running On-Demand G and VT instances** →
   request **8** (vCPUs) in your region. Approval can take from minutes to a day.
3. Create an access key for the CLI: Console → *IAM* → your user → *Security credentials* →
   *Create access key* (use an IAM user with EC2 and SSM read permissions, not the root account).
4. Install and configure the AWS CLI:
   ```bash
   cd /tmp && curl -fsSL "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o awscliv2.zip
   sudo apt install -y unzip && unzip -q awscliv2.zip && sudo ./aws/install
   aws configure          # paste the access key, secret, region ap-south-1, output json
   aws sts get-caller-identity
   ```

## 2. Create and set up the GPU server
From the Synora folder:
```bash
cd "/mnt/d/My Projects/synora"
infrastructure/deployment/maya/aws.sh create      # launches g6.xlarge with NVIDIA drivers + CUDA
infrastructure/deployment/maya/aws.sh bootstrap   # installs Docker runtime, builds and starts Maya
```
- Uses the AWS *Deep Learning Base OSS Nvidia Driver GPU AMI (Ubuntu 22.04)*, which ships the
  NVIDIA driver, CUDA 12.8 and the NVIDIA container toolkit.
- `bootstrap` takes 15–30 minutes the first time (it builds the image and installs PyTorch).
- Change size or region with environment variables, for example:
  `AWS_REGION=us-east-1 SYNORA_AWS_INSTANCE_TYPE=g5.xlarge infrastructure/deployment/maya/aws.sh create`

## 3. Connect Synora
1. Open the tunnel and leave the terminal open:
   ```bash
   infrastructure/deployment/maya/aws.sh tunnel
   ```
   It prints two lines. Add them to Synora's `.env`:
   ```
   SYNORA_MAYA_RUNTIME_URL=http://localhost:8200
   SYNORA_MAYA_RUNTIME_TOKEN=<printed token>
   ```
2. In another Ubuntu terminal restart Synora: `scripts/dev-down.sh && scripts/dev-up.sh`.
3. Open **Model Manager** → *Maya 2 Native* should show **available**. The first request downloads
   the Maya weights (several GB) onto the server and takes a few minutes.
4. In **Text to Speech**, choose *Maya 2 Native*, a language such as Kannada, and a voice.

## 4. Daily use
```bash
infrastructure/deployment/maya/aws.sh start     # when you need Maya
infrastructure/deployment/maya/aws.sh tunnel    # keep open while working
infrastructure/deployment/maya/aws.sh stop      # when finished (stops compute billing)
infrastructure/deployment/maya/aws.sh status
infrastructure/deployment/maya/aws.sh destroy   # delete everything
```
If your home IP changes, `start`, `tunnel` and `ssh` automatically allow your new IP.

## Security notes
- The runtime listens only on the server's loopback (`127.0.0.1:8200`); the tunnel is the only way in.
- Every runtime request also needs the bearer token stored in `.local/maya/runtime-token` (git-ignored).
- The SSH key is stored in `.local/maya/aws-key.pem` (git-ignored). Keep it private.
- Scripts and voice references you send for cloning are processed on this server in your AWS
  account. Only clone voices you have consent for; Synora still enforces consent records.

## Troubleshooting
| Problem | Fix |
|---|---|
| `VcpuLimitExceeded` / `InsufficientInstanceCapacity` | Quota not approved yet, or try another region / `g5.xlarge`. |
| `bootstrap` says nvidia-smi is not working | Wait two minutes after `create` and rerun `bootstrap`. |
| Model Manager still shows Maya unavailable | Tunnel not open, or `.env` not updated and Synora not restarted. |
| Slow first generation | Weights are downloading on first use; later requests are fast. |

Not yet verified end-to-end by the Synora project (no AWS credentials were used during development).
