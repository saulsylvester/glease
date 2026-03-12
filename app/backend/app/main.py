from __future__ import annotations

from datetime import datetime

from fastapi import Depends, FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from knowledge_core.config import settings
from knowledge_core.db import Base, engine, get_db

from .routers.auth import router as auth_router
from .routers.sources import router as sources_router
from .routers.search import router as search_router
from .routers.documents import router as documents_router
from .routers.ingest import router as ingest_router

app = FastAPI(title="glean-replacement")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def ensure_bootstrap() -> None:
    Base.metadata.create_all(bind=engine)


@app.on_event("startup")
def startup() -> None:
    ensure_bootstrap()


def require_token(authorization: str | None = Header(default=None)):
    if not settings.api_token:
        return True
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing authorization token")
    token = authorization
    if token.startswith("Bearer "):
        token = token.split(" ", 1)[1]
    if token != settings.api_token:
        raise HTTPException(status_code=401, detail="Invalid token")
    return True


@app.get("/health")
def health():
    return {"status": "ok", "time": datetime.utcnow().isoformat()}


@app.get("/health/db")
def health_db(db=Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


app.include_router(auth_router)
for router in (sources_router, search_router, documents_router, ingest_router):
    app.include_router(router, dependencies=[Depends(require_token)])
