FROM python:3.11-slim

WORKDIR /workspace

RUN pip install --no-cache-dir uv

COPY packages/core /workspace/packages/core
COPY app/backend /workspace/app/backend

RUN uv pip install --system -e /workspace/packages/core -e /workspace/app/backend

WORKDIR /workspace/app/backend

ENV PYTHONUNBUFFERED=1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
