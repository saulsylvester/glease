# Knowledge Search + Goose Bridge

This repo now has two surfaces over one shared knowledge core:

- `app/` is the standalone local search application.
- `goose/` is a read-only MCP companion for Goose.
- `packages/core/` contains the shared connectors, persistence, indexing, and search logic.

## Run the app

From the repo root:

```bash
docker compose up --build
```

Open:

- UI: `http://localhost:5173`
- API: `http://localhost:8000/health`

Credentials for Slack, GitHub, and Jira are configured through the app UI. The worker keeps the shared corpus fresh and both the app and Goose use the same Postgres/OpenSearch-backed index.

## Run the Goose MCP server

From the repo root:

```bash
uv sync --package knowledge-goose-mcp
uv run --package knowledge-goose-mcp knowledge-goose-mcp
```

In Goose, register a local STDIO extension with:

- command: `uv`
- args: `run --package knowledge-goose-mcp knowledge-goose-mcp`

You can label the extension `Glease`.
