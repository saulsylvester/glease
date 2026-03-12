# App

The `app/` directory contains the standalone local search application.

## Layout

- `backend/` contains the FastAPI API and sync worker.
- `frontend/` contains the React/Vite UI.

## Run

From the repo root:

```bash
docker compose up --build
```

Open:

- UI: `http://localhost:5173`
- API: `http://localhost:8000/health`

Source credentials are configured through the UI and the indexed corpus is shared with the Goose MCP companion in `../goose`.
