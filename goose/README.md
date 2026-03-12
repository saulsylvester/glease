# Goose MCP Companion

`goose/` contains the read-only MCP server that lets Goose search the shared Slack, GitHub, and Jira corpus.

## Local Run

From the repo root:

```bash
uv sync --package knowledge-goose-mcp
uv run --package knowledge-goose-mcp knowledge-goose-mcp
```

## Goose Extension Command

Use a local STDIO extension with:

- command: `uv`
- args: `run --package knowledge-goose-mcp knowledge-goose-mcp`

The extension display name can be `Glease`.
