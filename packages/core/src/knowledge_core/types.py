from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class SearchQuery(BaseModel):
    query: str = ""
    source: str | None = None
    channel_or_repo: str | None = None
    author: str | None = None
    source_type: str | None = None
    state: str | None = None
    from_date: datetime | None = None
    to_date: datetime | None = None
    limit: int = Field(default=25, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class SourceCredentialsPayload(BaseModel):
    credentials: dict[str, Any]


class SourceStatus(BaseModel):
    source: str
    is_enabled: bool
    valid: bool
    validation_error: str | None = None
    last_validated_at: datetime | None = None


class SyncResponse(BaseModel):
    run_id: str
    source: str
    status: str


class SyncRunSummary(BaseModel):
    run_id: str
    source: str
    status: str
    items_processed: int
    error_message: str | None = None


class SearchResultItem(BaseModel):
    id: str
    source: str
    source_type: str
    source_id: str
    title: str | None
    body: str | None
    url: str | None
    author: str | None
    created_at: datetime | None
    updated_at: datetime | None
    channel_or_repo: str | None
    team_or_project: str | None
    labels_or_tags: list[str] | None = None
    state: str | None = None
    score: float | None = None
    snippet: str | None = None


class SearchResultPage(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[SearchResultItem]


class DocumentResponse(SearchResultItem):
    participants: list[str] | None = None
    access_scope: str | None = None
    raw_payload: dict[str, Any] | None = None
    indexed_at: datetime | None


class IngestStatus(BaseModel):
    source: str
    last_synced_at: datetime | None
    next_sync_cursor: str | None
    error_state: str | None
    items_total: int
    updated_at: datetime | None


class IngestError(BaseModel):
    source: str
    error_state: str | None
    items_total: int
    updated_at: datetime | None
