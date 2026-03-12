from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from knowledge_core.db import get_db
from knowledge_core.sync import list_sync_errors, list_sync_statuses
from knowledge_core.types import IngestError, IngestStatus

router = APIRouter(prefix="/api/ingest", tags=["ingest"])


@router.get("/status", response_model=list[IngestStatus])
async def status(db: Session = Depends(get_db)):
    return list_sync_statuses(db)


@router.get("/errors", response_model=list[IngestError])
async def errors(db: Session = Depends(get_db)):
    return list_sync_errors(db)
