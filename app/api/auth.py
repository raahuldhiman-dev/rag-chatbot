from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..config import settings
from ..db import User
from ..dependencies import get_current_user, get_db
from ..models.schemas import AuthUser

router = APIRouter(prefix="/auth", tags=["auth"])

SUPPORTED = {"google", "github"}

_oauth = OAuth()


def _configured_clients() -> dict:
    clients = {}
    if settings.google_client_id and settings.google_client_secret:
        clients["google"] = {
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "server_metadata_url": "https://accounts.google.com/.well-known/openid-configuration",
            "client_kwargs": {"scope": "openid email profile"},
        }
    if settings.github_client_id and settings.github_client_secret:
        clients["github"] = {
            "client_id": settings.github_client_id,
            "client_secret": settings.github_client_secret,
            "access_token_url": "https://github.com/login/oauth/access_token",
            "authorize_url": "https://github.com/login/oauth/authorize",
            "client_kwargs": {"scope": "user:email"},
        }
    return clients


def oauth_clients() -> OAuth:
    for name, conf in _configured_clients().items():
        if _oauth._clients.get(name) is None:
            _oauth.register(name, **conf)
    return _oauth


def _redirect_uri(request: Request, provider: str) -> str:
    base = settings.redirect_base
    if base:
        return f"{base}/auth/callback/{provider}"
    return request.url_for("auth_callback", provider=provider)


@router.get("/providers")
def auth_providers() -> dict:
    return {"providers": sorted(_configured_clients().keys())}


@router.get("/login/{provider}")
async def login(provider: str, request: Request) -> RedirectResponse:
    if provider not in SUPPORTED:
        raise HTTPException(status_code=400, detail=f"Unknown provider '{provider}'")
    oauth = oauth_clients()
    client = oauth.create_client(provider)
    if client is None:
        raise HTTPException(
            status_code=503,
            detail=f"{provider} OAuth is not configured on this server",
        )
    redirect_uri = _redirect_uri(request, provider)
    return await client.authorize_redirect(request, redirect_uri)


@router.get("/callback/{provider}")
async def auth_callback(
    provider: str,
    request: Request,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    if provider not in SUPPORTED:
        raise HTTPException(status_code=400, detail=f"Unknown provider '{provider}'")
    oauth = oauth_clients()
    client = oauth.create_client(provider)
    if client is None:
        raise HTTPException(status_code=503, detail="Provider not configured")

    try:
        token = await client.authorize_access_token(request)
    except Exception:
        return RedirectResponse(
            url="/?auth_error=Sign-in+was+cancelled+or+expired.+Please+try+again.",
            status_code=303,
        )
    email, name, avatar, subject = await _fetch_profile(provider, client, token)

    if not email:
        raise HTTPException(status_code=400, detail="Provider did not return an email")

    user = _find_or_create(db, email, name, avatar, provider, subject)
    request.session["user_id"] = user.id
    return RedirectResponse(url="/", status_code=303)


async def _fetch_profile(provider: str, client, token) -> tuple:
    if provider == "google":
        userinfo = token.get("userinfo") or {}
        email = userinfo.get("email") or ""
        name = userinfo.get("name") or email.split("@")[0]
        avatar = userinfo.get("picture") or ""
        subject = userinfo.get("sub") or email
        return email, name, avatar, subject

    resp = await client.get("https://api.github.com/user", token=token)
    data = resp.json()
    email = data.get("email") or ""
    if not email:
        emails_resp = await client.get("https://api.github.com/user/emails", token=token)
        emails = emails_resp.json()
        primary = next((e for e in emails if e.get("primary")), None)
        email = (primary or {}).get("email") or ""
    name = data.get("name") or data.get("login") or email.split("@")[0]
    avatar = data.get("avatar_url") or ""
    subject = str(data.get("id") or email)
    return email, name, avatar, subject


def _find_or_create(
    db: Session,
    email: str,
    name: str,
    avatar: str,
    provider: str,
    subject: str,
) -> User:
    user = db.query(User).filter(User.email == email.lower()).first()
    if user is None:
        user = User(
            email=email.lower(),
            name=name,
            avatar_url=avatar,
            auth_provider=provider,
            provider_subject=subject,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


@router.post("/logout")
def logout(request: Request) -> dict:
    request.session.clear()
    return {"status": "ok"}


@router.get("/me", response_model=AuthUser)
def me(user: User = Depends(get_current_user)) -> User:
    return user
