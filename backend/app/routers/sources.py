from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..connectors.github import GitHubConnector
from ..connectors.jira import JiraConnector
from ..connectors.slack import SlackConnector
from ..db import get_db
from ..models import SourceConfig, SyncCheckpoint
from ..schemas import SourceCredentialsPayload, SourceStatus, SyncResponse
from ..services.sync import run_sync_for_source, list_status

router = APIRouter(prefix="/api/sources", tags=["sources"])


DEFAULT_SOURCES = {
    "slack": SlackConnector,
    "github": GitHubConnector,
    "jira": JiraConnector,
}


@router.get("", response_model=list[SourceStatus])
async def get_sources(db: Session = Depends(get_db)):
    rows = db.query(SourceConfig).all()
    status_map = {r.source: r for r in rows}
    response: list[SourceStatus] = []
    for source in DEFAULT_SOURCES:
        cfg = status_map.get(source)
        if cfg:
            response.append(SourceStatus(**cfg.__dict__))
        else:
            response.append(
                SourceStatus(
                    source=source,
                    is_enabled=False,
                    valid=False,
                    last_validated_at=None,
                    validation_error="not configured",
                )
            )
    return response


@router.post("/{name}/validate")
async def validate_source(name: str, payload: SourceCredentialsPayload, db: Session = Depends(get_db)):
    connector_cls = DEFAULT_SOURCES.get(name)
    if not connector_cls:
        raise HTTPException(status_code=404, detail="Unknown source")

    connector = connector_cls(payload.credentials)
    valid, error = connector.validate()
    cfg = db.query(SourceConfig).filter(SourceConfig.source == name).one_or_none()
    if not cfg:
        cfg = SourceConfig(source=name)
        db.add(cfg)
    cfg.credentials = payload.credentials
    cfg.is_enabled = bool(valid)
    cfg.valid = bool(valid)
    cfg.validation_error = error
    cfg.last_validated_at = datetime.utcnow()
    db.commit()
    return {"source": name, "valid": valid, "error": error}


@router.post("/{name}/sync", response_model=SyncResponse)
async def sync_source(name: str, db: Session = Depends(get_db)):
    if name not in DEFAULT_SOURCES:
        raise HTTPException(status_code=404, detail="Unknown source")
    cfg = db.query(SourceConfig).filter(SourceConfig.source == name).one_or_none()
    if not cfg:
        raise HTTPException(status_code=400, detail="Source not configured")
    run = run_sync_for_source(db, name)
    return SyncResponse(run_id=str(run.id), source=name, status=run.status)


@router.get("/checkpoint")
async def checkpoints(db: Session = Depends(get_db)):
    return list_status(db)
