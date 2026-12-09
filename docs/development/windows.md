# Developing on Windows

Windows 11 **Smart App Control** blocks unsigned native Python extensions (PyTorch, psycopg,
SQLAlchemy accelerators) and shows a notification for every blocked file. Turning Smart App Control
off cannot be undone without reinstalling Windows, so Synora runs its Python backend inside WSL2.

## One-time setup
1. Open Ubuntu (`wsl -d Ubuntu`) and install system packages:
   ```bash
   sudo apt update && sudo apt install -y python3 python3-venv python3-dev build-essential \
     curl git ffmpeg espeak-ng
   ```
2. Install uv: `curl -LsSf https://astral.sh/uv/install.sh | sh`
3. Docker must be available inside WSL (Docker Engine or Docker Desktop's WSL integration).

## Daily use
From an Ubuntu shell:
```bash
cd "/mnt/d/My Projects/synora"
docker compose --profile infra up -d
backend/scripts/dev.sh api       # http://localhost:8100, reachable from Windows
backend/scripts/dev.sh worker    # in a second terminal
```
From Windows PowerShell, prefix commands with `wsl -d Ubuntu -- bash`. From Git Bash, also set
`MSYS_NO_PATHCONV=1` so paths are not rewritten.

The backend virtual environment lives at `~/.venvs/synora-backend` inside Linux. Never create a
`.venv` inside `backend/` on the Windows side; loading it triggers Smart App Control blocks.

## Frontend
Next.js and Tailwind also ship unsigned native binaries, so the frontend runs in WSL as well.
Install Node.js into your home directory (no sudo) from https://nodejs.org/dist/ and add
`~/.local/node/bin` to `PATH`, then:
```bash
cd "/mnt/d/My Projects/synora/frontend"
npm install
npm run dev:wsl   # http://localhost:3100, webpack with polling so Windows edits hot-reload
```
Turbopack (`npm run dev`) does not see file changes made from Windows on `/mnt/*` drives.

Ports: the API uses 8100 and the UI 3100 to avoid clashing with other local projects on 8000/3000.
