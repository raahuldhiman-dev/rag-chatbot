import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .api import auth, chat, documents, sessions, settings
from .config import settings as app_settings

app = FastAPI(title="RAG Chatbot", version="1.0.0")

app.add_middleware(
    SessionMiddleware,
    secret_key=app_settings.secret_key,
    max_age=60 * 60 * 24 * 30,
    same_site="lax",
)

app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(sessions.router)
app.include_router(settings.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": "1.0.0"}


static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.isdir(static_dir):
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")
