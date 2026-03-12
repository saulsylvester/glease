from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from knowledge_core.db import get_db
from knowledge_core.search import search_documents as run_search
from knowledge_core.types import SearchQuery, SearchResultPage

router = APIRouter(prefix="/api/search", tags=["search"])


@router.get("", response_model=SearchResultPage)
def search_documents(
    q: str = "",
    source: str | None = None,
    channel_or_repo: str | None = None,
    author: str | None = None,
    type: str | None = None,
    state: str | None = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    limit: int = 25,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    return run_search(
        db,
        SearchQuery(
            query=q,
            source=source,
            channel_or_repo=channel_or_repo,
            author=author,
            source_type=type or None,
            state=state,
            from_date=from_date,
            to_date=to_date,
            limit=limit,
            offset=offset,
        ),
    )
