from __future__ import annotations

from collections.abc import Iterable
from base64 import b64encode
from datetime import datetime
import hashlib

import httpx

from .base import IndexedDocPayload, SourceConnector


class JiraConnector(SourceConnector):
    name = "jira"

    def _base_url(self) -> str:
        base = str(self.credentials.get("base_url", "")).rstrip("/")
        if not base:
            return ""
        if base.endswith("/rest/api/3"):
            return base
        return f"{base}/rest/api/3"

    def _auth(self) -> str:
        email = str(self.credentials.get("email", "")).strip()
        token = str(self.credentials.get("token", "")).strip()
        if not email or not token:
            return ""
        return b64encode(f"{email}:{token}".encode()).decode()

    def _headers(self) -> dict[str, str]:
        auth = self._auth()
        if not auth:
            return {}
        return {"Authorization": f"Basic {auth}", "Accept": "application/json"}

    def validate(self) -> tuple[bool, str | None]:
        base = self._base_url()
        headers = self._headers()
        if not base or not headers:
            return False, "Missing base_url, email, or token"
        with httpx.Client(timeout=20) as client:
            response = client.get(f"{base}/myself", headers=headers)
            if response.status_code == 401:
                return False, "invalid credentials"
            if response.status_code >= 300:
                return False, f"HTTP {response.status_code}"
        return True, None

    def fetch_documents(self, since: datetime | None = None) -> Iterable[IndexedDocPayload]:
        base = self._base_url()
        headers = self._headers()
        if not base or not headers:
            return []

        jql = str(self.credentials.get("jql", "")) or "ORDER BY updated DESC"
        if since:
            jql = f"updated >= '{since.isoformat()}' AND ({jql})"
        start_at = 0

        while True:
            with httpx.Client(timeout=30) as client:
                response = client.get(
                    f"{base}/search",
                    headers=headers,
                    params={
                        "jql": jql,
                        "startAt": start_at,
                        "maxResults": 100,
                        "fields": "summary,description,created,updated,labels,assignee,status,reporter,issuetype,comment,url,project",
                    },
                )
            response.raise_for_status()
            data = response.json()
            issues = data.get("issues", [])
            if not issues:
                break

            for issue in issues:
                key = issue.get("key")
                fields = issue.get("fields", {})
                description = fields.get("description")
                body = description.get("content") if isinstance(description, dict) else description
                updated = fields.get("updated")
                created = fields.get("created")
                updated_dt = datetime.fromisoformat(updated.replace("Z", "+00:00")) if updated else None
                created_dt = datetime.fromisoformat(created.replace("Z", "+00:00")) if created else None
                project = fields.get("project", {})
                assignee = fields.get("assignee")
                checksum = hashlib.sha256(
                    f"{key}:{fields.get('updated')}:{fields.get('summary')}".encode()
                ).hexdigest()
                yield IndexedDocPayload(
                    source=self.name,
                    source_type=(fields.get("issuetype") or {}).get("name", "issue").lower(),
                    source_id=str(key),
                    title=fields.get("summary") or key,
                    body=str(body)[:8000] if body else None,
                    url=f"{self._base_url().replace('/rest/api/3', '')}/browse/{key}",
                    author=(fields.get("reporter") or {}).get("displayName"),
                    created_at=created_dt,
                    updated_at=updated_dt,
                    channel_or_repo=project.get("key"),
                    team_or_project=project.get("name"),
                    labels_or_tags=list(fields.get("labels", [])),
                    participants=[assignee.get("displayName")] if assignee else [],
                    state=(fields.get("status") or {}).get("name"),
                    access_scope="jira",
                    raw_payload=issue,
                    checksum=checksum,
                )
            start_at += len(issues)
            if start_at >= data.get("total", 0):
                break
