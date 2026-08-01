# RAG Chatbot — Development Plan

Document Q&A chatbot using Retrieval-Augmented Generation (RAG). Upload documents, ask questions, get grounded answers with citations.

**Owner:** Rahul Dhiman · **Repo:** `raahuldhiman-dev/rag-chatbot` (fork: `DhimanSoft/rag-chatbot`)

---

## 1. Goals & Non-Goals

### Goals
- Ask natural-language questions over uploaded documents (PDF, TXT, MD).
- Answers are **grounded in the documents** with source citations (page/paragraph).
- Clean, well-tested, deployable code — a strong AI portfolio showcase.

### Non-Goals (v1)
- Fine-tuning custom models.
- Multi-user accounts / auth (add in v2).
- Massive-scale document corpora (design so ChromaDB can swap for Pinecone/Qdrant).

---

## 2. Architecture

```
                ┌─────────────────────────────────────────────┐
                │              Web UI (static)                │
                │        chat view + upload / manage docs      │
                └──────────────────────┬──────────────────────┘
                                       │ HTTP/JSON
                ┌──────────────────────▼──────────────────────┐
                │              FastAPI application             │
                │   /documents   upload · list · delete         │
                │   /chat        ask question · history         │
                └──────┬──────────────────────────┬────────────┘
                       │                          │
              ┌────────▼─────────┐      ┌─────────▼──────────┐
              │  INGEST PIPELINE │      │   RETRIEVE & GENERATE│
              │  parse → chunk →│      │  embed query → top-k │
              │  embed → store  │      │  → prompt → LLM      │
              └────────┬─────────┘      └─────────┬──────────┘
                       │                          │
              ┌────────▼──────────────────────────▼───────────┐
              │              ChromaDB (vector store)           │
              │         + OpenAI Embeddings + GPT model        │
              └───────────────────────────────────────────────┘
```

### Components
| Component | Choice | Why |
|---|---|---|
| API | FastAPI + Uvicorn | Async, auto-docs, typed via Pydantic |
| Embeddings | `text-embedding-3-small` | Cheap, high-quality, swap-friendly |
| LLM | `gpt-4o-mini` (default), `gpt-4o` optional | Cost/quality balance |
| Vector store | ChromaDB (local) | Zero-config; persistent by default |
| Parsing | pypdf (+ optional `markdown` for MD) | Lightweight, no paid services |
| Chunking | Recursive character split + tiktoken sizing | Predictable tokens per chunk |
| Frontend | Single-page HTML/JS served by FastAPI (v1) | Fast to ship; React optional later |

---

## 3. Phases & Milestones

### Phase 0 — Setup (done, mostly)
- [x] Repo scaffold, FastAPI skeleton, `requirements.txt`, `.env.example`
- [ ] `config.py` with pydantic-settings (OpenAI key, model names, chunk sizes, DB path)
- [ ] Local venv + `pip install -r requirements.txt` smoke test

### Phase 1 — Ingestion Pipeline
- [ ] `app/core/chunks.py` — recursive chunking with `tiktoken` token limit + overlap
- [ ] `app/core/embeddings.py` — OpenAI embeddings client wrapper
- [ ] `app/core/vectorstore.py` — ChromaDB wrapper (create/upsert/query/delete by doc_id)
- [ ] `app/core/ingestion.py` — orchestrator: parse file → chunk → embed → store
- [ ] `POST /documents` endpoint: multipart upload, save to `data/uploads/`, run ingestion
- [ ] `GET /documents`, `DELETE /documents/{doc_id}` endpoints
- **Milestone:** upload a PDF, verify chunks + embeddings exist in ChromaDB

### Phase 2 — Retrieval + Generation (core RAG)
- [ ] `app/core/retrieval.py` — embed query, `top_k` similarity search, return chunks + metadata
- [ ] `app/core/generator.py` — prompt template (system + retrieved context + question), LLM call, **citation output**
- [ ] `app/core/rag.py` — orchestrator tying retrieval → generation
- [ ] `POST /chat` endpoint: question → grounded answer + sources; handle "no relevant context" gracefully
- **Milestone:** end-to-end Q&A over an uploaded document works via `/docs`

### Phase 3 — Quality & Polish
- [ ] Chunking tuning (size 800 / overlap 150 as start, then experiment)
- [ ] `top_k` tuning (start 4)
- [ ] Prompt hardening: answer from context only; cite `[doc | page]`
- [ ] Query rewrite / conversation memory (last N turns as context, v1.1)
- [ ] Error handling + rate limits + request logging
- **Milestone:** consistent, well-cited answers on a real PDF test set

