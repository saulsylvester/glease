from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import SyncCheckpoint, IngestRun
from ..schemas import IngestError, IngestStatus

router = APIRouter(prefix="/api/ingest", tags=["ingest"])


@router.get("/status", response_model=list[IngestStatus])
async def status(db: Session = Depends(get_db)):
    checkpoints = db.query(SyncCheckpoint).all()
    return [
        IngestStatus(
            source=c.source,
            last_synced_at=c.last_synced_at,
            next_sync_cursor=c.next_sync_cursor,
            error_state=c.error_state,
            items_total=c.items_total,
            updated_at=c.updated_at,
        )
        for c in checkpoints
    ]


@router.get("/errors", response_model=list[IngestError])
async def errors(db: Session = Depends(get_db)):
    q = db.query(SyncCheckpoint).filter(SyncCheckpoint.error_state.is_not(None))
    return [
        IngestError(
            source=c.source,
            error_state=c.error_state,
            items_total=c.items_total,
            updated_at=c.updated_at,
        )
        for c in q.all()
    ]
