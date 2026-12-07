from fastapi import APIRouter

from app.core.security import authenticate_password
from app.schemas.models import LoginRequest, TokenResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest):
    return {"access_token": authenticate_password(payload.password)}