### Phase 4 — Web UI
- [ ] Simple chat UI: conversation pane, input, streaming display
- [ ] Document manager: upload + list + delete
- [ ] Loading/empty/error states; citation links
- **Milestone:** non-technical user can upload a PDF and chat

### Phase 5 — Testing, CI, Deployment
- [ ] `pytest` suite: chunking invariants, ingestion, retrieval, chat endpoint, mock LLM
- [ ] Dockerfile + `docker-compose.yml` (app + Chroma volume)
- [ ] GitHub Actions CI: lint (ruff), type-check (mypy), test, build image
- [ ] Deploy to free tier (Render/Railway) or cloud; `.env` secrets via env vars
- **Milestone:** live public URL with CI green on every push

### Phase 6 — Portfolio Polish
- [ ] README rewrite: architecture diagram, quickstart, screenshots, demo link
- [ ] `docs/architecture.md` + evaluation write-up (hit rate, sample Q&A)
- [ ] Demo video + LinkedIn/Medium write-up; sync DhimanSoft fork
- **Milestone:** shareable project that screens well

---

## 4. File Structure (target)

```
rag-chatbot/
├── app/
│   ├── __init__.py
│   ├── main.py               # FastAPI app + static mount
│   ├── config.py             # pydantic-settings
│   ├── api/
│   │   ├── documents.py      # upload / list / delete
│   │   └── chat.py           # chat endpoint
│   ├── core/
│   │   ├── chunks.py         # chunking
│   │   ├── embeddings.py     # embedding client
│   │   ├── vectorstore.py    # ChromaDB wrapper
│   │   ├── ingestion.py      # parse → chunk → embed → store
│   │   ├── retrieval.py      # top-k search
│   │   ├── generator.py      # prompt + LLM
│   │   └── rag.py            # RAG orchestrator
│   ├── models/
│   │   └── schemas.py        # request/response models
│   └── static/               # chat UI (HTML/JS/CSS)
├── tests/
│   ├── test_chunks.py
│   ├── test_ingestion.py
│   ├── test_retrieval.py
│   └── test_chat.py
├── docs/
│   └── architecture.md
├── data/
│   ├── uploads/              # raw files (gitignored)
│   └── chroma/               # vector DB (gitignored)
├── .env.example
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .github/workflows/ci.yml
├── PLAN.md
└── README.md
```

---

## 5. API Design (v1)

| Method | Path | Body / Params | Returns |
|---|---|---|---|
| `GET` | `/health` | — | `{status, vector_store_ok}` |
| `POST` | `/documents` | multipart `file` | `{doc_id, filename, chunk_count}` |
| `GET` | `/documents` | — | list of documents + status |
| `DELETE` | `/documents/{doc_id}` | — | `204` |
| `POST` | `/chat` | `{question, history?}` | `{answer, sources: [{doc_id, filename, page, snippet}]}` |

### Sample chat response
```json
{
  "answer": "The refund window is 30 days for unopened items. [doc1 | p.4]",
  "sources": [
    { "doc_id": "abc123", "filename": "returns-policy.pdf", "page": 4, "snippet": "Unopened items may be returned within 30 days..." }
  ]
}
```

---

## 6. RAG Quality Checklist
- [ ] Chunk overlap prevents context breaks mid-answer
- [ ] `top_k` tuned; answer always cites its source
- [ ] "No relevant context found" handled explicitly (no hallucinated answers)
- [ ] Test set of 10–15 questions per real doc to verify grounding
- [ ] Measure: retrieval hit-rate + LLM-as-judge faithfulness on 2–3 docs

---

## 7. Risks & Mitigations
| Risk | Mitigation |
|---|---|
| Hallucinated answers | Strict prompt + require citations + rejection when no context |
| OpenAI cost | gpt-4o-mini default; cache embeddings; cap tokens |
| Large PDFs | Chunk cap per doc; async ingestion; size limit on upload |
| ChromaDB persistence | Persistent client + volume in docker-compose |

---

## 8. Suggested Timeline (part-time, evenings/weekends)

| Week | Focus | Output |
|---|---|---|
| W1 | Phase 0–1 | Ingestion pipeline + `/documents` API working |
| W2 | Phase 2 | RAG Q&A working end-to-end via `/docs` |
| W3 | Phase 3–4 | Polished answers + web UI |
| W4 | Phase 5–6 | Tests, CI, deploy, README + write-up |

**v1.1 candidates:** conversation memory, document metadata editing, hybrid search (BM25 + vectors), streaming chat, admin auth.

---

## 9. Definition of Done (v1)
- [ ] Upload PDF → ask question → grounded, cited answer from the UI
- [ ] `pytest` suite green; CI green on `main`
- [ ] Docker build works; live URL accessible
- [ ] README with architecture diagram, screenshots, demo link
- [ ] DhimanSoft fork synced
