from __future__ import annotations

from opensearchpy import OpenSearch

from .config import settings


def get_search_client() -> OpenSearch | None:
    try:
        return OpenSearch(
            hosts=[settings.opensearch_url],
            use_ssl=False,
            verify_certs=False,
            ssl_show_warn=False,
            timeout=20,
        )
    except Exception:
        return None


def ensure_index(client: OpenSearch | None) -> None:
    if client is None:
        return
    index_name = settings.opensearch_index
    if client.indices.exists(index=index_name):
        return

    client.indices.create(
        index=index_name,
        body={
            "mappings": {
                "properties": {
                    "title": {"type": "text"},
                    "body": {"type": "text"},
                    "source": {"type": "keyword"},
                    "source_type": {"type": "keyword"},
                    "source_id": {"type": "keyword"},
                    "author": {"type": "keyword"},
                    "channel_or_repo": {"type": "keyword"},
                    "team_or_project": {"type": "keyword"},
                    "state": {"type": "keyword"},
                    "labels_or_tags": {"type": "keyword"},
                    "participants": {"type": "keyword"},
                    "access_scope": {"type": "keyword"},
                    "created_at": {"type": "date"},
                    "updated_at": {"type": "date"},
                }
            }
        },
    )
