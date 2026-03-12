from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
import hashlib

import httpx

from .base import IndexedDocPayload, SourceConnector


class GitHubConnector(SourceConnector):
    name = "github"

    def _headers(self):
        token = str(self.credentials.get("token", "")).strip()
        if not token:
            return {}
        return {"Authorization": f"token {token}", "Accept": "application/vnd.github+json"}

    def validate(self) -> tuple[bool, str | None]:
        headers = self._headers()
        if not headers:
            return False, "Missing token"
        with httpx.Client(timeout=20) as client:
            response = client.get("https://api.github.com/user", headers=headers)
            if response.status_code == 401:
                return False, "invalid token"
            if response.status_code >= 300:
                return False, f"HTTP {response.status_code}"
        return True, None

    def _repos(self) -> list[str]:
        repos = self.credentials.get("repos")
        owner = self.credentials.get("owner")
        if repos:
            if isinstance(repos, str):
                return [r.strip() for r in repos.split(",") if r.strip()]
            return [str(r).strip() for r in repos]
        if owner:
            return [str(owner).strip()]
        return []

    def fetch_documents(self, since: datetime | None = None) -> Iterable[IndexedDocPayload]:
        headers = self._headers()
        if not headers:
            return []
        since_ts = None
        if since:
            since_ts = since.strftime("%Y-%m-%dT%H:%M:%SZ")

        for repo in self._repos():
            page = 1
            while True:
                params = {"state": "all", "per_page": 100, "page": page}
                if since_ts:
                    params["since"] = since_ts
                with httpx.Client(timeout=20) as client:
                    response = client.get(
                        f"https://api.github.com/repos/{repo}/issues",
                        headers=headers,
                        params=params,
                    )
                if response.status_code >= 300:
                    raise RuntimeError(f"github request failed: {response.status_code}")
                issues = response.json()
                if not issues:
                    break

                for item in issues:
                    if item.get("pull_request"):
                        source_type = "pull_request"
                    else:
                        source_type = "issue"
                    body = item.get("body") or ""
                    updated = item.get("updated_at")
                    updated_dt = datetime.fromisoformat(updated.replace("Z", "+00:00")) if updated else None
                    created = item.get("created_at")
                    created_dt = datetime.fromisoformat(created.replace("Z", "+00:00")) if created else None
                    key = f"{repo}:{item.get('number')}:{item.get('node_id')}"
                    checksum = hashlib.sha256(f"{item.get('title')}{item.get('body')}{item.get('updated_at')}".encode()).hexdigest()
                    yield IndexedDocPayload(
                        source=self.name,
                        source_type=source_type,
                        source_id=key,
                        title=item.get("title") or f"GitHub {source_type} {item.get('number')}",
                        body=body[:8000],
                        url=item.get("html_url"),
                        author=(item.get("user") or {}).get("login"),
                        created_at=created_dt,
                        updated_at=updated_dt,
                        channel_or_repo=repo,
                        team_or_project=repo.split("/")[0],
                        labels_or_tags=[l.get("name") for l in item.get("labels", [])],
                        participants=[c.get("login") for c in item.get("assignees", [])],
                        state=item.get("state"),
                        raw_payload=item,
                        checksum=checksum,
                    )
                page += 1
                if len(issues) < 100:
                    break
