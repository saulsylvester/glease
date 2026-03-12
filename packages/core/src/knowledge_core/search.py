from __future__ import annotations

from uuid import UUID

from sqlalchemy import or_
from sqlalchemy.orm import Session

from .config import settings
from .models import IndexedDocument
from .search_client import ensure_index, get_search_client
from .types import DocumentResponse, SearchQuery, SearchResultItem, SearchResultPage


def _row_to_search_result(row: IndexedDocument, score: float | None = None, snippet: str | None = None) -> SearchResultItem:
    return SearchResultItem(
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
        score=score,
        snippet=snippet or ((row.body or "")[:240] if row.body else None),
    )


def _row_to_document(row: IndexedDocument) -> DocumentResponse:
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
        score=None,
        snippet=None,
        participants=row.participants,
        access_scope=row.access_scope,
        raw_payload=row.raw_payload,
        indexed_at=row.indexed_at,
    )


def _highlight_snippet(highlights: dict[str, list[str]]) -> str:
    if not highlights:
        return ""
    return " ".join(highlights.get("title", []) + highlights.get("body", []))[:600]


def _search_db_fallback(db: Session, search_query: SearchQuery) -> SearchResultPage:
    query = db.query(IndexedDocument)
    if search_query.query:
        pattern = f"%{search_query.query}%"
        query = query.filter(or_(IndexedDocument.title.ilike(pattern), IndexedDocument.body.ilike(pattern)))
    if search_query.source:
        query = query.filter(IndexedDocument.source == search_query.source)
    if search_query.author:
        query = query.filter(IndexedDocument.author == search_query.author)
    if search_query.channel_or_repo:
        query = query.filter(IndexedDocument.channel_or_repo == search_query.channel_or_repo)
    if search_query.source_type:
        query = query.filter(IndexedDocument.source_type == search_query.source_type)
    if search_query.state:
        query = query.filter(IndexedDocument.state == search_query.state)
    if search_query.from_date:
        query = query.filter(IndexedDocument.updated_at >= search_query.from_date)
    if search_query.to_date:
        query = query.filter(IndexedDocument.updated_at <= search_query.to_date)

    total = query.count()
    rows = query.order_by(IndexedDocument.updated_at.desc().nullslast()).offset(search_query.offset).limit(search_query.limit).all()
    return SearchResultPage(
        total=total,
        limit=search_query.limit,
        offset=search_query.offset,
        items=[_row_to_search_result(row) for row in rows],
    )


def search_documents(db: Session, search_query: SearchQuery) -> SearchResultPage:
    client = get_search_client()
    if client is None:
        return _search_db_fallback(db, search_query)

    try:
        ensure_index(client)
        filters = []
        if search_query.source:
            filters.append({"term": {"source": search_query.source}})
        if search_query.channel_or_repo:
            filters.append({"term": {"channel_or_repo": search_query.channel_or_repo}})
        if search_query.author:
            filters.append({"term": {"author": search_query.author}})
        if search_query.source_type:
            filters.append({"term": {"source_type": search_query.source_type}})
        if search_query.state:
            filters.append({"term": {"state": search_query.state}})
        if search_query.from_date or search_query.to_date:
            range_query: dict[str, str] = {}
            if search_query.from_date:
                range_query["gte"] = search_query.from_date.isoformat()
            if search_query.to_date:
                range_query["lte"] = search_query.to_date.isoformat()
            filters.append({"range": {"updated_at": range_query}})

        if search_query.query:
            query_body = {
                "function_score": {
                    "query": {
                        "bool": {
                            "must": [{"multi_match": {"query": search_query.query, "fields": ["title^3", "body"]}}],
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

        response = client.search(
            index=settings.opensearch_index,
            query=query_body,
            from_=search_query.offset,
            size=search_query.limit,
            highlight={"fields": {"title": {"number_of_fragments": 0}, "body": {"number_of_fragments": 0}}},
        )
    except Exception:
        return _search_db_fallback(db, search_query)

    items: list[SearchResultItem] = []
    for hit in response.get("hits", {}).get("hits", []):
        source_payload = hit.get("_source", {})
        source_name = source_payload.get("source")
        source_id = source_payload.get("source_id")
        row = db.query(IndexedDocument).filter(
            IndexedDocument.source == source_name,
            IndexedDocument.source_id == source_id,
        ).one_or_none()
        if row is not None:
            items.append(_row_to_search_result(row, hit.get("_score"), _highlight_snippet(hit.get("highlight", {}))))
            continue
        items.append(
            SearchResultItem(
                id=str(source_id or ""),
                source=source_payload.get("source", ""),
                source_type=source_payload.get("source_type", ""),
                source_id=str(source_id or ""),
                title=source_payload.get("title"),
                body=source_payload.get("body"),
                url=source_payload.get("url"),
                author=source_payload.get("author"),
                created_at=source_payload.get("created_at"),
                updated_at=source_payload.get("updated_at"),
                channel_or_repo=source_payload.get("channel_or_repo"),
                team_or_project=source_payload.get("team_or_project"),
                labels_or_tags=source_payload.get("labels_or_tags"),
                state=source_payload.get("state"),
                score=hit.get("_score"),
                snippet=_highlight_snippet(hit.get("highlight", {})),
            )
        )

    return SearchResultPage(
        total=response.get("hits", {}).get("total", {}).get("value", 0),
        limit=search_query.limit,
        offset=search_query.offset,
        items=items,
    )


def get_document_response(db: Session, document_id: UUID) -> DocumentResponse | None:
    row = db.query(IndexedDocument).filter(IndexedDocument.id == document_id).one_or_none()
    if row is None:
        return None
    return _row_to_document(row)
