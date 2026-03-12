from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict
from datetime import datetime
import hashlib
import time

import httpx

from .base import IndexedDocPayload, SourceConnector


class SlackConnector(SourceConnector):
    name = "slack"

    def _token(self) -> str:
        return str(self.credentials.get("token", ""))

    def validate(self) -> tuple[bool, str | None]:
        token = self._token()
        if not token:
            return False, "Missing token"
        headers = {"Authorization": f"Bearer {token}"}
        with httpx.Client(timeout=20) as client:
            response = client.get("https://slack.com/api/auth.test", headers=headers)
            if response.status_code != 200:
                return False, f"HTTP {response.status_code}"
            data = response.json()
            if not data.get("ok"):
                return False, str(data.get("error", "invalid token"))
        return True, None

    def _channels(self, headers) -> list[str]:
        channels = self.credentials.get("channels")
        if channels:
            return [str(x).strip() for x in str(channels).split(",") if str(x).strip()]

        with httpx.Client(timeout=20) as client:
            response = client.get("https://slack.com/api/conversations.list", headers=headers, params={"types": "public_channel,private_channel"})
            response.raise_for_status()
            data = response.json()
            if not data.get("ok"):
                return []
            return [ch["id"] for ch in data.get("channels", []) if ch.get("is_member")]

    def fetch_documents(self, since: datetime | None = None) -> Iterable[IndexedDocPayload]:
        token = self._token()
        if not token:
            return []

        headers = {"Authorization": f"Bearer {token}"}
        oldest = str(time.mktime(since.timetuple())) if since else None

        for channel_id in self._channels(headers):
            cursor = None
            while True:
                params = {"channel": channel_id, "limit": 200}
                if oldest:
                    params["oldest"] = oldest
                if cursor:
                    params["cursor"] = cursor
                with httpx.Client(timeout=20) as client:
                    resp = client.get(
                        "https://slack.com/api/conversations.history",
                        headers=headers,
                        params=params,
                    )
                resp.raise_for_status()
                data = resp.json()
                if not data.get("ok"):
                    raise RuntimeError(data.get("error", "slack-api-error"))

                for m in data.get("messages", []):
                    txt = m.get("text", "")
                    body = txt[:8000] if txt else None
                    created = datetime.utcfromtimestamp(float(m.get("ts", 0))) if m.get("ts") else None
                    key = f"{self.name}:{channel_id}:{m.get('ts')}"
                    checksum = hashlib.sha256(f"{txt}:{m.get('user')}".encode()).hexdigest()
                    yield IndexedDocPayload(
                        source=self.name,
                        source_type="message",
                        source_id=key,
                        title=m.get("text", "")[:120] if txt else f"Slack message {m.get('ts')}",
                        body=body,
                        url=f"https://slack.com/app_redirect?channel={channel_id}&message={m.get('ts')}",
                        author=m.get("user"),
                        created_at=created,
                        updated_at=created,
                        channel_or_repo=channel_id,
                        team_or_project=None,
                        labels_or_tags=["slack"],
                        participants=[m.get("user")] if m.get("user") else [],
                        state="",
                        access_scope=None,
                        raw_payload=m,
                        checksum=checksum,
                    )

                cursor = data.get("response_metadata", {}).get("next_cursor")
                if not cursor:
                    break

                time.sleep(0.5)
