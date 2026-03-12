from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import SearchResponse
from ..services.search_service import search

router = APIRouter(prefix="/api/search", tags=["search"])


@router.get("", response_model=SearchResponse)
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
    source_type = type if type else None
    total, rows = search(
        db=db,
        q=q,
        source=source,
        channel_or_repo=channel_or_repo,
        author=author,
        source_type=source_type,
        state=state,
        from_dt=from_date,
        to_dt=to_date,
        limit=limit,
        offset=offset,
    )

    return SearchResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[
            {
                "id": row["id"],
                "source": row["source"],
                "source_type": row["source_type"],
                "source_id": row["source_id"],
                "title": row["title"],
                "body": row["body"],
                "url": row["url"],
                "author": row["author"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "channel_or_repo": row["channel_or_repo"],
                "team_or_project": row["team_or_project"],
                "labels_or_tags": row["labels_or_tags"],
                "state": row["state"],
                "score": row.get("score"),
                "snippet": row.get("snippet"),
            }
            for row in rows
        ],
    )
