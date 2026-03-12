from __future__ import annotations

from datetime import datetime
from sqlalchemy.orm import Session

from ..connectors.base import SourceConnector
from ..models import IngestRun, SourceConfig, SyncCheckpoint
from .indexer import upsert_document

CONNECTOR_MAP: dict[str, type[SourceConnector]] = {}


def get_connector(name: str, credentials: dict) -> SourceConnector:
    if not CONNECTOR_MAP:
        from ..connectors.slack import SlackConnector
        from ..connectors.github import GitHubConnector
        from ..connectors.jira import JiraConnector

        CONNECTOR_MAP.update(
            slack=SlackConnector,
            github=GitHubConnector,
            jira=JiraConnector,
        )

    connector_type = CONNECTOR_MAP.get(name)
    if not connector_type:
        raise ValueError(f"unknown connector: {name}")
    return connector_type(credentials)


def run_sync_for_source(db: Session, source: str) -> IngestRun:
    cfg = db.query(SourceConfig).filter(SourceConfig.source == source).one_or_none()
    if not cfg or not cfg.credentials:
        raise RuntimeError(f"Source {source} not configured")

    checkpoint = db.query(SyncCheckpoint).filter(SyncCheckpoint.source == source).one_or_none()
    if not checkpoint:
        checkpoint = SyncCheckpoint(source=source)
        db.add(checkpoint)

    run = IngestRun(source=source, status="running")
    db.add(run)
    db.flush()

    connector = get_connector(source, cfg.credentials)
    since = checkpoint.last_synced_at
    changed = 0

    try:
        for payload in connector.fetch_documents(since=since):
            if upsert_document(db, payload):
                changed += 1
        checkpoint.last_synced_at = datetime.utcnow()
        checkpoint.error_state = None
        checkpoint.items_total = changed
        checkpoint.updated_at = datetime.utcnow()
        run.status = "success"
    except Exception as exc:
        checkpoint.error_state = str(exc)
        run.status = "failed"
        run.error_message = str(exc)
        raise
    finally:
        run.ended_at = datetime.utcnow()
        run.items_processed = changed
        db.commit()

    return run


def list_status(db: Session):
    return db.query(SyncCheckpoint).all()
