from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from ..schemas import SearchResponseItem


@dataclass
class IndexedDocPayload:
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
    participants: list[str] | None = None
    state: str | None = None
    access_scope: str | None = None
    raw_payload: dict | None = None
    checksum: str | None = None


class SourceConnector:
    name = "base"

    def __init__(self, credentials: dict[str, object]):
        self.credentials = credentials

    def validate(self) -> tuple[bool, str | None]:
        return True, None

    def fetch_documents(self, since: datetime | None = None) -> Iterable[IndexedDocPayload]:
        raise NotImplementedError
