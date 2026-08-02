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
# NB: use bash builtins only — Plesk deploy actions run with a minimal PATH.
SCRIPT_PATH="${BASH_SOURCE[0]}"
if [[ "$SCRIPT_PATH" == */* ]]; then
  SCRIPT_DIR="${SCRIPT_PATH%/*}"
else
  SCRIPT_DIR="$(pwd)"
fi
SCRIPT_DIR="$(cd "$SCRIPT_DIR" && pwd)"

APP_DIR="${APP_DIR:-$SCRIPT_DIR}"
PYTHON="${PYTHON:-}"

if [ ! -d "$APP_DIR" ]; then
  echo "ERROR: APP_DIR '$APP_DIR' does not exist" >&2
  exit 1
fi

cd "$APP_DIR"

# 0) If the deployed dir is a git checkout, pull latest so code and this
#    script always match the repo (makes deploy self-healing).
if [ -d "$APP_DIR/.git" ]; then
  echo "==> Pulling latest code"
  (cd "$APP_DIR" && git pull --ff-only) \
    || echo "WARNING: git pull failed; continuing with current files." >&2
fi

echo "==> Deploying to $APP_DIR"

# --- venv + dependencies -----------------------------------------------------
# Plesk's deploy action shell is chrooted/minimal and often cannot run python.
# If the venv already exists, reuse it; otherwise try to create it, and if we
# truly cannot (no python reachable), warn and continue so deploys don't fail.
VENV_PY="$APP_DIR/venv/bin/python"
VENV_PIP="$APP_DIR/venv/bin/pip"
SKIP_PY=""

if [ -x "$VENV_PY" ]; then
  echo "==> Using existing venv"
  PYTHON="$VENV_PY"
elif [ -z "$PYTHON" ]; then
  for cand in \
    /usr/local/bin/python3 \
    /usr/bin/python3 \
    /usr/bin/python3.12 \
    /usr/bin/python3.11 \
    /opt/plesk/python/3.12/bin/python3 \
    /opt/plesk/python/3.11/bin/python3; do
    if [ -x "$cand" ]; then
      PYTHON="$cand"
      break
    fi
  done
  if [ -z "$PYTHON" ]; then
    echo "WARNING: no python3 reachable and no venv yet." >&2
    echo "         Run once manually: sudo -u dhiman PYTHON=/usr/bin/python3 bash deploy.sh" >&2
    SKIP_PY=1
  fi
fi

if [ -z "$SKIP_PY" ]; then
  if [ ! -x "$VENV_PY" ]; then
    echo "==> Creating virtualenv with $PYTHON"
    "$PYTHON" -m venv venv
  fi
  echo "==> Installing dependencies"
  "$VENV_PIP" install -q -U pip
  "$VENV_PIP" install -q -r requirements.txt
else
  echo "WARNING: skipping venv + pip install (see above)." >&2
fi

# 3) Writable data dir (SQLite DB, Chroma, uploads)
mkdir -p data

# 4) .env bootstrap — NEVER overwrite an existing .env (it holds secrets)
if [ ! -f .env ]; then
  echo "WARNING: no .env found; copying .env.example." >&2
  echo "         Set real SECRET_KEY + OAuth/API values before starting." >&2
  cp .env.example .env
fi

# 5) Pre-warm the local embedding model so the first upload does not stall
# (and does not fail) on a ~80 MB one-time download from Hugging Face.
# Only needed when there is no service-level OPENAI_API_KEY to embed with.
if [ -x "$VENV_PY" ] && ! grep -q '^OPENAI_API_KEY=.' .env 2>/dev/null; then
  if [ ! -d "$HOME/.cache/chroma/onnx_models" ]; then
    echo "==> Pre-warming local embedding model (one-time download)"
    "$VENV_PY" -c "from chromadb.utils.embedding_functions import DefaultEmbeddingFunction; DefaultEmbeddingFunction()(['prewarm'])" \
      && echo "==> Embedding model ready" \
      || echo "WARNING: could not pre-warm embedder model; first upload may download it." >&2
  fi
fi

# 6) Restart the app service (see deploy/rag-chat.service).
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
