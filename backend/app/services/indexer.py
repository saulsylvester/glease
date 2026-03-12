from __future__ import annotations

import hashlib
from datetime import datetime

from sqlalchemy.orm import Session

from ..config import settings
from ..models import IndexedDocument
from .search_client import ensure_index, get_search_client


def make_checksum(payload: dict) -> str:
    raw = str(payload or {})
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _to_doc_dict(doc: IndexedDocument) -> dict:
    return {
        "source": doc.source,
        "source_type": doc.source_type,
        "source_id": doc.source_id,
        "title": doc.title,
        "body": doc.body,
        "url": doc.url,
        "author": doc.author,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
        "updated_at": doc.updated_at.isoformat() if doc.updated_at else None,
        "channel_or_repo": doc.channel_or_repo,
        "team_or_project": doc.team_or_project,
        "labels_or_tags": doc.labels_or_tags,
        "participants": doc.participants,
        "state": doc.state,
        "access_scope": doc.access_scope,
    }


def upsert_document(db: Session, payload) -> bool:
    checksum = payload.checksum or make_checksum(payload.raw_payload or {})

    existing = db.query(IndexedDocument).filter_by(source=payload.source, source_id=payload.source_id).one_or_none()
    changed = False

    if existing:
        if existing.checksum == checksum:
            return False

        existing.source_type = payload.source_type
        existing.title = payload.title
        existing.body = payload.body
        existing.url = payload.url
        existing.author = payload.author
        existing.created_at = payload.created_at
        existing.updated_at = payload.updated_at
        existing.channel_or_repo = payload.channel_or_repo
        existing.team_or_project = payload.team_or_project
        existing.labels_or_tags = payload.labels_or_tags
        existing.participants = payload.participants
        existing.state = payload.state
        existing.access_scope = payload.access_scope
        existing.raw_payload = payload.raw_payload
        existing.checksum = checksum
        existing.indexed_at = datetime.utcnow()
        db.flush()
        _index_to_search(existing)
        return True

    doc = IndexedDocument(
        source=payload.source,
        source_type=payload.source_type,
        source_id=payload.source_id,
        title=payload.title,
        body=payload.body,
        url=payload.url,
        author=payload.author,
        created_at=payload.created_at,
        updated_at=payload.updated_at,
        channel_or_repo=payload.channel_or_repo,
        team_or_project=payload.team_or_project,
        labels_or_tags=payload.labels_or_tags,
        participants=payload.participants,
        state=payload.state,
        access_scope=payload.access_scope,
        raw_payload=payload.raw_payload,
        checksum=checksum,
    )
    db.add(doc)
    db.flush()
    _index_to_search(doc)
    return True


def _index_to_search(doc: IndexedDocument) -> None:
    client = get_search_client()
    if not client:
        return

    ensure_index(client)
    payload = _to_doc_dict(doc)
    client.index(index=settings.opensearch_index, id=str(doc.id), document=payload, refresh=True)
