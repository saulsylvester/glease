from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from .connectors import GitHubConnector, JiraConnector, SlackConnector, SourceConnector
from .indexer import upsert_document
from .models import IngestRun, SourceConfig, SyncCheckpoint
from .types import IngestError, IngestStatus, SourceStatus, SyncRunSummary

CONNECTOR_REGISTRY: dict[str, type[SourceConnector]] = {
    "slack": SlackConnector,
    "github": GitHubConnector,
    "jira": JiraConnector,
}


def available_sources() -> tuple[str, ...]:
    return tuple(CONNECTOR_REGISTRY.keys())


def get_connector(name: str, credentials: dict) -> SourceConnector:
    connector_type = CONNECTOR_REGISTRY.get(name)
    if connector_type is None:
        raise ValueError(f"unknown connector: {name}")
    return connector_type(credentials)


def _to_source_status(row: SourceConfig | None, source: str) -> SourceStatus:
    if row is None:
        return SourceStatus(
            source=source,
            is_enabled=False,
            valid=False,
            last_validated_at=None,
            validation_error="not configured",
        )
    return SourceStatus(
        source=row.source,
        is_enabled=row.is_enabled,
        valid=row.valid,
        validation_error=row.validation_error,
        last_validated_at=row.last_validated_at,
    )


def list_source_statuses(db: Session) -> list[SourceStatus]:
    rows = {row.source: row for row in db.query(SourceConfig).all()}
    return [_to_source_status(rows.get(source), source) for source in available_sources()]


def validate_source_credentials(db: Session, source: str, credentials: dict) -> SourceStatus:
    connector = get_connector(source, credentials)
    valid, error = connector.validate()

    config_row = db.query(SourceConfig).filter(SourceConfig.source == source).one_or_none()
    if config_row is None:
        config_row = SourceConfig(source=source)
        db.add(config_row)

    config_row.credentials = credentials
    config_row.is_enabled = bool(valid)
    config_row.valid = bool(valid)
    config_row.validation_error = error
    config_row.last_validated_at = datetime.utcnow()
    db.commit()
    return _to_source_status(config_row, source)


def run_sync_for_source(db: Session, source: str) -> SyncRunSummary:
    config_row = db.query(SourceConfig).filter(SourceConfig.source == source).one_or_none()
    if config_row is None or not config_row.credentials:
        raise RuntimeError(f"Source {source} not configured")

    checkpoint = db.query(SyncCheckpoint).filter(SyncCheckpoint.source == source).one_or_none()
    if checkpoint is None:
        checkpoint = SyncCheckpoint(source=source)
        db.add(checkpoint)

    run = IngestRun(source=source, status="running")
    db.add(run)
    db.flush()

    changed = 0
    try:
        connector = get_connector(source, config_row.credentials)
        for payload in connector.fetch_documents(since=checkpoint.last_synced_at):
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

    return SyncRunSummary(
        run_id=str(run.id),
        source=source,
        status=run.status,
        items_processed=run.items_processed,
        error_message=run.error_message,
    )


def list_sync_statuses(db: Session) -> list[IngestStatus]:
    return [
        IngestStatus(
            source=row.source,
            last_synced_at=row.last_synced_at,
            next_sync_cursor=row.next_sync_cursor,
            error_state=row.error_state,
            items_total=row.items_total,
            updated_at=row.updated_at,
        )
        for row in db.query(SyncCheckpoint).all()
    ]


def list_sync_errors(db: Session) -> list[IngestError]:
    return [
        IngestError(
            source=row.source,
            error_state=row.error_state,
            items_total=row.items_total,
            updated_at=row.updated_at,
        )
        for row in db.query(SyncCheckpoint).filter(SyncCheckpoint.error_state.is_not(None)).all()
    ]


def list_enabled_sources(db: Session) -> list[str]:
    return [row.source for row in db.query(SourceConfig).filter(SourceConfig.is_enabled.is_(True)).all()]
