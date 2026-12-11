# Running Maya 2 Native on Modal (serverless GPU)

Modal runs the Synora Maya runtime on an NVIDIA GPU only while Synora is using it and shuts it
down when idle. Synora itself keeps running on your laptop.

```
Synora (laptop) ──HTTPS + bearer token──▶ Modal web endpoint ──▶ L4 GPU container (scales to zero)
                                                                  └─ model weights in a Modal Volume
```

## Cost (from modal.com/pricing — check the current page)
| GPU | Price | Notes |
|---|---|---|
| **L4** (default) | $0.000206/s ≈ $0.74/hour | 24 GB, recommended |
| A10 | $0.000275/s ≈ $0.99/hour | 24 GB |

- The Starter plan includes **$30 of compute per month** (about 40 L4-hours).
- You pay per second while a container runs: during generation **and** the idle window after it
  (5 minutes by default; set `SYNORA_MODAL_IDLE_SECONDS=60` before deploying to shorten it).
- Modal requires a payment method on file before GPUs can be used.
- Synora asks the runtime for its voice list at most once per hour, and listing voices does not
  load the model, so browsing Synora does not keep a GPU busy.

## 1. Account and spending limit
1. Sign up at **https://modal.com** and add a payment method (required for GPUs).
2. Open your workspace **Settings → Usage / Billing** and set a **workspace budget** (spend limit)
   equal to the free credit, e.g. **$30**, so usage stops instead of charging your card.
   Menu names can change; look for *Budget* or *Spend limit*.

## 2. Install the Modal CLI (in Ubuntu)
```bash
python3 -m venv ~/.venvs/modal
~/.venvs/modal/bin/pip install modal
echo 'export PATH="$HOME/.venvs/modal/bin:$PATH"' >> ~/.bashrc && source ~/.bashrc
modal setup        # opens a browser to link the CLI to your Modal account
```

## 3. Deploy the Maya runtime
```bash
cd "/mnt/d/My Projects/synora"
infrastructure/deployment/maya/modal.sh deploy
```
This stores a random access token as the Modal secret `synora-maya`, builds the image (first time
10–20 minutes) and deploys. The output ends with a URL like
`https://<your-workspace>--synora-maya-runtime-runtime.modal.run`.

Options (set before `deploy`): `SYNORA_MODAL_GPU=A10`, `SYNORA_MODAL_IDLE_SECONDS=60`.

## 4. Connect Synora
Add to Synora's `.env` (the deploy command prints the token line for you):
```
SYNORA_MAYA_RUNTIME_URL=https://<your-workspace>--synora-maya-runtime-runtime.modal.run
SYNORA_MAYA_RUNTIME_TOKEN=<printed token>
SYNORA_RUNTIME_TIMEOUT_SECONDS=900
```
Restart Synora: `scripts/dev-down.sh && scripts/dev-up.sh`. In **Model Manager**, *Maya 2 Native*
shows **available**.

## 5. First generation
The first synthesis downloads the Maya weights (several GB) into the Modal Volume
`synora-maya-models` and loads the model — expect several minutes. Later cold starts reuse the
cached weights; while the container is warm, generation is fast.

In **Text to Speech** choose *Maya 2 Native*, a language (Kannada, Tamil, Hindi, …) and a voice.

## Everyday commands
```bash
infrastructure/deployment/maya/modal.sh logs    # live runtime logs
infrastructure/deployment/maya/modal.sh stop    # remove the deployment (no further billing)
infrastructure/deployment/maya/modal.sh env     # reprint the .env lines
```

## Security and privacy
- Every request needs the bearer token (`.local/maya/runtime-token`, git-ignored, also stored as
  the Modal secret). Requests without it are rejected.
- `max_containers=1` caps concurrent GPUs at one, so costs cannot multiply.
- Scripts and voice references are processed on Modal's infrastructure (a third party). For
  sensitive enterprise material, prefer a GPU server in your own AWS or Azure account.

## Troubleshooting
| Problem | Fix |
|---|---|
| Deploy fails asking for a payment method | Add a card in Modal billing settings. |
| Synora shows "Maya runtime unreachable" | Check the URL and token in `.env`, restart Synora, then wait up to a minute (Synora rechecks failures every 60 seconds). |
| First generation times out | Weights still downloading; check `modal.sh logs`, then retry. |
| Costs higher than expected | Lower `SYNORA_MODAL_IDLE_SECONDS` and redeploy; stop the app when not in use. |

Validated locally against Modal 1.7.0 (the app definition imports cleanly); not yet run on a
Modal account by the Synora project.
