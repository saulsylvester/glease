from __future__ import annotations

from datetime import datetime
from typing import Any, List

from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..config import settings
from ..models import IndexedDocument
from ..services.search_client import ensure_index, get_search_client


def search_db_fallback(db: Session, q: str, filters, limit: int, offset: int):
    query = db.query(IndexedDocument)

    if q:
        pattern = f"%{q}%"
        query = query.filter(or_(IndexedDocument.title.ilike(pattern), IndexedDocument.body.ilike(pattern)))

    if filters.get("source"):
        query = query.filter(IndexedDocument.source == filters["source"])
    if filters.get("author"):
        query = query.filter(IndexedDocument.author == filters["author"])
    if filters.get("channel_or_repo"):
        query = query.filter(IndexedDocument.channel_or_repo == filters["channel_or_repo"])
    if filters.get("source_type"):
        query = query.filter(IndexedDocument.source_type == filters["source_type"])
    if filters.get("state"):
        query = query.filter(IndexedDocument.state == filters["state"])

    if filters.get("from"):
        query = query.filter(IndexedDocument.updated_at >= filters["from"])
    if filters.get("to"):
        query = query.filter(IndexedDocument.updated_at <= filters["to"])

    total = query.count()
    rows = query.order_by(IndexedDocument.updated_at.desc().nullslast()).offset(offset).limit(limit).all()

    return total, [
        {
            "id": str(row.id),
            "source": row.source,
            "source_type": row.source_type,
            "source_id": row.source_id,
            "title": row.title,
            "body": row.body,
            "url": row.url,
            "author": row.author,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
            "channel_or_repo": row.channel_or_repo,
            "team_or_project": row.team_or_project,
            "labels_or_tags": row.labels_or_tags,
            "state": row.state,
            "score": None,
            "snippet": (row.body or "")[:240] if row.body else None,
        }
        for row in rows
    ]


def _highlight_snippet(highlights: dict[str, List[str]]) -> str:
    if not highlights:
        return ""
    parts: list[str] = []
    parts.extend(highlights.get("title", []))
    parts.extend(highlights.get("body", []))
    return " ".join(parts)[:600]


def search(
    db: Session,
    q: str,
    source: str | None,
    channel_or_repo: str | None,
    author: str | None,
    source_type: str | None,
    state: str | None,
    from_dt: datetime | None,
    to_dt: datetime | None,
    limit: int,
    offset: int,
):
    client = get_search_client()

    if not client:
        return search_db_fallback(
            db,
            q,
            {
                "source": source,
                "author": author,
                "channel_or_repo": channel_or_repo,
                "source_type": source_type,
                "state": state,
                "from": from_dt,
                "to": to_dt,
            },
            limit,
            offset,
        )

    ensure_index(client)

    filters = []
    if source:
        filters.append({"term": {"source": source}})
    if channel_or_repo:
        filters.append({"term": {"channel_or_repo": channel_or_repo}})
    if author:
        filters.append({"term": {"author": author}})
    if source_type:
        filters.append({"term": {"source_type": source_type}})
    if state:
        filters.append({"term": {"state": state}})

    date_range: dict = {}
    if from_dt or to_dt:
        if from_dt:
            date_range["gte"] = from_dt.isoformat()
        if to_dt:
            date_range["lte"] = to_dt.isoformat()
        filters.append({"range": {"updated_at": date_range}})

    if q:
        query_body = {
            "function_score": {
                "query": {
                    "bool": {
                        "must": [{"multi_match": {"query": q, "fields": ["title^3", "body"]}}],
                        "filter": filters,
                    }
                },
                "functions": [
                    {"gauss": {"updated_at": {"origin": "now", "scale": "30d", "offset": "1d", "decay": 0.6}}}
                ],
                "boost_mode": "sum",
                "score_mode": "sum",
            }
        }
    else:
        query_body = {"bool": {"filter": filters}}

    resp = client.search(
        index=settings.opensearch_index,
        query=query_body,
        from_=offset,
        size=limit,
        highlight={"fields": {"title": {"number_of_fragments": 0}, "body": {"number_of_fragments": 0}},
                   },
    )

    total = resp.get("hits", {}).get("total", {}).get("value", 0)
    results = []

    for hit in resp.get("hits", {}).get("hits", []):
        source_payload = hit.get("_source", {})
        source_name = source_payload.get("source")
        source_id = source_payload.get("source_id")

        row = db.query(IndexedDocument).filter(
            IndexedDocument.source == source_name,
            IndexedDocument.source_id == source_id,
        ).one_or_none()

        if row:
            results.append(
                {
                    "id": str(row.id),
                    "source": row.source,
                    "source_type": row.source_type,
                    "source_id": row.source_id,
                    "title": row.title,
                    "body": row.body,
                    "url": row.url,
                    "author": row.author,
                    "created_at": row.created_at,
                    "updated_at": row.updated_at,
                    "channel_or_repo": row.channel_or_repo,
                    "team_or_project": row.team_or_project,
                    "labels_or_tags": row.labels_or_tags,
                    "state": row.state,
                    "score": hit.get("_score"),
                    "snippet": _highlight_snippet(hit.get("highlight", {})),
                }
            )
            continue

        results.append(
            {
                "id": str(source_id or ""),
                "source": source_payload.get("source"),
                "source_type": source_payload.get("source_type"),
                "source_id": source_id,
                "title": source_payload.get("title"),
                "body": source_payload.get("body"),
                "url": source_payload.get("url"),
                "author": source_payload.get("author"),
                "created_at": source_payload.get("created_at"),
                "updated_at": source_payload.get("updated_at"),
                "channel_or_repo": source_payload.get("channel_or_repo"),
                "team_or_project": source_payload.get("team_or_project"),
                "labels_or_tags": source_payload.get("labels_or_tags"),
                "state": source_payload.get("state"),
                "score": hit.get("_score"),
                "snippet": _highlight_snippet(hit.get("highlight", {})),
            }
        )

    return total, results
