# RAG Chatbot

Retrieval-Augmented Generation (RAG) document Q&A chatbot. Upload PDFs / TXT / Markdown files, then ask questions and get grounded answers with source citations.

**Stack:** Python · FastAPI · ChromaDB (vector store) · OpenAI (embeddings + GPT) · Docker · GitHub Actions

## Features

- Upload PDF, TXT, and Markdown documents (up to 20 MB each)
- Token-aware chunking with overlap (`tiktoken`)
- Semantic retrieval over a persistent ChromaDB vector store
- Grounded answers with inline source citations `[filename | p.N]`
- Conversation history support
- Web UI (chat + document manager) served by FastAPI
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

## Configuration (`.env`)

| Variable | Default | Description |
|---|---|---|
| `OPENAI_API_KEY` | — | OpenAI API key |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Embeddings model |
| `LLM_MODEL` | `gpt-4o-mini` | Chat model |
| `CHUNK_SIZE` | `800` | Target tokens per chunk |
| `CHUNK_OVERLAP` | `150` | Overlap between chunks |
| `TOP_K` | `4` | Retrieved chunks per query |
| `CHROMA_PATH` | `data/chroma` | Vector store directory |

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
└── static/               # web UI
tests/                    # offline unit + endpoint tests
```

## Roadmap

See [PLAN.md](./PLAN.md) for the full plan: quality tuning, streaming, hybrid search, and deployment hardening.
