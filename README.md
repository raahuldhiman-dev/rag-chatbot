# RAG Chatbot

Retrieval-Augmented Generation (RAG) document Q&A chatbot. Upload PDFs / TXT / Markdown files, then ask questions and get grounded answers with source citations.

**Stack:** Python · FastAPI · ChromaDB (vector store) · multi-provider LLM (OpenAI, Gemini, Claude, Grok, Groq, Ollama) · Docker · GitHub Actions

## Features

- Upload PDF, TXT, and Markdown documents (up to 20 MB each)
- Token-aware chunking with overlap (`tiktoken`)
- Semantic retrieval over a persistent ChromaDB vector store
- Grounded answers with inline source citations `[filename | p.N]`
- Conversation history support
- Web UI (chat + document manager + settings tab) served by FastAPI
- Pluggable LLM providers: OpenAI, Google Gemini, Anthropic Claude, xAI Grok, Groq (Llama), Ollama (local)
- Graceful "no relevant context" handling

## Quick Start (local)

```bash
python -m venv .venv
.\.venv\Scripts\activate        # Windows
source .venv/bin/activate       # macOS/Linux

pip install -r requirements.txt
cp .env.example .env            # add your OPENAI_API_KEY
uvicorn app.main:app --reload
```

Open http://localhost:8000 — upload a document and start chatting.
Interactive API docs are at http://localhost:8000/docs.

## Quick Start (Docker)

```bash
docker compose up --build
```

Set `OPENAI_API_KEY` via the environment or a `.env` file.

## API

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health + config status |
| `POST` | `/documents` | Upload a document (multipart `file`) |
| `GET` | `/documents` | List uploaded documents |
| `DELETE` | `/documents/{doc_id}` | Delete a document |
| `POST` | `/chat` | Ask a question `{question, history?}` |
| `GET` | `/settings` | Current provider, models, and configured status (no keys) |
| `PUT` | `/settings` | Update provider / models / API keys `{llm_provider?, models?, api_keys?}` |

## Configuration (`.env`)

| Variable | Default | Description |
|---|---|---|
| `LLM_PROVIDER` | `openai` | `openai`, `gemini`, `anthropic`, `grok`, `groq`, or `ollama` |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | — / `gpt-4o-mini` | OpenAI provider |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | — / `gemini-2.5-flash` | Google Gemini provider |
| `ANTHROPIC_API_KEY` / `ANTHROPIC_MODEL` | — / `claude-sonnet-4-5` | Anthropic Claude provider |
| `XAI_API_KEY` / `XAI_MODEL` | — / `grok-4` | xAI Grok provider |
| `GROQ_API_KEY` / `GROQ_MODEL` | — / `llama-3.3-70b-versatile` | Groq (Llama) provider |
| `OLLAMA_MODEL` | `llama3.1` | Ollama local model (`http://localhost:11434`) |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Embeddings model (OpenAI) |
| `LLM_TEMPERATURE` | `0.2` | Generation temperature |
| `CHUNK_SIZE` | `800` | Target tokens per chunk |
| `CHUNK_OVERLAP` | `150` | Overlap between chunks |
| `TOP_K` | `4` | Retrieved chunks per query |
| `CHROMA_PATH` | `data/chroma` | Vector store directory |

Example: `LLM_PROVIDER=anthropic` + `ANTHROPIC_API_KEY=...` switches the chat backend to Claude.
Ollama needs no API key — just run `ollama serve` locally (see `http://localhost:11434/v1`).
`GET /health` reports the active provider and which providers are configured.

The web UI's **Settings** tab lets you switch the active provider, edit models, and add
API keys at runtime — changes apply immediately (persisted to `.env`). Keys are write-only:
they are never returned by the API.

## Tests

```bash
pip install -r requirements-dev.txt
pytest tests -q
```

Tests run fully offline using a deterministic fake embedding function and a mock LLM.

## Project Structure

```
app/
├── main.py               # FastAPI app
├── config.py             # pydantic-settings
├── api/                  # /documents and /chat routers
├── core/                 # chunks, embeddings, vectorstore, ingestion, retrieval, generator, rag
├── models/               # request/response schemas
├── providers/            # LLM provider abstraction (openai, gemini, anthropic, grok, groq, ollama)
└── static/               # web UI
tests/                    # offline unit + endpoint tests
```

## Roadmap

See [PLAN.md](./PLAN.md) for the full plan: quality tuning, streaming, hybrid search, and deployment hardening.
