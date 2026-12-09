# Running Maya 2 Native on Azure

Same design as the AWS guide: Synora stays on your laptop, the **Maya runtime** runs on a private
Azure GPU VM, reached only through an SSH tunnel from your IP address.

## Choosing a VM size (check prices in the Azure pricing calculator)
Maya needs an NVIDIA GPU with CUDA 12.8 drivers and about 8–9 GB of free GPU memory.

| Size | GPU | VRAM | Driver | Typical price | Suitability |
|---|---|---|---|---|---|
| **Standard_NC24ads_A100_v4** (default) | A100 | 80 GB | CUDA | ~US$3.7/h | Most likely to work; expensive |
| Standard_NC4as_T4_v3 | T4 | 16 GB | CUDA (per Azure docs) | ~US$0.53/h | Cheapest; T4 has no native bf16 — Maya may run slowly or fail |
| Standard_NV36ads_A10_v5 | A10 | 24 GB | GRID | ~US$3.2/h | Azure documents CUDA issues with GRID drivers on A10; not recommended |

Azure's GPU sizes are more expensive than AWS for this workload. If cost matters, the AWS guide
(`g6.xlarge`, NVIDIA L4) is the better option. Microsoft notes that new NC capacity is focused on the
H100 series; A100 availability varies by region.

Billing: compute is charged while the VM runs. `stop` **deallocates** the VM so compute billing
stops; disks are still billed until `destroy`. Set a budget alert in *Cost Management* first.

## 1. One-time setup (in Ubuntu/WSL)
1. Create an Azure account and a subscription.
2. **Request GPU quota:** Portal → *Quotas* → *Compute* → your region (e.g. Central India) →
   request vCPUs for the family you will use (e.g. *Standard NCADSA100v4 Family*: 24, or
   *Standard NCASv3_T4 Family*: 4). Approval can take a day.
3. Install and log in to the Azure CLI:
   ```bash
   curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash
   az login --use-device-code
   az account show
   ```

## 2. Create and set up the GPU VM
```bash
cd "/mnt/d/My Projects/synora"
infrastructure/deployment/maya/azure.sh create       # VM + NVIDIA driver extension (CUDA)
infrastructure/deployment/maya/azure.sh bootstrap    # Docker runtime, builds and starts Maya
```
Change size, region or resource group with environment variables:
```bash
SYNORA_AZURE_VM_SIZE=Standard_NC4as_T4_v3 AZURE_LOCATION=southindia \
  infrastructure/deployment/maya/azure.sh create
```
- The VM uses Ubuntu 22.04 with *Standard* security type so the NVIDIA kernel driver can load.
- The NVIDIA driver is installed by Microsoft's `NvidiaGpuDriverLinux` extension.
- `bootstrap` takes 15–30 minutes the first time.

## 3. Connect Synora
```bash
infrastructure/deployment/maya/azure.sh tunnel     # keep this terminal open
```
Copy the two printed lines into `.env`:
```
SYNORA_MAYA_RUNTIME_URL=http://localhost:8200
SYNORA_MAYA_RUNTIME_TOKEN=<printed token>
```
Restart Synora (`scripts/dev-down.sh && scripts/dev-up.sh`) and check **Model Manager**:
*Maya 2 Native* should be **available**. The first request downloads the weights.

## 4. Daily use
```bash
infrastructure/deployment/maya/azure.sh start
infrastructure/deployment/maya/azure.sh tunnel
infrastructure/deployment/maya/azure.sh stop       # deallocates: compute billing stops
infrastructure/deployment/maya/azure.sh status
infrastructure/deployment/maya/azure.sh destroy    # deletes the whole resource group
```

## Security notes
- Only SSH (port 22) is open, and only from your current IP; the runtime listens on loopback.
- Requests also require the bearer token in `.local/maya/runtime-token` (git-ignored).
- The SSH key lives in `.local/maya/azure-key` (git-ignored).
- Data you send (scripts, voice references) is processed in your own Azure subscription.

## Troubleshooting
| Problem | Fix |
|---|---|
| `QuotaExceeded` / `SkuNotAvailable` | Quota pending, or choose another region or size. |
| `nvidia-smi` fails during bootstrap | Driver extension still installing; wait and rerun `bootstrap`. |
| Maya errors on T4 about bfloat16 | Use the A100 size, or use AWS `g6.xlarge`. |
| Maya still unavailable in Synora | Tunnel not open, `.env` not updated, or Synora not restarted. |

Not yet verified end-to-end by the Synora project (no Azure credentials were used during development).
