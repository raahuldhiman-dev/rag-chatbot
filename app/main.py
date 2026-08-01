"""RAG chatbot API entrypoint."""
from fastapi import FastAPI

app = FastAPI(title="RAG Chatbot")


@app.get("/health")
def health():
    return {"status": "ok"}