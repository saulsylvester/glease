from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from uuid import UUID

from ..db import get_db
from ..models import IndexedDocument
from ..schemas import DocumentResponse

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(document_id: str, db: Session = Depends(get_db)):
    try:
        doc_id = UUID(document_id)
    except Exception:
        raise HTTPException(status_code=400, detail="invalid document id")
    row = db.query(IndexedDocument).filter(IndexedDocument.id == doc_id).one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="document not found")
    return DocumentResponse(
        id=str(row.id),
        source=row.source,
        source_type=row.source_type,
        source_id=row.source_id,
        title=row.title,
        body=row.body,
        url=row.url,
        author=row.author,
        created_at=row.created_at,
        updated_at=row.updated_at,
        channel_or_repo=row.channel_or_repo,
        team_or_project=row.team_or_project,
        labels_or_tags=row.labels_or_tags,
        state=row.state,
        participants=row.participants,
        access_scope=row.access_scope,
        raw_payload=row.raw_payload,
        indexed_at=row.indexed_at,
    )
