import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .api import chat, documents, settings
from .config import settings as app_settings
from .dependencies import get_llm
from .providers import provider_status

app = FastAPI(title="RAG Chatbot", version="0.3.0")

app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(settings.router)


@app.get("/health")
def health() -> dict:
    llm = get_llm()
    return {
        "status": "ok",
        "provider": app_settings.llm_provider,
        "llm_configured": llm.is_configured(),
        "providers": provider_status(),
    }


static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.isdir(static_dir):
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")
