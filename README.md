# RAG Chatbot

Retrieval-Augmented Generation (RAG) document Q&A chatbot built with Python, OpenAI, and a vector store.

## Planned Features
- Upload PDFs / documents and ask questions over their content
- Embeddings + vector store (Chroma/Pinecone) for semantic retrieval
- OpenAI GPT model for grounded answers with citations
- FastAPI backend + simple web UI

## Getting Started (soon)
- Copy `.env.example` to `.env` and add your `OPENAI_API_KEY`
- `pip install -r requirements.txt`
- `uvicorn app.main:app --reload`
