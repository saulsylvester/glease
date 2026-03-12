# Glean replacement (local first)

Self-hosted local replacement for search over Slack + GitHub + Jira.

## Services
- `backend` – FastAPI API + connectors + indexer
- `worker` – APScheduler sync worker
- `web` – React UI
- `db` – Postgres
- `search` – OpenSearch

## Quick start

```bash
docker compose up --build
```

Open:
- UI: http://localhost:5173
- API: http://localhost:8000/health

### Connectors
Use the UI "Sources" cards and submit credentials for Slack / GitHub / Jira.

### Sync behavior
- Configured sources can be synced manually from the UI.
- Worker runs a default 24-hour sync interval.

## Caveats
- This is a starter MVP implementation.
- API token controls access to every `/api/*` route.
- Source parsing uses public REST fields and may need adaptation for your org.
