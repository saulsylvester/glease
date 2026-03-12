from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
import hashlib

import httpx

from .base import IndexedDocPayload, SourceConnector


class GitHubConnector(SourceConnector):
    name = "github"

    def _headers(self) -> dict[str, str]:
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
        if not repos:
            return []
        if isinstance(repos, str):
            return [repo.strip() for repo in repos.split(",") if repo.strip()]
        return [str(repo).strip() for repo in repos]

    def fetch_documents(self, since: datetime | None = None) -> Iterable[IndexedDocPayload]:
        headers = self._headers()
        if not headers:
            return []
        since_ts = since.strftime("%Y-%m-%dT%H:%M:%SZ") if since else None

        for repo in self._repos():
            page = 1
            while True:
                params: dict[str, str | int] = {"state": "all", "per_page": 100, "page": page}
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

                for issue in issues:
                    source_type = "pull_request" if issue.get("pull_request") else "issue"
                    updated = issue.get("updated_at")
                    created = issue.get("created_at")
                    updated_dt = datetime.fromisoformat(updated.replace("Z", "+00:00")) if updated else None
                    created_dt = datetime.fromisoformat(created.replace("Z", "+00:00")) if created else None
                    checksum = hashlib.sha256(
                        f"{issue.get('title')}{issue.get('body')}{issue.get('updated_at')}".encode()
                    ).hexdigest()
                    yield IndexedDocPayload(
                        source=self.name,
                        source_type=source_type,
                        source_id=f"{repo}:{issue.get('number')}:{issue.get('node_id')}",
                        title=issue.get("title") or f"GitHub {source_type} {issue.get('number')}",
                        body=(issue.get("body") or "")[:8000],
                        url=issue.get("html_url"),
                        author=(issue.get("user") or {}).get("login"),
                        created_at=created_dt,
                        updated_at=updated_dt,
                        channel_or_repo=repo,
                        team_or_project=repo.split("/")[0],
                        labels_or_tags=[label.get("name") for label in issue.get("labels", [])],
                        participants=[assignee.get("login") for assignee in issue.get("assignees", [])],
                        state=issue.get("state"),
                        raw_payload=issue,
                        checksum=checksum,
                    )
                page += 1
                if len(issues) < 100:
                    break
