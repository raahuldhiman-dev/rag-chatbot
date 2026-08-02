import base64
import json

from itsdangerous import TimestampSigner

from app.config import settings
from app.db import SessionLocal, User


def test_me_requires_auth(plain_client):
    assert plain_client.get("/auth/me").status_code == 401


def test_login_unconfigured_provider_returns_503(plain_client, monkeypatch):
    monkeypatch.setattr(settings, "google_client_id", "")
    monkeypatch.setattr(settings, "google_client_secret", "")
    monkeypatch.setattr(settings, "github_client_id", "")
    monkeypatch.setattr(settings, "github_client_secret", "")
    resp = plain_client.get("/auth/login/google", follow_redirects=False)
    assert resp.status_code == 503


def test_providers_endpoint_lists_available(plain_client):
    resp = plain_client.get("/auth/providers")
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body["providers"], list)
    assert all(p in ("google", "github") for p in body["providers"])


def test_session_cookie_auth_flow(plain_client):
    db = SessionLocal()
    try:
        user = User(
            email="cookie@example.com",
            name="Cookie User",
            auth_provider="github",
            provider_subject="123",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        uid = user.id
    finally:
        db.close()

    signer = TimestampSigner(settings.secret_key)
    data = base64.b64encode(json.dumps({"user_id": uid}).encode("utf-8"))
    plain_client.cookies.set("session", signer.sign(data).decode("utf-8"))

    me = plain_client.get("/auth/me")
    assert me.status_code == 200
    assert me.json()["id"] == uid

    out = plain_client.post("/auth/logout")
    assert out.status_code == 200
    set_cookie = out.headers.get("set-cookie", "")
    assert "session=" in set_cookie and "expires=Thu, 01 Jan 1970" in set_cookie
    plain_client.cookies.delete("session")
    assert plain_client.get("/auth/me").status_code == 401
