from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.security import HTTPBearer
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import require_auth
from app.routes.auth import router as auth_router
from app.routes.machines import router as machines_router
from app.routes.readings import router as readings_router

app = FastAPI(title="Retros", version="1.0.0")
app.include_router(auth_router)
app.include_router(machines_router)
app.include_router(readings_router)
bearer = HTTPBearer(auto_error=False)


@app.get("/api/health", tags=["health"])
def health(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    require_auth(credentials)
    return {"status": "ok"}


_frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@app.get("/{asset_path:path}", include_in_schema=False)
def frontend(asset_path: str, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if asset_path == "api" or asset_path.startswith("api/"):
        require_auth(credentials)
        raise HTTPException(status_code=404, detail="Not found")
    candidate = (_frontend_dist / asset_path).resolve()
    if _frontend_dist.resolve() not in candidate.parents and candidate != _frontend_dist.resolve():
        raise HTTPException(status_code=404, detail="Not found")
    if candidate.is_file():
        return FileResponse(candidate)
    index = _frontend_dist / "index.html"
    if index.is_file():
        return FileResponse(index)
    raise HTTPException(status_code=404, detail="Frontend build not found")
