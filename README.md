# RAG Chatbot

Multi-tenant Retrieval-Augmented Generation (RAG) document Q&A chatbot. Sign in with Google or GitHub, upload PDFs / TXT / Markdown files, then ask questions and get grounded answers with source citations. Every account is isolated; users bring their own AI provider keys, which are encrypted at rest.

**Stack:** Python · FastAPI · ChromaDB (vector store) · SQLite · multi-provider LLM (OpenAI, Gemini, Claude, Grok, Groq, Ollama) · OAuth (Google / GitHub) · Docker · GitHub Actions

## Features

- OAuth login (Google + GitHub) with per-user isolation
- Upload PDF, TXT, and Markdown documents (up to 20 MB each)
- Token-aware chunking with overlap (`tiktoken`)
- Semantic retrieval over a per-user ChromaDB collection
- Grounded answers with inline source citations
- Auto-suggested starter questions: right after upload, the LLM analyzes the
  document and proposes contextual questions to seed the chat with
- Automatic provider failover: when a provider hits its free-tier quota (429),
  the app instantly retries your other configured providers and keeps chatting
- Local transformer embeddings (free + offline): documents and memories are
  embedded on-device with the ONNX MiniLM model — no API key and no embedding
  quota needed (one-time auto re-embed on startup if a collection was ever built
  with a different model)
- Long-term memory: say "remember that …" in chat and the assistant stores the
  fact, injects relevant memories into later answers, and lets you manage /
  clear them from the sidebar
- Conversation summaries: long chats are rolled into a compact running summary,
  so the assistant keeps context after the history window shrinks
- Conversation history with session management (list / open / delete)
- Web UI (login, chat, document manager, history, settings) served by FastAPI
- Pluggable LLM providers: OpenAI, Google Gemini, Anthropic Claude, xAI Grok, Groq (Llama), Ollama (local)
- API keys encrypted at rest (Fernet); never returned by the API
- Graceful "no relevant context" handling

## Quick Start (local)

```bash
python -m venv .venv
.\.venv\Scripts\activate        # Windows
source .venv/bin/activate       # macOS/Linux

pip install -r requirements.txt
cp .env.example .env            # add SECRET_KEY + OAuth creds (see below)
uvicorn app.main:app --reload
```

Open http://localhost:8000 — sign in, upload a document, and start chatting.
Interactive API docs are at http://localhost:8000/docs.

## Quick Start (Docker)

```bash
docker compose up --build
```

The app is served at http://localhost:8002 (the compose file maps `8002:8000`
so it won't collide with other containers on port 8000 — adjust if needed).
Data (SQLite DB, vector store, uploads) persists in `./data`, which is mounted
into the container. Runtime config comes from your `.env` via `env_file`.

If you change `.env` (e.g., add OAuth keys), restart with `docker compose up -d`.

## Configuration (`.env`)

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | `dev-secret-change-me` | Signs session cookies and derives the encryption key for user API keys. **Set a strong random value** (`python -c "import secrets; print(secrets.token_hex(32))"`). |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | — | Google OAuth. Redirect URI: `http://<host>/auth/callback/google` |
| `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` | — | GitHub OAuth. Callback URL: `http://<host>/auth/callback/github` |
| `OAUTH_REDIRECT_BASE` | auto-detect | Base URL used to build OAuth callbacks (set to `http://localhost:8000` or your public URL). |
| `OPENAI_API_KEY` | — | Legacy service-level OpenAI key (encrypted at rest). No longer used for embeddings — documents and memories are embedded locally. |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Legacy; embeddings now always use the bundled local MiniLM transformer (384-dim). |
| `DATABASE_URL` | `sqlite:///./data/app.db` | SQLAlchemy database URL |
| `CHROMA_PATH` | `data/chroma` | Vector store directory |
| `UPLOADS_DIR` | `data/uploads` | Uploaded files directory |
| `MAX_UPLOAD_MB` | `20` | Per-file upload limit |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `800` / `150` | Ingestion chunking |
| `TOP_K` | `4` | Retrieved chunks per query |
| `MAX_HISTORY_TURNS` | `6` | Conversation turns fed to the LLM |

OAuth requires a public (or localhost) callback registered in each provider's console:

- Google: https://console.cloud.google.com/apis/credentials → OAuth client ID (Web application)
- GitHub: https://github.com/settings/developers → New OAuth App

## API

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health + version |
| `GET` | `/auth/providers` | Configured OAuth providers |
| `GET` | `/auth/login/{provider}` | Start OAuth (google / github) |
| `GET` | `/auth/callback/{provider}` | OAuth callback |
| `POST` | `/auth/logout` | End session |
| `GET` | `/auth/me` | Current user |
| `POST` | `/documents` | Upload a document (multipart `file`, auth required). Returns `suggested_questions` (LLM-analyzed starter prompts) when a provider is configured. |
| `GET` | `/documents` | List your documents |
| `DELETE` | `/documents/{doc_id}` | Delete a document |
| `POST` | `/chat` | Ask `{question, session_id?}` → grounded answer + sources |
| `GET` | `/chat/sessions` | List your conversations |
| `GET` | `/chat/sessions/{id}/messages` | Messages in a conversation |
| `DELETE` | `/chat/sessions/{id}` | Delete a conversation |
| `GET` | `/memory` | List your long-term memories |
| `POST` | `/memory` | Add a memory (`{memory}`) — same as saying "remember that …" in chat |
| `DELETE` | `/memory/{id}` | Delete one memory |
| `DELETE` | `/memory` | Clear all memories |
| `GET` | `/settings` | Your provider / models / temperature (no keys) |
| `PUT` | `/settings` | Update `{llm_provider?, models?, api_keys?, temperature?}` |

The web UI's **Settings** tab lets each user switch the active provider, edit models,
set temperature, and add API keys at runtime. Keys are write-only and encrypted at rest.

## Tests

```bash
pip install -r requirements-dev.txt
pytest tests -q
```

Tests run fully offline using a deterministic fake embedding function, a mock LLM,
and an isolated temp database — they never touch your real `data/`.

## Project Structure

```
app/
├── main.py               # FastAPI app (middleware, routers)
├── config.py             # pydantic-settings
├── db.py                 # SQLAlchemy models (User, UserSettings, ChatSession, ChatMessage)
├── crypto.py             # Fernet encrypt/decrypt for API keys
├── api/                  # auth, documents, chat, sessions, settings routers
├── core/                 # chunks, embeddings, vectorstore, ingestion, retrieval, generator, rag
├── models/               # request/response schemas
├── providers/            # LLM provider abstraction (openai, gemini, anthropic, grok, groq, ollama)
├── services/             # settings_service (payloads, per-user provider config)
└── static/               # web UI
tests/                    # offline unit + endpoint tests
Dockerfile                # container image
docker-compose.yml        # app + data volume + env_file
```

## Roadmap

See [PLAN.md](./PLAN.md) for the full plan: quality tuning, streaming, hybrid search, and deployment hardening.
