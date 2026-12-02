import os
from contextlib import asynccontextmanager

import chromadb
from fastapi import FastAPI, Request
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .api import auth, chat, documents, memory, sessions, settings
from .config import settings as app_settings
from .core.migrations import run_migrations

APP_VERSION = "1.2.1"


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        run_migrations()
    except Exception:
        # Migrations must never prevent startup; log and continue.
        from .core.migrations import logger

        logger.exception("Startup migrations failed")
    yield


app = FastAPI(title="RAG Chatbot", version=APP_VERSION, lifespan=lifespan)

app.add_middleware(
    SessionMiddleware,
    secret_key=app_settings.secret_key,
    max_age=60 * 60 * 24 * 30,
    same_site="lax",
)

# Never let a proxy or browser sniff response types, and keep this app
# frameable-by-nobody. CSP allows self + Google Fonts + inline styles/scripts
# (the UI ships a small inline theme script).
_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; "
    "img-src 'self' data: https:; "
    "connect-src 'self'; "
    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
)


@app.middleware("http")
async def security_headers(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = _CSP
    # The UI is plain static files with no content hashes. Make browsers
    # revalidate them on every load so a redeploy is picked up immediately
    # (ETag keeps this cheap) instead of serving a stale app.js/styles.css.
    path = request.url.path
    if request.method == "GET" and (path == "/" or path.endswith((".js", ".css", ".html"))):
        response.headers["Cache-Control"] = "no-cache"
    return response


app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(memory.router)
app.include_router(sessions.router)
app.include_router(settings.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": APP_VERSION, "chromadb": chromadb.__version__}


static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.isdir(static_dir):
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")
