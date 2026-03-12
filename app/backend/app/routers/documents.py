from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from uuid import UUID

from knowledge_core.db import get_db
from knowledge_core.search import get_document_response
from knowledge_core.types import DocumentResponse

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(document_id: str, db: Session = Depends(get_db)):
    try:
        doc_id = UUID(document_id)
    except Exception:
        raise HTTPException(status_code=400, detail="invalid document id")
    row = get_document_response(db, doc_id)
    if row is None:
        raise HTTPException(status_code=404, detail="document not found")
    return row
