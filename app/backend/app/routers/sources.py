from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from knowledge_core.db import get_db
from knowledge_core.sync import (
    available_sources,
    list_source_statuses,
    list_sync_statuses,
    run_sync_for_source,
    validate_source_credentials,
)
from knowledge_core.types import IngestStatus, SourceCredentialsPayload, SourceStatus, SyncResponse

router = APIRouter(prefix="/api/sources", tags=["sources"])


@router.get("", response_model=list[SourceStatus])
async def get_sources(db: Session = Depends(get_db)):
    return list_source_statuses(db)


@router.post("/{name}/validate")
async def validate_source(name: str, payload: SourceCredentialsPayload, db: Session = Depends(get_db)):
    if name not in available_sources():
        raise HTTPException(status_code=404, detail="Unknown source")
    status_row = validate_source_credentials(db, name, payload.credentials)
    return {"source": name, "valid": status_row.valid, "error": status_row.validation_error}


@router.post("/{name}/sync", response_model=SyncResponse)
async def sync_source(name: str, db: Session = Depends(get_db)):
    if name not in available_sources():
        raise HTTPException(status_code=404, detail="Unknown source")
    try:
        run = run_sync_for_source(db, name)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return SyncResponse(run_id=run.run_id, source=run.source, status=run.status)


@router.get("/checkpoint", response_model=list[IngestStatus])
async def checkpoints(db: Session = Depends(get_db)):
    return list_sync_statuses(db)
