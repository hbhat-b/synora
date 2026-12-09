# Running Synora locally

These steps run the complete stack: PostgreSQL and Redis (Docker), the FastAPI backend, the
Celery worker, and the Next.js frontend. On Windows everything runs inside WSL2 Ubuntu.

## 1. One-time prerequisites

### Windows: open Ubuntu
Press the Windows key, type **Ubuntu**, open it (or run `wsl -d Ubuntu` in any terminal).
All commands below are typed in that Ubuntu terminal.

### System packages
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-dev build-essential curl git ffmpeg espeak-ng
```

### Docker
Docker must work inside Ubuntu without `sudo`. Check with:
```bash
docker ps
```
If this fails, install Docker Desktop with WSL integration enabled, or Docker Engine in Ubuntu.

### uv (Python package manager)
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### Node.js (installed in your home folder, no sudo)
```bash
cd /tmp
curl -fLO https://nodejs.org/dist/v26.14.0/node-v26.14.0-linux-x64.tar.xz
mkdir -p ~/.local/node && tar -xJf node-v26.14.0-linux-x64.tar.xz -C ~/.local/node --strip-components=1
echo 'export PATH="$HOME/.local/bin:$HOME/.local/node/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
node --version
```

## 2. Start Synora
```bash
cd "/mnt/d/My Projects/synora"
scripts/dev-up.sh
```
The script:
1. creates `.env` with generated secrets if it does not exist,
2. starts PostgreSQL (port 5433) and Redis (port 6380) in Docker,
3. installs backend and frontend dependencies (first run takes several minutes),
4. applies database migrations,
5. starts the API (port 8100), the background worker and the web app (port 3100).

Logs are written to `.local/logs/` (`api.log`, `worker.log`, `frontend.log`).

The first page load compiles the app and can take up to a minute.

## 3. Use the application
1. Open **http://localhost:3100** in your browser.
2. On first run choose **Set up a deployment** and create the owner account
   (public registration closes after this).
3. Open **Model Manager** and install the models you need:
   - *Kokoro 82M* — text-to-speech on CPU
   - *Faster Whisper small* — speech-to-text
   - *Multilingual MiniLM* — semantic matching for Intelligent Sync
   Models download only when you press Install.
4. Try the core workflow:
   - **Text to Speech** → write a script → Generate narration → download WAV/MP3.
   - **Pronunciation** → add terms such as `UPI → U. P. I.` and test them.
   - **Speech to Text** → upload audio or video → Transcribe → export SRT/VTT.
   - **Video Studio** → choose a project → create a timeline from a video → mute the original
     audio, add narration from the media bin → Export MP4.
   - **Intelligent Sync** → choose project, original video and new narration → Analyze and map →
     review confidence per scene → Approve → Render synchronized video.
   - **Subtitle Studio** → generate captions from a narration or transcript → edit → export.

API documentation: **http://localhost:8100/api/docs**

## 4. Stop Synora
```bash
scripts/dev-down.sh          # stops API, worker and web app
scripts/dev-down.sh --all    # also stops PostgreSQL and Redis
```
Data (database, uploaded media, models) is kept between runs.

## 5. Tests and quality checks
```bash
backend/scripts/dev.sh test-all        # backend unit + integration tests
backend/scripts/dev.sh lint
backend/scripts/dev.sh typecheck
cd frontend && npm test && npm run lint && npm run typecheck
SYNORA_E2E_EMAIL=you@example.com SYNORA_E2E_PASSWORD='...' \
  SYNORA_E2E_BASE_URL=http://localhost:3100 npx playwright test   # browser tests
python3 scripts/check_file_lengths.py && python3 scripts/check_attribution.py
```
Playwright needs Chromium: `npx playwright install chromium-headless-shell`.

## Troubleshooting
| Symptom | Fix |
|---|---|
| Page at :3100 shows another app | Port 3100 must be free; check `ss -ltnp | grep 3100`. |
| "Synora API unreachable" | Check `.local/logs/api.log`; ensure Docker containers are up (`docker compose ps`). |
| Jobs stay queued | The worker is not running; check `.local/logs/worker.log`. |
| Edits on Windows not picked up | Use `npm run dev:wsl` (polling); the scripts already do this. |
| Windows "blocked" notifications | Do not run Python or Node natively on Windows; use Ubuntu as described. |
| Maya 2 unavailable | Requires a Linux machine with an NVIDIA GPU; see `backend/runtimes/maya/README.md`. |
