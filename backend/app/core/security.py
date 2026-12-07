from datetime import datetime, timedelta, timezone
import hmac
import os

import jwt
from fastapi import HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials

from app.core.config import get_settings

ALGORITHM = "HS256"
SESSION_HOURS = 24 * 7


def create_access_token() -> str:
    settings = get_settings()
    if not settings.session_secret:
        raise HTTPException(status_code=503, detail="SESSION_SECRET is not configured")
    expires_at = datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)
    return jwt.encode({"sub": "owner", "exp": expires_at}, settings.session_secret, algorithm=ALGORITHM)


def authenticate_password(password: str) -> str:
    settings = get_settings()
    if not settings.app_password or not settings.session_secret:
        raise HTTPException(status_code=503, detail="Authentication is not configured")
    if not hmac.compare_digest(password, settings.app_password):
        raise HTTPException(status_code=401, detail="Incorrect password")
    return create_access_token()


def require_auth(credentials: HTTPAuthorizationCredentials | None) -> None:
    settings = get_settings()
    if settings.disable_auth:
        if os.environ.get("VERCEL") == "1":
            raise HTTPException(status_code=503, detail="DISABLE_AUTH cannot be enabled on Vercel")
        return
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    if not settings.session_secret:
        raise HTTPException(status_code=503, detail="SESSION_SECRET is not configured")
    try:
        payload = jwt.decode(credentials.credentials, settings.session_secret, algorithms=[ALGORITHM])
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired session") from exc
    if payload.get("sub") != "owner":
        raise HTTPException(status_code=401, detail="Invalid session")
