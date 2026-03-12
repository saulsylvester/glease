from __future__ import annotations

from collections.abc import Iterable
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

    def _channels(self, headers: dict[str, str]) -> list[str]:
        channels = self.credentials.get("channels")
        if channels:
            return [str(x).strip() for x in str(channels).split(",") if str(x).strip()]

        with httpx.Client(timeout=20) as client:
            response = client.get(
                "https://slack.com/api/conversations.list",
                headers=headers,
                params={"types": "public_channel,private_channel"},
            )
            response.raise_for_status()
            data = response.json()
            if not data.get("ok"):
                return []
            return [channel["id"] for channel in data.get("channels", []) if channel.get("is_member")]

    def fetch_documents(self, since: datetime | None = None) -> Iterable[IndexedDocPayload]:
        token = self._token()
        if not token:
            return []

        headers = {"Authorization": f"Bearer {token}"}
        oldest = str(time.mktime(since.timetuple())) if since else None

        for channel_id in self._channels(headers):
            cursor = None
            while True:
                params: dict[str, str | int] = {"channel": channel_id, "limit": 200}
                if oldest:
                    params["oldest"] = oldest
                if cursor:
                    params["cursor"] = cursor
                with httpx.Client(timeout=20) as client:
                    response = client.get(
                        "https://slack.com/api/conversations.history",
                        headers=headers,
                        params=params,
                    )
                response.raise_for_status()
                data = response.json()
                if not data.get("ok"):
                    raise RuntimeError(data.get("error", "slack-api-error"))

                for message in data.get("messages", []):
                    text = message.get("text", "")
                    created = datetime.utcfromtimestamp(float(message.get("ts", 0))) if message.get("ts") else None
                    source_id = f"{self.name}:{channel_id}:{message.get('ts')}"
                    checksum = hashlib.sha256(f"{text}:{message.get('user')}".encode()).hexdigest()
                    yield IndexedDocPayload(
                        source=self.name,
                        source_type="message",
                        source_id=source_id,
                        title=text[:120] if text else f"Slack message {message.get('ts')}",
                        body=text[:8000] if text else None,
                        url=f"https://slack.com/app_redirect?channel={channel_id}&message={message.get('ts')}",
                        author=message.get("user"),
                        created_at=created,
                        updated_at=created,
                        channel_or_repo=channel_id,
                        team_or_project=None,
                        labels_or_tags=["slack"],
                        participants=[message.get("user")] if message.get("user") else [],
                        raw_payload=message,
                        checksum=checksum,
                    )

                cursor = data.get("response_metadata", {}).get("next_cursor")
                if not cursor:
                    break
                time.sleep(0.5)
