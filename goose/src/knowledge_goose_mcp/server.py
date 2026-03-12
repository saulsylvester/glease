from __future__ import annotations

from datetime import datetime
from typing import Any

from knowledge_core.db import session_scope
from knowledge_core.search import search_documents
from knowledge_core.sync import list_source_statuses
from knowledge_core.types import SearchQuery
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Glease")


def _index_unavailable(exc: Exception) -> dict[str, str]:
    return {
        "status": "unavailable",
        "message": f"Shared index is unavailable: {exc}",
    }


@mcp.tool()
def search_knowledge(
    query: str = "",
    source: str | None = None,
    author: str | None = None,
    channel_or_repo: str | None = None,
    source_type: str | None = None,
    state: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    try:
        with session_scope() as db:
            page = search_documents(
                db,
                SearchQuery(
                    query=query,
                    source=source,
                    author=author,
                    channel_or_repo=channel_or_repo,
                    source_type=source_type,
                    state=state,
                    from_date=datetime.fromisoformat(from_date) if from_date else None,
                    to_date=datetime.fromisoformat(to_date) if to_date else None,
                    limit=limit,
                    offset=0,
                ),
            )
        return {
            "total": page.total,
            "items": [
                {
                    "document_id": item.id,
                    "title": item.title,
                    "source": item.source,
                    "source_type": item.source_type,
                    "snippet": item.snippet,
                    "url": item.url,
                }
                for item in page.items
            ],
        }
    except Exception as exc:
        return _index_unavailable(exc)


@mcp.tool()
def list_sources() -> list[dict[str, Any]] | dict[str, str]:
    try:
        with session_scope() as db:
            rows = list_source_statuses(db)
        return [row.model_dump(mode="json") for row in rows]
    except Exception as exc:
        return _index_unavailable(exc)


def main() -> None:
    mcp.run(transport="stdio")
