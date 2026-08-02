# Deploying rag-chatbot to a Plesk Linux server

Target domain: `rag-chat.dhimansoft.com` · Deploy dir: `/rag-chat.dhimansoft.com` · Repo: `git@github.com:raahuldhiman-dev/rag-chatbot.git`

## 1. Plesk repository

- **Repository URL**: `git@github.com:raahuldhiman-dev/rag-chatbot.git`
- **Add new deploy key** → paste it into GitHub: repo → **Settings → Deploy keys → Add deploy key**
- **Repository name**: `rag-chatbot.git`
- **Deployment mode**: Automatic
- **Server path**: `/rag-chat.dhimansoft.com`
- **Deploy actions**:
  ```bash
  bash deploy.sh
  ```

`deploy.sh` creates the venv, installs `requirements.txt`, ensures `data/`, bootstraps `.env` from `.env.example` (only if missing), and restarts the `rag-chat` systemd unit.

> First deploy is slow: ChromaDB pulls `onnxruntime` (~500 MB).

## 2. Environment (once, via SSH/File Manager)

Create `/rag-chat.dhimansoft.com/.env` — it is gitignored, so deploys never overwrite it:

```
SECRET_KEY=<new random hex — generate on the server, e.g. python3 -c "import secrets; print(secrets.token_hex(32))">
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GITHUB_CLIENT_ID=...
GITHUB_CLIENT_SECRET=...
OAUTH_REDIRECT_BASE=https://rag-chat.dhimansoft.com
OPENAI_API_KEY=sk-...      # optional service-level embeddings key
DATABASE_URL=sqlite:///./data/app.db
CHROMA_PATH=./data/chroma
UPLOADS_DIR=./data/uploads
```

## 3. systemd service

```bash
sudo cp deploy/rag-chat.service /etc/systemd/system/rag-chat.service
sudo chown -R ragchat:ragchat /rag-chat.dhimansoft.com   # use the real site user
sudo systemctl daemon-reload
sudo systemctl enable --now rag-chat
sudo systemctl status rag-chat
```

The unit template lives in `deploy/rag-chat.service` (edit `User`, paths, and `-w` worker count for your VPS). The app reads `.env` automatically (pydantic-settings, working directory = app dir).

## 4. Reverse proxy + SSL

App binds `127.0.0.1:8456` (verified free; update if you choose another). In Plesk → **rag-chat.dhimansoft.com → Apache & nginx Settings → Additional nginx directives**:

```nginx
location / {
    proxy_pass http://127.0.0.1:8456;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_http_version 1.1;
}
```

Issue a Let's Encrypt certificate for the domain (Plesk → SSL/TLS Certificates).

## 5. OAuth callbacks

Update both provider consoles to the production URLs:

- `https://rag-chat.dhimansoft.com/auth/callback/google`
- `https://rag-chat.dhimansoft.com/auth/callback/github`

## 6. Verify

```bash
curl -fsS https://rag-chat.dhimansoft.com/health   # -> {"status":"ok","version":"1.0.0"}
```

Then push to `main` — Plesk auto-deploys and restarts the service.

## Rollback / restart

```bash
sudo systemctl restart rag-chat          # after manual .env edits
sudo systemctl status rag-chat           # logs: journalctl -u rag-chat -f
```

## Notes

- Small VPS → use `-w 1` in the service unit (chromadb + onnxruntime are memory hungry).
- `data/` is gitignored; SQLite DB, Chroma store, and uploads live there and persist across deploys.
- The app serves its own static files, so the reverse proxy is all the web tier you need.
