#!/usr/bin/env bash
# Plesk "Deploy actions" for rag-chatbot.
# Runs on every git deploy. Idempotent and safe to re-run.
#
# Usage in Plesk (Deployment settings > Deploy actions):
#   bash deploy.sh
# Override defaults, e.g.:  bash deploy.sh  # or set APP_DIR=...

set -euo pipefail

# Derive the app dir from this script's location so it works no matter
# where Plesk clones the repo (e.g. /var/www/vhosts/<domain>/<repo>).
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="${APP_DIR:-$SCRIPT_DIR}"
PYTHON="${PYTHON:-/usr/bin/python3}"

if [ ! -d "$APP_DIR" ]; then
  echo "ERROR: APP_DIR '$APP_DIR' does not exist" >&2
  exit 1
fi

cd "$APP_DIR"

echo "==> Deploying to $APP_DIR"

# 1) Python virtualenv (created once)
if [ ! -x "$APP_DIR/venv/bin/python" ]; then
  echo "==> Creating virtualenv"
  "$PYTHON" -m venv venv
fi

# 2) Dependencies (first run is slow: chromadb pulls onnxruntime)
echo "==> Installing dependencies"
./venv/bin/pip install -q -U pip
./venv/bin/pip install -q -r requirements.txt

# 3) Writable data dir (SQLite DB, Chroma, uploads)
mkdir -p data

# 4) .env bootstrap — NEVER overwrite an existing .env (it holds secrets)
if [ ! -f .env ]; then
  echo "WARNING: no .env found; copying .env.example." >&2
  echo "         Set real SECRET_KEY + OAuth/API values before starting." >&2
  cp .env.example .env
fi

# 5) Restart the app service (see deploy/rag-chat.service).
# Plesk deploy actions run as the site user, who may lack systemd rights.
if systemctl list-unit-files rag-chat.service >/dev/null 2>&1; then
  if systemctl restart rag-chat >/dev/null 2>&1; then
    echo "==> Restarted rag-chat"
  else
    echo "WARNING: could not restart rag-chat (site user lacks systemd rights). Restart manually: sudo systemctl restart rag-chat" >&2
  fi
else
  echo "WARNING: rag-chat systemd unit not found; skipping restart." >&2
fi

echo "==> Deploy complete"
