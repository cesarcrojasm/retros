from app.core.security import authenticate_password, require_auth
import app.core.security as security_module
from app.core.config import Settings
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
import pytest


def test_login_returns_signed_token(client, monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "correct horse")
    monkeypatch.setenv("SESSION_SECRET", "test-secret-with-more-than-32-bytes")
    response = client.post("/api/auth/login", json={"password": "correct horse"})
    assert response.status_code == 200
    assert response.json()["access_token"]


def test_login_rejects_wrong_password(client, monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "expected")
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    response = client.post("/api/auth/login", json={"password": "wrong"})
    assert response.status_code == 401


def test_login_reports_missing_auth_configuration(client, monkeypatch):
    monkeypatch.delenv("APP_PASSWORD", raising=False)
    monkeypatch.delenv("SESSION_SECRET", raising=False)
    monkeypatch.setattr(security_module, "get_settings", lambda: Settings(app_password="", session_secret=""))
    response = client.post("/api/auth/login", json={"password": "anything"})
    assert response.status_code == 503


def test_auth_bypass_is_rejected_on_vercel(monkeypatch):
    monkeypatch.setenv("DISABLE_AUTH", "true")
    monkeypatch.setenv("VERCEL", "1")
    with pytest.raises(HTTPException) as error:
        require_auth(None)
    assert error.value.status_code == 503


def test_health_requires_authentication(client, monkeypatch):
    monkeypatch.setenv("DISABLE_AUTH", "false")
    response = client.get("/api/health")
    assert response.status_code == 401
